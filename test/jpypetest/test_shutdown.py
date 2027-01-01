# *****************************************************************************
#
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
import subprocess
import sys
import unittest
import jpype
import subrun
import common


@subrun.TestCase
class ShutdownSignalRestoreTest(unittest.TestCase):
    """The JVM's fault handlers can be replaced while it runs; shutdownJVM
    must reinstate them before destroying the JVM or the first armed
    safepoint kills the process (see userguide, "Errors reported by Python
    fault handler").  This reproduces the exact kill chain: faulthandler
    enabled before the JVM exists, disabled after, restoring pre-JVM
    handlers over HotSpot's."""

    @classmethod
    def setUpClass(cls):
        import faulthandler
        faulthandler.enable()
        jpype.startJVM(convertStrings=False)
        faulthandler.disable()
        jpype.shutdownJVM()

    def testShutdownSurvived(self):
        # Reaching this line at all means the subprocess survived a shutdown
        # with the JVM's fault handlers clobbered.
        self.assertFalse(jpype.isJVMStarted())


class ShutdownSignalWarningTest(unittest.TestCase):

    def testNoWarningAfterShutdown(self):
        # The atexit hook shuts down again after an explicit shutdownJVM();
        # that second shutdown must do nothing (#1697).  So must calling
        # shutdownJVM() twice.  The warning only exists on POSIX; elsewhere
        # this checks that the repeated shutdowns are harmless.
        script = (
            "import jpype\n"
            "jpype.startJVM(convertStrings=False)\n"
            "jpype.shutdownJVM()\n"
            "jpype.shutdownJVM()\n"
            "print('done')\n"
        )
        result = subprocess.run([sys.executable, "-c", script],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"done", result.stdout)
        self.assertNotIn(b"signal handlers were replaced", result.stderr)

    def testRestoreWarning(self):
        if sys.platform == "win32":
            raise unittest.SkipTest("POSIX signal handling only")
        script = (
            "import faulthandler, jpype\n"
            "faulthandler.enable()\n"
            "jpype.startJVM(convertStrings=False)\n"
            "faulthandler.disable()\n"
            "jpype.shutdownJVM()\n"
        )
        result = subprocess.run([sys.executable, "-c", script],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"signal handlers were replaced", result.stderr)

    def testPreJVMHandlerRestored(self):
        # The JVM's lifetime must be handler-transparent: a handler installed
        # before startJVM works again after shutdownJVM.  The signal is sent
        # with os.kill so it is delivered asynchronously (no fault context);
        # without the post-destroy restore it would land in the dead JVM's
        # handler instead of Python's.
        if sys.platform == "win32":
            raise unittest.SkipTest("POSIX signal handling only")
        script = (
            "import jpype, os, signal\n"
            "hits = []\n"
            "signal.signal(signal.SIGSEGV, lambda s, f: hits.append(s))\n"
            "jpype.startJVM(convertStrings=False)\n"
            "jpype.shutdownJVM()\n"
            "os.kill(os.getpid(), signal.SIGSEGV)\n"
            "assert hits == [signal.SIGSEGV], hits\n"
            "print('PRE-JVM-RESTORED')\n"
        )
        result = subprocess.run([sys.executable, "-c", script],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"PRE-JVM-RESTORED", result.stdout)


class ShutdownFromOtherThreadTest(unittest.TestCase):
    def _check_shutdown(self, keep_worker_alive):
        script = """
import queue
import threading
import jpype
import sys

keep_alive = sys.argv[1] == "True"
ready = queue.Queue()
release = threading.Event()

def start():
    try:
        jpype.startJVM()
        thread = jpype.java.lang.Thread.currentThread()
        loader = jpype.java.lang.ClassLoader.getSystemClassLoader()
        assert thread.getContextClassLoader() == loader
        assert thread.getName() == "main", thread.getName()
        assert jpype.java.lang.System.getProperty("java.version")
    except BaseException as exc:
        ready.put(exc)
        return
    ready.put(None)
    release.wait()

worker = threading.Thread(target=start, daemon=True)
worker.start()
try:
    error = ready.get(timeout=10)
    if error is not None:
        raise error
    if not keep_alive:
        release.set()
        worker.join()
    assert worker.is_alive() == keep_alive
    jpype.shutdownJVM()
    assert not jpype.isJVMStarted()
    print("shutdown complete")
finally:
    release.set()
    worker.join(timeout=5)
"""
        result = subprocess.run(
            [sys.executable, "-c", script, str(keep_worker_alive)],
            capture_output=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"shutdown complete", result.stdout)

    def testAfterStartingThreadExits(self):
        self._check_shutdown(False)

    def testWhileStartingThreadIsAlive(self):
        self._check_shutdown(True)


