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
import decimal
import fractions
import unittest
import warnings
import jpype
from jpype.types import *
import common

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]

NAN = float('nan')
INF = float('inf')
INT_MAX = 2**31 - 1
INT_MIN = -2**31
LONG_MAX = 2**63 - 1
LONG_MIN = -2**63


class IntSubclass(int):
    pass


class FloatSubclass(float):
    pass


class OnlyIndex:
    def __index__(self):
        return 300


class OnlyFloat:
    def __float__(self):
        return 2.9


class IndexAndFloat:
    def __index__(self):
        return 7

    def __float__(self):
        return 2.9


class OnlyInt:
    def __init__(self, value=5):
        self.value = value

    def __int__(self):
        return self.value


class IntAndFloat:
    def __int__(self):
        return 5

    def __float__(self):
        return 2.9


class FloatIndexSubclass(float):
    def __index__(self):
        return 7


class IntString(str):
    def __int__(self):
        return 5


class CountingIndex:
    """ An integer beyond 64 bits which changes on each call. """
    calls = 0

    def __index__(self):
        self.calls += 1
        return 2**100 + 8 + self.calls


class Raises:
    """ An object whose conversion slots raise the given exceptions. """

    def __init__(self, **slots):
        def make(error):
            def slot(_):
                raise error("from the source")
            return slot
        ns = {"__%s__" % k: make(v) for k, v in slots.items()}
        self.source = type("Source", (), ns)()


F29 = 2.9000000953674316  # 2.9 rounded to a Java float
E = TypeError


def arrayFloat(value, expected):
    """ The expected float for an array of one element.  Whether that converts
    to a float is decided by numpy: older versions do, newer ones raise. """
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            float(value)
    except TypeError:
        return E
    return expected


def castSources():
    """ Rows of (name, source, integral, JFloat, JDouble, JBoolean).

    "integral" is the number Java narrows for the byte, short, char, int and
    long targets, or the exception raised.  The other columns are the expected
    result or exception.
    """
    lang = jpype.java.lang
    rows = [
        ("int", 300, 300, 300.0, 300.0, True),
        ("int subclass", IntSubclass(300), 300, 300.0, 300.0, True),
        ("True", True, 1, 1.0, 1.0, True),
        ("False", False, 0, 0.0, 0.0, False),
        ("float", 2.9, 2.9, F29, 2.9, True),
        ("float subclass", FloatSubclass(2.9), 2.9, F29, 2.9, True),
        ("__index__", OnlyIndex(), 300, 300.0, 300.0, True),
        ("__float__", OnlyFloat(), 2.9, F29, 2.9, True),
        ("__index__ and __float__", IndexAndFloat(), 7, F29, 2.9, True),
        ("__int__", OnlyInt(), 5, E, E, True),
        ("__int__ and __float__", IntAndFloat(), 5, F29, 2.9, True),
        ("float subclass with __index__", FloatIndexSubclass(2.9), 7,
         F29, 2.9, True),
        ("Decimal", decimal.Decimal("2.9"), 2.9, F29, 2.9, True),
        ("Fraction", fractions.Fraction(59, 10), 5.9, 5.900000095367432, 5.9, True),
        ("complex", 1j, E, E, E, True),
        ("str", "a", E, E, E, E),
        ("long str", "ab", E, E, E, E),
        ("bytes", b"a", E, E, E, E),
        ("str subclass with __int__", IntString("a"), 5, E, E, True),
        ("None", None, E, E, E, E),
        ("list", [1], E, E, E, E),
        ("JByte", JByte(-5), -5, -5.0, -5.0, E),
        ("JShort", JShort(300), 300, 300.0, 300.0, E),
        ("JChar", JChar("a"), 97, 97.0, 97.0, E),
        ("JInt", JInt(70000), 70000, 70000.0, 70000.0, E),
        ("JLong", JLong(2**40 + 7), 2**40 + 7, 2.0**40, 2.0**40 + 7, E),
        ("JFloat", JFloat(2.5), 2.5, 2.5, 2.5, E),
        ("JDouble", JDouble(1e30), 1e30, E, 1e30, E),
        ("JBoolean", JBoolean(True), E, E, E, True),
        ("boxed Long", lang.Long(300), E, E, E, E),
        ("boxed Double", lang.Double(2.9), E, E, E, E),
        ("boxed Boolean", lang.Boolean(True), E, E, E, E),
        ("String", JString("a"), E, E, E, E),
    ]
    if np is not None:
        rows += [
            ("int8", np.int8(-5), -5, -5.0, -5.0, True),
            ("uint8", np.uint8(200), 200, 200.0, 200.0, True),
            ("int64", np.int64(2**40 + 300), 2**40 + 300,
             2.0**40, 2.0**40 + 300, True),
            ("uint64", np.uint64(2**64 - 1), 2**64 - 1, 2.0**64, 2.0**64, True),
            ("float16", np.float16(2.5), 2.5, 2.5, 2.5, True),
            ("float32", np.float32(2.9), 2.9, F29, F29, True),
            ("float64", np.float64(2.9), 2.9, F29, 2.9, True),
            ("longdouble", np.longdouble(2.5), 2.5, 2.5, 2.5, True),
            ("numpy bool", np.bool_(True), 1, 1.0, 1.0, True),
            ("complex64", np.complex64(1), 1.0, 1.0, 1.0, True),
            ("datetime64", np.datetime64(5, "s"), E, E, E, True),
            ("0-d int array", np.array(5), 5, 5.0, 5.0, True),
            ("0-d float array", np.array(2.9), E, F29, 2.9, True),
            ("1 int array", np.array([5]), E, arrayFloat(np.array([5]), 5.0),
             arrayFloat(np.array([5]), 5.0), True),
            ("1 float array", np.array([2.9]), E,
             arrayFloat(np.array([2.9]), F29),
             arrayFloat(np.array([2.9]), 2.9), True),
            ("2 int array", np.array([1, 2]), E, E, E, ValueError),
        ]
    return rows


