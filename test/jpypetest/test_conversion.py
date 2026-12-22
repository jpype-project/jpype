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
import warnings

import common
import jpype
import _jpype
from jpype.types import *


class ConversionTestCase(common.JPypeTestCase):

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.jc1 = jpype.JClass("java.lang.String")
        self.jc2 = jpype.JClass("java.lang.Integer")

    def testList(self):
        cls = JClass('jpype.collection.CollectionTest')
        self.assertIsInstance(cls.testList(
            [1, 2, 3]), JClass('java.util.List'))

    def testMap(self):
        cls = JClass('jpype.collection.CollectionTest')
        self.assertIsInstance(cls.testMap(
            {'a': 1, 'b': 2}), JClass('java.util.Map'))

    def testCanConvertExact(self):
        self.assertEqual(self.jc1._canConvertToJava("a"), "exact")

    def testCanConvertNone(self):
        self.assertEqual(self.jc1._canConvertToJava(1), "none")

    def testCanConvertExplicit(self):
        # Issue #1098: Python int now implicitly converts to Integer (via _derived level)
        self.assertEqual(
            self.jc2._canConvertToJava(1), "implicit")

    def testCanConvertImplicit(self):
        self.assertEqual(
            self.jc1._canConvertToJava(None), "implicit")

    def testConvertExact(self):
        self.assertIsInstance(
            self.jc1._convertToJava("a"), self.jc1)

    def testConvertImplicit(self):
        self.assertIsInstance(
            self.jc1._convertToJava(None), self.jc1)

    def testConvertExplicit(self):
        self.assertIsInstance(
            self.jc2._convertToJava(1), self.jc2)

    def testConvertNone(self):
        with self.assertRaises(TypeError):
            self.jc1._convertToJava(1)

    def testUnbox(self):
        jf = JClass('jpype.common.Fixture')
        java = jpype.java
        with common.staticFixtureLock:
            jf.static_bool_field = java.lang.Boolean(True)
            self.assertEqual(jf.static_bool_field, True)
            jf.static_char_field = java.lang.Character("a")
            self.assertEqual(jf.static_char_field, "a")
            jf.static_byte_field = java.lang.Byte(123)
            self.assertEqual(jf.static_byte_field, 123)
            jf.static_short_field = java.lang.Short(123)
            self.assertEqual(jf.static_short_field, 123)
            jf.static_int_field = java.lang.Integer(123)
            self.assertEqual(jf.static_int_field, 123)
            jf.static_long_field = java.lang.Long(123)
            self.assertEqual(jf.static_long_field, 123)
            jf.static_float_field = java.lang.Float(123)
            self.assertEqual(jf.static_float_field, 123)
            jf.static_double_field = java.lang.Double(123)
            self.assertEqual(jf.static_double_field, 123)

    def testUnboxFail(self):
        java = jpype.java
        with self.assertRaises(TypeError):
            JBoolean._convertToJava(java.lang.Double(1))
        with self.assertRaises(TypeError):
            JChar._convertToJava(java.lang.Double(1))
        with self.assertRaises(TypeError):
            JByte._convertToJava(java.lang.Boolean(1))
        with self.assertRaises(TypeError):
            JShort._convertToJava(java.lang.Boolean(1))
        with self.assertRaises(TypeError):
            JInt._convertToJava(java.lang.Boolean(1))
        with self.assertRaises(TypeError):
            JLong._convertToJava(java.lang.Boolean(1))
        with self.assertRaises(TypeError):
            JFloat._convertToJava(java.lang.Boolean(1))
        with self.assertRaises(TypeError):
            JDouble._convertToJava(java.lang.Boolean(1))

    def testBox(self):
        java = jpype.java
        self.assertEqual(java.lang.Boolean(JBoolean(True)), True)
        # FIXME this one fails
        #self.assertEqual(java.lang.Character(JChar("A")), "A")
        self.assertEqual(java.lang.Byte(JByte(123)), 123)
        self.assertEqual(java.lang.Short(JShort(123)), 123)
        self.assertEqual(java.lang.Integer(JInt(123)), 123)
        self.assertEqual(java.lang.Long(JLong(123)), 123)
        self.assertEqual(java.lang.Float(JFloat(123)), 123)
        self.assertEqual(java.lang.Double(JDouble(123)), 123)

    def testCharConversion(self):
        self.assertEqual(JChar._canConvertToJava("a"), "implicit")
        self.assertEqual(JChar._canConvertToJava(bytes([1])), "implicit")
        self.assertEqual(JChar._canConvertToJava(bytes([1, 1])), "none")

     # This test is wrong 'char q = (char) 1000000;' works in Java
