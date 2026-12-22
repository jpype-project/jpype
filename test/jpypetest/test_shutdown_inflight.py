# *****************************************************************************
#   Licensed under the Apache License, Version 2.0 (the "License");
#   you may not use this file except in compliance with the License.
#   You may obtain a copy of the License at
#
#       http://www.apache.org/licenses/LICENSE-2.0
#
#   Unless required by applicable law or agreed to in writing, software
#   distributed under the License is distributed on an "AS IS" BASIS,
#   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#   See the License for the specific language governing permissions and
#   limitations under the License.
#
#   See NOTICE file for details.
#
# *****************************************************************************
"""Shutting down while Java threads are running Python callbacks.

The callbacks are still running when shutdownJVM() returns.  When the
interpreter then finalizes, Python ends every thread that tries to take the GIL
again.  On Linux that is a forced unwind of the C++ stack, which must not run
the destructors of a call that has Java frames beneath it.  The process used to
crash with a segmentation fault at exit.
"""
import subprocess
import sys
import textwrap
import unittest

SCRIPT = textwrap.dedent("""
    import threading, time, jpype
    from jpype import JImplements, JOverride
    jpype.startJVM()
    Thread = jpype.JClass("java.lang.Thread")
    Executors = jpype.JClass("java.util.concurrent.Executors")
    started = threading.Event()

    @JImplements("java.lang.Runnable")
    class Inner:
        @JOverride
        def run(self):
            pass

    @JImplements("java.lang.Runnable")
    class Slow:
        @JOverride
        def run(self):
            started.set()
            for _ in range(40):
                time.sleep(0.02)
                try:
                    # A call back into Java, while shutdown is racing.
                    Executors.callable(Inner()).call()
                except BaseException:
                    pass

    for _ in range(6):
        thread = Thread(Slow())
        thread.setDaemon(True)
        thread.start()
    started.wait(10)
    time.sleep(0.05)
    jpype.shutdownJVM()
    print("shutdown returned", flush=True)
""")


class ShutdownWithCallbacksInFlightTest(unittest.TestCase):

    def testExitStatusIsClean(self):
        # The crash happens while the interpreter finalizes, after the script
        # has printed its last line, so only the exit status shows it.
        for attempt in range(3):
            result = subprocess.run([sys.executable, "-c", SCRIPT],
                                    capture_output=True, text=True, timeout=60)
            self.assertIn("shutdown returned", result.stdout, result.stderr)
            self.assertEqual(result.returncode, 0,
                             "attempt %d: %s" % (attempt, result.stderr[-500:]))


# A daemon thread that is converting an argument for a Java call, with a
# Java frame beneath it, when the JVM is shut down.  When the conversion
# returns the thread must not call into the dead JVM: that call never
# returns, and the thread holds the GIL while it waits.
CONVERSION_SCRIPT = textwrap.dedent("""
    import threading, jpype
    from jpype import JConversion
    jpype.startJVM()
    JS = jpype.JClass("java.lang.String")
    entered = threading.Event()
    release = threading.Event()
    finished = threading.Event()
    result = {}

    class Foo:
        pass

    @JConversion("java.lang.CharSequence", instanceof=Foo)
    def conv(jcls, obj):
        entered.set()
        release.wait()
        return "abc"

    def work():
        try:
            # Attaches this thread to the JVM as a daemon.
            result["daemon"] = jpype.JClass("java.lang.Thread").currentThread().isDaemon()
            JS("abcd").contains(Foo())
            result["exc"] = "none"
        except BaseException as ex:
            result["exc"] = type(ex).__name__
        finally:
            finished.set()

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    assert entered.wait(20), "conversion never started"
    jpype.shutdownJVM()
    print("shutdown returned", flush=True)
    release.set()
    if not finished.wait(20):
        print("worker never finished", flush=True)
    print("main alive", result.get("daemon"), result.get("exc"), flush=True)
""")