# Sources where a char target differs from the other integral targets.
CHAR_CASES = {"str": ord("a"), "bytes": ord("a"),
              "str subclass with __int__": ord("a")}


def javaNarrow(cls, value):
    """ The Java narrowing conversion of a number, computed by Java. """
    if isinstance(value, float):
        number = jpype.java.lang.Double(value)
    elif -2**63 <= value < 2**63:
        number = jpype.java.lang.Long(value)
    else:
        number = jpype.java.math.BigInteger(str(value))
    if cls is JChar:
        return int(number.intValue()) & 0xFFFF
    method = {JByte: number.byteValue, JShort: number.shortValue,
              JInt: number.intValue, JLong: number.longValue}[cls]
    return int(method())


def javaTruncated(cls, value):
    """ The cast of a real number already truncated to a Python int. """
    value = max(LONG_MIN, min(LONG_MAX, value))
    if cls is not JLong:
        value = max(INT_MIN, min(INT_MAX, value))
    return javaNarrow(cls, value)


class JavaNumericCastTestCase(common.JPypeTestCase):
    """ The operator Type@number follows the Java cast rules (JLS 5.1.3). """

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.fixture = jpype.JClass("jpype.common.Fixture")()

    def check(self, cls, cases):
        for value, expected in cases:
            with self.subTest(cls=cls.__name__, value=value):
                self.assertEqual(int(cls @ value), expected)

    def checkCast(self, cls, value, expected):
        if isinstance(expected, type):
            with self.assertRaises(expected):
                cls @ value
        elif cls is JBoolean:
            self.assertIs(cls @ value, expected)
        elif cls is JChar:
            self.assertEqual(ord(str(cls @ value)), expected)
        elif cls in (JFloat, JDouble):
            self.assertEqual(float(cls @ value), expected)
        else:
            self.assertEqual(int(cls @ value), expected)

    def testSourceTargetMatrix(self):
        for name, value, integral, jfloat, jdouble, jboolean in castSources():
            cases = [(JFloat, jfloat), (JDouble, jdouble), (JBoolean, jboolean)]
            for cls in (JByte, JShort, JChar, JInt, JLong):
                if cls is JChar and name in CHAR_CASES:
                    expected = CHAR_CASES[name]
                elif integral is E:
                    expected = E
                else:
                    expected = javaNarrow(cls, integral)
                cases.append((cls, expected))
            for cls, expected in cases:
                with self.subTest(source=name, target=cls.__name__), \
                        warnings.catch_warnings():
                    # numpy warns when a complex scalar drops to its real part
                    warnings.filterwarnings("ignore", "Casting complex")
                    self.checkCast(cls, value, expected)

    def checkTruncated(self, value, truncated):
        for cls in (JByte, JShort, JChar, JInt, JLong):
            with self.subTest(cls=cls.__name__, value=repr(value)[:60]):
                self.checkCast(cls, value, javaTruncated(cls, truncated))

    def testExactTruncation(self):
        # None of these survive a trip through a double
        for value, truncated in [
                (decimal.Decimal(2**53 + 1), 2**53 + 1),
                (decimal.Decimal(-2**62 - 1), -2**62 - 1),
                (decimal.Decimal("2.99999999999999999999"), 2),
                (fractions.Fraction(2**60 + 1), 2**60 + 1),
                (fractions.Fraction(3 * 10**20 - 1, 10**20), 2),
                (fractions.Fraction(10**400), 10**400),
                (decimal.Decimal("1E400"), 10**400),
                (decimal.Decimal("-1E400"), -10**400),
                (OnlyInt(300), 300),
                (OnlyInt(2**100), 2**100)]:
            self.checkTruncated(value, truncated)
        self.assertEqual(int(JByte @ OnlyInt(300)), 44)

    @unittest.skipIf(np is None or np.finfo(np.longdouble).nmant < 60,
                     "numpy with an extended long double required")
    def testExactLongDouble(self):
        value = np.longdouble(2**53) + 1
        self.checkTruncated(value, 2**53 + 1)

    def testNoIntegerValue(self):
        self.checkTruncated(decimal.Decimal("NaN"), 0)
        self.checkTruncated(decimal.Decimal("Infinity"), LONG_MAX)
        self.checkTruncated(decimal.Decimal("-Infinity"), LONG_MIN)
        with self.assertRaises(ValueError):
            JInt @ decimal.Decimal("sNaN")

    def testIndexCalledOnce(self):
        source = CountingIndex()
        self.assertEqual(int(JInt @ source), 9)
        self.assertEqual(source.calls, 1)

    def testSourceExceptions(self):
        for error in (RuntimeError, TypeError, ValueError, OverflowError,
                      KeyboardInterrupt):
            for slot in ("index", "int", "float"):
                with self.subTest(slot=slot, error=error.__name__):
                    with self.assertRaises(error):
                        JInt @ Raises(**{slot: error}).source
        # An __index__ error is not replaced by another conversion
        with self.assertRaises(KeyError):
            JInt @ Raises(index=KeyError, int=RuntimeError).source
        # When __int__ fails, its error stands over the one from __float__
        with self.assertRaises(ValueError):
            JInt @ Raises(int=ValueError, float=RuntimeError).source

        class FiniteFloat:
            def __int__(self):
                raise ValueError

            def __float__(self):
                return 2.9
        with self.assertRaises(ValueError):
            JInt @ FiniteFloat()
        with self.assertRaises(KeyboardInterrupt):
            JInt @ Raises(int=ValueError, float=KeyboardInterrupt).source
        # Only a failure to find an integer value is retried as a float
        class BadInt:
            def __int__(self):
                raise TypeError("from the source")

            def __float__(self):
                return NAN
        with self.assertRaises(TypeError):
            JInt @ BadInt()

    def testIntSaturatesFloat(self):
        self.check(JInt, [(1e30, INT_MAX), (-1e30, INT_MIN),
                          (INF, INT_MAX), (-INF, INT_MIN),
                          (2.0**31, INT_MAX), (-2.0**31, INT_MIN)])

    def testLongSaturatesFloat(self):
        self.check(JLong, [(1e30, LONG_MAX), (-1e30, LONG_MIN),
                           (1e300, LONG_MAX), (INF, LONG_MAX), (-INF, LONG_MIN)])

    def testNaNIsZero(self):
        for cls in (JByte, JShort, JInt, JLong):
            with self.subTest(cls=cls.__name__):
                self.assertEqual(int(cls @ NAN), 0)
        self.assertEqual(ord(JChar @ NAN), 0)

    def testIntegerRolls(self):
        self.check(JByte, [(300, 44), (255, -1), (256, 0), (-129, 127)])
        self.check(JShort, [(70000, 4464), (65536, 0), (32768, -32768)])
        self.check(JInt, [(2**31, INT_MIN), (2**32 + 5, 5), (-2**31 - 1, INT_MAX)])
        self.check(JLong, [(2**63, LONG_MIN), (2**64 + 5, 5)])

    def testBigPythonIntRolls(self):
        self.check(JInt, [(2**100 + 7, 7), (2**63, 0), (-2**100 + 7, 7)])
        self.check(JByte, [(2**63, 0), (2**100 + 300, 44)])
        self.check(JLong, [(2**100, 0), (2**100 + 7, 7)])

    def testNarrowThroughInt(self):
        self.check(JByte, [(1e30, -1), (-1e30, 0), (INF, -1), (-INF, 0),
                           (2.9, 2), (-2.9, -2), (300.7, 44)])
        self.check(JShort, [(1e30, -1), (-1e30, 0), (-2.9, -2), (70000.5, 4464)])

    def testCharFromFloat(self):
        for value, expected in [(2.9, 2), (-2.9, 0xFFFE), (1e30, 0xFFFF),
                                (-1e30, 0)]:
            with self.subTest(value=value):
                self.assertEqual(ord(JChar @ value), expected)

    def testCharFromInteger(self):
        for value, expected in [(-1, 0xFFFF), (70000, 0x1170), (65536, 0),
                                (2**100 + 65, 65)]:
            with self.subTest(value=value):
                self.assertEqual(ord(JChar @ value), expected)

    def testCharFromString(self):
        self.assertEqual(str(JChar @ 'a'), 'a')

    def testJavaPrimitiveSource(self):
        self.assertEqual(int(JInt @ JLong(2**40 + 7)), 7)
        self.assertEqual(int(JByte @ JInt(300)), 44)
        self.assertEqual(int(JInt @ JDouble(1e30)), INT_MAX)
        self.assertEqual(int(JInt @ JDouble(NAN)), 0)
        self.assertEqual(int(JInt @ JFloat(2.9)), 2)
        self.assertEqual(ord(JChar @ JInt(70000)), 0x1170)
        self.assertEqual(int(JLong @ JDouble(-1e30)), LONG_MIN)
        self.assertEqual(int(JLong @ JDouble(2.0**63)), LONG_MAX)
        self.assertEqual(int(JLong @ JDouble(-2.0**63)), LONG_MIN)

    def testControls(self):
        self.assertEqual(int(JInt @ 2.9), 2)
        self.assertEqual(int(JInt @ 300), 300)
        self.assertEqual(int(JInt @ -2.9), -2)
        self.assertEqual(int(JByte @ -128), -128)
        self.assertEqual(float(JFloat @ 1e300), INF)
        self.assertTrue(float(JDouble @ NAN) != float(JDouble @ NAN))

    def testImplicitStillStrict(self):
        with self.assertRaises(OverflowError):
            self.fixture.callInt(2**31)
        with self.assertRaises(OverflowError):
            self.fixture.callByte(300)
        with self.assertRaises(TypeError):
            self.fixture.callInt(2.5)

    def testConstructorUnchanged(self):
        self.assertEqual(int(JInt(2**31)), INT_MIN)
        self.assertEqual(int(JByte(300)), 44)
        self.assertEqual(int(JInt(2.9)), 2)
        self.assertEqual(int(JLong(2**64 + 5)), 5)
        with self.assertRaises(ValueError):
            JInt(NAN)

    def testNegativeZero(self):
        self.check(JInt, [(-0.0, 0)])
        self.check(JLong, [(-0.0, 0)])
        self.check(JByte, [(-0.0, 0)])

    def testHalfBoundaries(self):
        self.check(JInt, [(2147483647.5, INT_MAX), (-2147483648.5, INT_MIN),
                          (4294967296.5, INT_MAX),
                          (9223372036854775807.0, INT_MAX)])
        self.check(JLong, [(4294967296.5, 4294967296),
                           (9223372036854775807.0, LONG_MAX)])

    @unittest.skipIf(np is None, "numpy not available")
    def testNumpyFloats(self):
        self.assertEqual(int(JInt @ np.float32('nan')), 0)
        self.assertEqual(int(JLong @ np.float32('nan')), 0)
        self.assertEqual(int(JByte @ np.float32('nan')), 0)
        self.assertEqual(int(JInt @ np.float32(1e30)), INT_MAX)
        self.assertEqual(int(JLong @ np.float32(1e30)), LONG_MAX)
        self.assertEqual(int(JByte @ np.float32(1e30)), -1)
        self.assertEqual(int(JShort @ np.float32(1e30)), -1)
        self.assertEqual(int(JInt @ np.float64(-2.9)), -2)
