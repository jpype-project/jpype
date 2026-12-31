# *****************************************************************************
#   Licensed under the Apache License, Version 2.0 (the "License");
#   you may not use this file except in compliance with the License.
#   You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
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
"""Python state on a Java thread that calls back into Python.

A thread created by the JVM has no Python thread state.  Each callback on it
used to create one and delete it again, so thread-local state was lost between
two callbacks on the same thread.
"""
import contextvars
import decimal
import gc
import subprocess
import sys
import threading
import time
import weakref

import jpype
from jpype import JImplements, JOverride
import common


class _Marker(object):
    pass


def _makeProbe():
    """A Callable that records what survives from one callback to the next."""

    @JImplements("java.util.concurrent.Callable")
    class Probe(object):
        def __init__(self):
            self.local = threading.local()
            self.var = contextvars.ContextVar("javathread_probe", default=None)
            self.kept = {"local": 0, "context": 0, "decimal": 0}
            self.threads = []
            self.idents = set()

        @JOverride
        def call(self):
            self.idents.add(threading.get_ident())
            self.threads.append(threading.current_thread())
            if hasattr(self.local, "x"):
                self.kept["local"] += 1
            self.local.x = 1
            if self.var.get() is not None:
                self.kept["context"] += 1
            self.var.set(1)
            if decimal.getcontext().prec == 7:
                self.kept["decimal"] += 1
            decimal.getcontext().prec = 7
            return None
    return Probe()


def _makeSentinel():
    """A Callable that leaves a weakly referenced object on the calling thread."""

    @JImplements("java.util.concurrent.Callable")
    class Sentinel(object):
        def __init__(self):
            self.local = threading.local()
            self.ref = None

        @JOverride
        def call(self):
            marker = _Marker()
            self.local.marker = marker
            self.ref = weakref.ref(marker)
            return None
    return Sentinel()


def _runOnJavaThread(task, count):
    Executors = jpype.JClass("java.util.concurrent.Executors")
    ArrayList = jpype.JClass("java.util.ArrayList")
    executor = Executors.newSingleThreadExecutor()
    try:
        tasks = ArrayList()
        for _ in range(count):
            tasks.add(task)
        for future in executor.invokeAll(tasks):
            future.get()
    finally:
        executor.shutdown()
        executor.awaitTermination(10, jpype.JClass("java.util.concurrent.TimeUnit").SECONDS)


def _collected(ref, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        gc.collect()
        if ref() is None:
            return True
        time.sleep(0.05)
    return False


@common.threadUnsafe  # starts its own threads
class JavaThreadStateTestCase(common.JPypeTestCase):

    def testStateSurvivesCallbacks(self):
        probe = _makeProbe()
        _runOnJavaThread(probe, 200)
        self.assertEqual(len(probe.idents), 1)
        self.assertEqual(probe.kept["local"], 199)
        self.assertEqual(probe.kept["context"], 199)
        self.assertEqual(probe.kept["decimal"], 199)

    def testSameThreadObject(self):
        probe = _makeProbe()
        _runOnJavaThread(probe, 50)
        self.assertEqual(len(set(map(id, probe.threads))), 1)

    def testStateFreedWhenThreadExits(self):
        sentinel = _makeSentinel()
        _runOnJavaThread(sentinel, 3)
        self.assertIsNotNone(sentinel.ref)
        # The Java thread is gone once the executor has terminated, and its
        # Python state, with everything stored on it, goes with it.
        self.assertTrue(_collected(sentinel.ref),
                        "state of an exited Java thread was not released")

    def testManyShortLivedThreadsDoNotAccumulate(self):
        refs = []
        for _ in range(20):
            sentinel = _makeSentinel()
            _runOnJavaThread(sentinel, 1)
            refs.append(sentinel.ref)
        for ref in refs:
            self.assertTrue(_collected(ref))

    def testPythonThreadsKeepTheirOwnState(self):
        # A Python thread already has a state; a callback from Java on it
        # runs there and must not be affected.
        probe = _makeProbe()
        FutureTask = jpype.JClass("java.util.concurrent.FutureTask")
        result = []

        def work():
            for _ in range(5):
                task = FutureTask(probe)
                task.run()  # Java calls the proxy on this Python thread
                task.get()
            result.append((dict(probe.kept), len(probe.idents)))
        t = threading.Thread(target=work)
        t.start()
        t.join()
        self.assertEqual(result[0][0]["local"], 4)
        self.assertEqual(result[0][1], 1)


class JavaThreadStateShutdownTestCase(common.JPypeTestCase):

    def testShutdownWithLiveJavaThread(self):
        script = """
import jpype
from jpype import JImplements, JOverride
jpype.startJVM()
CompletableFuture = jpype.JClass("java.util.concurrent.CompletableFuture")

@JImplements("java.lang.Runnable")
class Task:
    @JOverride
    def run(self):
        pass

# The common pool uses daemon threads, so shutdownJVM() does not wait for them.
for _ in range(8):
    CompletableFuture.runAsync(Task()).get()
# The pool threads are still alive, each holding a kept Python state.
jpype.shutdownJVM()
print("clean exit")
"""
        result = subprocess.run([sys.executable, "-c", script],
                                capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"clean exit", result.stdout)

    def testShutdownWhileJavaThreadsExit(self):
        # Non-daemon threads exit while shutdownJVM() runs.  Their Python
        # state is released as each thread exits, which must neither wait on
        # the shutdown nor touch the interpreter or the JVM after they are gone.
        script = """
import jpype
from jpype import JImplements, JOverride
jpype.startJVM()
Executors = jpype.JClass("java.util.concurrent.Executors")

@JImplements("java.lang.Runnable")
class Task:
    @JOverride
    def run(self):
        pass

ex = Executors.newFixedThreadPool(4)
for _ in range(8):
    ex.submit(Task()).get()
ex.shutdown()
jpype.shutdownJVM()
print("clean exit")
"""
        for _ in range(15):
            result = subprocess.run([sys.executable, "-c", script],
                                    capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"clean exit", result.stdout)