# A Java daemon thread that is inside a Python proxy when the JVM is shut down.
PROXY_SCRIPT = textwrap.dedent("""
    import os, threading, time, jpype
    from jpype import JImplements, JOverride
    jpype.startJVM()
    Thread = jpype.JClass("java.lang.Thread")
    started = threading.Event()
    release = threading.Event()
    resumed = threading.Event()
    tid = []

    @JImplements("java.lang.Runnable")
    class Slow:
        @JOverride
        def run(self):
            tid.append(threading.get_native_id())
            started.set()
            release.wait()
            resumed.set()

    thread = Thread(Slow())
    thread.setDaemon(True)
    thread.start()
    assert started.wait(20), "proxy never started"
    jpype.shutdownJVM()
    print("shutdown returned", flush=True)
    release.set()
    assert resumed.wait(20), "proxy never resumed"
    # The abandoned thread ends itself; wait for the kernel to say so.
    path = "/proc/self/task/%d" % tid[0]
    for _ in range(300):
        if not os.path.exists(path):
            break
        time.sleep(0.1)
    print("thread gone", not os.path.exists(path), flush=True)
    print("main alive", flush=True)
""")

# The Python class customizer runs inside a Java call into JPype (newWrapper).
# The JVM is shut down while it waits, and then it raises: converting the
# error into a Java exception is a call into the dead JVM, from a thread that
# holds the GIL.
GATE_SCRIPT = textwrap.dedent("""
    import os, sys, threading, time, jpype
    from jpype import JImplementationFor
    jpype.startJVM()
    entered = threading.Event()
    release = threading.Event()
    raising = threading.Event()
    finished = threading.Event()
    tid = []

    @JImplementationFor("java.util.zip.Adler32")
    class _Custom:
        def __jclass_init__(cls):
            tid.append(threading.get_native_id())
            entered.set()
            release.wait()
            raising.set()
            raise RuntimeError("customizer failed")

    def work():
        try:
            jpype.JClass("java.util.zip.Adler32")
        except BaseException:
            pass
        finished.set()

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    assert entered.wait(20), "customizer never started"
    jpype.shutdownJVM()
    print("shutdown returned", flush=True)
    release.set()
    assert raising.wait(20), "customizer never resumed"

    def sample():
        try:
            with open("/proc/self/task/%d/stat" % tid[0]) as f:
                fields = f.read().rsplit(")", 1)[1].split()
        except OSError:
            return ("gone", 0)
        # state, then utime + stime in clock ticks
        return (fields[0], int(fields[11]) + int(fields[12]))

    # The thread has to be asleep (not on the CPU) and use no CPU time for a
    # sustained time, with this thread sleeping so that the GIL is free, and
    # it must never come back from the Java call.  A thread that was only
    # waiting for the GIL would have taken it during that time.  What this
    # cannot tell apart: a thread parked by the fix and one blocked for some
    # other reason after "raising" was set.  Without the fix the thread holds
    # the GIL while it calls into the dead JVM, and the process fails at this
    # point instead of reaching the sampling below.
    start = time.monotonic()
    calm = 0
    last = sample()
    for _ in range(300):
        time.sleep(0.1)
        now = sample()
        calm = calm + 1 if (now[0] == "S" and now[1] == last[1]) else 0
        last = now
        if calm >= 10 and time.monotonic() - start >= 1.0:
            break
    ok = calm >= 10 and time.monotonic() - start >= 1.0 and not finished.is_set()
    print("parked", ok, flush=True)
    print("main alive", flush=True)
""")

# Same, but the interface is closed by hand with the JVM still running.
FORCED_GATE_SCRIPT = textwrap.dedent("""
    import os, sys, threading, time, jpype
    import _jpype
    from jpype import JImplementationFor
    jpype.startJVM()
    entered = threading.Event()
    release = threading.Event()

    @JImplementationFor("java.util.zip.Adler32")
    class _Custom:
        def __jclass_init__(cls):
            entered.set()
            release.wait()
            raise RuntimeError("customizer failed")

    def work():
        try:
            jpype.JClass("java.util.zip.Adler32")
        except BaseException:
            pass

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    assert entered.wait(20), "customizer never started"
    _jpype._closeJNIForTest()
    release.set()
    for _ in range(300):
        if _jpype._parkedCountForTest() == 1:
            break
        time.sleep(0.1)
    print("parked", _jpype._parkedCountForTest(), flush=True)
    print("main alive", flush=True)
    # The parked thread holds a monitor that the real shutdown needs.
    os._exit(0)
""")


