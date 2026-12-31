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
import inspect
import threading

import _jpype
import jpype
from jpype import JClass, JImplementationFor
import common


class InnerClassTestCase(common.JPypeTestCase):
    """ Inner classes are attributes of the outer class and are built when they
    are first used.
    """

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.map = JClass("java.util.Map")
        self.hashmap = JClass("java.util.HashMap")

    def testIdentity(self):
        entry = JClass("java.util.Map$Entry")
        for obj in (self.map, self.hashmap, self.hashmap(), super(self.hashmap, self.hashmap())):
            with self.subTest(obj=type(obj)):
                self.assertIs(obj.Entry, entry)
                self.assertIs(obj.Entry, entry)
        self.assertIn("Entry", dir(self.map))
        self.assertIn("Entry", dir(self.hashmap()))
        self.assertIn("Entry", vars(self.map))
        self.assertNotIn("Entry", vars(self.hashmap))

    def testMembers(self):
        entry = JClass("java.util.Map$Entry")
        self.assertIn(("Entry", entry), inspect.getmembers(self.hashmap, inspect.isclass))

    def testNotWritable(self):
        for obj in (self.map, self.hashmap, self.hashmap()):
            with self.subTest(obj=type(obj)):
                with self.assertRaisesRegex(AttributeError, "not settable"):
                    obj.Entry = 1
                with self.assertRaisesRegex(AttributeError, "not settable"):
                    del obj.Entry

    def testDescriptor(self):
        value = vars(self.map)["Entry"]
        self.assertIsInstance(value, _jpype._JInnerClass)
        self.assertEqual(repr(value), "<java inner class 'java.util.Map$Entry'>")
        with self.assertRaisesRegex(TypeError, "cannot create"):
            _jpype._JInnerClass()

    def testSameName(self):
        seen = []

        @JImplementationFor("jpype.types.InnerNames")
        class _InnerNames:
            Custom = "custom"

            def __jclass_init__(cls):
                # The other members are still visible here.
                seen.append((str(cls.Field), str(cls.Method()), cls.Custom))

        names = JClass("jpype.types.InnerNames")
        self.assertEqual(seen, [("field", "method", "custom")])
        for name in ("Field", "Method", "Custom"):
            with self.subTest(name=name):
                self.assertIs(getattr(names, name), JClass("jpype.types.InnerNames$" + name))
        self.assertFalse(hasattr(names, "Hidden"))

    def testVisibleBeforeTheClassIsFinished(self):
        # Another thread can find a class while its customizers run.
        seen = []

        def look():
            cls = JClass("jpype.types.InnerWatched")
            seen.append((cls, "Inner" in dir(cls)))

        @JImplementationFor("jpype.types.InnerWatched")
        class _Watched:
            def __jclass_init__(cls):
                th = threading.Thread(target=look, daemon=True)
                th.start()
                th.join(10)

        cls = JClass("jpype.types.InnerWatched")
        self.assertEqual(seen, [(cls, True)])
