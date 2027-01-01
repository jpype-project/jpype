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
import sys

import jpype
import _jpype
import common


class DocStringTestCase(common.JPypeTestCase):

    def testDocClass(self):
        cls = jpype.JClass('java.util.Iterator')
        self.assertIsNotNone(cls.__doc__)
        cls = jpype.JClass('java.lang.String')
        self.assertIsNotNone(cls.__doc__)

    def testDocMethod(self):
        cls = jpype.JClass('java.lang.String')
        self.assertIsNotNone(cls.substring.__doc__)

    @common.threadUnsafe
    def testConcurrentMethodMetadata(self):
        # __doc__ (which also lazily extracts the class Javadoc) and
        # __annotations__ are cached in method slots.  Every thread must see
        # the same fully built objects, never a partial one.
        # Each access through an instance makes a new method object.  Deleting
        # what it copied from the class leaves its slots empty, whatever other
        # tests have read before.
        method = jpype.JClass('java.util.ArrayList')().add
        # Build both once first, so that the threads race on the slots and not
        # on the first use of the reflection methods.
        method.__doc__
        method.__annotations__
        del method.__doc__
        del method.__annotations__

        def worker(index):
            return (method.__doc__, method.__annotations__)

        results = common.runConcurrently(worker, 8)
        doc, annotations = results[0]
        self.assertIsInstance(doc, str)
        self.assertIsInstance(annotations, dict)
        for other in results[1:]:
            self.assertIs(doc, other[0])
            self.assertIs(annotations, other[1])

    def testBoundMethodCopiesMetadata(self):
        cls = jpype.JClass('java.util.ArrayList')
        doc = cls.add.__doc__
        annotations = cls.add.__annotations__
        bound = cls().add
        self.assertIs(bound.__doc__, doc)
        self.assertIs(bound.__annotations__, annotations)
        # It is a copy: changing it does not change the class.
        bound.__doc__ = "changed"
        bound.__annotations__ = {}
        self.assertEqual(bound.__doc__, "changed")
        self.assertEqual(bound.__annotations__, {})
        self.assertIs(cls.add.__doc__, doc)
        self.assertIs(cls.add.__annotations__, annotations)

    @common.threadUnsafe
    def testMethodSlotsAreCollected(self):
        # A tuple can't break a reference cycle, so only clearing the slot of
        # the method can.  The marker shows whether the tuple was freed; a weak
        # reference would not, as the collector clears those first.
        for name in ("__doc__", "__annotations__"):
            marker = object()
            before = sys.getrefcount(marker)
            method = jpype.JClass('java.util.ArrayList')().add
            setattr(method, name, (method, marker))
            self.assertGreater(sys.getrefcount(marker), before)
            del method
            gc.collect()
            self.assertEqual(sys.getrefcount(marker), before, name)

    def testDocEnumClass(self):
        cls = jpype.JClass('java.lang.Character.UnicodeScript')
        self.assertIsNotNone(cls.__doc__)

    def testDocUnbound(self):
        # __doc__ on the metaclasses themselves (not on one of their
        # instances) must behave like an ordinary str-or-None attribute,
        # rather than leaking the raw getset descriptor object used to
        # implement per-class dynamic Javadoc lookup. This is what tools
        # doing full introspection (e.g. mypy stubgen) hit. See #1213.
        for doc in (_jpype._JClass.__doc__, _jpype._JMethod.__doc__):
            self.assertTrue(doc is None or isinstance(doc, str))
