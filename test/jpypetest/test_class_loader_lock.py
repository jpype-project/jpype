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
"""JPype must not hold a lock of its own while a class loader runs.

A Java thread holds the monitor of a class loader and calls into JPype, while a
Python thread waits for that monitor because JPype looks at a class for the
first time.  If the Python thread keeps the GIL or JPype's list of classes,
neither can go on.  Each case runs in its own process, which is killed if it
hangs.
"""
import os
from pathlib import Path
import subprocess
import sys
import unittest


CLASSES = Path(__file__).resolve().parents[1] / "classes"

START = r'''
import sys
import threading
import jpype
jpype.startJVM(classpath=[sys.argv[1]])
Loader = jpype.JClass("jpype.gil.HeldLoader")
loader = Loader()
def proxy(count):
    # A listener in Python.  It has started before the lookup begins, and then
    # needs the GIL and the wrapper of a new class.
    def run():
        loader.meet(count)
        jpype.JClass("java.util.BitSet")
    return jpype.JProxy("java.lang.Runnable", dict={"run": run})
'''

LOOKUP = START + r'''
@SETUP@
holder = loader.hold(@ACTION@)
loader.use()
result = @CALL@
holder.join()
expected = @EXPECTED@
assert result == expected, (result, expected)
# The call did wait for the class loader, so the action ran during it.
assert loader.waited
print("FINISHED", flush=True)
'''

THREADS = START + r'''
@SETUP@
found = []
def lookup():
    loader.use()
    found.append(@CALL@)
holder = loader.hold(proxy(4))
threads = [threading.Thread(target=lookup, daemon=True) for _ in range(4)]
for th in threads:
    th.start()
for th in threads:
    th.join()
assert loader.waited
assert len(found) == 4
assert all(one is found[0] for one in found), [id(one) for one in found]
assert @CALL@ is found[0]
@CHECK@
print("FINISHED", flush=True)
'''

RETRY = START + r'''
cls = loader.find("Partial")
loader.missing = True
for _ in range(2):
    try:
        jpype.JClass(cls)
    except jpype.JException as err:
        assert "Late" in str(err), err
    else:
        raise AssertionError("no error")
loader.missing = False
assert jpype.JClass(cls)().field == 3
print("FINISHED", flush=True)
'''

MISSING = START + r'''
cls = loader.find("Broken")
loader.missing = True
Broken = jpype.JClass(cls)
assert Broken.hello() == 0.1
names = [n for n, v in vars(Broken).items() if type(v).__name__ == "_JInnerClass"]
assert sorted(names) == ["Bad", "Good"], names
assert Broken.Good is jpype.JClass(loader.find("Broken$Good"))
Broken.Good()
assert jpype.JArray(Broken.Good).__name__.endswith("Broken.Good[]"), jpype.JArray(Broken.Good)
Partless = jpype.JClass(loader.find("Partless"))
for obj, name in ((Broken, "Bad"), (Broken, "Bad"), (Broken(), "Bad"), (Partless, "Late")):
    try:
        getattr(obj, name)
    except jpype.JClass("java.lang.NoClassDefFoundError") as err:
        assert "Late" in str(err), err
    else:
        raise AssertionError("no error")
loader.missing = False
assert Broken.Bad is jpype.JClass(loader.find("Broken$Bad"))
assert Broken().Bad is Broken.Bad
print("FINISHED", flush=True)
'''

UNREADABLE = START + r'''
cls = loader.find("Broken")
loader.missing = loader.hidden = True
for _ in range(2):
    try:
        jpype.JClass(cls)
    except jpype.JClass("java.lang.NoClassDefFoundError") as err:
        assert "Late" in str(err), err
    else:
        raise AssertionError("no error")
print("FINISHED", flush=True)
'''

SHUTDOWN = START + r'''
Slow = jpype.JClass("jpype.gil.SlowFailure")
@SETUP@
Slow.delayExit()
loader.slow = True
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
assert seen == ["JVMNotRunning"], seen
print("FINISHED", flush=True)
'''


