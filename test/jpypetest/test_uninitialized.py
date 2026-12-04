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
import _jpype
import jpype
from jpype.types import *
import common


class UninitializedObjectTestCase(common.JPypeTestCase):
    # Objects built in ways JPype doesn't expect (with __new__ but no
    # __init__, or with a descriptor applied to the wrong type) used to
    # crash the process.  Each must raise instead.

    def testFieldCannotBeCreated(self):
        with self.assertRaises(TypeError):
            jpype.JField()

        class SubField(jpype.JField):
            pass
        with self.assertRaises(TypeError):
            SubField()
        # Real fields still work.
        self.assertIsInstance(vars(JClass("java.lang.Integer"))["MAX_VALUE"], jpype.JField)
        self.assertEqual(JClass("java.lang.Integer").MAX_VALUE, 2**31 - 1)

    def testDocDescriptorOnWrongType(self):
        for owner in (_jpype._JClass, _jpype._JMethod):
            doc = vars(owner)["__doc__"]
            with self.assertRaises(TypeError):
                doc.__get__(5, int)
            with self.assertRaises(TypeError):
                doc.__set__(5, "x")
        # The documented uses still work.
        String = JClass("java.lang.String")
        self.assertIsInstance(String.__doc__, str)
        self.assertIsInstance(String.length.__doc__, str)

    def testPackageWithoutName(self):
        pkg = jpype.JPackage("jpype")
        d = vars(pkg)
        name = d["__name__"]
        try:
            for replacement in (None, 5):
                if replacement is None:
                    del d["__name__"]
                else:
                    d["__name__"] = replacement
                self.assertEqual(repr(pkg), "<java package '?'>")
                with self.assertRaises(TypeError):
                    pkg()
                with self.assertRaises(AttributeError):
                    pkg.no_such_thing_here
        finally:
            d["__name__"] = name
        self.assertEqual(repr(pkg), "<java package 'jpype'>")

    def testArrayNotInitialized(self):
        IntArray = JArray(JInt)
        empty = IntArray.__new__(IntArray)
        with self.assertRaises(TypeError):
            IntArray(empty)
        with self.assertRaises(ValueError):
            empty.length
        # A real array copies as before.
        a = IntArray([1, 2, 3])
        self.assertEqual(list(IntArray(a)), [1, 2, 3])

    def testPackageWithoutNameNotLoaded(self):
        # A package whose Java package was never looked up goes through
        # getPackage, as dir() does.
        pkg = jpype.JPackage("jpype.common")
        d = vars(pkg)
        name = d["__name__"]
        jpackage = d.pop("_jpackage", None)
        try:
            del d["__name__"]
            with self.assertRaises(AttributeError):
                dir(pkg)
        finally:
            d["__name__"] = name
            if jpackage is not None:
                d["_jpackage"] = jpackage

    def testArrayFailedInit(self):
        # A failed copy leaves the array uninitialized, not half-built, so
        # it can be initialized again.
        IntArray = JArray(JInt)
        a = IntArray.__new__(IntArray)
        with self.assertRaises(TypeError):
            a.__init__([1, "x"])
        with self.assertRaises(ValueError):
            len(a)
        a.__init__([1, 2])
        self.assertEqual(list(a), [1, 2])

    def testArrayReinit(self):
        a = JArray(JInt)([1, 2, 3])
        with self.assertRaises(TypeError):
            a.__init__(5)
        self.assertEqual(list(a), [1, 2, 3])

    def testMonitorNotInitialized(self):
        m = _jpype._JMonitor.__new__(_jpype._JMonitor)
        with self.assertRaises(TypeError):
            m.__enter__()
        with self.assertRaises(TypeError):
            m.__exit__(None, None, None)
        # A real monitor still works, and can't be initialized twice.
        o = JClass("java.lang.Object")()
        lock = jpype.synchronized(o)
        with self.assertRaises(TypeError):
            lock.__init__(o)
        with lock:
            pass
