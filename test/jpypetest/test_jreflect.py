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
import _jpype
import common


class JReflectMethodTestCase(common.JPypeTestCase):
    """ Exercises the ``toPython()`` customizer added to
    ``java.lang.reflect.Method``: binds a Python
    callable to exactly one already-resolved overload, skipping jpype's
    normal per-call overload search.
    """

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.Math = jpype.JClass("java.lang.Math")
        self.String = jpype.JClass("java.lang.String")

    def testStaticMethod(self):
        m = self.Math.class_.getDeclaredMethod(
            "max", jpype.JInt, jpype.JInt)
        f = m.toPython()
        self.assertEqual(f(3, 5), 5)

    def testInstanceMethodTakesInstanceFirst(self):
        m = self.String.class_.getDeclaredMethod("length")
        f = m.toPython()
        s = self.String("hello")
        self.assertEqual(f(s), 5)

    def testInstanceMethodWithArgs(self):
        m = self.String.class_.getDeclaredMethod("charAt", jpype.JInt)
        f = m.toPython()
        s = self.String("hello")
        self.assertEqual(str(f(s, 1)), "e")

    def testDoesNotFallBackToFullDispatch(self):
        # Math.max has int, long, float and double overloads.  Full
        # dispatch picks max(double, double) for float arguments and
        # max(int, int) for small integers; a callable bound to
        # max(long, long) must do neither.
        self.assertEqual(self.Math.max(1.5, 2.5), 2.5)
        self.assertIsInstance(self.Math.max(1, 2), jpype.JInt)
        m = self.Math.class_.getDeclaredMethod(
            "max", jpype.JLong, jpype.JLong)
        f = m.toPython()
        with self.assertRaises(TypeError):
            f(1.5, 2.5)
        r = f(1, 2)
        self.assertIsInstance(r, jpype.JLong)
        self.assertEqual(r, 2)

    def testRepeatedLookupReusesDispatch(self):
        # getDeclaredMethod returns a fresh Method object each call; the
        # type manager keys its dispatch cache on Method.equals, so both
        # lookups must resolve to the same native dispatch entry.
        tm = _jpype.context().getTypeManager()
        field = tm.getClass().getDeclaredField("reflectMethodCache")
        field.setAccessible(True)
        cache = field.get(tm)
        m1 = self.Math.class_.getDeclaredMethod("max", jpype.JInt, jpype.JInt)
        m2 = self.Math.class_.getDeclaredMethod("max", jpype.JInt, jpype.JInt)
        self.assertIsNot(m1, m2)
        f1 = m1.toPython()
        size = cache.size()
        f2 = m2.toPython()
        self.assertEqual(cache.size(), size)
        self.assertEqual(cache.get(m1), cache.get(m2))
        self.assertNotEqual(cache.get(m1), None)
        self.assertEqual(f1(1, 2), 2)
        self.assertEqual(f2(1, 2), 2)