#    def testCharOverflow(self):
#        with self.assertRaises(OverflowError):
#            JChar(1000000)

    def testCharBytes(self):
        # setArrayRange directly calls Char conversion so it is a good way
        # to test without checking if conversion is possible first
        ja = JArray(JChar)(2)
        with self.assertRaises(ValueError):
            ja[0:1] = [bytes([1, 1, 1])]
        with self.assertRaises(OverflowError):
            ja[0:1] = [1000000]
        with self.assertRaises(ValueError):
            ja[0:1] = ["AAA"]
        with self.assertRaises(ValueError):
            ja[0:1] = ["\U0001F600"]
        with self.assertRaises(TypeError):
            ja[0:1] = [object()]
        ja[0:1] = ["\u265E"]

    def testDerived(self):
        # Test Java Object any conversion
        self.assertEqual(jpype.JClass("java.lang.Object")._canConvertToJava(jpype.JClass("java.lang.String")("a")), "derived")
        # Test Java Object specific conversion
        self.assertEqual(jpype.JClass("java.util.List")._canConvertToJava(jpype.JClass("java.util.ArrayList")()), "derived")

    def testBytearrayToByteArray(self):
        """Test issue #598: bytearray should prefer byte[] over char[]"""
        # Test that bytearray converts to byte[] with derived match
        byte_array_class = JArray(JByte)
        self.assertEqual(byte_array_class._canConvertToJava(bytearray([1, 2, 3])), "derived")

        # Test actual conversion works
        ba = bytearray([1, 2, 3, 4, 5])
        ja = byte_array_class(ba)
        self.assertEqual(len(ja), 5)
        self.assertEqual(ja[0], 1)
        self.assertEqual(ja[4], 5)

    def testBytesToByteArray(self):
        """Test that bytes still work for byte[] conversion"""
        byte_array_class = JArray(JByte)
        self.assertEqual(byte_array_class._canConvertToJava(bytes([1, 2, 3])), "implicit")

        # Test actual conversion
        b = bytes([1, 2, 3, 4, 5])
        ja = byte_array_class(b)
        self.assertEqual(len(ja), 5)
        self.assertEqual(ja[0], 1)

    @common.threadUnsafeWarnings
    def testBytesToCharArrayDeprecated(self):
        """Implicit bytes -> char[] warns; str and explicit decode do not"""
        String = jpype.JClass("java.lang.String")
        with self.assertWarnsRegex(jpype.JPypeDeprecationWarning, "char\\[\\]"):
            self.assertEqual(str(String.copyValueOf("é".encode())), "é")
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            self.assertEqual(str(String.copyValueOf("é")), "é")
            self.assertEqual(str(String.copyValueOf("é".encode().decode())), "é")

    @common.threadUnsafe  # changes the process-wide warning filters
    def testBytesToCharArrayWarningAsError(self):
        String = jpype.JClass("java.lang.String")
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with self.assertRaises(jpype.JPypeDeprecationWarning):
                String.copyValueOf(b"abc")

    @common.threadUnsafe  # changes the process-wide warning filters
    def testBytesToCharArrayWarningShownByDefault(self):
        """The warning survives Python's default ignore::DeprecationWarning"""
        String = jpype.JClass("java.lang.String")
        self.assertFalse(issubclass(jpype.JPypeDeprecationWarning, DeprecationWarning))
        with warnings.catch_warnings(record=True) as caught:
            warnings.resetwarnings()
            warnings.filterwarnings("ignore", category=DeprecationWarning)
            String.copyValueOf(b"abc")
        self.assertEqual([w.category for w in caught], [jpype.JPypeDeprecationWarning])


