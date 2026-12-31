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
import common
from jpype.types import *


def _Character():
    # A plain JClass lookup, deferred until actually called, so the module
    # stays importable without a running JVM (e.g. when run outside of
    # pytest, where conftest.py does not start it). Works the same way on
    # both platforms.
    return jpype.JClass('java.lang.Character')


class JChar2TestCase(common.JPypeTestCase):

    def testCharRange(self):
        self.assertEqual(ord(str(jpype.JChar(65))), 65)
        self.assertEqual(ord(str(jpype.JChar(512))), 512)

    def testCharFromStr(self):
        self.assertEqual(ord(jpype.JChar(chr(65))), 65)
        self.assertEqual(ord(jpype.JChar(chr(128))), 128)
        self.assertEqual(ord(jpype.JChar(chr(255))), 255)
        self.assertEqual(ord(jpype.JChar(chr(10255))), 10255)

    def testCastFromFloatIsRangeChecked(self):
        import math
        import decimal
        import fractions
        self.assertEqual(JChar(65.9), "A")
        self.assertEqual(JChar(fractions.Fraction(131, 2)), "A")
        for value in (-1.0, 65536.0, 1e20, math.inf, decimal.Decimal(70000)):
            with self.subTest(value=value):
                with self.assertRaises(OverflowError):
                    JChar(value)
        with self.assertRaises(ValueError):
            JChar(math.nan)

    def testCharCastFloat(self):
        self.assertEqual(ord(jpype.JChar(65.0)), 65)

    @common.requireInstrumentation
    def testJPChar_new(self):
        _jpype.fault("PyJPChar_new")
        with self.assertRaisesRegex(SystemError, "fault"):
            JChar("a")
        _jpype.fault("PyJPModule_getContext")
        with self.assertRaisesRegex(SystemError, "fault"):
            JChar("a")
        JChar("a")

    @common.requireInstrumentation
    def testJPChar_str(self):
        jc = JChar("a")
        _jpype.fault("PyJPChar_str")
        with self.assertRaisesRegex(SystemError, "fault"):
            str(jc)

    @common.requireInstrumentation
    def testJCharGetJavaConversion(self):
        _jpype.fault("JPCharType::findJavaConversion")
        with self.assertRaisesRegex(SystemError, "fault"):
            JChar._canConvertToJava(object())

    @common.requireInstrumentation
    def testJPJavaFrameCharArray(self):
        ja = JArray(JChar)(5)
        _jpype.fault("JPJavaFrame::NewCharArray")
        with self.assertRaisesRegex(SystemError, "fault"):
            JArray(JChar)(1)
        _jpype.fault("JPJavaFrame::SetCharArrayRegion")
        with self.assertRaisesRegex(SystemError, "fault"):
            ja[0] = 0
        _jpype.fault("JPJavaFrame::GetCharArrayRegion")
        with self.assertRaisesRegex(SystemError, "fault"):
            print(ja[0])
        _jpype.fault("JPJavaFrame::GetCharArrayElements")
        # Special case, only BufferError is allowed from getBuffer
        with self.assertRaises(BufferError):
            memoryview(ja[0:3])
        _jpype.fault("JPJavaFrame::ReleaseCharArrayElements")
        with self.assertRaisesRegex(SystemError, "fault"):
            ja[0:3] = bytes([1, 2, 3])
        # Not sure why this one changed.
        _jpype.fault("JPJavaFrame::ReleaseCharArrayElements")
        with self.assertRaisesRegex(SystemError, "fault"):
            jpype.JObject(ja[::2], jpype.JObject)
        _jpype.fault("JPJavaFrame::ReleaseCharArrayElements")

        def f():
            # Special case no fault is allowed
            memoryview(ja[0:3])
        f()
        # codeql[py/similar-function]
        ja = JArray(JChar)(5)
        _jpype.fault("JPCharType::setArrayRange")
        with self.assertRaisesRegex(SystemError, "fault"):
            ja[1:3] = [0, 0]

    def testFromObject(self):
        ja = JArray(JChar)(5)
        with self.assertRaises(TypeError):
            ja[1] = object()
        jf = JClass("jpype.common.Fixture")
        with self.assertRaises(TypeError):
            jf.static_char_field = object()
        with self.assertRaises(TypeError):
            jf().char_field = object()

    def testCharArrayAsString(self):
        t = JClass("jpype.array.TestArray")()
        v = t.getCharArray()
        self.assertEqual(str(v), 'avcd')

    def testArrayConversionChar(self):
        t = JClass("jpype.array.TestArray")()
        v = t.getCharArray()
        self.assertEqual(str(v[:]), 'avcd')

    def testArrayEqualsChar(self):
        contents = "abc"
        array = jpype.JArray(jpype.JChar)(contents)
        array2 = jpype.JArray(jpype.JChar)(contents)
        self.assertEqual(array, array)
        self.assertNotEqual(array, array2)
        self.assertEqual(array, "abc")

    def testArrayHash(self):
        ja = JArray(JByte)([1, 2, 3])
        self.assertIsInstance(hash(ja), int)

    def testNone(self):
        self.assertEqual(JChar._canConvertToJava(None), "none")


