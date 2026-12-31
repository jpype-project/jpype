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
import math
import sys
import jpype
import common
from jpype.types import *
from jpype import java


def passThrough(item):
    al = JClass("java.util.ArrayList")()
    al.add(item)
    return al.get(0)


class BoxedTestCase(common.JPypeTestCase):
    __name__ = "BoxedTestCase"

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.TestBoxed = jpype.JClass('jpype.boxed.Boxed')
        self.Number = jpype.JClass('java.lang.Number')
        self.Comparable = jpype.JClass('java.lang.Comparable')

    def testUnboxNull(self):
        # A typed null of a boxed type has nothing to unbox; Java throws
        # NullPointerException (#1692).
        NPE = java.lang.NullPointerException
        for t in (JBoolean, JByte, JChar, JShort, JInt, JLong, JFloat, JDouble):
            with self.subTest(type=t.__name__):
                a = JArray(t)(1)
                with self.assertRaises(NPE):
                    a[0] = JObject(None, t)
        with self.assertRaises(NPE):
            java.lang.Math.abs(JObject(None, JInt))
        Fixture = JClass("jpype.common.Fixture")
        with self.assertRaises(NPE):
            Fixture.static_int_field = JObject(None, JInt)

    def testShort(self):
        c1 = 12345
        # Check passed from and passed to
        d1 = self.TestBoxed.newShort(c1)
        d2 = java.lang.Short(c1)
        self.assertEqual(d1, c1)
        self.assertEqual(d2, c1)
        self.assertEqual(c1, d1)
        self.assertEqual(c1, d2)
        self.assertEqual(d1, d2)
        self.assertEqual(self.TestBoxed.callShort(c1),
                         self.TestBoxed.callShort(d2))
        # Verify ops
        self.assertEqual(d1 + 2, d1 + 2)
        self.assertEqual(d1 * 2, d1 * 2)

    def testInteger(self):
        c1 = 12345
        # Check passed from and passed to
        d1 = self.TestBoxed.newInteger(c1)
        d2 = java.lang.Integer(c1)
        self.assertEqual(d1, c1)
        self.assertEqual(d2, c1)
        self.assertEqual(c1, d1)
        self.assertEqual(c1, d2)
        self.assertEqual(d1, d2)
        self.assertEqual(self.TestBoxed.callInteger(c1),
                         self.TestBoxed.callInteger(d2))
        # Verify ops
        self.assertEqual(d1 + 2, d1 + 2)
        self.assertEqual(d1 * 2, d1 * 2)

    def testLong(self):
        c1 = 12345
        # Check passed from and passed to
        d1 = self.TestBoxed.newLong(c1)
        d2 = java.lang.Long(c1)
        self.assertEqual(d1, c1)
        self.assertEqual(d2, c1)
        self.assertEqual(c1, d1)
        self.assertEqual(c1, d2)
        self.assertEqual(d1, d2)
        self.assertEqual(self.TestBoxed.callLong(c1),
                         self.TestBoxed.callLong(d2))
        # Verify ops
        self.assertEqual(d1 + 2, d1 + 2)
        self.assertEqual(d1 * 2, d1 * 2)

    def testDoubleFromFloat(self):
        java.lang.Double(1.0)

    def testFloatFromInt(self):
        java.lang.Float(1)

    def testDoubleFromInt(self):
        java.lang.Double(1)

    def testBoxed2(self):
        java.lang.Short(java.lang.Integer(1))
        java.lang.Integer(java.lang.Integer(1))
        java.lang.Long(java.lang.Integer(1))
        java.lang.Float(java.lang.Integer(1))
        java.lang.Float(java.lang.Long(1))
        java.lang.Double(java.lang.Integer(1))
        java.lang.Double(java.lang.Long(1))
        java.lang.Double(java.lang.Float(1))

    def testFloat(self):
        c1 = 123124 / 256.0
        # Check passed from and passed to
        d1 = self.TestBoxed.newFloat(c1)
        d2 = java.lang.Float(c1)
        self.assertEqual(d1, c1)
        self.assertEqual(d2, c1)
        self.assertEqual(c1, d1)
        self.assertEqual(c1, d2)
        self.assertEqual(d1, d2)
        self.assertEqual(self.TestBoxed.callFloat(c1),
                         self.TestBoxed.callFloat(d2))
        # Verify ops
        self.assertEqual(d1 + 2, d1 + 2)
        self.assertEqual(d1 * 2, d1 * 2)
        self.assertTrue(d2 < c1 + 1)
        self.assertTrue(d2 > c1 - 1)

    def testDouble(self):
        c1 = 123124 / 256.0
        # Check passed from and passed to
        d1 = self.TestBoxed.newDouble(c1)
        d2 = java.lang.Double(c1)
        self.assertEqual(d1, c1)
        self.assertEqual(d2, c1)
        self.assertEqual(c1, d1)
        self.assertEqual(c1, d2)
        self.assertEqual(d1, d2)
        self.assertEqual(self.TestBoxed.callDouble(c1),
                         self.TestBoxed.callDouble(d2))
        # Verify ops
        self.assertEqual(d1 + 2, d1 + 2)
        self.assertEqual(d1 * 2, d1 * 2)
        self.assertTrue(d2 < c1 + 1)
        self.assertTrue(d2 > c1 - 1)

    def testShortResolve(self):
        self.assertEqual(self.TestBoxed.whichShort(1), 1)
        self.assertEqual(self.TestBoxed.whichShort(java.lang.Short(1)), 2)

    def testIntegerResolve(self):
        self.assertEqual(self.TestBoxed.whichInteger(1), 1)
        self.assertEqual(self.TestBoxed.whichInteger(java.lang.Integer(1)), 2)

    def testLongResolve(self):
        self.assertEqual(self.TestBoxed.whichLong(1), 1)
        self.assertEqual(self.TestBoxed.whichLong(java.lang.Long(1)), 2)

    def testFloatResolve(self):
        self.assertEqual(self.TestBoxed.whichFloat(1.0), 1)
        self.assertEqual(self.TestBoxed.whichFloat(java.lang.Float(1.0)), 2)

    def testDoubleResolve(self):
        self.assertEqual(self.TestBoxed.whichDouble(1.0), 1)
        self.assertEqual(self.TestBoxed.whichDouble(java.lang.Double(1.0)), 2)

    def testPrivitiveToBoxed(self):
        java.lang.Boolean(JBoolean(0))
        java.lang.Byte(JByte(0))
        java.lang.Short(JShort(0))
        java.lang.Integer(JInt(0))
        java.lang.Long(JLong(0))
        java.lang.Float(JFloat(0))
        java.lang.Double(JDouble(0))

    def testBooleanBad(self):
        # java.lang.Boolean(X) works like bool(X)
        # Explicit is a cast
        self.assertFalse(java.lang.Boolean(tuple()))
        self.assertFalse(java.lang.Boolean(list()))
        self.assertFalse(java.lang.Boolean(dict()))
        self.assertFalse(java.lang.Boolean(set()))
        self.assertTrue(java.lang.Boolean(tuple(['a'])))
        self.assertTrue(java.lang.Boolean(['a']))
        self.assertTrue(java.lang.Boolean({'a': 1}))
        self.assertTrue(java.lang.Boolean(set(['a', 'b'])))

        # Implicit does not automatically cast
        fixture = JClass('jpype.common.Fixture')()
        with self.assertRaises(TypeError):
            fixture.callBoxedBoolean(tuple())
        with self.assertRaises(TypeError):
            fixture.callBoxedBoolean(list())
        with self.assertRaises(TypeError):
            fixture.callBoxedBoolean(dict())
        with self.assertRaises(TypeError):
            fixture.callBoxedBoolean(set())

    def testByteBad(self):
        with self.assertRaises(TypeError):
            java.lang.Byte(tuple())

    def testCharacterBad(self):
        with self.assertRaises(TypeError):
            java.lang.Character(tuple())

    def testShortBad(self):
        with self.assertRaises(TypeError):
            java.lang.Short(tuple())

    def testIntegerBad(self):
        with self.assertRaises(TypeError):
            java.lang.Integer(tuple())

    def testLongBad(self):
        with self.assertRaises(TypeError):
            java.lang.Long(tuple())

    def testFloatBad(self):
        with self.assertRaises(TypeError):
            java.lang.Float(tuple())

    def testDoubleBad(self):
        with self.assertRaises(TypeError):
            java.lang.Double(tuple())

    def testBooleanBad2(self):
        with self.assertRaises(TypeError):
            java.lang.Boolean(tuple(), tuple())

    def testByteBad2(self):
        with self.assertRaises(TypeError):
            java.lang.Byte(tuple(), tuple())

    def testCharacterBad2(self):
        with self.assertRaises(TypeError):
            java.lang.Character(tuple(), tuple())

    def testShortBad2(self):
        with self.assertRaises(TypeError):
            java.lang.Short(tuple(), tuple())

    def testIntegerBad2(self):
        with self.assertRaises(TypeError):
            java.lang.Integer(tuple(), tuple())

    def testLongBad2(self):
        with self.assertRaises(TypeError):
            java.lang.Long(tuple(), tuple())

    def testFloatBad2(self):
        with self.assertRaises(TypeError):
            java.lang.Float(tuple(), tuple())

    def testDoubleBad2(self):
        with self.assertRaises(TypeError):
            java.lang.Double(tuple(), tuple())

    def compareTest(self, u, v):
        self.assertEqual(u, v)
        self.assertNotEqual(u, v - 1)
        self.assertTrue(u > v - 1)
        self.assertFalse(u > v + 1)
        self.assertTrue(u >= v)
        self.assertTrue(u <= v)
        self.assertFalse(u < v)
        self.assertFalse(u > v)
        self.assertTrue(u < v + 1)
        self.assertTrue(u > v - 1)

    def testByteBoxOps(self):
        u = JObject(81, JByte)
        self.assertIsInstance(u, jpype.java.lang.Byte)
        self.compareTest(u, 81)

    def testCharBoxOps(self):
        u = JObject('Q', JChar)
        self.assertIsInstance(u, jpype.java.lang.Character)
        self.compareTest(u, 81)

    def testShortBoxOps(self):
        u = JObject(81, JShort)
        self.assertIsInstance(u, jpype.java.lang.Short)
        self.compareTest(u, 81)

    def testIntBoxOps(self):
        u = JObject(81, JInt)
        self.assertIsInstance(u, jpype.java.lang.Integer)
        self.compareTest(u, 81)

    def testLongBoxOps(self):
        u = JObject(81, JLong)
        self.assertIsInstance(u, jpype.java.lang.Long)
        self.compareTest(u, 81)

    def testIntBoxOps_2(self):
        u = JObject(81, JFloat)
        self.assertIsInstance(u, jpype.java.lang.Float)
        self.compareTest(u, 81)

    def testLongBoxOps_2(self):
        u = JObject(81, JDouble)
        self.assertIsInstance(u, jpype.java.lang.Double)
        self.compareTest(u, 81)

    def testCharBox(self):
        u = passThrough(JChar('Q'))
        self.assertIsInstance(u, jpype.java.lang.Character)
        self.assertEqual(u, jpype.java.lang.Character('Q'))

    def testBooleanBox(self):
        u = passThrough(JBoolean(True))
        self.assertIsInstance(u, jpype.java.lang.Boolean)
        self.assertEqual(u, jpype.java.lang.Boolean(True))
        self.assertEqual(u, True)
        u = passThrough(JBoolean(False))
        self.assertIsInstance(u, jpype.java.lang.Boolean)
        self.assertEqual(u, jpype.java.lang.Boolean(False))
        self.assertEqual(u, False)

    def testByteBox(self):
        u = passThrough(JByte(5))
        self.assertIsInstance(u, java.lang.Byte)
        self.assertEqual(u, java.lang.Byte(5))

    def testShortBox(self):
        u = passThrough(JShort(5))
        self.assertIsInstance(u, java.lang.Short)
        self.assertEqual(u, java.lang.Short(5))

    def testIntBox(self):
        u = passThrough(JInt(5))
        self.assertIsInstance(u, java.lang.Integer)
        self.assertEqual(u, java.lang.Integer(5))

    def testLongBox(self):
        u = passThrough(JLong(5))
        self.assertIsInstance(u, java.lang.Long)
        self.assertEqual(u, java.lang.Long(5))

    def testFloatBox(self):
        u = passThrough(JFloat(5))
        self.assertIsInstance(u, java.lang.Float)
        self.assertEqual(u, java.lang.Float(5))

    def testDoubleBox(self):
        u = passThrough(JDouble(5))
        self.assertIsInstance(u, java.lang.Double)
        self.assertEqual(u, java.lang.Double(5))

    def testBooleanNull(self):
        n = JObject(None, JBoolean)
        self.assertIsInstance(n, java.lang.Boolean)
        self.assertEqual(n, None)
        self.assertNotEqual(n, True)
        self.assertNotEqual(n, False)
        with self.assertRaises(TypeError):
            int(n)
        with self.assertRaises(TypeError):
            float(n)
        self.assertEqual(str(n), str(None))
        self.assertEqual(repr(n), str(None))
        self.assertEqual(hash(n), hash(None))
        u = passThrough(n)
        self.assertEqual(u, None)

    def testCharNull(self):
        n = JObject(None, JChar)
        self.assertIsInstance(n, java.lang.Character)
        self.assertNotEqual(n, 0)
        with self.assertRaises(TypeError):
            int(n)
        with self.assertRaises(TypeError):
            float(n)
        self.assertEqual(str(n), str(None))
        self.assertEqual(repr(n), str(None))
        self.assertEqual(hash(n), hash(None))
        u = passThrough(n)
        self.assertEqual(u, None)

    def testByteNull(self):
        n = JObject(None, JByte)
        self.assertIsInstance(n, java.lang.Byte)
        self.assertNotEqual(n, 0)
        with self.assertRaises(TypeError):
            int(n)
        with self.assertRaises(TypeError):
            float(n)
        self.assertEqual(str(n), str(None))
        self.assertEqual(repr(n), str(None))
        self.assertEqual(hash(n), hash(None))
        u = passThrough(n)
        self.assertEqual(u, None)

    def testShortNull(self):
        n = JObject(None, JShort)
        self.assertIsInstance(n, java.lang.Short)
        self.assertNotEqual(n, 0)
        with self.assertRaises(TypeError):
            int(n)
        with self.assertRaises(TypeError):
            float(n)
        self.assertEqual(str(n), str(None))
        self.assertEqual(repr(n), str(None))
        self.assertEqual(hash(n), hash(None))
        u = passThrough(n)
        self.assertEqual(u, None)

    def testIntNull(self):
        n = JObject(None, JInt)
        self.assertIsInstance(n, java.lang.Integer)
        self.assertNotEqual(n, 0)
        with self.assertRaises(TypeError):
            int(n)
        with self.assertRaises(TypeError):
            float(n)
        self.assertEqual(str(n), str(None))
        self.assertEqual(repr(n), str(None))
        self.assertEqual(hash(n), hash(None))
        u = passThrough(n)
        self.assertEqual(u, None)

    def testLongNull(self):
        n = JObject(None, JLong)
        self.assertIsInstance(n, java.lang.Long)
        self.assertNotEqual(n, 0)
        with self.assertRaises(TypeError):
            int(n)
        with self.assertRaises(TypeError):
            float(n)
        self.assertEqual(str(n), str(None))
        self.assertEqual(repr(n), str(None))
        self.assertEqual(hash(n), hash(None))
        u = passThrough(n)
        self.assertEqual(u, None)

    def testFloatNull(self):
        n = JObject(None, JFloat)
        self.assertIsInstance(n, java.lang.Float)
        self.assertNotEqual(n, 0)
        self.assertNotEqual(n, 0.0)
        with self.assertRaises(TypeError):
            int(n)
        with self.assertRaises(TypeError):
            float(n)
        self.assertEqual(str(n), str(None))
        self.assertEqual(repr(n), str(None))
        self.assertEqual(hash(n), hash(None))
        u = passThrough(n)
        self.assertEqual(u, None)

    def testDoubleNull(self):
        n = JObject(None, JDouble)
        self.assertIsInstance(n, java.lang.Double)
        self.assertNotEqual(n, 0)
        self.assertNotEqual(n, 0.0)
        with self.assertRaises(TypeError):
            int(n)
        with self.assertRaises(TypeError):
            float(n)
        self.assertEqual(str(n), str(None))
        self.assertEqual(repr(n), str(None))
        self.assertEqual(hash(n), hash(None))
        u = passThrough(n)
        self.assertEqual(u, None)

    def testNullSingletonIdentity(self):
        # Long/Boolean/Char keep no per-instance Java value, so
        # JObject(None, cls) must always resolve to the exact same per-class
        # singleton object, not a fresh instance each call.
        for cls in (JBoolean, JByte, JShort, JInt, JLong, JChar):
            with self.subTest(cls=cls):
                n1 = JObject(None, cls)
                n2 = JObject(None, cls)
                self.assertIs(n1, n2)

    def testNullSingletonDistinctPerClass(self):
        nInt = JObject(None, JInt)
        nLong = JObject(None, JLong)
        nShort = JObject(None, JShort)
        nByte = JObject(None, JByte)
        nBool = JObject(None, JBoolean)
        nChar = JObject(None, JChar)
        singletons = [nInt, nLong, nShort, nByte, nBool, nChar]
        for i, a in enumerate(singletons):
            for b in singletons[i + 1:]:
                self.assertIsNot(a, b)

    def testNullSingletonSurvivesGC(self):
        import gc
        n1 = JObject(None, JInt)
        del n1
        gc.collect()
        n2 = JObject(None, JInt)
        n3 = JObject(None, JInt)
        self.assertIs(n2, n3)

    def testAsNumber(self):
        self.assertIsInstance(java.lang.Byte(1), java.lang.Number)
        self.assertIsInstance(java.lang.Short(1), java.lang.Number)
        self.assertIsInstance(java.lang.Integer(1), java.lang.Number)
        self.assertIsInstance(java.lang.Long(1), java.lang.Number)
        self.assertIsInstance(java.lang.Float(1), java.lang.Number)
        self.assertIsInstance(java.lang.Double(1), java.lang.Number)


