# *****************************************************************************
#   Licensed under the Apache License, Version 2.0 (the "License");
#   you may not use this file except in compliance with the License.
#   You may obtain a copy of the License at
#
#          http://www.apache.org/licenses/LICENSE-2.0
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
""" Typed nulls, bad conversions, monitors and shutdown must raise, not crash. """
import subprocess
import sys
import _jpype
import jpype
from jpype.types import *
from jpype import JImplements, JOverride, JConversion
import common


def _run(code):
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    return p


class TypedNullTestCase(common.JPypeTestCase):

    def testFieldOfNull(self):
        null = JObject(None, JClass("java.awt.Point"))
        with self.assertRaises(JClass("java.lang.NullPointerException")):
            null.x
        with self.assertRaises(JClass("java.lang.NullPointerException")):
            null.x = 1

    def testFieldOfInstanceStillWorks(self):
        p = JClass("java.awt.Point")(3, 4)
        self.assertEqual(p.x, 3)
        p.x = 5
        self.assertEqual(p.x, 5)

    def testBufferOfNullArray(self):
        null = JObject(None, JArray(JInt))
        with self.assertRaises(ValueError):
            memoryview(null)
        nullDims = JObject(None, JArray(JInt, 2))
        with self.assertRaises(ValueError):
            memoryview(nullDims)

    def testRaiseNullException(self):
        # "throw null" is a NullPointerException, as in Java.
        @JImplements("java.lang.Runnable")
        class Thrower:
            @JOverride
            def run(self):
                raise JObject(None, JClass("java.lang.IllegalStateException"))

        thread = JClass("java.lang.Thread")(Thrower())
        with self.assertRaises(JClass("java.lang.NullPointerException")):
            thread.run()

    def testClassSetterRefusesNull(self):
        Number = JClass("java.lang.Number")

        # A wrapper made in Python has no Java class until class_ is set.
        class Wrapper(Number, internal=True):
            pass

        null = JObject(None, JClass("java.lang.Class"))
        # The refused value is not kept, so the second attempt fails the same.
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "Unable to find class"):
                Wrapper.class_ = null


class BadConversionTestCase(common.JPypeTestCase):
    """ A @JConversion result is handed to the JVM, so it must be checked. """

    Target = "java.util.concurrent.atomic.AtomicLong"

    def _convert(self, returns):
        # A private Python type keeps the conversion from affecting anything
        # else, since conversions are registered globally.
        class Source:
            pass

        @JConversion(self.Target, exact=Source)
        def convert(jcls, value):
            return returns()

        return JObject(Source(), JClass(self.Target))

    def testPrimitiveForObject(self):
        with self.assertRaises(TypeError):
            self._convert(lambda: JInt(3))

    def testWrongReferenceType(self):
        with self.assertRaises(TypeError):
            self._convert(lambda: JString("not an AtomicLong"))

    def testCorrectType(self):
        obj = self._convert(lambda: JClass(self.Target)(7))
        self.assertEqual(obj.get(), 7)

    def testSubclassIsAccepted(self):
        # AtomicLong is not final, a subclass instance is a valid result.
        sub = JClass("java.util.concurrent.atomic.AtomicLong")(9)
        self.assertEqual(self._convert(lambda: sub).get(), 9)

    def testProxyOfWrongType(self):
        @JImplements("java.lang.Runnable")
        class Wrong:
            @JOverride
            def run(self):
                pass

        class Source:
            pass

        @JConversion(self.Target, exact=Source)
        def convert(jcls, value):
            return Wrong()

        with self.assertRaises(TypeError):
            JObject(Source(), JClass(self.Target))

    def testProxyOfRightType(self):
        # Callable, not Runnable: conversions are registered globally and
        # stay for the rest of the session, and other tests convert objects
        # to Runnable.
        @JImplements("java.util.concurrent.Callable")
        class Right:
            @JOverride
            def call(self):
                return None

        class Source:
            pass

        @JConversion("java.util.concurrent.Callable", exact=Source)
        def convert(jcls, value):
            return Right()

        self.assertIsNotNone(
            JObject(Source(), JClass("java.util.concurrent.Callable")))

    def testNullResult(self):
        # A typed null is a valid result for any reference type.
        obj = self._convert(lambda: JObject(None, JClass(self.Target)))
        self.assertIsNotNone(obj)


