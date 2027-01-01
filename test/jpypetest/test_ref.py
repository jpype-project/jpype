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
import os
import subprocess
import sys
import _jpype
import jpype
from jpype import JImplements, JOverride
from jpype.types import *
import common


class ReferenceQueueTestCase(common.JPypeTestCase):
    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.refqueue = jpype.JClass(
            'org.jpype.ref.JPypeReferenceQueue').getInstance()

    def testAccess(self):
        # Make sure we can get the instance
        self.assertTrue(self.refqueue != None)

    def testRunning(self):
        # Get the queue instance
        self.assertTrue(self.refqueue.isRunning())

    def testRefs(self):
        # This routine will exercise each of the clean up paths once
        fixture = JClass("jpype.common.Fixture")()

        def f():
            # Create a proxy to test the proxy path
            @JImplements("java.util.function.Supplier")
            class MySupplier(object):
                @JOverride
                def get(self):
                    # Send a Python exc to trigger Python ref path
                    raise RuntimeError("foo")
            try:
                u = MySupplier()
                fixture.callSupplier(u)
            except RuntimeError as ex:
                pass
        f()

        # Force a direct byffer and then trash it
        b = bytearray([1, 2, 3])
        _jpype.convertToDirectBuffer(b, False)

        # Then force a GC to clean it up
        jpype.java.lang.System.gc()

        # We can't check the results here as the GC may chose not
        # to run which would trigger a failure


