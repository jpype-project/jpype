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
import gc
import subprocess
import sys
import time
import unittest
import weakref

import _jpype
import common
from jpype import JArray, JClass, JImplementationFor, JInt


class Holder(object):
    """Holds a Java object, in a cycle that only the collector can free."""

    def __init__(self, value, use, seen, kept=None):
        self.me = self
        self.value = value
        self.use = use
        self.seen = seen
        self.kept = kept

    def __del__(self):
        try:
            self.seen.append(self.use(self.value))
        except Exception as ex:
            self.seen.append(ex)
        if self.kept is not None:
            self.kept.append(self)


# Customizers and the collector are shared by the whole process.
@common.threadUnsafe
class DelTestCase(common.JPypeTestCase):
    """A ``__del__`` can use every Java object that it reaches."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.StringBuilder = JClass("java.lang.StringBuilder")
        self.WeakReference = JClass("java.lang.ref.WeakReference")
        self.Objects = JClass("java.util.Objects")
        gc.collect()
        # A collection between two lines of a test would hide the fault.
        enabled = gc.isenabled()
        gc.disable()
        if enabled:
            self.addCleanup(gc.enable)

    def collect(self, done=None):
        """Run the collector.  Without the GIL ``gc.collect()`` does nothing
        while another thread collects, so repeat it until it had an effect."""
        if done is None:
            cycle = Holder(None, id, [])
            ref = weakref.ref(cycle)
            del cycle
            def done(): return ref() is None
        end = time.monotonic() + 10
        gc.collect()
        while not done() and time.monotonic() < end:
            time.sleep(0.01)
            gc.collect()

    def assertReleased(self, refs):
        """Java can collect the objects: no reference to them is left."""
        for i in range(50):
            JClass("java.lang.System").gc()
            left = sum(ref.get() is not None for ref in refs)
            if left == 0:
                return
            time.sleep(0.05)
        self.fail("%d of %d Java objects are still referenced" % (left, len(refs)))

    def checkUse(self, make, use, expected):
        # The Java object is made before its holder.  The collector goes
        # through a cycle from the oldest object to the newest.
        seen = []
        value = make()
        Holder(value, use, seen)
        del value
        self.collect(lambda: len(seen) == 1)
        self.assertEqual(seen, [expected])
        # and after it
        holder = Holder(None, use, seen)
        holder.value = make()
        del holder
        self.collect(lambda: len(seen) == 2)
        self.assertEqual(seen, [expected, expected])

    def testObject(self):
        self.checkUse(lambda: self.StringBuilder("text"),
                      lambda v: (str(v), v.length(), v is None), ("text", 4, False))

    def testString(self):
        self.checkUse(lambda: JClass("java.lang.String")("text"),
                      lambda v: (str(v), v.length()), ("text", 4))

    def testClassInstance(self):
        self.checkUse(lambda: JClass("java.lang.Class").forName("java.util.List"),
                      lambda v: str(v.getName()), "java.util.List")

    def testException(self):
        self.checkUse(lambda: JClass("java.lang.Exception")("text"),
                      lambda v: str(v.getMessage()), "text")

    def testArray(self):
        toString = JClass("java.util.Arrays").toString
        self.checkUse(lambda: JArray(JInt)([1, 2]),
                      lambda v: (list(v), str(toString(v))), ([1, 2], "[1, 2]"))

    def testBuffer(self):
        self.checkUse(lambda: JClass("java.nio.ByteBuffer").allocateDirect(4),
                      lambda v: (v.capacity(), len(memoryview(v))), (4, 4))

    def testBoxed(self):
        # Only Double and Float hold a Java reference.  The others rebuild it
        # from their value, so freeing one must not look for a reference.
        for name, value, text in (("Double", 1.5, "1.5"), ("Float", 1.5, "1.5"),
                                  ("Long", 5, "5"), ("Integer", 5, "5"),
                                  ("Short", 5, "5"), ("Byte", 5, "5"),
                                  ("Boolean", True, "true"), ("Character", "x", "x")):
            with self.subTest(name=name):
                cls = JClass("java.lang." + name)
                self.checkUse(lambda: cls(value),
                              lambda v: (v == value, str(self.Objects.toString(v))), (True, text))

    def testObjectInCycle(self):
        # The Java object is itself part of the cycle.
        seen = []
        value = self.StringBuilder("text")
        ref = self.WeakReference(value)
        value._holder = Holder(value, str, seen)
        del value
        self.collect(lambda: len(seen) == 1)
        self.assertEqual(seen, ["text"])
        self.assertReleased([ref])

    def testReleased(self):
        seen = []
        refs = []
        for i in range(20):
            for value in (self.StringBuilder("text"), JClass("java.lang.Exception")("text"),
                          JArray(JInt)([1, 2])):
                refs.append(self.WeakReference(value))
                Holder(value, self.Objects.isNull, seen)
        del value
        self.collect(lambda: len(seen) == 60)
        self.assertEqual(seen, [False] * 60)
        self.assertReleased(refs)

    def testRevived(self):
        # __del__ brings the objects back, they work, and die for good later.
        seen = []
        kept = []
        refs = []
        for value in (self.StringBuilder("text"), JClass("java.lang.Exception")("text")):
            refs.append(self.WeakReference(value))
            Holder(value, self.Objects.isNull, seen, kept)
        del value
        self.collect(lambda: len(kept) == 2)
        self.assertEqual(seen, [False, False])
        self.assertEqual(sorted(str(h.value) for h in kept), ["java.lang.Exception: text", "text"])
        self.assertTrue(all(ref.get() is not None for ref in refs))
        del kept[:]
        self.collect()
        self.assertReleased(refs)

    def checkDel(self, cls, seen):
        refs = []
        for cycle in (False, True):
            value = cls()
            expected = str(value)
            refs.append(self.WeakReference(value))
            if cycle:
                value._me = value
            del value
            self.collect(lambda: len(seen) == 1)
            self.assertEqual(seen, [expected])
            del seen[:]
        self.assertReleased(refs)

    def testCustomizer(self):
        # A customizer can give a Java class a __del__.
        for name, first in (("LongAdder", True), ("DoubleAdder", False)):
            with self.subTest(name):
                name = "java.util.concurrent.atomic." + name
                seen = []
                if not first:
                    JClass(name)

                @JImplementationFor(name)
                class Customizer(object):
                    def __del__(self):
                        seen.append(str(self))

                self.checkDel(JClass(name), seen)

    def testCustomizerBase(self):
        seen = []

        @JImplementationFor("java.util.zip.CRC32C", base=True)
        class Customizer(_jpype._JObject, internal=True):
            def __del__(self):
                seen.append(str(self))

        self.checkDel(JClass("java.util.zip.CRC32C"), seen)


class DelShutdownTestCase(unittest.TestCase):
    """The same objects are freed when the JVM is gone."""

    script = (
        "import gc, jpype\n"
        "gc.disable()\n"
        "jpype.startJVM(convertStrings=False)\n"
        "kept = []\n"
        "class Holder(object):\n"
        "    def __init__(self, value):\n"
        "        self.me, self.value = self, value\n"
        "    def __del__(self):\n"
        "        try:\n"
        "            str(self.value)\n"
        "        except jpype.JVMNotRunning:\n"
        "            pass\n"
        "        if kept is not None and len(kept) < 3:\n"
        "            kept.append(self)\n"
        "def fill():\n"
        "    for name in ('Object', 'String', 'Exception'):\n"
        "        for i in range(10):\n"
        "            Holder(jpype.JClass('java.lang.' + name)())\n"
        "    for i in range(10):\n"
        "        Holder(jpype.JArray(jpype.JInt)(3))\n"
        "fill()\n"
    )

    def run_script(self, tail):
        result = subprocess.run([sys.executable, "-c", self.script + tail + "print('done')\n"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"done", result.stdout)
        self.assertNotIn(b"Exception ignored", result.stderr)

    def testAfterShutdown(self):
        self.run_script("jpype.shutdownJVM()\n"
                        "gc.collect()\n"
                        "assert len(kept) == 3\n"
                        "del kept[:]\n"
                        "gc.collect()\n")

    def testAtExit(self):
        self.run_script("")

    def testAtExitRunningJVM(self):
        self.run_script("import jpype.config\n"
                        "jpype.config.onexit = False\n"
                        "jpype.config.destroy_jvm = False\n")