class ShutdownParkedDaemonProxyTest(unittest.TestCase):
    """A Python proxy invoked from a *daemon* thread can still be blocked
    inside its Python callback when shutdownJVM() runs: DestroyJavaVM()
    only waits for non-daemon Java threads, so it returns - and frees every
    JPClass/context resource - while that thread is still parked
    underneath it. Releasing the callback afterwards used to resume
    execution on top of a destroyed JVM and segfault. JPype must instead
    detect this in hostInvoke() and get the thread off the JVM permanently
    (terminate it, or park it forever) rather than let it touch freed
    state.  Run out-of-process since a regression here is a hard crash.

    Covers both ways a thread can end up daemon-attached and parked inside
    hostInvoke():
      - java.lang.Thread(runnable): a JVM-native thread, never previously
        seen by Python, that calls straight into the proxy (Java -> Python).
      - a plain Python threading.Thread that calls into Java through a
        Java-typed reference to the same proxy, which routes back into the
        same callback on that same OS thread (Python -> Java -> Python).
        This thread auto-attaches as a daemon via JPContext::getEnv()'s
        AttachCurrentThreadAsDaemon fallback the first time it touches
        Java, so it is exposed to the same race, but arrives at
        hostInvoke() with GIL/thread-state history a java.lang.Thread never
        has (it already had a live PyThreadState before touching Java)."""

    _SPAWN_JAVA_THREAD = (
        "jthread = jpype.java.lang.Thread(runnable)\n"
        "jthread.setDaemon(True)\n"
        "jthread.start()\n"
    )

    _SPAWN_PYTHON_THREAD = (
        "jrunnable = jpype.java.lang.Runnable @ runnable\n"
        "def worker():\n"
        "    jrunnable.run()\n"
        "jthread = threading.Thread(target=worker, daemon=True)\n"
        "jthread.start()\n"
    )

    def _run(self, action, spawn):
        script = (
            "import threading, time, jpype\n"
            "from jpype import JImplements, JOverride\n"
            "jpype.startJVM(convertStrings=False)\n"
            "started = threading.Event()\n"
            "release = threading.Event()\n"
            "@JImplements(jpype.java.lang.Runnable)\n"
            "class Parked:\n"
            "    @JOverride\n"
            "    def run(self):\n"
            "        started.set()\n"
            "        release.wait()\n"
            f"        {action}\n"
            "runnable = Parked()\n"
            f"{spawn}"
            "assert started.wait(timeout=10)\n"
            "time.sleep(0.2)\n"
            "jpype.shutdownJVM()\n"
            "release.set()\n"
            "time.sleep(1)\n"
            "print('SURVIVED')\n"
        )
        result = subprocess.run([sys.executable, "-c", script],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"SURVIVED", result.stdout)
        self.assertIn(b"Application error, blocked python proxy attached as "
                      b"a daemon thread and called after JVM shutdown",
                      result.stderr)

    def testRaiseAfterShutdownJavaThread(self):
        # Callback resumes and raises - exercises the exception-conversion
        # path (JPPythonError::toJava), which needs the freed exception
        # classes.
        self._run("raise RuntimeError('boom after JVM destroyed')",
                  self._SPAWN_JAVA_THREAD)

    def testCallAfterShutdownJavaThread(self):
        # Callback resumes and makes a fresh JNI call - exercises the case
        # where the callback doesn't merely return but tries to use the
        # (destroyed) JVM again.
        self._run("jpype.java.lang.System.currentTimeMillis()",
                  self._SPAWN_JAVA_THREAD)

    def testRaiseAfterShutdownPythonThread(self):
        self._run("raise RuntimeError('boom after JVM destroyed')",
                  self._SPAWN_PYTHON_THREAD)

    def testCallAfterShutdownPythonThread(self):
        self._run("jpype.java.lang.System.currentTimeMillis()",
                  self._SPAWN_PYTHON_THREAD)