# Threads that hold the GIL (inside C code) between calls into Java while the
# JVM shuts down.
GIL_HOLDER_SCRIPT = textwrap.dedent("""
    import ctypes, faulthandler, threading, time, jpype
    jpype.startJVM()
    sleep = ctypes.PyDLL(None).usleep      # a PyDLL call keeps the GIL
    StringBuilder = jpype.JClass("java.lang.StringBuilder")
    stop = threading.Event()
    seen = {}
    calls = []
    lock = threading.Lock()
    done = []
    shutdown_done = threading.Event()
    after = [0] * 12     # calls per worker that began after shutdown returned

    def work(index):
        sb = StringBuilder()
        while not stop.is_set():
            time.sleep(0.0005)     # lets other threads run
            sleep(300)
            late = shutdown_done.is_set()
            try:
                sb.append("x")
                with lock:
                    calls.append(1)
            except BaseException as ex:
                with lock:
                    seen[type(ex).__name__] = seen.get(type(ex).__name__, 0) + 1
            if late:
                after[index] += 1
        done.append(1)

    threads = [threading.Thread(target=work, args=(i,), daemon=True)
               for i in range(12)]
    for t in threads:
        t.start()
    while len(calls) < 200:
        time.sleep(0.01)
    jpype.shutdownJVM()
    print("shutdown returned", flush=True)
    shutdown_done.set()
    # Every worker has to make at least one call after shutdown.
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline and min(after) < 1:
        time.sleep(0.01)
    missing = [i for i, n in enumerate(after) if n < 1]
    print("workers called after shutdown", not missing, flush=True)
    if missing:
        print("missing workers", missing, flush=True)
        faulthandler.dump_traceback(all_threads=True)
    stop.set()
    for _ in range(300):
        if len(done) == len(threads):
            break
        time.sleep(0.1)
    print("workers done", len(done) == len(threads), flush=True)
    print("errors", sorted(seen), flush=True)
""")

# A Java thread (it has no Python thread state) enters a native that Java calls
# after the JNI interface is closed, while a Python thread holds the GIL.  The
# interface is closed by hand with the JVM still running.  The Java thread does
# not hold the GIL, so it must not be mistaken for a thread that does and be
# made to release the spinner's GIL.
JAVA_THREAD_SCRIPT = textwrap.dedent("""
    import os, threading, time, jpype
    import _jpype
    from jpype import JImplements, JOverride
    jpype.startJVM()
    Executors = jpype.JClass("java.util.concurrent.Executors")
    TimeUnit = jpype.JClass("java.util.concurrent.TimeUnit")
    fired = threading.Event()
    stop = threading.Event()
    count = [0]

    @JImplements("java.lang.Runnable")
    class Task:
        @JOverride
        def run(self):
            fired.set()

    def spin():
        n = 0
        while not stop.is_set():
            n += 1
            count[0] = n

    # The pool thread is created by Java and has no Python state.  It calls
    # the proxy a second from now, after the interface is closed.
    pool = Executors.newSingleThreadScheduledExecutor()
    pool.schedule(Task(), 1500, TimeUnit.MILLISECONDS)
    spinner = threading.Thread(target=spin, daemon=True)
    spinner.start()
    _jpype._closeJNIForTest()
    # No more calls into Java from this thread.
    for _ in range(300):
        if _jpype._parkedCountForTest() >= 1:
            break
        time.sleep(0.05)
    print("parked", _jpype._parkedCountForTest(), flush=True)
    before = count[0]
    time.sleep(1.0)
    print("spinner advanced", count[0] > before, flush=True)
    print("proxy body ran", fired.is_set(), flush=True)
    print("main alive", flush=True)
    os._exit(0)
""")

# A package keeps a global reference to its Java package in a capsule.  The
# capsule is freed after the JNI interface was closed, while the JVM is still
# marked as running; its destructor is called by CPython and must not throw.
PACKAGE_CAPSULE_SCRIPT = textwrap.dedent("""
    import ctypes, os, jpype
    import _jpype
    jpype.startJVM()
    pkg = jpype.JPackage("java.util")
    pkg.ArrayList
    capsule = pkg.__dict__.pop("_jpackage")
    _jpype._closeJNIForTest()
    # The package code keeps one reference to the capsule that nothing
    # releases, so give it back to make the next release the last one.
    ctypes.pythonapi.Py_DecRef(ctypes.py_object(capsule))
    print("releasing", flush=True)
    del capsule
    print("released", flush=True)
    os._exit(0)
""")

