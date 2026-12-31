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
"""Java code that Python runs implicitly must not keep the GIL.

A Java thread holds a lock and calls Python while a Python thread waits for
that lock in, say, a toString() called by str().  If the Python thread keeps
the GIL, neither can go on.  Each case runs in its own process, which is
killed if it hangs.
"""
import os
from pathlib import Path
import subprocess
import sys
import unittest


CLASSES = Path(__file__).resolve().parents[1] / "classes"

SCRIPT = r'''
import sys
import jpype
jpype.startJVM(classpath=[sys.argv[1]])
Locked = jpype.JClass("jpype.gil.LockedCalls")
obj, other = Locked(), Locked()
ran = []
callback = jpype.JProxy("java.lang.Runnable", dict={"run": lambda: ran.append(1)})
@SETUP@
Locked.hold(callback)
result = @CALL@
expected = @EXPECTED@
assert result == expected, (result, expected)
# The call did wait for the lock, so the callback ran during it.
assert Locked.waited
assert ran == [1]
print("FINISHED", flush=True)
'''


class ReleaseGILTestCase(unittest.TestCase):

    def check(self, call, expected, setup=""):
        script = (SCRIPT.replace("@SETUP@", setup).replace("@CALL@", call)
                  .replace("@EXPECTED@", expected))
        env = dict(os.environ)
        env.pop("CLASSPATH", None)
        try:
            result = subprocess.run([sys.executable, "-c", script, str(CLASSES)],
                                    capture_output=True, text=True, timeout=20, env=env)
        except subprocess.TimeoutExpired:
            self.fail("%s hangs" % call)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FINISHED", result.stdout)

    def testStr(self):
        self.check("str(obj)", "'text1'")

    def testHash(self):
        self.check("hash(obj)", "7")

    def testEquals(self):
        self.check("obj == other", "True")

    def testOrder(self):
        self.check("obj < other", "True")

    def testExceptionText(self):
        self.check("str(ex)", "'jpype.gil.LockedCalls$Failure: message1'",
                   "ex = Locked.failure()")

    def testExceptionReturned(self):
        # getMessage() is called to build the Python exception.
        self.check("Locked.failure() is None", "False")

    RAISE = """
def attempt(ex):
    try:
        Locked.fail(ex)
    except jpype.JException:
        return True
ex = jpype.JClass("jpype.gil.LockedCalls$%s")()
"""

    def testExceptionCause(self):
        self.check("attempt(ex)", "True", self.RAISE % "Caused")

    def testExceptionTrace(self):
        self.check("attempt(ex)", "True", self.RAISE % "Traced")

    def testFailedCustomizer(self):
        # The exception can not be wrapped; its text goes into the context.
        self.check("attempt()", "'jpype.gil.LockedCalls$Unwrapped: message1'", """
@jpype.JImplementationFor("jpype.gil.LockedCalls.Unwrapped")
class _Unwrapped:
    def __jclass_init__(cls):
        raise ValueError("customizer failed")
def attempt():
    try:
        Locked.failUnwrapped()
    except ValueError as ex:
        return str(ex.__context__).split(": ", 1)[1]
""")

    def testClassInitializer(self):
        self.check("jpype.JClass('jpype.gil.LockedInit').value", "3")

    def testClassInitializerFromPackage(self):
        self.check("jpype.JPackage('jpype.gil').LockedInit.value", "3")


SHUTDOWN = r"""
import sys
import threading
import jpype
jpype.startJVM(classpath=[sys.argv[1]])
Slow = jpype.JClass("jpype.gil.SlowFailure")
Locked = jpype.JClass("jpype.gil.LockedCalls")
@SETUP@
Slow.delayExit()
seen = []
def work():
    try:
        @CALL@
    except BaseException as err:
        seen.append(type(err).__name__)
worker = threading.Thread(target=work, daemon=True)
worker.start()
assert Slow.awaitEntered()
jpype.shutdownJVM()
worker.join(10)
assert seen == ["@SEEN@"], seen
print("FINISHED", flush=True)
"""


class ShutdownDuringCallTestCase(unittest.TestCase):
    """The JVM shuts down while Java code that Python runs implicitly runs."""

    def check(self, call, setup="", seen="JVMNotRunning"):
        env = dict(os.environ)
        env.pop("CLASSPATH", None)
        script = (SHUTDOWN.replace("@SETUP@", setup).replace("@CALL@", call)
                  .replace("@SEEN@", seen))
        result = subprocess.run([sys.executable, "-c", script, str(CLASSES)],
                                capture_output=True, text=True, timeout=30, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FINISHED", result.stdout)

    def checkException(self, kind, **kwargs):
        self.check("Locked.fail(ex)",
                   'ex = jpype.JClass("jpype.gil.SlowFailure$%s")()' % kind, **kwargs)

    def testMessage(self):
        self.checkException("Message")

    def testStackTrace(self):
        # The trace is optional: without it the exception is still raised.
        self.checkException("Trace", seen="jpype.gil.SlowFailure.Trace")

    def testCause(self):
        # The cause is optional: without it the exception is still raised.
        self.checkException("Cause", seen="jpype.gil.SlowFailure.Cause")

    def testClassInitializer(self):
        self.check('jpype.JClass("jpype.gil.SlowInit")')

    def testClassInitializerFromPackage(self):
        self.check('jpype.JPackage("jpype.gil").SlowInit')

    def testClassInitializerFromImport(self):
        self.check("jgil.SlowInit", """
import jpype.imports
jpype.imports.registerDomain("jgil", alias="jpype.gil")
import jgil
""")


if __name__ == "__main__":
    unittest.main()