class JCharTestCase(common.JPypeTestCase):
    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.nc = JChar('B')

    def testStr(self):
        self.assertEqual(type(str(self.nc)), str)
        self.assertEqual(str(self.nc), 'B')

    def testRepr(self):
        self.assertEqual(type(repr(self.nc)), str)
        self.assertEqual(repr(self.nc), "'B'")

    def testAbs(self):
        self.assertEqual(abs(self.nc), self.nc)

    def testOrd(self):
        self.assertEqual(ord(self.nc), 66)

    def testInt(self):
        self.assertEqual(int(self.nc), 66)

    def testFloat(self):
        self.assertEqual(float(self.nc), 66.0)

    def testLen(self):
        self.assertEqual(len(self.nc), 1)

    def testHash(self):
        self.assertEqual(hash(self.nc), hash('B'))

    def testAdd(self):
        self.assertEqual(self.nc + 1, 67)
        self.assertIsInstance(self.nc + 1, int)
        self.assertEqual(self.nc + 1.1, 67.1)
        self.assertIsInstance(self.nc + 1.1, float)

    def testSub(self):
        self.assertEqual(self.nc - 1, 65)
        self.assertIsInstance(self.nc - 1, int)
        self.assertEqual(self.nc - 1.1, 64.9)
        self.assertIsInstance(self.nc - 1.1, float)

    def testMult(self):
        self.assertEqual(self.nc * 2, 132)
        self.assertIsInstance(self.nc * 2, int)
        self.assertEqual(self.nc * 0.25, 16.5)
        self.assertIsInstance(self.nc * 2.0, float)

    def testRshift(self):
        self.assertEqual(self.nc >> 1, 33)
        self.assertIsInstance(self.nc >> 2, int)

    def testLshift(self):
        self.assertEqual(self.nc << 1, 132)
        self.assertIsInstance(self.nc << 2, int)

    def testAnd(self):
        self.assertEqual(self.nc & 244, 66 & 244)
        self.assertIsInstance(self.nc & 2, int)

    def testOr(self):
        self.assertEqual(self.nc | 40, 66 | 40)
        self.assertIsInstance(self.nc | 2, int)

    def testXor(self):
        self.assertEqual(self.nc ^ 1, 66 ^ 1)
        self.assertIsInstance(self.nc ^ 1, int)

    def testMod(self):
        # Integral, as in Java; not str formatting.
        self.assertEqual(self.nc % 5, 66 % 5)
        self.assertIsInstance(self.nc % 5, int)
        self.assertEqual(200 % self.nc, 200 % 66)
        self.assertEqual(self.nc % 2.5, 66 % 2.5)
        self.assertEqual(self.nc % JChar('A'), 66 % 65)
        # A str on the left is still string formatting.
        self.assertEqual("%s" % self.nc, "B")
        self.assertEqual("%r" % self.nc, "'B'")
        self.assertEqual("<%s|%r>" % (self.nc, self.nc), "<B|'B'>")

    def testTrueDiv(self):
        # Promoted to int, then Python's true division, as for JInt.
        self.assertEqual(self.nc / 4, 66 / 4)
        self.assertIsInstance(self.nc / 2, float)
        self.assertEqual(33 / self.nc, 33 / 66)
        self.assertEqual(self.nc / 0.5, 66 / 0.5)
        self.assertEqual(self.nc / JChar('!'), 66 / 33)
        with self.assertRaises(ZeroDivisionError):
            self.nc / 0

    def testPass(self):
        fixture = jpype.JClass('jpype.common.Fixture')()
        self.assertEqual(type(fixture.callChar(self.nc)), JChar)
        self.assertEqual(type(fixture.callObject(self.nc)), _Character())

    def check(self, u, v0, v1, v2):
        self.assertEqual(v1, u)
        self.assertEqual(u, v1)
        self.assertNotEqual(v0, u)
        self.assertNotEqual(u, v0)
        self.assertNotEqual(v2, u)
        self.assertNotEqual(u, v2)
        self.assertTrue(u > v0)
        self.assertFalse(u > v2)
        self.assertTrue(u < v2)
        self.assertFalse(u < v0)
        self.assertTrue(v0 < u)
        self.assertFalse(v2 < u)
        self.assertTrue(v2 > u)
        self.assertFalse(v0 > u)
        self.assertTrue(u >= v1)
        self.assertFalse(u >= v2)
        self.assertTrue(v1 <= u)
        self.assertFalse(v2 <= u)

    def testCompareInt(self):
        self.check(self.nc, 65, 66, 67)

    def testCompareFloat(self):
        self.check(self.nc, 65.0, 66.0, 67.0)

    def testCompareJInt(self):
        self.check(self.nc, JInt(65), JInt(66), JInt(67))

    def testCompareJFloat(self):
        self.check(self.nc, JFloat(65.0), JFloat(66.0), JFloat(67.0))


