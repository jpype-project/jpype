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
import sys
import jpype
import common
import operator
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

    def testExplicitCastStillChecked(self):
        # Boxing through valueOf must not accept more than the constructors
        # did: a float is not an Integer.
        for cls in (java.lang.Integer, java.lang.Long, java.lang.Short, java.lang.Byte):
            with self.assertRaises(TypeError, msg=cls):
                JObject(1.5, cls)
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


class NullBoxedTestCase(common.JPypeTestCase):
    # A null boxed number acts as None wherever it can.  It used to act as
    # 0 in arithmetic and indexing, while int() already raised.

    def nulls(self):
        return [JObject(None, cls) for cls in (
            JClass("java.lang.Integer"), JClass("java.lang.Long"),
            JClass("java.lang.Short"), JClass("java.lang.Byte"),
            JClass("java.lang.Double"), JClass("java.lang.Float"),
            JClass("java.lang.Boolean"))]

    def testBinary(self):
        ops = [operator.add, operator.sub, operator.mul, operator.truediv,
               operator.floordiv, operator.mod, divmod, pow]
        for n in self.nulls():
            for op in ops:
                for a, b in ((n, 1), (1, n), (n, 1.5), (n, n), (n, JInt(2)),
                             (JDouble(2), n)):
                    with self.assertRaisesRegex(TypeError, "unsupported operand", msg=(n, op)):
                        op(a, b)

    def testInPlace(self):
        n = JObject(None, JClass("java.lang.Integer"))
        x = n
        with self.assertRaises(TypeError):
            x += 1

    def testBitwise(self):
        for cls in ("java.lang.Integer", "java.lang.Long", "java.lang.Boolean"):
            n = JObject(None, JClass(cls))
            for op in (operator.and_, operator.or_, operator.xor,
                       operator.lshift, operator.rshift):
                with self.assertRaises(TypeError, msg=(cls, op)):
                    op(n, 1)
                with self.assertRaises(TypeError, msg=(cls, op)):
                    op(1, n)
            with self.assertRaises(TypeError):
                ~n

    def testUnary(self):
        for n in self.nulls():
            for op in (operator.neg, operator.pos, abs):
                with self.assertRaisesRegex(TypeError, "bad operand", msg=(n, op)):
                    op(n)

    def testIndex(self):
        # CPython reads an int subclass directly for indexing and int
        # methods (so [10, 20][null] is still 10); only the slot is ours.
        n = JObject(None, JClass("java.lang.Integer"))
        with self.assertRaisesRegex(TypeError, "cannot be interpreted as an integer"):
            n.__index__()

    def testStillNoneLike(self):
        for n in self.nulls():
            self.assertFalse(n)
            self.assertEqual(n, None)
            self.assertEqual(hash(n), hash(None))

    def testValuesUnchanged(self):
        Integer = JClass("java.lang.Integer")
        Double = JClass("java.lang.Double")
        self.assertEqual(Integer(5) + 1, 6)
        self.assertEqual(1 - Integer(5), -4)
        self.assertEqual(JInt(5) * JInt(3), 15)
        self.assertEqual(Double(1.5) * 2, 3.0)
        self.assertEqual(-Integer(5), -5)
        self.assertEqual(~JInt(0), -1)
        self.assertEqual(Integer(6) & 3, 2)
        self.assertEqual(pow(JInt(2), 10), 1024)
        self.assertEqual(pow(JInt(2), 10, 1000), 24)
        self.assertEqual([10, 20][Integer(1)], 20)
        self.assertEqual(divmod(Double(7.0), 2), (3.0, 1.0))
        self.assertEqual(JClass("java.lang.Boolean")(True) + 1, 2)

    def testForeignOperands(self):
        # These types accept an int subclass, so they used to read the null
        # as 0 (null + Decimal(1) gave Decimal(1), [1] * null gave []).
        import decimal
        import fractions
        for n in self.nulls():
            for other in (decimal.Decimal(1), fractions.Fraction(1), 1j,
                          [1], (1,), "a", b"a"):
                with self.assertRaises(TypeError, msg=(n, other)):
                    n * other
            # On the left, Decimal, Fraction, complex and bool run their own
            # method first, which reads an int subclass as a number, so only
            # sequences are ours there.
            for other in ([1], (1,), "a", b"a"):
                with self.assertRaises(TypeError, msg=(n, other)):
                    other * n

    def testPowModulo(self):
        n = JObject(None, JClass("java.lang.Integer"))
        with self.assertRaisesRegex(TypeError, "pow"):
            pow(JInt(2), 2, n)
        with self.assertRaisesRegex(TypeError, "pow"):
            pow(n, 2, 5)

    def testRounding(self):
        import math
        for n in self.nulls():
            for op in (round, math.floor, math.ceil, math.trunc):
                with self.assertRaises(TypeError, msg=(n, op)):
                    op(n)
        Double = JClass("java.lang.Double")
        self.assertEqual(round(Double(2.567), 2), 2.57)
        self.assertEqual(round(JDouble(2.5)), 2)
        self.assertEqual(math.floor(JDouble(-1.5)), -2)
        self.assertEqual(math.ceil(Double(1.2)), 2)
        self.assertEqual(math.trunc(JFloat(-1.5)), -1)
        self.assertEqual(round(JInt(1234), -2), 1200)
        self.assertEqual(math.floor(JClass("java.lang.Integer")(7)), 7)

    def testZeroIsNotNull(self):
        # A primitive 0.0 has the same bits as a null reference.
        self.assertEqual(JDouble(0) + 1, 1.0)
        self.assertEqual(JFloat(0) * 2, 0.0)
        self.assertEqual(-JDouble(0), 0.0)
        self.assertEqual(JClass("java.lang.Double")(0.0) + 1, 1.0)
        self.assertEqual(JInt(0) + 1, 1)
        self.assertEqual(JClass("java.lang.Integer")(0) + 1, 1)

    def testHashError(self):
        # A Java hashCode() that throws used to be reported as a
        # SystemError (hash returned 0 with an exception set).
        bad = JClass("jpype.common.BadHash")()
        with self.assertRaises(JClass("java.lang.IllegalStateException")):
            hash(bad)
        with self.assertRaises(JClass("java.lang.IllegalStateException")):
            {bad: 1}