class ShutdownInsideCallTest(unittest.TestCase):
    """Python code that runs during a call to Java can't shut the JVM down:
    the call goes on to use Java (#2060), or Java itself waits for the code to
    return (#2061).  This crashed or hung, so each test has its own process.
    """

    _SETUP = (
        "import ctypes, sys\n"
        "if sys.platform == 'linux':\n"
        "    ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)\n"
        "import jpype\n"
        "from jpype import JArray, JClass, JImplementationFor, JInt\n"
        "refused = []\n"
        "def shutdown():\n"
        "    try:\n"
        "        jpype.shutdownJVM()\n"
        "    except RuntimeError as ex:\n"
        "        assert 'during a call to Java' in str(ex), ex\n"
        "        refused.append(ex)\n"
        "    else:\n"
        "        raise AssertionError('the JVM was shut down')\n"
    )

    # Once the calls have returned the JVM can be shut down.
    _END = (
        "assert JClass('java.lang.Integer').toString(5) == '5'\n"
        "jpype.shutdownJVM()\n"
        "assert not jpype.isJVMStarted()\n"
        "print('DONE')\n"
    )

    def _run(self, script):
        result = subprocess.run([sys.executable, "-c", self._SETUP + script + self._END],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"DONE", result.stdout)

    def testConversion(self):
        self._run(
            "class Index:\n"
            "    def __index__(self):\n"
            "        shutdown()\n"
            "        return 1\n"
            "class Items:\n"
            "    def __len__(self):\n"
            "        return 1\n"
            "    def __getitem__(self, i):\n"
            "        shutdown()\n"
            "        return 7\n"
            "jpype.startJVM(convertStrings=False)\n"
            "assert JClass('java.lang.Integer').toString(Index()) == '1'\n"
            "assert JClass('java.util.Arrays').toString(JArray(JInt)(Items())) == '[7]'\n"
            "array = JArray(JInt)(3)\n"
            "array[Index()] = Index()\n"
            "assert list(array) == [0, 1, 0]\n"
            "assert JInt(Index()) == 1\n"
            "assert len(refused) == 5, refused\n")

    def testCustomizer(self):
        self._run(
            "@JImplementationFor('java.util.zip.CRC32')\n"
            "class _CRC32:\n"
            "    def __jclass_init__(cls):\n"
            "        shutdown()\n"
            "jpype.startJVM(convertStrings=False)\n"
            "assert JClass('java.util.zip.CRC32')().getValue() == 0\n"
            "assert len(refused) == 1, refused\n")

    def testProxy(self):
        self._run(
            "jpype.startJVM(convertStrings=False)\n"
            "run = jpype.JProxy('java.lang.Runnable', dict={'run': shutdown})\n"
            "JClass('java.lang.Thread')(run).run()\n"
            "assert len(refused) == 1, refused\n")

    def testProxyNotCaught(self):
        # The error reaches the Python code that called Java.
        self._run(
            "jpype.startJVM(convertStrings=False)\n"
            "run = jpype.JProxy('java.lang.Runnable', dict={'run': jpype.shutdownJVM})\n"
            "try:\n"
            "    JClass('java.lang.Thread')(run).run()\n"
            "except RuntimeError as ex:\n"
            "    assert 'during a call to Java' in str(ex), ex\n"
            "else:\n"
            "    raise AssertionError('no error')\n")

    def testStartedByWorker(self):
        # The frames of the thread that started the JVM are counted apart.
        for alive in (True, False):
            self._run(
                "import threading\n"
                "started, end = threading.Event(), threading.Event()\n"
                "def start():\n"
                "    jpype.startJVM(convertStrings=False)\n"
                "    started.set()\n"
                "    end.wait()\n"
                "worker = threading.Thread(target=start, daemon=True)\n"
                "worker.start()\n"
                "assert started.wait(30)\n"
                "if not %s:\n"
                "    end.set()\n"
                "    worker.join()\n"
                "run = jpype.JProxy('java.lang.Runnable', dict={'run': shutdown})\n"
                "JClass('java.lang.Thread')(run).run()\n"
                "assert len(refused) == 1, refused\n" % alive)

    def testNotDestroyed(self):
        # Without destroy_jvm the JVM stays, so there is nothing to refuse.
        self._run(
            "import jpype.config\n"
            "jpype.config.destroy_jvm = False\n"
            "jpype.startJVM(convertStrings=False)\n"
            "class Index:\n"
            "    def __index__(self):\n"
            "        jpype.shutdownJVM()\n"
            "        return 1\n"
            "def get():\n"
            "    jpype.shutdownJVM()\n"
            "    return Index()\n"
            "supplier = jpype.JProxy('java.util.function.IntSupplier', dict={'getAsInt': get})\n"
            "stream = JClass('java.util.stream.IntStream').generate(supplier)\n"
            "assert stream.limit(3).sum() == 3\n"
            "assert JClass('java.lang.Integer').toString(Index()) == '1'\n"
            "assert jpype.isJVMStarted()\n"
            "jpype.config.destroy_jvm = True\n")

    def testAfterJavaException(self):
        # A frame that an exception leaves is closed too.
        self._run(
            "jpype.startJVM(convertStrings=False)\n"
            "try:\n"
            "    JClass('java.lang.Integer').parseInt('x')\n"
            "except JClass('java.lang.NumberFormatException'):\n"
            "    pass\n"
            "try:\n"
            "    JClass('java.lang.Integer').parseInt(object())\n"
            "except TypeError:\n"
            "    pass\n")