# What a thread sees when it uses Java after shutdownJVM().
AFTER_SCRIPT = textwrap.dedent("""
    import jpype
    from jpype import JClass, JArray, JInt
    jpype.startJVM()
    sb = JClass("java.lang.StringBuilder")("x")
    text = JClass("java.lang.String")("hello")
    numbers = JArray(JInt)(3)
    point = JClass("java.awt.Point")(1, 2)
    jpype.shutdownJVM()

    def expect(name, call):
        try:
            call()
        except jpype.JVMNotRunning:
            print(name, "JVMNotRunning")
        except BaseException as ex:
            print(name, "WRONG", type(ex).__name__)
        else:
            print(name, "NO ERROR")

    def sync():
        with jpype.synchronized(sb):
            pass

    expect("method", lambda: sb.append("y"))
    expect("field", lambda: point.x)
    expect("array", lambda: numbers[0])
    expect("string", lambda: str(text))
    expect("new", lambda: JClass("java.lang.StringBuilder")())
    expect("synchronized", sync)
    # Dropping the last reference to a Java object is silent.
    del sb, text, numbers, point
    print("dropped")
""")


def run_script(script, timeout=45):
    try:
        return subprocess.run([sys.executable, "-c", script], capture_output=True,
                              text=True, timeout=timeout)
    except subprocess.TimeoutExpired as ex:
        out = ex.stdout.decode() if isinstance(ex.stdout, bytes) else (ex.stdout or "")
        err = ex.stderr.decode() if isinstance(ex.stderr, bytes) else (ex.stderr or "")
        raise AssertionError("script hung after %ds\nstdout: %s\nstderr: %s"
                             % (timeout, out, err[-500:]))


linux_only = unittest.skipUnless(sys.platform.startswith("linux"),
                                 "reads /proc/self/task")