class BoxedIdentityTestCase(common.JPypeTestCase):
    # Boxing goes through valueOf, as Java's autoboxing does, so values that
    # Java caches keep their identity when they pass through Python.

    def identitySet(self, *items):
        s = java.util.Collections.newSetFromMap(java.util.IdentityHashMap())
        for item in items:
            s.add(item)
        return s

    def testBooleanSingletons(self):
        s = self.identitySet(java.lang.Boolean.TRUE, java.lang.Boolean.FALSE)
        self.assertTrue(s.contains(java.lang.Boolean.TRUE))
        self.assertTrue(s.contains(java.lang.Boolean.FALSE))
        self.assertTrue(s.contains(JObject(True, java.lang.Boolean)))
        self.assertEqual(s.size(), 2)

    def testCachedIntegers(self):
        for cls in (java.lang.Integer, java.lang.Long, java.lang.Short, java.lang.Byte):
            s = self.identitySet(cls.valueOf(7))
            self.assertTrue(s.contains(cls.valueOf(7)), cls)

    def testCachedCharacter(self):
        s = self.identitySet(java.lang.Character.valueOf("a"))
        self.assertTrue(s.contains(java.lang.Character.valueOf("a")))

    def testPythonBoolToObject(self):
        # Python True passed where Java expects an Object becomes the
        # Boolean.TRUE singleton, as Java's autoboxing gives.
        lst = java.util.ArrayList()
        lst.add(True)
        lst.add(False)
        s = self.identitySet(java.lang.Boolean.TRUE, java.lang.Boolean.FALSE)
        self.assertTrue(s.containsAll(lst))

    def testValuesThroughBoxing(self):
        # Each boxed type gets its value back.  (The jvalue member it is
        # stored in only matters on a big-endian machine.)
        lst = java.util.ArrayList()
        for cls, value in ((java.lang.Byte, -5), (java.lang.Short, -300),
                           (java.lang.Integer, -70000), (java.lang.Long, -2**40),
                           (java.lang.Boolean, True), (java.lang.Boolean, False)):
            lst.add(JObject(value, cls))
            self.assertEqual(lst.get(lst.size() - 1), value, cls)

    def testPythonIntToObject(self):
        # Small Python and numpy ints passed as an Object get Java's cached
        # objects, as autoboxing gives.
        lst = java.util.ArrayList()
        lst.add(5)
        try:
            import numpy
            lst.add(numpy.int32(5))
            lst.add(numpy.int64(5))
        except ImportError:
            pass
        s = self.identitySet(java.lang.Long.valueOf(5), java.lang.Integer.valueOf(5))
        self.assertTrue(s.containsAll(lst))

    def testExplicitCastConvertsLikePrimitive(self):
        # An explicit cast to a boxed type converts as the cast to its
        # primitive does, then boxes the result through valueOf.
        for cls, prim in ((java.lang.Integer, JInt), (java.lang.Long, JLong),
                          (java.lang.Short, JShort), (java.lang.Byte, JByte)):
            self.assertEqual(JObject(1.5, cls), 1, cls)
            self.assertEqual(JObject(1.5, cls), prim(1.5), cls)
        self.assertEqual(JObject(7, java.lang.Integer), 7)
        self.assertEqual(JObject(True, java.lang.Boolean), True)

    def testProxyReturnsBooleanSingleton(self):
        # A Python callable returning True for an Object result gave a new
        # Boolean, which failed identity checks such as Clojure's true?.
        @jpype.JImplements("java.util.function.Supplier")
        class Supply:
            @jpype.JOverride
            def get(self):
                return True
        # Collect on the Java side: passing each value back through Python
        # would rebox it and hide what the proxy returned.
        result = java.util.stream.Stream.generate(Supply()).limit(1).collect(
            java.util.stream.Collectors.toList())
        self.assertEqual(result.size(), 1)
        s = self.identitySet(java.lang.Boolean.TRUE)
        self.assertTrue(s.containsAll(result))