@subrun.TestCase
class AutoDetachAfterShutdownTest(unittest.TestCase):
    """Regression test for the JVM thread-attachment-leak fix
    (native/common/jp_context.cpp): a thread that auto-attached (or
    explicitly attached) to the JVM and is still alive/attached when the
    JVM shuts down must not crash the process later when it finally
    exits and its TLS auto-detach destructor fires -- by then the
    JavaVM* it captured at attach time may point into an already
    dlclose()'d/FreeLibrary()'d shared library
    (JPPlatformAdapter::unloadLibrary(), called from shutdownJVM() when
    freeJVM is set). The destructor must check
    JPContext_global->isRunning() before touching that pointer rather
    than assuming its own bookkeeping is still valid. Needs subrun since
    it starts and shuts down its own JVM."""

    @classmethod
    def setUpClass(cls):
        import threading

        jpype.startJVM(convertStrings=False)

        attached = threading.Event()
        release = threading.Event()

        def worker():
            # Implicit ("auto") attach -- first call into Java on this
            # brand-new native thread, registered as a daemon attach so
            # shutdownJVM()'s DestroyJavaVM() does not wait for it.
            jpype.JString("worker")
            attached.set()
            # Stay alive (and attached) until told to exit, so the JVM
            # shutdown below happens while this thread is still attached
            # -- this thread's eventual exit (after release.set(), below)
            # is what fires the auto-detach destructor post-shutdown.
            release.wait(timeout=10)

        t = threading.Thread(target=worker)
        t.start()
        if not attached.wait(timeout=10):
            raise RuntimeError("worker thread never attached")

        jpype.shutdownJVM()

        # Let the still-attached worker thread exit now that the JVM is
        # already down, then wait for it.
        release.set()
        t.join(timeout=10)
        cls.workerSurvived = not t.is_alive()

    def testSurvivedShutdownWhileAttached(self):
        # Reaching this line at all means the subprocess survived a
        # worker thread auto-detaching after the JVM it was attached to
        # had already shut down.
        self.assertTrue(self.workerSurvived)
        self.assertFalse(jpype.isJVMStarted())


