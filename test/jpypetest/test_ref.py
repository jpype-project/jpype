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

    classes = os.path.join(os.path.dirname(__file__), '..', 'classes')

    def run_child(self, code):
        p = subprocess.run([sys.executable, "-c", code, self.classes],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def testStopWorker(self):
        # The exit hook that Android registers stops the worker thread, but
        # keeps the references, so Java can still use a proxy afterwards.
        out = self.run_child(
            "import sys, jpype, jpype._core\n"
            "from jpype import JClass, JProxy\n"
            "jpype.startJVM(classpath=[sys.argv[1]])\n"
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

    def testNoCleanupWhileFinalizing(self):
        # A Java thread enters the cleanup hook again and again while Python
        # exits without shutting the JVM down.  Without the guard this
        # aborts the process (seen on 3.12; from 3.14 a thread that waits for
        # the GIL during finalization hangs instead, so this can pass either
        # way there).
        self.run_child(
            "import sys, jpype, jpype.config\n"
            "from jpype import JClass, JLong\n"
            "jpype.config.onexit = False\n"
            "jpype.startJVM(classpath=[sys.argv[1]])\n"
            "native = JClass('org.jpype.ref.JPypeReferenceNative')\n"
            "method = native.class_.getMethod('removeHostReference', JLong, JLong)\n"
            "JClass('jpype.ref.ExitRace').start(method, JLong(0), JLong(0))\n")