class MonitorTestCase(common.JPypeTestCase):

    def testUninitializedMonitor(self):
        monitor = _jpype._JMonitor.__new__(_jpype._JMonitor)
        with self.assertRaisesRegex(TypeError, "not initialized"):
            monitor.__enter__()
        with self.assertRaisesRegex(TypeError, "not initialized"):
            monitor.__exit__(None, None, None)

    def testReinitRefused(self):
        # Replacing the monitor would free it under a thread blocked in
        # __enter__, so a second __init__ raises and the first one stays.
        obj = JClass("java.lang.Object")()
        monitor = jpype.synchronized(obj)
        with self.assertRaisesRegex(TypeError, "already initialized"):
            monitor.__init__(JClass("java.lang.Object")())
        with self.assertRaisesRegex(TypeError, "already initialized"):
            monitor.__init__(None)
        with monitor:
            self.assertTrue(JClass("java.lang.Thread").holdsLock(obj))
        self.assertFalse(JClass("java.lang.Thread").holdsLock(obj))

    def testReinitInsideWithKeepsLockReleasable(self):
        obj = JClass("java.lang.Object")()
        monitor = jpype.synchronized(obj)
        with monitor:
            with self.assertRaisesRegex(TypeError, "already initialized"):
                monitor.__init__(JClass("java.lang.Object")())
        self.assertFalse(JClass("java.lang.Thread").holdsLock(obj))

    @common.unittest.skipUnless(
        getattr(sys, "_is_gil_enabled", lambda: True)() is False,
        "needs a free-threaded build with the GIL disabled")
    def testConcurrentInitKeepsOne(self):
        # Without the GIL two threads can both find the monitor uninitialized;
        # only one may set it, and the others must not replace it.
        import threading
        Object = JClass("java.lang.Object")
        Thread = JClass("java.lang.Thread")
        count = 4
        for _ in range(500):
            monitor = _jpype._JMonitor.__new__(_jpype._JMonitor)
            objs = [Object() for _ in range(count)]
            barrier = threading.Barrier(count, timeout=30)
            won, refused = [], []

            def init(obj):
                barrier.wait()
                try:
                    monitor.__init__(obj)
                    won.append(obj)
                except TypeError as ex:
                    # Any other error leaves refused short, failing below.
                    if "already initialized" in str(ex):
                        refused.append(obj)
            threads = [threading.Thread(target=init, args=(obj,)) for obj in objs]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(len(won), 1)
            self.assertEqual(len(refused), count - 1)
            with monitor:
                self.assertTrue(Thread.holdsLock(won[0]))

    def testFailedInitLeavesUninitialized(self):
        monitor = _jpype._JMonitor.__new__(_jpype._JMonitor)
        with self.assertRaises(TypeError):
            monitor.__init__(None)
        with self.assertRaisesRegex(TypeError, "not initialized"):
            monitor.__enter__()
        # A failed init may be retried.
        obj = JClass("java.lang.Object")()
        monitor.__init__(obj)
        with monitor:
            self.assertTrue(JClass("java.lang.Thread").holdsLock(obj))

    def testStillWorks(self):
        obj = JClass("java.lang.Object")()
        with jpype.synchronized(obj):
            pass


class ArrayInitTestCase(common.JPypeTestCase):

    def testReinitRefused(self):
        # A second __init__ would replace an array that is already in use.
        Ints = JArray(JInt)
        arr = Ints([1, 2, 3])
        with self.assertRaisesRegex(TypeError, "already initialized"):
            arr.__init__([4, 5])
        self.assertEqual(list(arr), [1, 2, 3])

    @common.unittest.skipUnless(
        getattr(sys, "_is_gil_enabled", lambda: True)() is False,
        "needs a free-threaded build with the GIL disabled")
    def testConcurrentInitKeepsOne(self):
        # Without the GIL two threads can both find the array uninitialized;
        # only one may set it, and the others must not replace it.
        import threading
        Ints = JArray(JInt)
        count = 4
        for _ in range(500):
            arr = Ints.__new__(Ints)
            barrier = threading.Barrier(count, timeout=30)
            won, refused = [], []

            def init(n):
                barrier.wait()
                try:
                    arr.__init__([n] * 8)
                    won.append(n)
                except TypeError as ex:
                    # Any other error leaves refused short, failing below.
                    if "already initialized" in str(ex):
                        refused.append(n)
            threads = [threading.Thread(target=init, args=(n,)) for n in range(count)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(len(won), 1)
            self.assertEqual(len(refused), count - 1)
            self.assertEqual(list(arr), [won[0]] * 8)


class ShutdownTestCase(common.JPypeTestCase):
    """ Each of these ran in a JVM that was already shut down. """

    def testProxyClassAfterShutdown(self):
        p = _run("import jpype\n"
                 "from jpype import JImplements, JOverride\n"
                 "jpype.startJVM()\n"
                 "@JImplements('java.lang.Runnable')\n"
                 "class R:\n"
                 "    @JOverride\n"
                 "    def run(self): pass\n"
                 "r = R()\n"
                 "jpype.shutdownJVM()\n"
                 "try:\n"
                 "    r.__javaclass__\n"
                 "except Exception as ex:\n"
                 "    print('raised', type(ex).__name__)\n")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("raised", p.stdout)

    def testReleasingOneViewKeepsTheOthers(self):
        # The exported buffers of one array share a single view; releasing one
        # after the JVM is gone must not free it under the others.
        p = _run("import jpype\n"
                 "from jpype.types import *\n"
                 "jpype.startJVM()\n"
                 "a = JArray(JInt, 2)([[1, 2], [3, 4]])\n"
                 "views = [memoryview(a) for i in range(4)]\n"
                 "jpype.shutdownJVM()\n"
                 "views[0].release()\n"
                 "views[1].release()\n"
                 "import array\n"
                 "expected = array.array('i', [1, 2, 3, 4]).tobytes()\n"
                 "print('same' if views[2].tobytes() == expected and\n"
                 "      views[3].tobytes() == expected else 'corrupt')\n")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("same", p.stdout)
