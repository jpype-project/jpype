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
from jpype.types import *
import common


class JStringTestCase(common.JPypeTestCase):

    def testAddself(self):
        a = jpype.JString("abc")
        a = a + "def"
        self.assertEqual(a, "abcdef")

    def testEq(self):
        a = jpype.JString("abc")
        b = jpype.JClass("java.lang.String")("abc")
        self.assertEqual(a, b)

    def testEqPy(self):
        a = jpype.JString("abc")
        self.assertEqual(a, "abc")

    def testNotEq(self):
        a = jpype.JString("abc")
        b = jpype.JClass("java.lang.String")("def")
        self.assertNotEqual(a, b)

    def testNotEqPy(self):
        a = jpype.JString("abc")
        self.assertNotEqual(a, "def")

    def testLen(self):
        a = jpype.JString("abc")
        self.assertEqual(len(a), 3)

    def testGetItem(self):
        a = jpype.JString("abc")
        self.assertEqual(a[0], 'a')
        self.assertEqual(a[1], 'b')
        self.assertEqual(a[2], 'c')
        self.assertEqual(a[-1], 'c')
        self.assertEqual(a[-2], 'b')
        self.assertEqual(a[-3], 'a')
        with self.assertRaises(IndexError):
            x = a[3]
        with self.assertRaises(IndexError):
            x = a[-4]

    def testLt(self):
        a = jpype.JString("abc")
        b = jpype.JString("def")
        self.assertTrue(a < b)
        self.assertFalse(b < a)
        self.assertFalse(b < "def")
        self.assertTrue(a < "def")

    def testLe(self):
        a = jpype.JString("abc")
        b = jpype.JString("def")
        self.assertTrue(a <= a)
        self.assertTrue(a <= b)
        self.assertFalse(b <= a)
        self.assertTrue(b <= "def")
        self.assertTrue(a <= "def")

    def testGt(self):
        a = jpype.JString("abc")
        b = jpype.JString("def")
        self.assertFalse(a < a)
        self.assertTrue(a < b)
        self.assertFalse(b < a)
        self.assertFalse(b < "def")
        self.assertTrue(a < "def")

    def testGe(self):
        a = jpype.JString("abc")
        b = jpype.JString("def")
        self.assertTrue(a >= a)
        self.assertFalse(a >= b)
        self.assertTrue(b >= a)
        self.assertTrue(b >= "def")
        self.assertFalse(a >= "def")

    def testContains(self):
        a = jpype.JString("abc")
        self.assertTrue("ab" in a)
        self.assertFalse("cd" in a)

    def testHash(self):
        a = jpype.JString("abc")
        self.assertEqual(hash(a), hash("abc"))

    def testRepr(self):
        a = jpype.JString("abc")
        self.assertEqual(repr(a), "'abc'")

    def testConversion(self):
        self.assertEqual(jpype.JString("AAAA"), "AAAA")
        self.assertEqual(jpype.JString(bytes([65, 65, 65, 65])), "AAAA")

    def testStringDictKey1(self):
        d = dict()
        d['foo'] = 'a'
        self.assertEqual(d[JString('foo')], 'a')

    def testStringDictKey2(self):
        d = dict()
        d[JString('foo')] = 'a'
        self.assertEqual(d['foo'], 'a')

    def testStringDictKey3(self):
        d = dict()
        d[JString('foo')] = 'a'
        self.assertEqual(d[JString('foo')], 'a')

    def testNullString(self):
        self.assertEqual(str(JObject(None, JString)), "null")

    def testNullCompare(self):
        jsn = JObject(None, JString)
        self.assertFalse("a" == jsn)
        self.assertTrue("a" != jsn)
        self.assertFalse(jsn == "a")
        self.assertTrue(jsn != "a")
        self.assertTrue(jsn == jsn)
        self.assertFalse(jsn != jsn)
        with self.assertRaises(ValueError):
            jsn < "a"
        with self.assertRaises(ValueError):
            jsn <= "a"
        with self.assertRaises(ValueError):
            jsn > "a"
        with self.assertRaises(ValueError):
            jsn >= "a"
        with self.assertRaises(ValueError):
            "a" < jsn
        with self.assertRaises(ValueError):
            "a" <= jsn
        with self.assertRaises(ValueError):
            "a" > jsn
        with self.assertRaises(ValueError):
            "a" >= jsn

    def testNullAdd(self):
        jsn = JObject(None, JString)
        with self.assertRaises(ValueError):
            jsn + "a"

    def testNullHash(self):
        jsn = JObject(None, JString)
        self.assertEqual(hash(jsn), hash(None))

    def testEmptyHash(self):
        jsn = JObject('', JString)
        self.assertEqual(hash(jsn), hash(''))

    def testSlice(self):
        s = 'abcdefghijklmnop'
        s2 = JString(s)
        self.assertEqual(s[:], s2[:])
        self.assertEqual(s[1:5], s2[1:5])
        self.assertEqual(s[:5], s2[:5])
        self.assertEqual(s[3:], s2[3:])
        self.assertEqual(s[::-1], s2[::-1])

    def testBad(self):
        bad = jpype.JClass("jpype.str.Bad")()
        self.assertEqual(str(bad), "null")

    def testBytearrayConstructor(self):
        """Test issue #598: bytearray should map to byte[] not char[]"""
        # Single byte bytearray - should not raise ambiguity error
        s1 = JString(bytearray([1]))
        self.assertIsNotNone(s1)

        # ASCII bytes
        s2 = JString(bytearray([72, 101, 108, 108, 111]))
        self.assertEqual(s2, "Hello")

        # Verify it uses byte[] constructor (UTF-8 encoding)
        s3 = JString(bytearray([65, 66, 67]))
        self.assertEqual(s3, "ABC")

    def testBytesConstructor(self):
        """Test that bytes still work (for comparison with bytearray)"""
        s1 = JString(bytes([72, 101, 108, 108, 111]))
        self.assertEqual(s1, "Hello")

        s2 = JString(bytes([65, 66, 67]))
        self.assertEqual(s2, "ABC")

    def testLoneSurrogateDoesNotSwallowNextChar(self):
        # A lone high surrogate used to merge with whatever 3-byte character
        # followed it, silently dropping that character.  Every unpaired
        # surrogate must now fail the same way, whatever follows it, and
        # the transcoded bytes must still hold every original character.
        String = JClass("java.lang.String")
        hi, hi2, lo = chr(0xd800), chr(0xd83d), chr(0xdc00)
        euro = chr(0x20ac)
        for chars in [[lo, euro, 'X'], [hi, euro, 'X'], ['A', hi, 'B'],
                      [hi2, hi2, chr(0xde00)], [hi], ['X', lo], [hi, euro]]:
            s = String(JArray(JChar)(chars))
            with self.assertRaises(UnicodeDecodeError, msg=ascii(chars)) as cm:
                str(s)
            # Round trip through UTF-16 to combine any valid pair in chars
            # the way the transcoder does, keeping the lone surrogates.
            expected = ''.join(chars).encode('utf-16-le', 'surrogatepass') \
                .decode('utf-16-le', 'surrogatepass')
            self.assertEqual(
                cm.exception.object.decode('utf-8', 'surrogatepass'),
                expected, msg=ascii(chars))

    def testValidSurrogatePairStillDecodes(self):
        String = JClass("java.lang.String")
        s = String(JArray(JChar)(['A', chr(0xd83d), chr(0xde00), chr(0x20ac)]))
        self.assertEqual(str(s), 'A\U0001f600' + chr(0x20ac))

    # Java's own UTF-8 writes a NUL as two bytes, and what is above the BMP as
    # two surrogates (Android as four bytes).
    MIXED_TEXTS = ["\0", "a\0b", "\0\0a\0", "\xe9\0\u20ac",
                   "\U0001f600", "a\U0001f600\0\U0010ffff\u20ac", "\U00010000\0"]

    def _chars(self, text):
        data = text.encode("utf-16-be")
        return [data[i] * 256 + data[i + 1] for i in range(0, len(data), 2)]

    def testNulAndSupplementaryToJava(self):
        String = JClass("java.lang.String")
        for text in self.MIXED_TEXTS:
            for value in (text, text.encode("utf-8")):
                for s in (JString(value), String.valueOf(JObject(value, String))):
                    self.assertEqual([ord(c) for c in s.toCharArray()],
                                     self._chars(text), ascii(value))

    def testNulAndSupplementaryFromJava(self):
        String = JClass("java.lang.String")
        for text in self.MIXED_TEXTS:
            s = String(JArray(JChar)([chr(c) for c in self._chars(text)]))
            self.assertEqual(str(s), text, ascii(text))
            self.assertEqual(len(str(s)), len(text), ascii(text))
            self.assertEqual(JString(text), s, ascii(text))

    def testNulInExceptionMessage(self):
        for text in self.MIXED_TEXTS:
            ex = JClass("java.lang.IllegalStateException")(text)
            self.assertEqual(str(ex.getMessage()), text, ascii(text))
            self.assertIn(text, str(ex), ascii(text))