class HashErrorTestCase(common.JPypeTestCase):

    def testHashError(self):
        # hash() of an object whose hashCode() throws raises the Java
        # exception.
        bad = JClass("jpype.common.BadHash")()
        with self.assertRaises(JClass("java.lang.IllegalStateException")):
            hash(bad)
        d = {}
        with self.assertRaises(JClass("java.lang.IllegalStateException")):
            d[bad] = 1

    def testNullBoxedHash(self):
        for cls in ("java.lang.Integer", "java.lang.Double", "java.lang.Boolean"):
            self.assertEqual(hash(JObject(None, JClass(cls))), hash(None))

    def testNullBoxedReadsAsDocumented(self):
        # The user guide documents what a null boxed number does in Python.
        i = JObject(None, JClass("java.lang.Integer"))
        d = JObject(None, JClass("java.lang.Double"))
        c = JObject(None, JClass("java.lang.Character"))
        # Reads as zero.
        self.assertEqual(i + 1, 1)
        self.assertEqual(d + 1, 1.0)
        self.assertFalse(i)
        self.assertFalse(d)
        self.assertEqual([10, 20][i], 10)
        self.assertEqual("%d" % i, "0")
        # Does not read as zero.
        for box in (i, d):
            with self.assertRaises(TypeError):
                float(box)
            with self.assertRaises(TypeError):
                int(box)
            with self.assertRaises(TypeError):
                box < 1
        with self.assertRaises(TypeError):
            math.sqrt(i)
        with self.assertRaises(TypeError):
            c + 1


