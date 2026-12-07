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
import jpype
from jpype.types import *
from jpype import java
import common


class ClassAssignmentTestCase(common.JPypeTestCase):
    # A Java object's Python type must match its Java object.  Assigning
    # __class__ between types with the same layout used to be allowed, so an
    # int[] relabelled as long[] let Java write past the end of the array.

    def pairs(self):
        # Each object with a type of the same layout, which Python would
        # otherwise accept as a new __class__.
        lang = java.lang
        return [
            (lang.Object(), lang.String),
            (JString("a"), lang.Object),
            (JArray(JInt)(2), JArray(JLong)),
            (JArray(lang.Object)(1), JArray(lang.String)),
            (JInt(1), JLong),
            (JBoolean(True), JInt),
            (lang.Integer(1), lang.Long),
            (JDouble(1), JFloat),
            (lang.Double(1.0), lang.Float),
            (lang.Exception("x"), lang.RuntimeException),
            (java.nio.ByteBuffer.allocateDirect(4), java.nio.ByteBuffer),
        ]

    def testRefused(self):
        for obj, target in self.pairs():
            with self.assertRaises(TypeError, msg=type(obj)):
                obj.__class__ = target
            with self.assertRaises(TypeError, msg=type(obj)):
                object.__setattr__(obj, "__class__", target)
            with self.assertRaises(TypeError, msg=type(obj)):
                del obj.__class__
            self.assertIsNot(type(obj), target)

    def testArrayRelabel(self):
        a = JArray(JInt)(4)
        with self.assertRaises(TypeError):
            a.__class__ = JArray(JLong)
        self.assertIs(type(a), JArray(JInt))

    def testClassStillReadable(self):
        for obj, _ in self.pairs():
            self.assertIs(obj.__class__, type(obj))
        self.assertIsInstance(JString("a"), java.lang.String)
        self.assertNotIsInstance(JInt(1), str)
