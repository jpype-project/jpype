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
import sys
import logging
import time
import common
from jpype.types import *


try:
    import numpy as np
    gotNP = True
except ImportError:
    gotNP = False


def haveNumpy():
    return gotNP


class BufferTestCase(common.JPypeTestCase):

    def testToMemoryview(self):
        data = [1, 2, 3, 4, 5]
        ja = JArray(JInt)(data)
        m1 = memoryview(ja)

    def testDoubleOpen(self):
        data = [1, 2, 3, 4, 5]
        ja = JArray(JInt)(data)
        m1 = memoryview(ja)
        m2 = memoryview(ja)
        del m1
        del m2

    def testBytesToBytes(self):
        data = [0, 1, 2, 3, 4, 5]
        ja = JArray(JByte)(data)
        self.assertEqual(len(bytes(ja)), 6)

    def testShortToBytes(self):
        data = [0, 1, 2, 3, 4, 5]
        ja = JArray(JShort)(data)
        self.assertEqual(len(bytes(ja)), 6 * 2)

    def testIntToBytes(self):
        data = [0, 1, 2, 3, 4, 5]
        ja = JArray(JInt)(data)
        self.assertEqual(len(bytes(ja)), 6 * 4)

    def testLongToBytes(self):
        data = [0, 1, 2, 3, 4, 5]
        ja = JArray(JLong)(data)
        self.assertEqual(len(bytes(ja)), 6 * 8)

    def testMemoryViewWriteShort(self):
        data = [1, 2, 3, 4, 5]
        ja = JArray(JShort)(data)
        b = memoryview(ja).cast("B")  # Create a view
        with self.assertRaises(TypeError):
            b[0] = 123  # Alter the memory using the view

    def testMemoryViewWriteInt(self):
        data = [1, 2, 3, 4, 5]
        ja = JArray(JInt)(data)
        b = memoryview(ja).cast("B")  # Create a view
        with self.assertRaises(TypeError):
            b[0] = 123  # Alter the memory using the view

    def testMemoryViewWriteLong(self):
        data = [1, 2, 3, 4, 5]
        ja = JArray(JLong)(data)
        b = memoryview(ja).cast("B")  # Create a view
        with self.assertRaises(TypeError):
            b[0] = 123  # Alter the memory using the view

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testSlice(self):
        data = [0, 1, 2, 3, 4, 5]
        ja = JArray(JInt)(data)
        self.assertTrue(bytes(ja[1:3]) == bytes(
            np.array(data[1:3], dtype=np.int32)))
        self.assertTrue(bytes(ja[1:]) == bytes(
            np.array(data[1:], dtype=np.int32)))
        self.assertTrue(bytes(ja[:-1]) ==
                        bytes(np.array(data[:-1], dtype=np.int32)))
        self.assertTrue(bytes(ja[::2]) == bytes(
            np.array(data[::2], dtype=np.int32)))
        self.assertTrue(bytes(ja[::-1]) ==
                        bytes(np.array(data[::-1], dtype=np.int32)))
        self.assertTrue(bytes(ja[::-2]) ==
                        bytes(np.array(data[::-2], dtype=np.int32)))

    def executeConvert(self, jtype, dtype):
        n = 100
        na = np.random.randint(0, 1, size=n).astype(np.bool_)
        self.assertTrue(np.all(np.array(jtype(na), dtype=dtype)
                               == np.array(na, dtype=dtype)))
        na = np.random.randint(-2**7, 2**7 - 1, size=n, dtype=np.int8)
        self.assertTrue(np.all(np.array(jtype(na), dtype=dtype)
                               == np.array(na, dtype=dtype)))
        na = np.random.randint(0, 2**8 - 1, size=n, dtype=np.uint8)
        self.assertTrue(np.all(np.array(jtype(na), dtype=dtype)
                               == np.array(na, dtype=dtype)))
        na = np.random.randint(-2**15, 2**15 - 1, size=n, dtype=np.int16)
        self.assertTrue(np.all(np.array(jtype(na), dtype=dtype)
                               == np.array(na, dtype=dtype)))
        na = np.random.randint(0, 2**16 - 1, size=n, dtype=np.uint16)
        self.assertTrue(np.all(np.array(jtype(na), dtype=dtype)
                               == np.array(na, dtype=dtype)))
        na = np.random.randint(-2**31, 2**31 - 1, size=n, dtype=np.int32)
        self.assertTrue(np.all(np.array(jtype(na), dtype=dtype)
                               == np.array(na, dtype=dtype)))
        na = np.random.randint(0, 2**32 - 1, size=n, dtype=np.uint32)
        self.assertTrue(np.all(np.array(jtype(na), dtype=dtype)
                               == np.array(na, dtype=dtype)))
        na = np.random.randint(-2**63, 2**63 - 1, size=n, dtype=np.int64)
        self.assertTrue(np.all(np.array(jtype(na), dtype=dtype)
                               == np.array(na, dtype=dtype)))
        na = np.random.randint(0, 2**64 - 1, size=n, dtype=np.uint64)
        self.assertTrue(np.allclose(np.array(jtype(na), dtype=dtype),
                               np.array(na, dtype=dtype), atol=1e-8))
        na = np.random.random(n).astype(np.float32)
        self.assertTrue(np.all(np.array(jtype(na), dtype=dtype)
                               == np.array(na, dtype=dtype)))
        na = np.random.random(n).astype(np.float64)
        self.assertTrue(np.all(np.array(jtype(na), dtype=dtype)
                               == np.array(na, dtype=dtype)))

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testBoolConvert(self):
        self.executeConvert(JArray(JBoolean), np.bool_)

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testByteConvert(self):
        self.executeConvert(JArray(JByte), np.int8)

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testShortConvert(self):
        self.executeConvert(JArray(JShort), np.int16)

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testIntConvert(self):
        self.executeConvert(JArray(JInt), np.int32)

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testLongConvert(self):
        self.executeConvert(JArray(JLong), np.int64)

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testFloatConvert(self):
        self.executeConvert(JArray(JFloat), np.float32)

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testDoubleConvert(self):
        self.executeConvert(JArray(JDouble), np.float64)

    def executeIntTest(self, jtype, limits, size, dtype, code):
        data = np.random.randint(limits[0], limits[1], size=size, dtype=dtype)
        a = JArray(jtype, data.ndim)(data.tolist())
        u = np.array(a)
        mv = memoryview(a)
        self.assertEqual(mv.format, code, "Type issue %s" % type(a))
        self.assertEqual(mv.shape, data.shape)
        self.assertTrue(mv.readonly)
        self.assertEqual(u.dtype.type, dtype, "Problem with %s %s" % (jtype, dtype))
        self.assertTrue(np.all(data == u))

    def executeFloatTest(self, jtype, size, dtype, code):
        data = np.random.rand(*size).astype(dtype)
        a = JArray(jtype, data.ndim)(data)
        u = np.array(a)
        self.assertTrue(np.all(data == u))
        mv = memoryview(a)
        self.assertEqual(mv.format, code)
        self.assertEqual(mv.shape, data.shape)
        self.assertTrue(mv.readonly)

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testBooleanToNP1D(self):
        self.executeIntTest(JBoolean, [0, 1], (100,), np.bool_, "?")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testCharToNP1D(self):
        self.executeIntTest(JChar, [0, 2**16], (100,), np.uint16, "H")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testByteToNP1D(self):
        self.executeIntTest(JByte, [-2**7, 2**7 - 1], (100,), np.int8, "b")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testShortToNP1D(self):
        self.executeIntTest(JShort, [-2**15, 2**15 - 1], (100,), np.int16, "h")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testIntToNP1D(self):
        self.executeIntTest(JInt, [-2**31, 2**31 - 1], (100,), np.int32, "=i")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testLongToNP1D(self):
        self.executeIntTest(JLong, [-2**63, 2**63 - 1], (100,), np.int64, "=q")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testFloatToNP1D(self):
        self.executeFloatTest(JFloat, (100,), np.float32, "f")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testDoubleToNP1D(self):
        self.executeFloatTest(JDouble, (100,), np.float64, "d")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testBooleanToNP2D(self):
        self.executeIntTest(JBoolean, [0, 1], (11, 10), np.bool_, "?")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testCharToNP2D(self):
        self.executeIntTest(JChar, [0, 2**16], (11, 10), np.uint16, "H")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testByteToNP2D(self):
        self.executeIntTest(JByte, [-2**7, 2**7 - 1], (11, 10), np.int8, "b")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testShortToNP2D(self):
        self.executeIntTest(JShort, [-2**15, 2**15 - 1], (11, 10), np.int16, "h")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testIntToNP2D(self):
        self.executeIntTest(JInt, [-2**31, 2**31 - 1], (11, 10), np.int32, "=i")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testLongToNP2D(self):
        self.executeIntTest(JLong, [-2**63, 2**63 - 1], (11, 10), np.int64, "=q")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testFloatToNP2D(self):
        self.executeFloatTest(JFloat, (11, 10), np.float32, "f")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testDoubleToNP2D(self):
        self.executeFloatTest(JDouble, (11, 10), np.float64, "d")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testBooleanToNP3D(self):
        self.executeIntTest(JBoolean, [0, 1], (11, 10, 9), np.bool_, "?")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testCharToNP3D(self):
        self.executeIntTest(JChar, [0, 2**16], (11, 10, 9), np.uint16, "H")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testByteToNP3D(self):
        self.executeIntTest(JByte, [-2**7, 2**7 - 1], (11, 10, 9), np.int8, "b")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testShortToNP3D(self):
        self.executeIntTest(JShort, [-2**15, 2**15 - 1],
                            (11, 10, 9), np.int16, "h")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testIntToNP3D(self):
        self.executeIntTest(JInt, [-2**31, 2**31 - 1],
                            (11, 10, 9), np.int32, "=i")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testLongToNP3D(self):
        self.executeIntTest(JLong, [-2**63, 2**63 - 1],
                            (11, 10, 9), np.int64, "=q")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testFloatToNP3D(self):
        self.executeFloatTest(JFloat, (11, 10, 9), np.float32, "f")

    @common.unittest.skipUnless(haveNumpy(), "numpy not available")
    def testDoubleToNP3D(self):
        self.executeFloatTest(JDouble, (11, 10, 9), np.float64, "d")

    def executeOrder(self, jtype, dtype):
        a = np.array([1, 2, 3])
        ja2 = jtype[:](a)
        for order in ("=", "<", ">"):
            dt = np.dtype(dtype).newbyteorder(order)
            a = np.array([1, 2, 3], dtype=dt)
            ja = jtype[:](a)
            self.assertTrue(jpype.java.util.Arrays.equals(ja, ja2), "Order issue with %s %s" % (jtype, dtype))

    @common.requireNumpy
    def testFloatNarrowingIsRangeChecked(self):
        # A float converted to an integral array element truncates toward
        # zero, as int() does; NaN raises ValueError and a value outside the
        # element type's range raises OverflowError, on every path, before
        # anything is written.
        import math
        values = [3.7, -3.7, -0.5, 127.9, 128.0, -128.9, -129.0, 300.0, 65504.0,
                  2147483647.0, 2147483648.0, 1e20, 2.0**63, -2.0**63,
                  math.inf, -math.inf, math.nan]
        ranges = {JByte: (-128, 127), JShort: (-32768, 32767),
                  JInt: (-2**31, 2**31 - 1), JLong: (-2**63, 2**63 - 1)}
        for dtype in (np.float64, np.dtype(">f8"), np.float32, np.float16, np.dtype(">f2")):
            for jtype, (lo, hi) in ranges.items():
                for value in values:
                    src = np.array([1.0, value, 2.0], dtype=dtype)
                    v = float(src[1])
                    if math.isnan(v):
                        error = ValueError
                    elif math.isinf(v) or not lo <= math.trunc(v) <= hi:
                        error = OverflowError
                    else:
                        error = None
                    target = JArray(jtype)([7, 7, 7])
                    paths = (("constructor", lambda: JArray(jtype)(src)),
                             ("of", lambda: JArray.of(src, jtype)),
                             ("reversed", lambda: JArray(jtype)(src[::-1])[::-1]),
                             ("slice", lambda: target.__setitem__(slice(None), src) or target))
                    for name, make in paths:
                        with self.subTest(dtype=str(dtype), jtype=jtype.__name__, value=v, path=name):
                            if error is not None:
                                with self.assertRaises(error):
                                    make()
                                self.assertEqual(list(target), [7, 7, 7])
                            else:
                                self.assertEqual(list(make()), [1, math.trunc(v), 2])

    @common.requireNumpy
    def testFloatNarrowingChecksEveryDimension(self):
        # A bad value anywhere in a multi-dimensional or non-contiguous
        # source is found; one sliced out of the source is not.
        src = np.zeros((3, 4))
        src[2, 3] = 1e20
        for view in (src, src.T, src[:, ::-1], np.asfortranarray(src)):
            with self.assertRaises(OverflowError):
                JArray.of(view, JInt)
        self.assertEqual(len(JArray.of(src[:2, :], JInt)), 2)
        self.assertEqual(len(JArray.of(src[:, ::2], JInt)), 3)

    @common.requireNumpy
    def testFloatNarrowingToCharIsRangeChecked(self):
        import math
        for dtype in (np.float64, np.float32, np.float16):
            src = np.array([65.9, 0.0, 65535.0], dtype=dtype) if dtype != np.float16 \
                else np.array([65.9, 0.0, 65504.0], dtype=dtype)
            self.assertEqual([ord(c) for c in JArray.of(src, JChar)],
                             [65, 0, math.trunc(float(src[2]))])
            for bad, error in ((-1.0, OverflowError), (65536.0, OverflowError),
                               (math.nan, ValueError), (math.inf, OverflowError)):
                if dtype == np.float16 and bad == 65536.0:
                    continue  # rounds to inf, covered by the inf case
                with self.subTest(dtype=dtype.__name__, value=bad):
                    with self.assertRaises(error):
                        JArray.of(np.array([bad], dtype=dtype), JChar)

    @common.requireNumpy
    def testByteSwappedHalfFloats(self):
        src = np.array([1.5, -2.0, 3.0], dtype=">f2")
        self.assertEqual(list(JArray(JDouble)(src)), [1.5, -2.0, 3.0])
        self.assertEqual(list(JArray(JInt)(src)), [1, -2, 3])

    @common.requireNumpy
    def testIntegerNarrowingWraps(self):
        # Integer data keeps a Java cast's wrap, so unsigned bytes reach a
        # Java byte[] unchanged.
        self.assertEqual(list(JArray(JByte)(np.array([200, 255], dtype=np.uint8))), [-56, -1])
        self.assertEqual(list(JArray.of(np.array([200], dtype=np.uint8), JByte)), [-56])

    @common.requireNumpy
    def testOrder(self):
        for i in (jpype.JBoolean, jpype.JByte, jpype.JShort, jpype.JInt, jpype.JLong, jpype.JFloat, jpype.JDouble):
            for j in (np.int8, np.int16, np.int32, np.int64, np.uint8, np.uint16, np.uint32, np.uint64, np.float32, np.float64):
                self.executeOrder(i, j)
        for j in (np.int8, np.int16, np.int32, np.int64, np.uint8, np.uint16, np.uint32, np.uint64):
            self.executeOrder(jpype.JChar, j)

    def testMemoryByte(self):
        mv = memoryview(bytes(256))
        jtype = jpype.JByte[:]

        # Simple checks
        for dtype in "c?bBhHiIlLqQfdnN":
            jtype(mv.cast(dtype))
            jtype(mv.cast("@" + dtype))

        for dtype in "spP":
            with self.assertRaises(Exception):
                jtype(mv.cast(dtype))

    def testMemoryInt(self):
        mv = memoryview(bytes(256))
        jtype = jpype.JInt[:]

        # Simple checks
        for dtype in "c?bBhHiIlLqQfdnN":
            print(dtype)
            jtype(mv.cast(dtype))
            jtype(mv.cast("@" + dtype))

        for dtype in "spP":
            with self.assertRaises(Exception):
                jtype(mv.cast(dtype))

    def testMemoryShort(self):
        mv = memoryview(bytes(256))
        jtype = jpype.JShort[:]

        # Simple checks
        for dtype in "c?bBhHiIlLqQfdnN":
            jtype(mv.cast(dtype))
            jtype(mv.cast("@" + dtype))

        for dtype in "spP":
            with self.assertRaises(Exception):
                jtype(mv.cast(dtype))

    def testMemoryLong(self):
        mv = memoryview(bytes(256))
        jtype = jpype.JLong[:]

        # Simple checks
        for dtype in "c?bBhHiIlLqQfdnN":
            jtype(mv.cast(dtype))
            jtype(mv.cast("@" + dtype))

        for dtype in "spP":
            with self.assertRaises(Exception):
                jtype(mv.cast(dtype))

    def testMemoryFloat(self):
        mv = memoryview(bytes(256))
        jtype = jpype.JFloat[:]

        # Simple checks
        for dtype in "c?bBhHiIlLqQfdnN":
            jtype(mv.cast(dtype))
            jtype(mv.cast("@" + dtype))

        for dtype in "spP":
            with self.assertRaises(Exception):
                jtype(mv.cast(dtype))

    def testMemoryDouble(self):
        mv = memoryview(bytes(256))
        jtype = jpype.JDouble[:]

        # Simple checks
        for dtype in "c?bBhHiIlLqQfdnN":
            jtype(mv.cast(dtype))
            jtype(mv.cast("@" + dtype))

        for dtype in "spP":
            with self.assertRaises(Exception):
                jtype(mv.cast(dtype))

    def testMemoryBoolean(self):
        mv = memoryview(bytes(256))
        jtype = jpype.JBoolean[:]

        # Simple checks
        for dtype in "c?bBhHiIlLqQfdnN":
            jtype(mv.cast(dtype))
            jtype(mv.cast("@" + dtype))

        for dtype in "spP":
            with self.assertRaises(Exception):
                jtype(mv.cast(dtype))

    def testMemoryChar(self):
        mv = memoryview(bytes(256))
        jtype = jpype.JChar[:]

        # Simple checks
        for dtype in "c?bBhHiIlLqQnN":
            jtype(mv.cast(dtype))
            jtype(mv.cast("@" + dtype))

        jtype(mv.cast("P"))
        for dtype in ("s", "p", "f", "d", "@f", "@d"):
            with self.assertRaises(Exception):
                jtype(mv.cast(dtype))