class ClassLoaderLockTestCase(unittest.TestCase):

    def run_script(self, script):
        env = dict(os.environ)
        env.pop("CLASSPATH", None)
        try:
            result = subprocess.run([sys.executable, "-c", script, str(CLASSES)],
                                    capture_output=True, text=True, timeout=20, env=env)
        except subprocess.TimeoutExpired:
            self.fail("the lookup hangs")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FINISHED", result.stdout)

    def check(self, setup, call, expected):
        # The first action needs only the list of classes, the second one also
        # the GIL.
        for action in ("loader.findClassAction()", "proxy(1)"):
            with self.subTest(action=action):
                self.run_script(LOOKUP.replace("@SETUP@", setup).replace("@CALL@", call)
                                .replace("@EXPECTED@", expected).replace("@ACTION@", action))

    def testClass(self):
        self.check("cls = loader.find('Method')", "jpype.JClass(cls).__name__",
                   "'jpype.gil.HeldLoader.Method'")

    def testObject(self):
        self.check("loader.make('Method')", "type(loader.take()).__name__",
                   "'jpype.gil.HeldLoader.Method'")

    def testMembers(self):
        self.check("cls = loader.find('Hidden')", "jpype.JClass(cls).__name__",
                   "'jpype.gil.HeldLoader.Hidden'")

    def testParameters(self):
        self.check("obj = jpype.JClass(loader.find('Argument'))()", "obj.accept(None)", "5")

    # Outer.Bad is not loaded, because its parent was missing.
    BROKEN = ("cls = loader.find('Broken')\nloader.missing = True\n"
              "outer = jpype.JClass(cls)\nloader.missing = False")

    def testInnerClassSearch(self):
        self.check("cls = loader.find('Nested')", "jpype.JClass(cls).Inner.__name__",
                   "'jpype.gil.HeldLoader.Nested.Inner'")

    def testInnerClassUse(self):
        self.check("outer = jpype.JClass(loader.find('Nested'))", "outer.Inner.__name__",
                   "'jpype.gil.HeldLoader.Nested.Inner'")

    def testInnerClassInitializer(self):
        for name in ("Inner", "Built"):
            self.check("outer = jpype.JClass(loader.find('Static'))", "outer.%s.__name__" % name,
                       "'jpype.gil.HeldLoader.Static.%s'" % name)

    def testInnerClassLoad(self):
        self.check(self.BROKEN, "outer.Bad.__name__", "'jpype.gil.HeldLoader.Broken.Bad'")

    def threads(self, setup, call, check=""):
        # Four threads find the class unknown and wait for the loader.
        self.run_script(THREADS.replace("@SETUP@", setup).replace("@CALL@", call)
                        .replace("@CHECK@", check))

    def testSameClassFromThreads(self):
        self.threads("cls = loader.find('Method')", "jpype.JClass(cls)",
                     "assert found[0]().get() is None")

    def testSameArrayFromThreads(self):
        self.threads("name = loader.find('Method').getName()\n"
                     "cls = jpype.JClass('java.lang.Class').forName('[L%s;' % name, False, loader)",
                     "jpype.JClass(cls)", "assert len(found[0](2)) == 2")

    def testSameAnonymousFromThreads(self):
        self.threads("loader.makeAnonymous()", "type(loader.take())",
                     "assert found[0].__name__.endswith('Shape$Anonymous'), found[0]")

    def testSameInnerClassFromThreads(self):
        self.threads("outer = jpype.JClass(loader.find('Nested'))", "outer.Inner",
                     "assert found[0] is jpype.JClass(loader.find('Nested$Inner'))")

    def testRetryAfterMissingClass(self):
        self.run_script(RETRY)

    def testInnerClassWithMissingParent(self):
        self.run_script(MISSING)

    def testInnerClassWithMissingParentAndNoClassFile(self):
        self.run_script(UNREADABLE)

    def shutdown(self, setup, call):
        self.run_script(SHUTDOWN.replace("@SETUP@", setup).replace("@CALL@", call))

    def testShutdownInClass(self):
        self.shutdown("cls = loader.find('Method')", "jpype.JClass(cls)")

    def testShutdownInMembers(self):
        self.shutdown("cls = loader.find('Hidden')", "jpype.JClass(cls)")

    def testShutdownInInnerClassSearch(self):
        self.shutdown("cls = loader.find('Broken')", "jpype.JClass(cls)")

    def testShutdownInInnerClassLoad(self):
        self.shutdown(self.BROKEN, "outer.Bad")

    def testShutdownInParameters(self):
        self.shutdown("obj = jpype.JClass(loader.find('Argument'))()", "obj.accept(None)")


if __name__ == "__main__":
    unittest.main()