class BoxedExplicitCastTestCase(common.JPypeTestCase):
    """An explicit cast to a boxed type converts as the cast to its
    primitive does, then boxes the result."""

    def check(self, prim, boxed, values):
        for v in values:
            try:
                expected = prim @ v
            except Exception as ex:
                with self.assertRaises(type(ex), msg=repr(v)):
                    boxed @ v
                with self.assertRaises(type(ex), msg=repr(v)):
                    JObject(v, prim)
                continue
            for r in (boxed @ v, JObject(v, prim)):
                self.assertIsInstance(r, boxed, msg=repr(v))
                self.assertEqual(r, expected, msg=repr(v))

    def testIntegral(self):
        import decimal
        import fractions
        values = [1.5, -1.5, 1e10, float("nan"), 7, 300, JChar("A"),
                  JByte(5), JShort(5), decimal.Decimal("2.5"),
                  fractions.Fraction(5, 2)]
        values += [-129, 2**31, 2**64 + 5, 1e30, float("inf"), JLong(2**40 + 7),
                   JDouble(1e30), True]
        for prim, name in ((JByte, "Byte"), (JShort, "Short"),
                           (JInt, "Integer"), (JLong, "Long")):
            self.check(prim, JClass("java.lang." + name), values)

    def testCharacter(self):
        Character = JClass("java.lang.Character")
        for v in (65, 65.9, -129, 2**64 + 5, 1e30, float("nan"), JByte(-1),
                  JShort(65)):
            for r in (Character @ v, JObject(v, JChar)):
                self.assertIsInstance(r, Character, msg=repr(v))
                self.assertEqual(str(r), str(JChar @ v), msg=repr(v))
        self.assertEqual(str(Character @ "a"), "a")

    def testRangeChecksKept(self):
        # Only the explicit cast rolls; a call and an argument do not.
        Byte = JClass("java.lang.Byte")
        self.assertEqual(Byte @ 300, 44)
        self.assertEqual(JObject(300, JByte), 44)
        with self.assertRaises(OverflowError):
            Byte(300)
        with self.assertRaises(OverflowError):
            Byte.valueOf(0).compareTo(300)

    def testUserConversionKept(self):
        Integer = JClass("java.lang.Integer")

        class Money:
            def __int__(self):
                return 1

        @jpype.JConversion(Integer, instanceof=Money)
        def convert(jcls, value):
            return jcls(42)

        self.assertEqual(Integer @ Money(), 42)
        self.assertEqual(JObject(Money(), Integer), 42)

    def testBoolean(self):
        self.check(JBoolean, JClass("java.lang.Boolean"),
                   [True, 1.5, 0.0, float("nan")])

    def testExplicitCastRejectsText(self):
        for name in ("Byte", "Short", "Integer", "Long", "Boolean"):
            cls = JClass("java.lang." + name)
            for v in ("1", b"1"):
                with self.assertRaises(TypeError, msg=(name, v)):
                    cls @ v
                with self.assertRaises(TypeError, msg=(name, v)):
                    JObject(v, getattr(jpype, "J" + {"Integer": "Int"}.get(name, name)))

    def _proxy(self, name, value):
        source = jpype.JImplements("jpype.proxy.ReturnTypes$%sSupplier" % name)(
            type("Source", (), {"get": jpype.JOverride(lambda self: value)}))
        return JObject(source())

    def testProxyReturn(self):
        # A proxy return must convert implicitly, boxed types included; the
        # constructor or the cast states the intent.
        Boxed = JClass("jpype.boxed.Boxed")

        @jpype.JImplements("jpype.boxed.Boxed$IntegerSource")
        class Source:
            def __init__(self, value):
                self.value = value

            @jpype.JOverride
            def get(self):
                return self.value

        self.assertEqual(Boxed.callSource(Source(7)), 7)
        with self.assertRaises(TypeError):
            Boxed.callSource(Source(1.5))
        self.assertEqual(Boxed.callSource(Source(JInt(1.5))), 1)
        self.assertEqual(Boxed.callSource(Source(JInt @ 1.5)), 1)

    def testProxyReturnExplicitRejected(self):
        import decimal
        import fractions
        values = [2.9, float("nan"), 1e30, decimal.Decimal("2.9"),
                  fractions.Fraction(29, 10)]
        for name in ("Byte", "Short", "Integer", "Long", "Boolean"):
            for v in values + ([0.5] if name == "Boolean" else []):
                with self.assertRaisesRegex(TypeError, "explicit conversion", msg=(name, v)):
                    self._proxy(name, v).get()

    def testProxyReturnNumpyRejected(self):
        np = __import__("pytest").importorskip("numpy")
        for name in ("Byte", "Short", "Integer", "Long", "Boolean"):
            for v in [np.float32(2.5), np.float64(2.5)] + ([] if name == "Boolean" else [np.bool_(True)]):
                with self.assertRaisesRegex(TypeError, "explicit conversion", msg=(name, v)):
                    self._proxy(name, v).get()

    def testProxyReturnCharForShortRejected(self):
        for interface in ("jpype.proxy.ReturnTypes$ShortSupplier",
                          "jpype.types.VirtualTest$ShortSupplier"):
            source = jpype.JImplements(interface)(
                type("Source", (), {"get": jpype.JOverride(lambda self: JChar(0xffff))}))
            with self.assertRaisesRegex(TypeError, "explicit conversion", msg=interface):
                JObject(source()).get()

    def testProxyReturnConstructorAndCastAccepted(self):
        for name, prim in (("Byte", JByte), ("Short", JShort),
                           ("Integer", JInt), ("Long", JLong)):
            for v in (prim(5.6), prim @ 5.6):
                self.assertEqual(self._proxy(name, v).get(), 5, name)
        for v in (JBoolean(5.6), JBoolean @ 5.6):
            self.assertEqual(self._proxy("Boolean", v).get(), True)
