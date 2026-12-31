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

    def _bytesToString(self, data):
        """The Java string made from data by each way of handing it over."""
        String = JClass("java.lang.String")
        ArrayList = JClass("java.util.ArrayList")

        def add():
            items = ArrayList()
            items.add(data)
            return items.get(0)

        source = jpype.JProxy("java.util.function.Supplier", dict={"get": lambda: data})
        return {
            "JString()": lambda: JString(data),
            "JString@": lambda: JString @ data,
            "JObject()": lambda: JObject(data, JString),
            "String parameter": lambda: JClass("java.lang.Exception")(data).getMessage(),
            "Object parameter": add,
            "String[] element": lambda: JArray(JString)([data])[0],
            "proxy return": lambda: JObject(source).get(),
        }

    def testBytesDecodedAsUTF8(self):
        texts = ["", "abc", "h\xe9\u20ac", "\U0001f600"]
        if not common.isAndroid():  # NewStringUTF ends there at the NUL
            texts.append("a\0b")
        for text in texts:
            for way, convert in self._bytesToString(text.encode()).items():
                self.assertEqual(str(convert()), text, (way, text))

    def testBytesNotUTF8Raise(self):
        # Invalid, truncated, surrogate and overlong sequences
        for data in (b"a\xffbc", b"\xffabc", b"ab\x80cd", b"abc\xc3",
                     b"\xed\xa0\x80", b"\xc0\xaf"):
            for way, convert in self._bytesToString(data).items():
                with self.assertRaises(UnicodeDecodeError, msg=(way, data)):
                    convert()

    def testBytesNotUTF8CompareUnequal(self):
        for name in ("String", "Object", "CharSequence", "Comparable"):
            s = JObject(JString("z"), JClass("java.lang." + name))
            for data in (b"a\xff", b"\xed\xa0\x80", b"\xc0\xaf"):
                msg = (name, data)
                self.assertFalse(s == data, msg)
                self.assertFalse(data == s, msg)
                self.assertTrue(s != data, msg)
                self.assertTrue(data != s, msg)
                self.assertNotIn(data, [s], msg)
                self.assertNotIn(s, [data], msg)
                self.assertIsNone({s: 1}.get(data), msg)
            if name != "Comparable":  # takes no bytes
                self.assertTrue(s == b"z", name)
                self.assertFalse(s != b"z", name)

    def testBytesNotUTF8NotEqualToPrefix(self):
        # Cut short at the bad byte these would be equal
        for text, data in (("a", b"a\xff"), ("/", b"\xc0\xaf")):
            s = JString(text)
            self.assertFalse(s == data, data)
            self.assertTrue(s != data, data)
            self.assertNotIn(data, [s])

    def testBytesNotUTF8InComparedListRaises(self):
        # As for other values in a list which do not convert
        array = JArray(JString)(["a"])
        items = JObject(JClass("java.util.ArrayList")([JString("a")]),
                        JClass("java.util.Collection"))
        for obj in (array, items):
            with self.assertRaises(UnicodeDecodeError):
                obj == [b"a\xff"]
        with self.assertRaises(OverflowError):
            JArray(JInt)([1]) == [2**80]

    def testBytesNotUTF8OrderingRaises(self):
        with self.assertRaises(UnicodeDecodeError):
            JString("a") < b"a\xff"

    def testBytesNotUTF8AsArgumentToQueryRaises(self):
        items = JClass("java.util.ArrayList")([JString("a")])
        for query in (items.contains, items.__contains__, JString("a").__contains__):
            with self.assertRaises(UnicodeDecodeError):
                query(b"a\xff")

    def testComparisonKeepsConversionError(self):
        class Source(bytes):
            pass

        def fail(cls, obj):
            raise UnicodeDecodeError("utf-8", bytes(obj), 0, 1, "from the conversion")

        UUID = JClass("java.util.UUID")
        jpype.JConversion("java.util.UUID", exact=Source)(fail)
        with self.assertRaisesRegex(UnicodeDecodeError, "from the conversion"):
            UUID(1, 2) == Source(b"\xff")

    def testBytesClassNameNotUTF8Raise(self):
        with self.assertRaises(UnicodeDecodeError):
            JClass(b"java.lang.String\xff")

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

    @common.skipOnAndroid("toStringUTF8 bypasses the transcoder on Android")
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

    @common.skipOnAndroid("toStringUTF8 bypasses the transcoder on Android")
    def testValidSurrogatePairStillDecodes(self):
        String = JClass("java.lang.String")
        s = String(JArray(JChar)(['A', chr(0xd83d), chr(0xde00), chr(0x20ac)]))
        self.assertEqual(str(s), 'A\U0001f600' + chr(0x20ac))
