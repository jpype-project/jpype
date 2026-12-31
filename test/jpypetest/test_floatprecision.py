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
from decimal import Decimal
from fractions import Fraction

from jpype import JClass, JFloat, JInt, JLong, java
import common

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]

THIRD = 1 / 3


class FloatSubclass(float):
    pass


class HasFloat:
    def __float__(self):
        return THIRD


# These classes are not local to a test, because JPype remembers an overload by
# the address of a type, which a later class can get.
class Both(HasFloat):
    def __init__(self, *items):
        self.items = items

    def __len__(self):
        if not self.items:
            raise TypeError("a number")
        return len(self.items)

    def __getitem__(self, i):
        return self.items[i]


class Indexed(float):
    def __index__(self):
        return int(self)


class FloatPrecisionTestCase(common.JPypeTestCase):
    """A number with more precision than a Java float must not be passed to a
    float if the method has a version for double."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.P = JClass("jpype.overloads.FloatPrecision")
        self.Derived = JClass("jpype.overloads.FloatPrecision$Derived")
        self.precise = [THIRD, FloatSubclass(THIRD), Decimal(1) / 3,
                        Fraction(1, 3), HasFloat()]
        self.single = [JFloat(THIRD), java.lang.Float(THIRD)]
        self.integers = [3, True, JInt(3)]
        if np is not None:
            self.precise += [np.float64(THIRD), np.longdouble(1) / 3]
            self.single += [np.float32(THIRD), np.float16(THIRD),
                            type("Float32Subclass", (np.float32,), {})(THIRD)]
            self.integers += [np.int8(3), np.int64(3), np.uint64(3)]

    def check(self, expected, values, *methods):
        for method in methods:
            for value in values:
                with self.subTest(method=str(method), type=type(value).__name__):
                    # The second call uses the cached overload.
                    self.assertEqual(method(value), expected)
                    self.assertEqual(method(value), expected)

    def testMath(self):
        for value in self.precise:
            with self.subTest(type=type(value).__name__):
                self.assertEqual(java.lang.Math.abs(value), THIRD)
        self.assertEqual(java.lang.Math.abs(FloatSubclass(1e300)), 1e300)
        self.assertEqual(java.lang.Math.scalb(FloatSubclass(0.1), 2), 0.4)

    def testPrecise(self):
        self.check("double", self.precise, self.P.prim)
        self.check("Double", self.precise, self.P.boxed, self.P.boxedDouble)

    def testSingle(self):
        self.check("float", self.single, self.P.prim, self.P.boxedDouble)

    def testInteger(self):
        self.check("float", self.integers, self.P.boxedDouble)
        self.check("int", self.integers, self.P.prim)

    def testOnlyFloat(self):
        self.check("float", self.precise + self.single + self.integers, self.P.only)
        self.check("float...", self.precise + self.single + self.integers,
                   self.P.onlyVariable)
        self.check("Float", self.precise, self.P.noDouble)
        self.check("float", self.precise, self.P.arity)
        self.assertEqual(self.P.second(THIRD, 1), "float,int")

    def testAlternating(self):
        for _ in range(3):
            self.assertEqual(self.P.prim(FloatSubclass(THIRD)), "double")
            self.assertEqual(self.P.prim(JFloat(THIRD)), "float")

    def testNone(self):
        # A null has no precision to keep, so it decides nothing.
        self.assertEqual(self.P.boxedDouble(None), "Double")
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            self.P.boxed(None)

    @common.unittest.skipIf(np is None, "numpy required")
    def testNumpyBool(self):
        self.check("float", [np.bool_(True)], self.P.boxedDouble)

    def checkSequences(self, numbers, sequences):
        # An overload chosen for a number must not be used for a sequence of
        # the same type.
        scalar = FloatSubclass(THIRD)
        for before in numbers + sequences:
            for value in sequences:
                with self.subTest(type=type(value).__name__):
                    self.P.either(before)
                    self.assertEqual(self.P.either(value), "float...")
                    self.P.beside(scalar, before)
                    self.assertEqual(self.P.beside(scalar, value), "float,float...")

    @common.unittest.skipIf(np is None, "numpy required")
    def testNumpyArray(self):
        self.checkSequences([np.array(THIRD), np.array(3)],
                            [np.array([THIRD]), np.array([THIRD, 1])])
        self.check("float", [np.array(THIRD)], self.P.boxedDouble)

    def testNumberOrSequence(self):
        self.checkSequences([Both()], [Both(THIRD), Both(THIRD, 1)])

    def testListBeside(self):
        for value in self.precise:
            with self.subTest(type=type(value).__name__):
                self.assertEqual(self.P.list(value, [1, 2]), "double,float[]")
        self.assertEqual(self.P.list(JFloat(1), [1, 2]), "float,float[]")

    def testFloatWithIndex(self):
        # Still a float, and not an integer because of its __index__.
        self.check("double", [Indexed(THIRD)], self.P.either)
        self.check("Double", [Indexed(THIRD)], self.P.boxedDouble)

    def testVariableArity(self):
        self.check("double...", self.precise, self.P.variable, self.P.fixed)
        self.check("double", self.precise, self.P.either)
        self.assertEqual(self.P.variable(THIRD, 1), "double...")
        self.assertEqual(self.P.variable(1, FloatSubclass(THIRD)), "double...")
        self.check("float", [JFloat(THIRD), 3], self.P.fixed)

    def testSeveral(self):
        for value in self.precise:
            with self.subTest(type=type(value).__name__):
                for args in ((value, value), (value, 1), (1, value),
                             (value, JFloat(1)), (JFloat(1), value)):
                    self.assertEqual(self.P.two(*args), "double,double")
                self.assertEqual(self.P.first(value, value), "double,double")
                self.assertEqual(self.P.first(1, value), "float,double")
                self.assertEqual(self.P.wider(value, 1), "double,long")
                self.assertEqual(self.P.boxedFirst(value, 1), "Double,int")
                self.assertEqual(self.P.traded(JLong(1), value), "double,double")
        self.assertEqual(self.P.traded(JLong(1), JFloat(1)), "long,float")
        self.assertEqual(self.P.two(JFloat(1), 1), "float,float")
        self.assertEqual(self.P.two(1, 1), "float,float")
        self.assertEqual(self.P.wider(JFloat(1), 1), "float,int")

    def testOtherArgumentNotNarrowed(self):
        # Choosing double must not pass the 1000 to a byte.
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            self.P.narrower(THIRD, 1000)

    def testCrossed(self):
        self.assertEqual(self.P.crossed(THIRD, 1), "double,float")
        self.assertEqual(self.P.crossed(1, THIRD), "float,double")
        self.assertEqual(self.P.crossed(THIRD, JFloat(1)), "double,float")
        # No version keeps both.
        self.assertEqual(self.P.crossed(THIRD, THIRD), "float,float")
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            self.P.opposed(THIRD, THIRD)

    def testNoNewAmbiguity(self):
        # The two versions for double are equally good.  The one for float
        # comes before both and still decides.
        self.assertEqual(self.P.undecided(THIRD, THIRD), "float,float")

    def testMembers(self):
        obj = self.Derived()
        self.check("double", self.precise, obj.inherited, obj.member,
                   lambda v: self.Derived.member(obj, v),
                   lambda v: self.Derived(v).made)
        self.check("float", [JFloat(THIRD)], obj.inherited, obj.member,
                   lambda v: self.Derived.member(obj, v),
                   lambda v: self.Derived(v).made)

    def testStaticThroughInstance(self):
        obj = self.P()
        self.check("double", self.precise, obj.prim)
        self.check("double...", self.precise, obj.variable)
        self.assertEqual(obj.two(THIRD, 1), "double,double")