class BufferExportCurrentTestCase(common.JPypeTestCase):
    """Each buffer export shows the array as it is when the export is made,
    even while an earlier export is still open."""

    @common.requireNumpy
    def testPrimitive(self):
        a = JArray(JInt)([1, 2, 3])
        first = np.asarray(a)
        a[0] = 99
        self.assertEqual(np.asarray(a).tolist(), [99, 2, 3])
        del first
        a[1] = 98
        self.assertEqual(np.asarray(a).tolist(), [99, 98, 3])

    @common.requireNumpy
    def testReleasedOutOfOrder(self):
        a = JArray(JInt)([1, 2, 3])
        first = np.asarray(a)
        a[0] = 99
        second = np.asarray(a)
        del first
        self.assertEqual(second.tolist(), [99, 2, 3])
        a[1] = 98
        third = np.asarray(a)
        del second
        self.assertEqual(third.tolist(), [99, 98, 3])

    @common.requireNumpy
    def testSlice(self):
        a = JArray(JInt)([1, 2, 3, 4])
        s = a[1:3]
        first = np.asarray(s)
        a[1] = 99
        self.assertEqual(np.asarray(s).tolist(), [99, 3])
        del first

    @common.requireNumpy
    def testMultiDimensional(self):
        a = JArray(JInt, 2)([[1, 2], [3, 4]])
        first = np.asarray(a)
        a[0][0] = 99
        self.assertEqual(np.asarray(a).tolist(), [[99, 2], [3, 4]])
        del first