class BufferElementTestCase(common.JPypeTestCase):
    """ A buffer whose items are stored like the Java element type picks that
    primitive array over the others (#1645). """

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.take = JClass("jpype.array.BufferOverloads").take

    def testBytesLike(self):
        import array
        for value in (memoryview(b"AB"), memoryview(bytearray(b"AB")),
                      bytearray(b"AB"), array.array("b", b"AB"),
                      array.array("B", b"AB")):
            self.assertEqual(self.take(value), "byte[65, 66]", value)
            self.assertEqual(str(JString(value)), "AB", value)

    def testArrayModule(self):
        import array
        self.assertEqual(self.take(array.array("h", [1, -2])), "short[1, -2]")
        self.assertEqual(self.take(array.array("H", [1, 65535])), "char[1, 65535]")
        self.assertEqual(self.take(array.array("i", [1, -2])), "int[1, -2]")
        self.assertEqual(self.take(array.array("q", [1, -2])), "long[1, -2]")
        self.assertEqual(self.take(array.array("f", [1.5])), "float[1.5]")
        self.assertEqual(self.take(array.array("d", [1.5])), "double[1.5]")

    def testBytearraySubclass(self):
        # A subclass can change its items, so the overload chosen for one
        # call is not reused for the next.
        class Items(bytearray):
            def __getitem__(self, index):
                return 1.5 if bytearray.__getitem__(self, index) == 0 else 7
        pair = JClass("jpype.array.BufferOverloads").pair
        self.assertEqual(pair(Items(b"\x00")), "double")
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            pair(Items(b"\x01"))
        self.assertEqual(self.take(Items(b"AB")), "byte[65, 66]")

    def testBytearrayRatingIgnoresLength(self):
        # An exact bytearray rates the same against a primitive array type
        # whether or not it is empty, which is why one cached choice serves
        # every exact bytearray.  byte[] takes it as stored; the others
        # convert its int items.
        for jtype, rating in ((JByte, "derived"), (JChar, "implicit"),
                              (JShort, "implicit"), (JInt, "implicit"),
                              (JLong, "implicit"), (JFloat, "implicit"),
                              (JDouble, "implicit"), (JBoolean, "implicit")):
            for data in (bytearray(), bytearray(b"AB"), bytearray(b"\x00")):
                with self.subTest(jtype=jtype.__name__, size=len(data)):
                    self.assertEqual(JArray(jtype)._canConvertToJava(data), rating)

    @common.requireInstrumentation
    def testBytearrayOverloadCached(self):
        # An exact bytearray always has format "B", so its overload is
        # chosen by type and reused.  The fault fires if the call resolves
        # its overload again instead of using the cache.
        valueOf = JClass("java.lang.String").valueOf
        self.assertEqual(str(valueOf(bytearray(b"AB"))), "AB")
        _jpype.fault("JPMethodDispatch::findOverload::resolve")
        try:
            self.assertEqual(str(valueOf(bytearray())), "")
            self.assertEqual(str(valueOf(bytearray(b"C"))), "C")
        finally:
            _jpype.fault(None)

    @common.requireInstrumentation
    def testBytearraySubclassNotCached(self):
        # A subclass can change its items, so an overload chosen for one
        # call is resolved again from the next call's contents.
        class Items(bytearray):
            def __getitem__(self, index):
                return 1.5 if bytearray.__getitem__(self, index) == 0 else 7
        valueOf = JClass("java.lang.String").valueOf
        # The exact bytearray fills the cache with the char[] overload.
        self.assertEqual(str(valueOf(bytearray(b"AB"))), "AB")
        # The subclass reads its items as 7, which char[] accepts.
        self.assertEqual(str(valueOf(Items(b"AB"))), "\x07\x07")
        # Item 0 reads as 1.5, which no overload accepts.
        with self.assertRaises(TypeError):
            valueOf(Items(b"\x00"))
        valueOf(Items(b"AB"))
        _jpype.fault("JPMethodDispatch::findOverload::resolve")
        try:
            with self.assertRaises(SystemError):
                valueOf(Items(b"AB"))
        finally:
            _jpype.fault(None)

    def testStridedView(self):
        # A view that skips items is not read as a buffer of bytes, so its
        # items are converted one by one and no overload takes it as stored.
        import array
        view = memoryview(array.array("B", range(6)))[::2]
        self.assertEqual(JArray(JByte)._canConvertToJava(view), "implicit")
        self.assertEqual(list(JArray(JByte)(view)), [0, 2, 4])
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            self.take(view)

    def exporter(self, fmt, values):
        # A buffer of one format, which array and numpy only export with
        # their own spelling of it.
        try:
            from _testbuffer import ndarray  # type: ignore[import-not-found]
        except ImportError:
            raise common.unittest.SkipTest("_testbuffer not available")
        return memoryview(ndarray(values, shape=[2], format=fmt))

    def testFormatPrefixes(self):
        # A byte order or alignment prefix does not change what an item is.
        for prefix in ("", "@", "=", "<", ">", "!"):
            with self.subTest(prefix=prefix):
                view = self.exporter(prefix + "i", [1, -2])
                self.assertEqual(JArray(JInt)._canConvertToJava(view), "derived")
                self.assertEqual(list(JArray(JInt)(view)), [1, -2])

    def testNativeLong(self):
        # A native "l" is as wide as the platform's C long (8 bytes on
        # Linux and macOS, 4 on Windows), so it is a Java long or int to
        # match; a standard "=l" is always 4 bytes.
        import array
        import struct
        nativeLong = struct.calcsize("@l")
        same, other = (JLong, JInt) if nativeLong == 8 else (JInt, JLong)
        native = array.array("l", [1, -2])
        self.assertEqual(native.itemsize, nativeLong)
        self.assertEqual(JArray(same)._canConvertToJava(native), "derived")
        self.assertEqual(JArray(other)._canConvertToJava(native), "implicit")
        self.assertEqual(self.take(native), "long[1, -2]" if nativeLong == 8 else "int[1, -2]")
        standard = self.exporter("=l", [1, -2])
        self.assertEqual(standard.itemsize, 4)
        self.assertEqual(JArray(JInt)._canConvertToJava(standard), "derived")

    @common.requireNumpy
    def testNumpy(self):
        import numpy as np
        cases = [
            (np.bool_, [True, False], "boolean[true, false]"),
            (np.int8, [1, -2], "byte[1, -2]"),
            (np.uint8, [1, 255], "byte[1, -1]"),
            (np.uint16, [1, 65535], "char[1, 65535]"),
            (np.int16, [1, -2], "short[1, -2]"),
            (np.int32, [1, -2], "int[1, -2]"),
            (np.int64, [1, -2], "long[1, -2]"),
            (np.float32, [1.5], "float[1.5]"),
            (np.float64, [1.5], "double[1.5]"),
            (">i2", [1, -2], "short[1, -2]"),
            ("<i4", [1, -2], "int[1, -2]"),
            (">f8", [1.5], "double[1.5]"),
        ]
        # Alternating element types through the same method also checks
        # that the choice is not reused from an earlier call.
        for _ in range(2):
            for dtype, values, expected in cases:
                self.assertEqual(self.take(np.array(values, dtype=dtype)), expected, dtype)
        self.assertEqual(str(JString(np.array([65, 66], dtype=np.uint8))), "AB")
        self.assertEqual(str(JString(np.array([65, 66], dtype=np.int8))), "AB")

    @common.requireNumpy
    def testNoExactElement(self):
        import numpy as np
        # Java has no unsigned 32 or 64 bit type, so these stay ambiguous.
        for dtype in (np.uint32, np.uint64):
            with self.assertRaisesRegex(TypeError, "Ambiguous"):
                self.take(np.array([1, 2], dtype=dtype))
        # A two dimensional buffer is not a buffer of bytes.
        # Its items are only convertible, so no overload takes it as stored.
        byte = JArray(JByte)
        self.assertEqual(byte._canConvertToJava(np.zeros((2, 2), dtype=np.uint8)), "implicit")
        self.assertEqual(byte._canConvertToJava(np.zeros(2, dtype=np.uint8)), "derived")
        self.assertEqual(byte._canConvertToJava(np.zeros(0, dtype=np.uint8)), "derived")
        self.assertEqual(JArray(JChar)._canConvertToJava(np.zeros(2, dtype=np.uint8)), "implicit")