@subrun.TestCase
class ShutdownTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        jpype.startJVM(convertStrings=False)

        # Create some resources
        cls.jstr = jpype.java.lang.String("good morning")
        cls.jobj = jpype.java.lang.Object()
        cls.jcls = jpype.JClass("java.lang.String")
        cls.jarray = jpype.JArray(jpype.JInt)([1, 2, 3, 4])
        cls.jobjarray = jpype.JArray(jpype.JString)(["a", "b"])
        cls.jobjiter = iter(cls.jobjarray)
        cls.IntArray = jpype.JArray(jpype.JInt)
        cls.jchar = jpype.JChar("a")
        cls.jcharBoxed = jpype.java.lang.Character("b")
        cls.jbool = jpype.JBoolean(True)
        cls.jboolBoxed = jpype.java.lang.Boolean(True)
        cls.jint = jpype.JInt(5)
        cls.jdouble = jpype.JDouble(1.5)

        # Then blow everything up
        jpype.shutdownJVM()

    def testArrayGet(self):
        with self.assertRaises(jpype.JVMNotRunning):
            type(self).jarray[0]

    def testArraySet(self):
        with self.assertRaises(jpype.JVMNotRunning):
            type(self).jarray[0] = 1

    def testArrayGetSlice(self):
        with self.assertRaises(jpype.JVMNotRunning):
            type(self).jarray[0:2]

    def testArraySetSlice(self):
        with self.assertRaises(jpype.JVMNotRunning):
            type(self).jarray[0:2] = [1, 2]

    def testArrayStr(self):
        with self.assertRaises(jpype.JVMNotRunning):
            str(type(self).jarray)

    def testClassCtor(self):
        with self.assertRaises(jpype.JVMNotRunning):
            obj = type(self).jcls()

    def testObjectInvoke(self):
        with self.assertRaises(jpype.JVMNotRunning):
            type(self).jobj.wait()

    def testObjectStr(self):
        with self.assertRaises(jpype.JVMNotRunning):
            str(type(self).jobj)

    def testStringInvoke(self):
        with self.assertRaises(jpype.JVMNotRunning):
            type(self).jstr.substring(1)

    def testStringStr(self):
        with self.assertRaises(jpype.JVMNotRunning):
            str(type(self).jstr)

    # Values whose class shutdownJVM() frees.
    def testArrayCtor(self):
        with self.assertRaises(jpype.JVMNotRunning):
            type(self).IntArray([1, 2])

    def testObjectArrayCtor(self):
        with self.assertRaises(jpype.JVMNotRunning):
            type(type(self).jobjarray)(["x"])

    # These already raised; kept so that later changes keep raising.
    def testObjectArrayGet(self):
        with self.assertRaises(jpype.JVMNotRunning):
            type(self).jobjarray[0]

    def testObjectArrayIter(self):
        with self.assertRaises(jpype.JVMNotRunning):
            next(type(self).jobjiter)

    def testCharCtor(self):
        with self.assertRaises(jpype.JVMNotRunning):
            jpype.JChar("x")

    # The char and boolean slots.
    def testCharStr(self):
        with self.assertRaises(jpype.JVMNotRunning):
            str(type(self).jchar)

    def testCharRepr(self):
        with self.assertRaises(jpype.JVMNotRunning):
            repr(type(self).jchar)

    def testCharHash(self):
        with self.assertRaises(jpype.JVMNotRunning):
            hash(type(self).jchar)

    def testCharCompare(self):
        with self.assertRaises(jpype.JVMNotRunning):
            type(self).jchar == "a"

    def testCharAdd(self):
        with self.assertRaises(jpype.JVMNotRunning):
            type(self).jchar + 1

    def testCharBool(self):
        with self.assertRaises(jpype.JVMNotRunning):
            bool(type(self).jchar)

    def testBoxedCharStr(self):
        with self.assertRaises(jpype.JVMNotRunning):
            str(type(self).jcharBoxed)

    def testBooleanStr(self):
        with self.assertRaises(jpype.JVMNotRunning):
            str(type(self).jbool)

    def testBoxedBooleanRepr(self):
        with self.assertRaises(jpype.JVMNotRunning):
            repr(type(self).jboolBoxed)

    # A hash slot reports its error as an error, not as a hash of 0.
    def testIntHash(self):
        with self.assertRaises(jpype.JVMNotRunning):
            hash(type(self).jint)

    def testDoubleHash(self):
        with self.assertRaises(jpype.JVMNotRunning):
            hash(type(self).jdouble)

    def testObjectHash(self):
        with self.assertRaises(jpype.JVMNotRunning):
            hash(type(self).jobj)