class JCharBoxedTestCase(common.JPypeTestCase):
    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.nc = _Character()('B')

    def testStr(self):
        self.assertEqual(type(str(self.nc)), str)
        self.assertEqual(str(self.nc), 'B')

    def testRepr(self):
        self.assertEqual(type(repr(self.nc)), str)
        self.assertEqual(repr(self.nc), "'B'")

    def testOrd(self):
        self.assertEqual(ord(self.nc), 66)

    def testInt(self):
        self.assertEqual(int(self.nc), 66)

    def testFloat(self):
        self.assertEqual(float(self.nc), 66.0)

    def testLen(self):
        self.assertEqual(len(self.nc), 1)

    def testHash(self):
        self.assertEqual(hash(self.nc), hash('B'))

    def testAdd(self):
        self.assertEqual(self.nc + 1, 67)
        self.assertIsInstance(self.nc + 1, int)
        self.assertEqual(self.nc + 1.1, 67.1)
        self.assertIsInstance(self.nc + 1.1, float)

    def testSub(self):
        self.assertEqual(self.nc - 1, 65)
        self.assertIsInstance(self.nc - 1, int)
        self.assertEqual(self.nc - 1.1, 64.9)
        self.assertIsInstance(self.nc - 1.1, float)

    def testMult(self):
        self.assertEqual(self.nc * 2, 132)
        self.assertIsInstance(self.nc * 2, int)
        self.assertEqual(self.nc * 0.25, 16.5)
        self.assertIsInstance(self.nc * 2.0, float)

    def testRshift(self):
        self.assertEqual(self.nc >> 1, 33)
        self.assertIsInstance(self.nc >> 2, int)

    def testLshift(self):
        self.assertEqual(self.nc << 1, 132)
        self.assertIsInstance(self.nc << 2, int)

    def testAnd(self):
        self.assertEqual(self.nc & 244, 66 & 244)
        self.assertIsInstance(self.nc & 2, int)

    def testOr(self):
        self.assertEqual(self.nc | 40, 66 | 40)
        self.assertIsInstance(self.nc | 2, int)

    def testXor(self):
        self.assertEqual(self.nc ^ 1, 66 ^ 1)
        self.assertIsInstance(self.nc ^ 1, int)

    def testFloorDiv(self):
        self.assertEqual(self.nc // 3, 66 // 3)
        self.assertEqual(3 // self.nc, 3 // 66)

    def testDivMod(self):
        self.assertEqual(divmod(self.nc, 3), divmod(66, 3))
        self.assertEqual(divmod(3, self.nc), divmod(3, 66))

    def testMod(self):
        self.assertEqual(self.nc % 5, 66 % 5)
        self.assertEqual(200 % self.nc, 200 % 66)
        self.assertEqual("%s" % self.nc, "B")

    def testTrueDiv(self):
        self.assertEqual(self.nc / 4, 66 / 4)
        self.assertEqual(33 / self.nc, 33 / 66)

    def testInv(self):
        self.assertEqual(~self.nc, ~66)

    def testPos(self):
        self.assertEqual(+self.nc, +66)

    def testNeg(self):
        self.assertEqual(-self.nc, -66)

    def testBool(self):
        self.assertTrue(bool(self.nc))
        self.assertFalse(bool(JChar(0)))

    def testPass(self):
        fixture = jpype.JClass('jpype.common.Fixture')()
        self.assertEqual(type(fixture.callObject(self.nc)), type(self.nc))

    def check(self, u, v0, v1, v2):
        self.assertEqual(v1, u)
        self.assertEqual(u, v1)
        self.assertNotEqual(v0, u)
        self.assertNotEqual(u, v0)
        self.assertNotEqual(v2, u)
        self.assertNotEqual(u, v2)
        self.assertTrue(u > v0)
        self.assertFalse(u > v2)
        self.assertTrue(u < v2)
        self.assertFalse(u < v0)
        self.assertTrue(v0 < u)
        self.assertFalse(v2 < u)
        self.assertTrue(v2 > u)
        self.assertFalse(v0 > u)
        self.assertTrue(u >= v1)
        self.assertFalse(u >= v2)
        self.assertTrue(v1 <= u)
        self.assertFalse(v2 <= u)

    def testCompareInt(self):
        self.check(self.nc, 65, 66, 67)

    def testCompareFloat(self):
        self.check(self.nc, 65.0, 66.0, 67.0)

    def testCompareJInt(self):
        self.check(self.nc, JInt(65), JInt(66), JInt(67))

    def testCompareJFloat(self):
        self.check(self.nc, JFloat(65.0), JFloat(66.0), JFloat(67.0))


class JCharBoxedNullTestCase(common.JPypeTestCase):
    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.nc = jpype.JObject(None, _Character())

    def testStr(self):
        self.assertEqual(type(str(self.nc)), str)
        self.assertEqual(str(self.nc), 'None')

    def testRepr(self):
        self.assertEqual(type(repr(self.nc)), str)
        self.assertEqual(repr(self.nc), 'None')

    def testInt(self):
        with self.assertRaises(TypeError):
            int(self.nc)

    def testFloat(self):
        with self.assertRaises(TypeError):
            float(self.nc)

    def testLen(self):
        with self.assertRaises(TypeError):
            len(self.nc)

    def testHash(self):
        self.assertEqual(hash(self.nc), hash(None))

    def testAdd(self):
        with self.assertRaises(TypeError):
            self.nc + 1
        with self.assertRaises(TypeError):
            1 + self.nc

    def testSub(self):
        with self.assertRaises(TypeError):
            self.nc - 1
        with self.assertRaises(TypeError):
            1 - self.nc

    def testMult(self):
        with self.assertRaises(TypeError):
            self.nc * 1
        with self.assertRaises(TypeError):
            1 * self.nc

    def testRshift(self):
        with self.assertRaises(TypeError):
            self.nc >> 1
        with self.assertRaises(TypeError):
            1 >> self.nc

    def testLshift(self):
        with self.assertRaises(TypeError):
            self.nc << 1
        with self.assertRaises(TypeError):
            1 << self.nc

    def testAnd(self):
        with self.assertRaises(TypeError):
            self.nc & 1
        with self.assertRaises(TypeError):
            1 & self.nc

    def testOr(self):
        with self.assertRaises(TypeError):
            self.nc | 1
        with self.assertRaises(TypeError):
            1 | self.nc

    def testXor(self):
        with self.assertRaises(TypeError):
            self.nc ^ 1
        with self.assertRaises(TypeError):
            1 ^ self.nc

    def testFloorDiv(self):
        with self.assertRaises(TypeError):
            self.nc // 1
        with self.assertRaises(TypeError):
            1 // self.nc

    def testDivMod(self):
        with self.assertRaises(TypeError):
            divmod(self.nc, 1)
        with self.assertRaises(TypeError):
            divmod(1, self.nc)

    def testTrueDiv(self):
        with self.assertRaises(TypeError):
            self.nc / 1
        with self.assertRaises(TypeError):
            1 / self.nc

    def testMod(self):
        with self.assertRaises(TypeError):
            self.nc % 1
        with self.assertRaises(TypeError):
            1 % self.nc
        self.assertEqual("%s" % self.nc, "None")

    def testInv(self):
        with self.assertRaises(TypeError):
            ~self.nc

    def testPos(self):
        with self.assertRaises(TypeError):
            +self.nc

    def testNeg(self):
        with self.assertRaises(TypeError):
            -self.nc

    def testBool(self):
        self.assertFalse(bool(self.nc))

    def testEq(self):
        self.assertTrue(self.nc == self.nc)
        self.assertFalse(self.nc != self.nc)

    def testPass(self):
        fixture = jpype.JClass('jpype.common.Fixture')()
        self.assertEqual(fixture.callObject(self.nc), None)


class JCharTestCase_2(common.JPypeTestCase):

    def testOps(self):
        self.assertEqual(JChar("x") + "test", "xtest")
        self.assertEqual("test" + JChar("x"), "testx")
        self.assertEqual(JChar("x") + 1, 121)
        self.assertEqual(1 + JChar("x"), 121)
        self.assertEqual(JChar(1) + JChar("x"), 121)
        self.assertEqual(JChar("x") - 1, 119)
        self.assertEqual(1 - JChar("x"), -119)
        self.assertEqual(JChar("x") - JChar(1), 119)
        self.assertEqual(JChar("x") * 1, 120)
        self.assertEqual(1 * JChar("x"), 120)
        self.assertEqual(JChar("x") & 1, 0)
        self.assertEqual(1 & JChar("x"), 0)
        self.assertEqual(JChar("x") | 1, 121)
        self.assertEqual(1 | JChar("x"), 121)

    def testArithmeticWithNonCharJavaOperand(self):
        Integer = jpype.JClass("java.lang.Integer")
        # The other operand must not be read as a char just because it is a
        # Java value.
        c = JChar('a')
        self.assertEqual(c + Integer(7), 104)
        self.assertEqual(Integer(7) + c, 104)
        self.assertEqual(c * JDouble(2.0), 194.0)
        self.assertEqual(c - JInt(7), 90)
        self.assertEqual(c & JInt(0x0f), 1)
        for op in (lambda a, b: a + b, lambda a, b: b + a,
                   lambda a, b: a - b, lambda a, b: a * b):
            with self.assertRaises(TypeError):
                op(c, JString('xyz'))
        self.assertEqual(c + JChar('b'), 97 + 98)

    def testReflectedArithmeticWithNonCharJavaOperand(self):
        # A non-char Java value on the left takes apply()'s reflected branch.
        Integer = jpype.JClass("java.lang.Integer")
        c = JChar('a')
        self.assertEqual(JInt(100) - c, 3)
        self.assertEqual(JDouble(2.0) * c, 194.0)
        self.assertEqual(Integer(7) & c, 1)
        self.assertEqual(Integer(7) | c, 103)

    def testBoxedCharWithNonCharJavaOperand(self):
        Character = jpype.JClass("java.lang.Character")
        Integer = jpype.JClass("java.lang.Integer")
        bc = Character('a')
        self.assertEqual(bc + Integer(7), 104)
        self.assertEqual(Integer(7) + bc, 104)
        self.assertEqual(bc - JInt(7), 90)
        self.assertEqual(JInt(100) - bc, 3)

    def testNullNonCharJavaOperand(self):
        # A null Java number must raise, not be treated as 0.
        c = JChar('a')
        nulls = [jpype.JObject(None, jpype.JClass(name)) for name in (
            "java.lang.Integer", "java.lang.Long", "java.lang.Double",
            "java.lang.Boolean")]
        ops = (lambda a, b: a + b, lambda a, b: a - b, lambda a, b: a * b,
               lambda a, b: a // b, lambda a, b: a / b, divmod, lambda a, b: a % b,
               lambda a, b: a & b,
               lambda a, b: a | b, lambda a, b: a ^ b,
               lambda a, b: a << b, lambda a, b: a >> b)
        for null in nulls:
            for op in ops:
                # No subTest: it is not safe when the test body runs in
                # several threads on one TestCase (pytest-run-parallel).
                msg = "null=%s op=%r" % (type(null).__name__, op)
                with self.assertRaises(TypeError, msg=msg):
                    op(c, null)
                with self.assertRaises(TypeError, msg=msg):
                    op(null, c)

    def testBytesAreNotSignExtended(self):
        a = JArray(JChar)(2)
        a[0] = b'\xe9'
        a[1:2] = [b'\xe9']
        self.assertEqual(ord(str(a[0])), 0xe9)
        self.assertEqual(ord(str(a[1])), 0xe9)
        self.assertEqual(ord(str(JChar(b'\xe9'))), 0xe9)
        fixture = JClass("jpype.common.Fixture")()
        fixture.char_field = b'\xe9'
        self.assertEqual(ord(str(fixture.char_field)), 0xe9)

    def testBytesToCharArrayParameterAreUTF8(self):
        # bytes passed where Java expects a char[] are decoded as UTF-8.
        # The conversion is deprecated, so each call warns.
        String = JClass("java.lang.String")
        with self.assertWarns(jpype.JPypeDeprecationWarning):
            self.assertEqual(str(String.copyValueOf(b'abc')), 'abc')
        with self.assertWarns(jpype.JPypeDeprecationWarning):
            self.assertEqual(str(String.copyValueOf(b'\xc3\xa9')), '\xe9')
        with self.assertWarns(jpype.JPypeDeprecationWarning):
            self.assertEqual(str(String.copyValueOf('\U0001F600'.encode())),
                             '\U0001F600')
        # Invalid UTF-8 raises rather than being silently cut short.
        with self.assertWarns(jpype.JPypeDeprecationWarning):
            with self.assertRaises(UnicodeDecodeError):
                String.copyValueOf(b'a\xe9b')

    def testCharBufferIsNotSignExtended(self):
        # A 'c' buffer item is a single byte, read as 0..255.
        buf = memoryview(b'\xe9').cast('c')
        self.assertEqual(ord(str(JArray.of(buf, JChar)[0])), 0xe9)
        self.assertEqual(list(JArray(JShort)(buf)), [0xe9])
        self.assertEqual(ord(str(JArray(JChar)(buf)[0])), 0xe9)

    def testEmptyStrRejected(self):
        a = JArray(JChar)(1)
        with self.assertRaisesRegex(ValueError, "length 1"):
            a[0:1] = [b'']
        # An empty str keeps the IndexError it has always raised.
        with self.assertRaisesRegex(IndexError, "length 1"):
            a[0:1] = ['']

    def testNonBmpRejected(self):
        emoji = chr(0x1F600)
        with self.assertRaises(ValueError):
            JChar(emoji)
        # The boxed type keeps the OverflowError it has always raised.
        with self.assertRaises(OverflowError):
            JClass("java.lang.Character")(emoji)
        a = JArray(JChar)(1)
        with self.assertRaises(ValueError):
            a[0] = emoji
        with self.assertRaises(ValueError):
            a[0:1] = [emoji]

    def testIntIsACast(self):
        # Like JByte(300), JChar of an int truncates rather than raising.
        self.assertEqual(ord(str(JChar(0x1F600))), 0xF600)
        self.assertEqual(ord(str(JChar(-1))), 0xFFFF)
        # Beyond a C long, keep the low 16 bits like JByte does.
        self.assertEqual(str(JChar(2**64 + 65)), 'A')
        self.assertEqual(str(JChar(-2**64 + 65)), 'A')

    def testNullCharacterRejected(self):
        null = jpype.JObject(None, JClass("java.lang.Character"))
        with self.assertRaisesRegex(TypeError, "null"):
            JChar(null)
        with self.assertRaisesRegex(TypeError, "null"):
            JClass("java.lang.Character")(null)

    def testBytearrayLengthChecked(self):
        self.assertEqual(ord(str(JChar(bytearray(b'a')))), 97)
        for bad in (bytearray(b'abc'), bytearray()):
            with self.assertRaises(TypeError):
                JChar(bad)