class ShutdownWithThreadsInJavaCallsTest(unittest.TestCase):

    def testConversionResumedAfterShutdown(self):
        """A thread that resumes in a conversion callback after shutdown.

        Without the fix the thread calls into the dead JVM while holding the
        GIL, and the process hangs.  This is the detection test for that hang.
        """
        result = run_script(CONVERSION_SCRIPT)
        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        self.assertIn("shutdown returned", result.stdout)
        self.assertNotIn("worker never finished", result.stdout)
        # The conversion returns a str, which is not a Java object, so the
        # call fails with TypeError and cleaning up after it must not call
        # into the JVM.  Only TypeError is accepted: JVMNotRunning would mean
        # the cleanup reached for the dead JVM.  This does not show that the
        # thread never touches memory that shutdown has freed.
        self.assertRegex(result.stdout, r"main alive True TypeError")

    @linux_only
    def testErrorConversionAfterShutdownParksThread(self):
        """A class customizer that raises after the JVM was shut down.

        The error has to be turned into a Java exception, which is a call
        into the dead JVM from a thread holding the GIL.  The thread must be
        stopped without that call and without keeping the GIL.
        """
        result = run_script(GATE_SCRIPT)
        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        self.assertIn("shutdown returned", result.stdout)
        self.assertIn("parked True", result.stdout)
        self.assertIn("main alive", result.stdout)
        self.assertNotIn("unexpected error occurred", result.stderr)

    @linux_only
    def testProxyResumedAfterShutdown(self):
        """Regression test: a proxy call resumed after shutdown ends its thread.

        The thread is stopped by the proxy code that predates the JNI guards,
        and this test passes without them.  It does not show the guards in
        hostInvoke; it only checks that a proxy thread resumed after shutdown
        is gone and that the interpreter exits normally.
        """
        result = run_script(PROXY_SCRIPT)
        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        self.assertIn("main alive", result.stdout)
        self.assertIn("thread gone True", result.stdout)
        self.assertIn("blocked python proxy", result.stderr)

    @unittest.skipIf(sys.platform == "win32",
                     "the script calls usleep through ctypes.PyDLL(None), "
                     "which does not exist on Windows")
    def testGilHoldersRacingShutdownStillRaise(self):
        """Regression test: GIL holders racing shutdown still get JVMNotRunning.

        Twelve threads alternate between a C call that keeps the GIL and a
        Java call, and the JVM is shut down under them.  Each call either
        completes or raises JVMNotRunning, shutdown returns, and every
        worker makes at least one more call after it returned.

        This does not detect the hang: it passes on the code without the JNI
        guards, because the window in which a GIL holder can reach a dying
        JVM is a few milliseconds and cannot be forced from Python, and
        after shutdown the older entry checks already refuse nearly every
        call.  It checks that the guards do not break the threads that
        merely race with shutdown.  It can fail on either code if a worker
        is descheduled inside a Java call that never returns.  It also does
        not detect the CPython 3.8-3.11 holdsRight() defect;
        testJavaThreadIsNotAGilHolder is the test that does.
        """
        result = run_script(GIL_HOLDER_SCRIPT)
        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        self.assertIn("shutdown returned", result.stdout)
        self.assertIn("workers called after shutdown True", result.stdout,
                      result.stderr[-1500:])
        self.assertIn("workers done True", result.stdout)
        self.assertIn("errors ['JVMNotRunning']", result.stdout)

    def testJavaUseAfterShutdown(self):
        """Regression test: every kind of Java use after shutdown raises.

        The entry points already check that the JVM is running, so this
        passes without the JNI guards.  It does not detect the hang.  It
        pins the exception a caller sees, and that dropping the last
        reference to a Java object afterwards is silent.
        """
        result = run_script(AFTER_SCRIPT)
        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        for name in ("method", "field", "array", "string", "new", "synchronized"):
            self.assertIn("%s JVMNotRunning" % name, result.stdout, result.stderr[-500:])
        self.assertIn("dropped", result.stdout)

    @unittest.skipUnless(hasattr(__import__("_jpype"), "_closeJNIForTest"),
                         "needs a build with JP_INSTRUMENTATION "
                         "(cmake -DENABLE_COVERAGE=ON); test hooks are absent")
    def testErrorConversionAfterBarrierParksThread(self):
        """The same as the real-shutdown test, closing the interface by hand.

        Runs only on a build with the test hooks (JP_INSTRUMENTATION), which
        is the build made with ENABLE_COVERAGE=ON; the coverage job in
        .github/workflows/build.yml does that, and a normal build skips it.
        The JVM stays alive, so the parked thread can be counted.
        """
        result = run_script(FORCED_GATE_SCRIPT)
        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        self.assertIn("parked 1", result.stdout)
        self.assertIn("main alive", result.stdout)
        self.assertNotIn("unexpected error occurred", result.stderr)

    @unittest.skipUnless(hasattr(__import__("_jpype"), "_closeJNIForTest"),
                         "needs a build with JP_INSTRUMENTATION "
                         "(cmake -DENABLE_COVERAGE=ON); test hooks are absent")
    def testJavaThreadIsNotAGilHolder(self):
        """A Java thread entering a native after the interface closed is not parked
        as if it held the GIL, while a Python thread holds it.

        Detects the fault on CPython before 3.12, where the current thread
        state is one process-wide value, so a thread without a Python state
        reads as holding the GIL whenever another thread has it.  The thread
        was then made to release the spinner's GIL.  On 3.12 and later the
        state is per thread and the test passes with or without the
        comparison; it is a test of that version range only.  It runs only on
        the instrumented build (it needs the hook that closes the interface by
        hand), and the thread it parks stays parked.
        """
        result = run_script(JAVA_THREAD_SCRIPT)
        self.assertEqual(result.returncode, 0,
                         result.stderr[-800:] + result.stdout[-800:])
        self.assertIn("parked 1", result.stdout)
        self.assertIn("spinner advanced True", result.stdout)
        self.assertIn("main alive", result.stdout)

    @unittest.skipUnless(hasattr(__import__("_jpype"), "_closeJNIForTest"),
                         "needs a build with JP_INSTRUMENTATION "
                         "(cmake -DENABLE_COVERAGE=ON); test hooks are absent")
    def testPackageCapsuleFreedAfterInterfaceClosed(self):
        """Freeing a package capsule after the interface closed does not throw.

        The destructor runs inside CPython, so an exception leaving it ends
        the process in std::terminate.  The package code leaks one reference
        to the capsule, so the script returns that reference by hand to make
        the release happen at a known point.  Runs only on the instrumented
        build (it needs the hook that closes the interface by hand).
        """
        result = run_script(PACKAGE_CAPSULE_SCRIPT)
        self.assertEqual(result.returncode, 0,
                         result.stderr[-800:] + result.stdout[-800:])
        self.assertIn("released", result.stdout)


if __name__ == "__main__":
    unittest.main()