@common.unittest.skipIf(common.isAndroid(), "needs a subprocess and startJVM")
class ReferenceQueueExitTestCase(common.unittest.TestCase):
    """Where the JVM outlives Python (Android), the reference queue must not
    call into Python while the interpreter is exiting."""

    def run_child(self, code):
        p = subprocess.run([sys.executable, "-c", code],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def testStopWorker(self):
        # The exit hook that Android registers stops the worker thread, but
        # keeps the references, so Java can still use a proxy afterwards.
        out = self.run_child(
            "import jpype, jpype._core\n"
            "from jpype import JClass, JProxy\n"
            "jpype.startJVM()\n"
            "queue = JClass('org.jpype.ref.JPypeReferenceQueue').getInstance()\n"
            "jpype._core._JStopReferenceQueue()\n"
            "Thread = JClass('java.lang.Thread')\n"
            "names = [str(t.getName()) for t in Thread.getAllStackTraces().keySet()]\n"
            "print('worker', 'Python Reference Queue' in names)\n"
            "print('running', queue.isRunning())\n"
            "before = queue.getQueueSize()\n"
            "calls = []\n"
            "proxy = JProxy('java.lang.Runnable', dict={'run': lambda: calls.append(1)})\n"
            "Thread(proxy).run()\n"
            "print('kept', queue.getQueueSize() > before, len(calls))\n")
        self.assertIn("worker False", out)
        self.assertIn("running True", out)
        self.assertIn("kept True 1", out)

    def testStopThenStart(self):
        # stop() releases every reference it holds and refuses new ones
        # until the queue is started again.
        out = self.run_child(
            "import jpype\n"
            "from jpype import JClass, JProxy\n"
            "jpype.startJVM()\n"
            "import sys\n"
            "queue = JClass('org.jpype.ref.JPypeReferenceQueue').getInstance()\n"
            "held = JClass('java.util.ArrayList')()\n"
            "class Target:\n"
            "    def run(self):\n"
            "        pass\n"
            "target = Target()\n"
            "base = sys.getrefcount(target)\n"
            "held.add(JProxy('java.lang.Runnable', inst=target))\n"
            "print('held', sys.getrefcount(target) > base)\n"
            "queue.stop()\n"
            "print('flushed', queue.getQueueSize(), sys.getrefcount(target) - base)\n"
            "queue.start()\n"
            "calls = []\n"
            "proxy = JProxy('java.lang.Runnable', dict={'run': lambda: calls.append(1)})\n"
            "JClass('java.lang.Thread')(proxy).run()\n"
            "print('tracked', queue.getQueueSize() > 0, len(calls))\n")
        self.assertIn("held True", out)
        # The proxy's reference was released once, and the set is empty.
        self.assertIn("flushed 0 0", out)
        self.assertIn("tracked True 1", out)


@common.unittest.skipIf(common.isAndroid(), "needs a subprocess and startJVM")
class ReferenceQueueRunningJVMTestCase(common.unittest.TestCase):
    """ A JVM that Python leaves running at exit must not call into Python
    while the interpreter is finalizing (#2065). """

    def _run(self, options, script="jpype.startJVM()\n"):
        # Exit handlers run in reverse, so this one comes after that of JPype.
        prefix = (
            "import atexit, gc, os, sys, time\n"
            "main = os.getpid()\n"
            "def report():\n"
            "    if os.getpid() != main:\n"
            "        return\n"
            "    threads = jpype.JClass('java.lang.Thread').getAllStackTraces().keySet()\n"
            "    names = [str(t.getName()) for t in threads]\n"
            "    print('main', 'main' in names, 'worker', 'Python Reference Queue' in names)\n"
            "atexit.register(report)\n"
            "import jpype, jpype.config\n")
        for option in options:
            prefix += "jpype.config.%s = False\n" % option
        result = subprocess.run([sys.executable, "-c", prefix + script], timeout=60,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def _assertStopped(self, *args):
        result = self._run(*args)
        self.assertIn(b"main True worker False", result.stdout)

    def testNotDestroyed(self):
        self._assertStopped(["destroy_jvm"])

    def testNotNotified(self):
        self._assertStopped(["onexit"])

    def testFailedStart(self):
        # The JVM runs on if the start fails after it is up.
        self._assertStopped(
            ["destroy_jvm"],
            "@jpype.onJVMStart\n"
            "def fail():\n"
            "    raise ValueError('initializer')\n"
            "try:\n"
            "    jpype.startJVM()\n"
            "except ValueError:\n"
            "    pass\n")

    def testShutdownRaises(self):
        self._assertStopped(
            [],
            "import _jpype\n"
            "jpype.startJVM()\n"
            "def fail(*args):\n"
            "    raise RuntimeError('shutdown')\n"
            "_jpype.shutdown = fail\n")

    def testErrorNotPrinted(self):
        # An error in the stop itself is not worth a traceback at exit.  Stop
        # the thread first, as it could end the process.
        result = self._run(
            ["destroy_jvm"],
            "import _jpype, jpype._core\n"
            "jpype.startJVM()\n"
            "jpype._core._stopReferenceWorker()\n"
            "def fail():\n"
            "    print('failed')\n"
            "    raise ValueError('stop')\n"
            "_jpype.isStarted = fail\n")
        self.assertIn(b"failed", result.stdout)
        self.assertNotIn(b"Traceback", result.stderr)

    @common.unittest.skipUnless(hasattr(os, "fork"), "needs fork")
    def testForkedChild(self):
        # A child has no Java threads.  Waiting for one takes 10 seconds.
        # A garbage collection there can ask Java for one too and then hangs,
        # which is another fault, so take that callback away.
        for option in ("destroy_jvm", "onexit"):
            result = self._run(
                [option],
                "jpype.startJVM()\n"
                "start = time.time()\n"
                "pid = os.fork()\n"
                "if pid == 0:\n"
                "    gc.callbacks.clear()\n"
                "    sys.exit(0)\n"
                "status = os.waitpid(pid, 0)[1]\n"
                "print('child', status, 'fast', time.time() - start < 8)\n")
            self.assertIn(b"child 0 fast True", result.stdout, option)


# Stops the process-wide worker and swaps _jpype.isStarted; threads
# restoring each other's replacement leave it raising for later tests.
@common.threadUnsafe
class ReferenceQueueStopWorkerTestCase(common.JPypeTestCase):
    """ The parts of the Android exit hook that can run inside the test
    session; the worker is restarted afterwards. """

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.queue = JClass('org.jpype.ref.JPypeReferenceQueue').getInstance()

    def workerAlive(self):
        Thread = JClass('java.lang.Thread')
        return any(str(t.getName()) == 'Python Reference Queue'
                   for t in Thread.getAllStackTraces().keySet())

    def testStopWorkerAndRestart(self):
        self.assertTrue(self.workerAlive())
        try:
            self.queue.stopWorker()
            self.assertFalse(self.workerAlive())
            self.queue.stopWorker()  # a second call returns at once
            self.assertTrue(self.queue.isRunning())
        finally:
            self.queue.start()
        self.assertTrue(self.workerAlive())

    def testExitHookHonoursOnexit(self):
        import jpype.config
        import jpype._core
        old = jpype.config.onexit
        jpype.config.onexit = False
        try:
            jpype._core._JStopReferenceQueue()
        finally:
            jpype.config.onexit = old
        self.assertTrue(self.workerAlive())

    def testExitHookIgnoresErrors(self):
        import jpype._core

        def fail():
            raise RuntimeError("no JVM")
        old = jpype._core._jpype.isStarted
        jpype._core._jpype.isStarted = fail
        try:
            jpype._core._JStopReferenceQueue()  # must not raise
        finally:
            jpype._core._jpype.isStarted = old
        self.assertTrue(self.workerAlive())
