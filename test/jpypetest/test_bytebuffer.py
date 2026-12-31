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
import time
import jpype
import jpype.nio
import _jpype
import common


class ByteBufferCase(common.JPypeTestCase):

    def testConvertToDirectBuffer(self):
        a = bytearray([0, 0, 0, 0])
        bb = jpype.nio.convertToDirectBuffer(a)
        self.assertIsInstance(bb, jpype.JClass("java.nio.DirectByteBuffer"))
        self.assertFalse(bb.isReadOnly())
        bb.put(1)
        bb.put(2)
        bb.put(3)
        bb.put(4)
        self.assertEqual(a, bytearray([1, 2, 3, 4]))
        with self.assertRaises(jpype.JException):
            bb.put(5)

    def testConvertToReadonlyBuffer(self):
        a = bytes([1, 2, 3, 4])
        bb = jpype.nio.convertToDirectBuffer(a)
        self.assertIsInstance(bb, jpype.JClass("java.nio.DirectByteBuffer"))
        self.assertTrue(bb.isReadOnly())
        self.assertEqual(a, bytearray([1, 2, 3, 4]))
        with self.assertRaises(jpype.JException):
            bb.put(0, 1)

    def testConvertMemoryViewToReadonlyBuffer(self):
        a = bytearray([1, 2, 3, 4])
        a = memoryview(a).toreadonly()
        bb = jpype.nio.convertToDirectBuffer(a)
        self.assertIsInstance(bb, jpype.JClass("java.nio.DirectByteBuffer"))
        self.assertTrue(bb.isReadOnly())
        self.assertEqual(a, bytearray([1, 2, 3, 4]))
        with self.assertRaises(jpype.JException):
            bb.put(0, 1)

    def testRepr(self):
        a = bytearray([0, 0, 0, 0])
        bb = jpype.nio.convertToDirectBuffer(a)
        self.assertIsInstance(repr(bb), str)
        self.assertEqual(repr(bb), "<java buffer 'java.nio.DirectByteBuffer'>")

    def testMemoryView(self):
        self.assertEqual(memoryview(jpype.java.nio.ByteBuffer.allocateDirect(100)).nbytes, 100)


class DirectBufferExportTestCase(common.JPypeTestCase):

    def testReadOnlyDerivedKeepsExport(self):
        # A buffer derived from a read-only one keeps the Python buffer
        # exported after the read-only buffer itself is collected.
        ba = bytearray(1 << 20)
        ba[100] = 7
        ro = memoryview(ba).toreadonly()
        dup = jpype.nio.convertToDirectBuffer(ro).duplicate()
        del ro
        for _ in range(5):
            jpype.java.lang.System.gc()
            time.sleep(0.2)
        with self.assertRaises(BufferError):
            ba.extend(bytes(16))
        self.assertEqual(dup.get(100), 7)

    @common.unittest.skipIf(sys.maxsize < 2**32 or sys.platform == "win32",
                            "needs a lazily allocated 2 GiB mapping")
    def testOversizedBufferIsNotTruncated(self):
        # The low 32 bits of this size are 10, which older JVMs took as the
        # capacity.
        import mmap
        try:
            m = mmap.mmap(-1, 2**32 + 10)
        except OSError:
            raise common.unittest.SkipTest("4 GiB mapping refused")
        with self.assertRaises(jpype.java.lang.IllegalArgumentException):
            jpype.nio.convertToDirectBuffer(m)
        m.close()

    @common.unittest.skipIf(sys.maxsize < 2**32 or sys.platform == "win32",
                            "needs a lazily allocated 2 GiB mapping")
    def testFailedConversionReleasesExport(self):
        # A buffer too large for a Java ByteBuffer is refused, and the
        # Python buffer is not left exported.
        import mmap
        try:
            m = mmap.mmap(-1, 2**31 + 1)
        except OSError:
            raise common.unittest.SkipTest("2 GiB mapping refused")
        with self.assertRaisesRegex(jpype.java.lang.IllegalArgumentException,
                                    "larger than Integer.MAX_VALUE"):
            jpype.nio.convertToDirectBuffer(m)
        m.close()
