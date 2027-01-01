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
import unittest
import jpype
import common


def compareList(l1, l2):
    if len(l1) != len(l2):
        return False
    for i in range(0, len(l1)):
        if l1[i] != l2[i]:
            return False
    return True


class VarArgsTestCase(common.JPypeTestCase):
    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.VarArgs = jpype.JClass('jpype.varargs.VarArgs')
        self.Object = jpype.JClass('java.lang.Object')
        self.ObjectA = jpype.JArray(self.Object)
        self.Integer = jpype.JClass('java.lang.Integer')
        self.String = jpype.JClass('java.lang.String')
        self.StringA = jpype.JArray(self.String)

    def testConflict(self):
        m = jpype.java.util.LinkedHashMap({"a": 1, "b": 2, "c": 3})
        test = self.VarArgs()
        self.assertEqual(test.conflict2([1, 2, 3]), 1)
        self.assertEqual(test.conflict2(m, m), 2)
        self.assertEqual(test.conflict3(['h', 'e']), 1)
        self.assertEqual(test.conflict3('h'), 2)
        self.assertEqual(test.conflict3('hello'), 2)
        self.assertEqual(test.conflict1(1), 1)
        self.assertEqual(test.conflict1([1, 2, 3]), 1)
        self.assertEqual(test.conflict1({"a": 1, "b": 2, "c": 3}), 2)
        self.assertEqual(test.conflict1(m), 2)
        self.assertEqual(test.conflict4(None, [1.0, 2.0, 3.0]), 1)
        self.assertEqual(test.conflict4(None, 1.0), 2)
        self.assertEqual(test.conflict5([1.0, 2.0, 3.0]), 1)
        self.assertEqual(test.conflict5(1.0), 2)

    def testVarArgsCtor(self):
        va0 = self.VarArgs('1')
        va1 = self.VarArgs('1', 'a')
        va2 = self.VarArgs('1', 'a', 'b')

        self.assertTrue(isinstance(va0.rest, self.ObjectA))
        self.assertTrue(isinstance(va1.rest, self.ObjectA))
        self.assertTrue(isinstance(va2.rest, self.ObjectA))
        self.assertEqual(len(va0.rest), 0)
        self.assertEqual(len(va1.rest), 1)
        self.assertEqual(len(va2.rest), 2)

    def testVarArgsMethod(self):
        va = self.VarArgs()
        a0 = va.method('a')
        a1 = va.method('a', 'b')
        a2 = va.method('a', 'b', 'c')

    def testVarArgsStatic(self):
        a0 = self.VarArgs.call()
        a1 = self.VarArgs.call(self.Object())
        a2 = self.VarArgs.call(self.Object(), self.Object())

        self.assertTrue(isinstance(a0, self.ObjectA))
        self.assertEqual(len(a0), 0)
        self.assertTrue(isinstance(a1, self.ObjectA))
        self.assertEqual(len(a1), 1)
        self.assertTrue(isinstance(a2, self.ObjectA))
        self.assertEqual(len(a2), 2)

        s2 = self.VarArgs.call('a', 'b')
        i2 = self.VarArgs.call(1, 2)
        m2 = self.VarArgs.call('a', 1, 1.0)

        self.assertTrue(isinstance(s2, self.ObjectA))
        self.assertEqual(len(s2), 2)
        self.assertTrue(isinstance(i2, self.ObjectA))
        self.assertEqual(len(i2), 2)
        self.assertTrue(isinstance(m2, self.ObjectA))
        self.assertEqual(len(m2), 3)

    def testVarArgsOverload(self):
        m0 = self.VarArgs.callOverload(self.Integer(1))
        m1 = self.VarArgs.callOverload('a')
        m2 = self.VarArgs.callOverload('a', '1')
        self.assertTrue(isinstance(m0, self.Integer))
        self.assertTrue(isinstance(m1, self.StringA))
        self.assertTrue(isinstance(m2, self.StringA))

    def testFixedFirst(self):
        """ Java calls a method that takes the arguments as they are before
        one of variable arity, however well the elements match. """
        F = jpype.JClass('jpype.varargs.FixedFirst')
        i = jpype.JInt(5)
        s = jpype.JString('a')
        sa = self.StringA(['a'])
        o = F()
        calls = [
            lambda: F.widen(i), lambda: F.widen(i, i), lambda: F.widen(),
            lambda: F.widen(jpype.JArray(jpype.JInt)([5])),
            lambda: F.floating(i), lambda: F.floating(5), lambda: F.floating(),
            lambda: F.pair(s, s), lambda: F.pair(s, s, s), lambda: F.pair(sa),
            lambda: F.head(s), lambda: F.head(s, s), lambda: F.head(None),
            lambda: F.box(i), lambda: F.box(5), lambda: F.box(jpype.JLong(5000000000)),
            lambda: F.box(i, i),
            lambda: F.small(i), lambda: F.small(jpype.JByte(5)),
            lambda: F.letter('a'), lambda: F.letter(jpype.JChar('a')),
            lambda: F.phases(i), lambda: F.unbox(self.Integer(5)),
            lambda: F.fromChar(jpype.JChar('a')), lambda: F.nullArray(None, i),
            lambda: F.real(1.5), lambda: F.real(jpype.JFloat(1.5)),
            lambda: F.array(sa), lambda: F.array(sa, sa),
            lambda: F.none(), lambda: F.none(i),
            lambda: o.inherited(i), lambda: o.inherited(i, i),
            lambda: o.fromInterface(i), lambda: o.fromInterface(i, i),
            lambda: o.mixed(s), lambda: o.mixed(s, s),
            lambda: F(s).made, lambda: F(s, s).made,
            lambda: F.onClass(o, i), lambda: o.onClass(i),
            lambda: F.single(jpype.JFloat(1.5)), lambda: F.single(jpype.JDouble(1.5)),
            lambda: o.whole(jpype.JLong(5)), lambda: o.whole(i), lambda: o.whole(jpype.JShort(5)),
            lambda: o.whole(jpype.JByte(5)), lambda: o.huge(i),
        ]
        expected = [str(x) for x in F.javaChoices()]
        self.assertEqual(len(calls), len(expected))
        # The second round may be answered from the cache.
        for _ in range(2):
            self.assertEqual([str(call()) for call in calls], expected)

    def testFixedFirstPython(self):
        """ An int, float, bool or str has the type of the same literal in
        Java, so one that only JPype converts does not go first. """
        F = jpype.JClass('jpype.varargs.FixedFirst')
        self.assertEqual(F.widen(5), 'long')
        self.assertEqual(F.widen(2**40), 'long')
        self.assertEqual(F.pair('a', 'b'), 'Object,Object')
        self.assertEqual(F.head('a'), 'Object')
        self.assertEqual(F.letter('a'), 'String...')
        self.assertEqual(F.pair(['a', 'b']), 'String...')

    def testFixedFirstFloatLike(self):
        """ Values that convert to a float are doubles.  Reading one as a
        Java float would lose digits or give Infinity. """
        class Real(float):
            pass

        class HasFloat:
            def __float__(self):
                return 1e300
        F = jpype.JClass('jpype.varargs.FixedFirst')
        for value in (1e300, Real(1e300), HasFloat()):
            with self.subTest(type=type(value)):
                self.assertEqual(F.real(value), 'double 1.0E300')

    @common.requireNumpy
    def testFixedFirstNumpy(self):
        import numpy as np
        F = jpype.JClass('jpype.varargs.FixedFirst')
        self.assertEqual(F.real(np.float64(1e300)), 'double 1.0E300')
        self.assertEqual(F.real(np.float32(1.5)), 'float 1.5')
        self.assertEqual(F.widen(np.int32(5)), 'long')
        self.assertEqual(F.flag(np.bool_(True)), 'boolean')
        # Java does not take a float for a Double, nor a long for an Integer.
        self.assertEqual(F.single(np.float32(1.5)), 'double...')
        self.assertEqual(F.single(np.float16(1.5)), 'double...')
        self.assertEqual(F.single(np.float64(1.5)), 'Double')
        for kind in (np.int64, np.uint32, np.int8, np.uint16):
            with self.subTest(kind=kind):
                self.assertEqual(F().whole(kind(5)), 'Integer' if kind is np.uint16 else 'long...')
        self.assertEqual(F().whole(np.int32(5)), 'Integer')
        # An array has the methods of a number, but is none.
        self.assertEqual(F().whole(np.array([5, 6])), 'long...')
        self.assertEqual(F().flags(np.array([1.5]), 1), 'boolean,int...')

    def testFixedFirstIntSize(self):
        """ The choice for a small int is not used for one that needs a
        long, nor the other way round. """
        F = jpype.JClass('jpype.varargs.FixedFirst')
        for _ in range(2):
            self.assertEqual(F.box(5), 'int')
            with self.assertRaises(TypeError):
                F.box(2**40)
            with self.assertRaises(TypeError):
                F.small(5)
            self.assertEqual(F().huge(5), 'Number')
            self.assertEqual(F().huge(2**64), 'double...')

    def testFixedFirstIntDigits(self):
        """ A large int is not rounded to a float or double because another
        method needs the packing, and the choice is not used for others. """
        F = jpype.JClass('jpype.varargs.FixedFirst')
        for _ in range(2):
            self.assertEqual(F.digits(2**53), 'double 9.007199254740992E15')
            self.assertEqual(F.digits(-2**54), 'double -1.8014398509481984E16')
            for value in (2**53 + 1, -2**53 - 1, 2**63 - 1, 2**64 + 1, 10**30):
                with self.subTest(value=value), self.assertRaisesRegex(TypeError, 'Ambiguous'):
                    F.digits(value)
            self.assertEqual(F.real(2**24), 'float 1.6777216E7')
            self.assertEqual(F.real(2**24 + 1), 'double 1.6777217E7')

    def checkNotRounded(self, large, small):
        """ large has 2**53 + 1 or 2**24 + 1, which needs one bit too many. """
        F = jpype.JClass('jpype.varargs.FixedFirst')
        for _ in range(2):
            for value in large:
                with self.subTest(type=type(value)), self.assertRaisesRegex(TypeError, 'Ambiguous'):
                    F.digits(value)
            for value in small:
                with self.subTest(type=type(value)):
                    with self.assertRaisesRegex(TypeError, 'Ambiguous'):
                        F.floats(value)
                    self.assertEqual(F.digits(value), 'double 1.6777217E7')

    def testFixedFirstIndexDigits(self):
        """ The same for other objects that are an int. """
        class Int(int):
            pass

        class Index:
            def __init__(self, value):
                self.value = value

            def __index__(self):
                return self.value
        self.checkNotRounded([Int(2**53 + 1), Index(2**53 + 1), Index(2**64 + 1)],
                             [Int(2**24 + 1), Index(2**24 + 1)])

    def testFixedFirstIndexError(self):
        """ An error of __index__ is raised, whenever it happens. """
        class Index:
            def __init__(self, error=None, fail=0):
                self.error = error
                self.fail = fail
                self.calls = 0

            def __index__(self):
                self.calls += 1
                if self.calls == self.fail:
                    raise self.error("index")
                return 5
        F = jpype.JClass('jpype.varargs.FixedFirst')
        value = Index()
        self.assertEqual(F.digits(value), 'double 5.0')
        # One for the choice and one for the conversion.
        self.assertEqual(value.calls, 2)
        for error in (KeyboardInterrupt, ValueError, TypeError):
            for fail in (1, 2):
                with self.subTest(error=error, fail=fail), self.assertRaisesRegex(error, "index"):
                    F.digits(Index(error, fail))

    @unittest.skipIf(sys.version_info < (3, 12), "needs __buffer__")
    def testFixedFirstBufferError(self):
        class Buffer:
            def __index__(self):
                return 5

            def __buffer__(self, flags):
                raise KeyboardInterrupt("buffer")
        F = jpype.JClass('jpype.varargs.FixedFirst')
        with self.assertRaisesRegex(KeyboardInterrupt, "buffer"):
            F.digits(Buffer())

    @common.requireNumpy
    def testFixedFirstNumpyNoBuffer(self):
        """ This numpy type raises ValueError when asked for its buffer. """
        import numpy as np
        F = jpype.JClass('jpype.varargs.FixedFirst')
        with self.assertRaisesRegex(TypeError, 'Ambiguous'):
            F.digits(np.array('2020-01-01', dtype='datetime64[D]'))

    def testFixedFirstJavaDigits(self):
        """ Java rounds its own values. """
        F = jpype.JClass('jpype.varargs.FixedFirst')
        self.assertEqual(F.digits(jpype.JLong(2**53 + 1)), 'double 9.007199254740992E15')
        self.assertEqual(F.floats(jpype.JInt(2**24 + 1)), 'float 1.6777216E7')

    @common.requireNumpy
    def testFixedFirstNumpyDigits(self):
        import numpy as np
        self.checkNotRounded([np.int64(2**53 + 1), np.uint64(2**53 + 1), np.array(2**53 + 1)],
                             [np.int32(2**24 + 1), np.uint32(2**24 + 1), np.int64(2**24 + 1),
                              np.array(2**24 + 1)])
        F = jpype.JClass('jpype.varargs.FixedFirst')
        self.assertEqual(F.digits(np.int64(2**53)), 'double 9.007199254740992E15')

    @common.requireNumpy
    def testFixedFirstNumpyFloatArray(self):
        """ JPype can not convert this array to an Object. """
        import numpy as np
        F = jpype.JClass('jpype.varargs.FixedFirst')
        for _ in range(2):
            self.assertEqual(F.object(np.array(2.5)), 'double... 2.5')
            self.assertEqual(F.object(np.array(2)), 'Object 2')
            self.assertEqual(F.single(np.array(2.5)), 'Double')
            self.assertEqual(F.digits(np.array(2.5)), 'double 2.5')

    @common.requireNumpy
    def testFixedFirstNumpyUnsigned(self):
        """ An unsigned 64 bit value is a long only if it fits. """
        import numpy as np
        F = jpype.JClass('jpype.varargs.FixedFirst')
        for _ in range(2):
            self.assertEqual(F.object(np.uint64(5)), 'Object 5')
            self.assertRegex(str(F.object(np.uint64(2**63 + 2**20))), '^double')
            self.assertEqual(F.widen(np.uint64(2**63 - 1)), 'long')

    @common.requireNumpy
    def testFixedFirstNumpyArray(self):
        """ An array is a number only if it has no dimensions, so the choice
        for one is not used for another. """
        import numpy as np
        o = jpype.JClass('jpype.varargs.FixedFirst')()
        for _ in range(2):
            self.assertEqual(o.lead(np.array(3)), 'double')
            with self.assertRaisesRegex(TypeError, 'Ambiguous'):
                o.lead(np.array([1, 2]))

    def testFixedFirstUndecided(self):
        """ If Java could not choose among the fixed methods, the one of
        variable arity is still called. """
        F = jpype.JClass('jpype.varargs.FixedFirst')
        self.assertEqual(F.tie(jpype.JInt(1), jpype.JInt(2)), 'int,int...')

    def testFixedFirstTypeVariable(self):
        """ A method is not put first because of what its type variable is
        erased to, as a subclass may give it a type that does not fit. """
        G = jpype.JClass('jpype.varargs.FixedFirstGeneric')
        o = G.OfInteger()
        bounded = G.BoundedInteger()
        i = self.Integer(1)
        s = jpype.JString('a')
        null = jpype.JObject(None, jpype.JString)
        calls = [
            (o, 'plain', s), (o, 'plain', i), (o, 'replaced', s),
            (o, 'replaced', null), (o, 'replaced', i), (G.OfNumber(), 'narrow', i),
            (o, 'array', self.StringA([])), (o, 'array', jpype.JArray(self.Integer)([])),
            (o, 'ofMethod', s), (bounded, 'bounded', s), (bounded, 'bounded', i),
            (G.Visible(), 'visible', jpype.JInt(1)), (G.Visible(), 'wide', s), (G.Visible(), 'wide', i),
            (G.VisibleOfLong(), 'hidden', jpype.JChar('a')), (G.VisibleOfLong(), 'hidden', jpype.JLong(1)),
        ]
        expected = [str(x) for x in G.javaChoices()]
        self.assertEqual([str(getattr(obj, name)(arg)) for obj, name, arg in calls],
                         expected)
        self.assertEqual([str(getattr(type(obj), name)(obj, arg)) for obj, name, arg in calls],
                         expected)
        # Java calls the hidden narrower(T). If JPype can not tell which one it
        # is then an error is better than narrower(int).
        try:
            self.assertEqual(G.VisibleOfNumber().narrower(i), 'T')
        except TypeError:
            pass
        self.assertEqual(o.plain('a'), 'String...')
        self.assertEqual(o.replaced('a'), 'String...')

    def testVariableOnPurpose(self):
        """ An array of the element type calls the varargs method. """
        F = jpype.JClass('jpype.varargs.FixedFirst')
        self.assertEqual(F.widen(jpype.JInt[:]([5])), 'int...')
        self.assertEqual(F.pair(jpype.JString[:](['a', 'b'])), 'String...')
        self.assertEqual(F.head('a', jpype.JString[:]([])), 'String,String...')

    def testVarArgsStringTest(self):
        strArray = jpype.JArray(jpype.JString)
        self.assertTrue(compareList(
            self.VarArgs.callString('a', 'b'), ['a', 'b']))
        self.assertTrue(compareList(self.VarArgs.callString('a'), ['a']))
        self.assertTrue(compareList(self.VarArgs.callString(), []))

    def testVarArgsPlus0(self):
        self.assertEqual(self.VarArgs.callString0("a"), 0)
        self.assertEqual(self.VarArgs.callString0("a", "b"), 1)
        self.assertEqual(self.VarArgs.callString0("a", "b", "c"), 2)

    def testVarArgsPlus1(self):
        var = self.VarArgs()
        self.assertEqual(var.callString1("a"), 0)
        self.assertEqual(var.callString1("a", "b"), 1)
        self.assertEqual(var.callString1("a", "b", "c"), 2)

    def testStaticVarArgsCalledOnInstance(self):
        # A static varargs method called through an instance (#1527)
        x = self.String("x")
        self.assertEqual(self.String.format("%s|%s", "a", "b"), "a|b")
        self.assertEqual(x.format("%s|%s", "a", "b"), "a|b")
        self.assertEqual(x.format("%s", "a"), "a")
        self.assertEqual(x.format("none"), "none")
        self.assertEqual(x.join("-", "a", "b"), "a-b")
        self.assertEqual(x.join("-", "a"), "a")

    def testStaticVarArgsArrayCalledOnInstance(self):
        # Passing the varargs array directly also has to work through an
        # instance; the direct match looked at the wrong argument (#1527).
        x = self.String("x")
        CharSequence = jpype.JClass("java.lang.CharSequence")
        self.assertEqual(x.format("%s|%s", self.ObjectA(["a", "b"])), "a|b")
        self.assertEqual(x.join("-", jpype.JArray(CharSequence)(["a", "b"])),
                         "a-b")

    def testStaticVarArgsOnlyCalledOnInstance(self):
        # A static method whose only parameter is varargs, called through an
        # instance, wrote the varargs array before the start of the packed
        # argument vector in packArgs and corrupted the heap, with any
        # number of arguments (#1527).
        Stream = jpype.JClass("java.util.stream.Stream")
        self.assertEqual(list(Stream.empty().of(1).toArray()), [1])
        result = self.VarArgs().call(self.Object())
        self.assertEqual(len(result), 1)
        self.assertEqual(list(self.VarArgs().callString("a")), ["a"])
        self.assertEqual(len(self.VarArgs().call()), 0)

    def testStaticVarArgsCalledOnInstanceMatchesClass(self):
        # Overload resolution through an instance has to give the same
        # result as through the class (#1527).
        x = self.String("x")
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            self.String.join("-", ["a", "b"])
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            x.join("-", ["a", "b"])
        List = jpype.JClass("java.util.List")
        self.assertEqual(x.join("-", List.of("a", "b")), "a-b")

    def testStaticVarArgsTwoFixedCalledOnInstance(self):
        # Two fixed parameters before the varargs (#1527).
        Locale = jpype.JClass("java.util.Locale")
        x = self.String("x")
        self.assertEqual(x.format(Locale.US, "%s|%s", "a", "b"), "a|b")
        self.assertEqual(x.format(Locale.US, "%.1f", 1.25), "1.3")

    def testStaticPrimitiveVarArgsCalledOnInstance(self):
        # Primitive varargs through an instance (#1527).
        IntStream = jpype.JClass("java.util.stream.IntStream")
        s = IntStream.empty()
        self.assertEqual(list(s.of(1, 2, 3).toArray()), [1, 2, 3])
        self.assertEqual(list(s.of(7).toArray()), [7])
        self.assertEqual(list(s.of(jpype.JArray(jpype.JInt)([4, 5])).toArray()),
                         [4, 5])
