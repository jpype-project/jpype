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
import signal
import sys
import threading
import time
import unittest
import jpype
import subrun


@subrun.TestCase
class SignalsTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # set up signal handling before starting jpype
        cls.sigint_event = threading.Event()
        cls.sigterm_event = threading.Event()

        def sigint_handler(sig, frame):
            cls.sigint_event.set()

        def sigterm_handler(sig, frame):
            cls.sigterm_event.set()

        signal.signal(signal.SIGINT, sigint_handler)
        signal.signal(signal.SIGTERM, sigterm_handler)

        # start jpype with interrupt=False to pass back control to python
        jpype.startJVM(interrupt=False)

    def setUp(self):
        if sys.platform == "win32":
            raise unittest.SkipTest("signals test not applicable on windows")
        self.sigint_event.clear()
        self.sigterm_event.clear()

    def testSigInt(self):
        os.kill(os.getpid(), signal.SIGINT)

        # the test is executed in the main thread. The signal cannot interrupt the threading.Event.wait() call
        # so asserting the return value of `wait` does not work.
        # However, after returning from the wait, the control should go to the signal handler, and the next `is_set`
        # call will reflect the actual value of the flag.
        self.sigint_event.wait(0.1)
        self.assertTrue(self.sigint_event.is_set())
        self.assertFalse(self.sigterm_event.is_set())

    def testSigTerm(self):
        os.kill(os.getpid(), signal.SIGTERM)

        self.sigterm_event.wait(0.1)
        if sys.version_info < (3, 10):
            # python versions below 3.10 do not support PyErr_SetInterruptEx
            # so SIGTERM will be sent as SIGINT to the interpreter
            self.assertTrue(self.sigint_event.is_set())
            self.assertFalse(self.sigterm_event.is_set())
        else:
            self.assertTrue(self.sigterm_event.is_set())
            self.assertFalse(self.sigint_event.is_set())


def _assertSigIntInProxyRaises(test):
    """Raise SIGINT inside a proxy callback and expect KeyboardInterrupt."""
    def get():
        signal.raise_signal(signal.SIGINT)
        # The JVM may catch the signal and JPype forward it to Python from
        # a Java thread, so wait for it to arrive here.
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            time.sleep(0.01)
    supplier = jpype.JProxy("java.util.function.Supplier",
                            dict={"get": get})
    with test.assertRaises(KeyboardInterrupt):
        jpype.JClass("java.util.Optional").empty().orElseGet(supplier)


@subrun.TestCase
class DefaultSigIntTest(unittest.TestCase):
    """Ctrl-C during a Python callback must raise KeyboardInterrupt.

    Python's default SIGINT handler sets KeyboardInterrupt without an
    instance, which crashed JPype on Python 3.10 and 3.11 (#1612).  The
    test runs in a subprocess, so the signal never reaches the test runner,
    and a crash shows up as a failed test.
    """

    @classmethod
    def setUpClass(cls):
        signal.signal(signal.SIGINT, signal.default_int_handler)
        jpype.startJVM(interrupt=False)

    def setUp(self):
        if sys.platform == "win32":
            raise unittest.SkipTest("signals test not applicable on windows")

    def testSigIntInProxy(self):
        _assertSigIntInProxyRaises(self)


@subrun.TestCase
class SigIntHandlerAfterStartTest(unittest.TestCase):
    """Python's SIGINT handler registered after startJVM() (#1612).

    startJVM() with the default interrupt setting installs its own SIGINT
    handler.  A program that puts Python's default handler back afterwards
    gets KeyboardInterrupt raised directly in the callback, which crashed
    1.8.0 on Python 3.10 and 3.11.
    """

    @classmethod
    def setUpClass(cls):
        jpype.startJVM()
        signal.signal(signal.SIGINT, signal.default_int_handler)

    def setUp(self):
        if sys.platform == "win32":
            raise unittest.SkipTest("signals test not applicable on windows")

    def testSigIntInProxy(self):
        _assertSigIntInProxyRaises(self)
