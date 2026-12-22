# *****************************************************************************
#
#   Licensed under the Apache License, Version 2.0 (the "License");
#   you may not use this file except in compliance with the License.
#   You may obtain a copy of the License at
#
#          http://www.apache.org/licenses/LICENSE-2.0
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
"""Edge cases of the org.jpype support classes that need a running JVM."""
import threading

import jpype
from jpype.types import JArray, JByte, JInt, JObject
import common


class ByteBufferInputStreamTestCase(common.JPypeTestCase):
    """The stream pickle reads from, fed one chunk at a time."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.stream = jpype.JClass("org.jpype.pickle.ByteBufferInputStream")()

    def readArray(self, buf, offset, length, timeout=20):
        """read(byte[], int, int) on a thread, so a read that never
        returns fails the test instead of hanging the suite."""
        result = []
        error = []

        def run():
            try:
                result.append(self.stream.read(buf, offset, length))
            except BaseException as ex:
                error.append(ex)
        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        thread.join(timeout)
        if thread.is_alive():
            # Closing empties the stream, which lets a looping read return.
            self.stream.close()
            thread.join(timeout)
            self.fail("read(byte[], int, int) did not return")
        if error:
            raise error[0]
        return result[0]

    def testReadEmpty(self):
        self.assertEqual(self.stream.read(), -1)
        self.assertEqual(self.stream.read(JArray(JByte)(4)), -1)

    def testReadSkipsEmptyChunks(self):
        self.stream.put(JArray(JByte)(0))
        self.stream.put(JArray(JByte)([1, 2]))
        self.stream.put(JArray(JByte)(0))
        self.stream.put(JArray(JByte)([-1]))
        self.assertEqual(self.stream.read(), 1)
        self.assertEqual(self.stream.read(), 2)
        # A byte is returned unsigned.
        self.assertEqual(self.stream.read(), 255)
        self.assertEqual(self.stream.read(), -1)

    def testReadArrayAcrossChunks(self):
        self.stream.put(JArray(JByte)([1, 2, 3]))
        self.stream.put(JArray(JByte)(0))
        self.stream.put(JArray(JByte)([4, 5]))
        buf = JArray(JByte)(8)
        self.assertEqual(self.readArray(buf, 1, 4), 4)
        self.assertEqual(list(buf[:6]), [0, 1, 2, 3, 4, 0])
        self.assertEqual(self.stream.read(buf), 1)
        self.assertEqual(buf[0], 5)
        self.assertEqual(self.stream.read(buf), -1)

    def testReadArrayRaisesTheRealException(self):
        # A read that raises reports that exception, not an IndexError
        # from the missing result.
        with self.assertRaisesRegex(jpype.JClass("java.lang.NullPointerException"),
                                    "Buffer cannot be null"):
            self.readArray(None, 0, 1)

    def testReadArrayArguments(self):
        buf = JArray(JByte)(4)
        self.assertEqual(self.stream.read(buf, 0, 0), 0)
        # The stream rejects it itself, rather than failing on buffer.length.
        with self.assertRaisesRegex(jpype.JClass("java.lang.NullPointerException"),
                                    "Buffer cannot be null"):
            self.stream.read(None, 0, 1)
        with self.assertRaises(jpype.JClass("java.lang.IndexOutOfBoundsException")):
            self.stream.read(buf, -1, 1)
        with self.assertRaises(jpype.JClass("java.lang.IndexOutOfBoundsException")):
            self.stream.read(buf, 0, -1)
        with self.assertRaises(jpype.JClass("java.lang.IndexOutOfBoundsException")):
            self.stream.read(buf, 2, 3)

    def testClose(self):
        self.stream.put(JArray(JByte)([1]))
        self.stream.close()
        self.assertEqual(self.stream.read(), -1)


class JPypeContextTestCase(common.JPypeTestCase):

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.context = jpype.JClass("org.jpype.JPypeContext").getInstance()

    def testCollectRectangular(self):
        arr = JArray(JInt, 2)([[1, 2], [3, 4]])
        out = self.context.collectRectangular(arr)
        self.assertEqual(out[0], JInt.class_)
        self.assertEqual(list(out[1]), [2, 2])
        self.assertEqual(len(out), 4)

    def testCollectRectangularRejects(self):
        collect = self.context.collectRectangular
        self.assertIsNone(collect(None))
        self.assertIsNone(collect(JObject("not an array")))
        # Object arrays are not rectangular primitive arrays.
        self.assertIsNone(collect(JArray(jpype.java.lang.String, 2)([["a"]])))
        # Empty and jagged arrays.
        self.assertIsNone(collect(JArray(JInt, 2)(0)))
        self.assertIsNone(collect(JArray(JInt, 2)([[1, 2], [3]])))
        # A null row.
        rows = JArray(JInt, 2)(2)
        self.assertIsNone(collect(rows))
        # Five dimensions is more than a memoryview is built for.
        five = JArray(JInt, 5)(1)
        five[0] = JArray(JInt, 4)(1)
        five[0][0] = JArray(JInt, 3)(1)
        five[0][0][0] = JArray(JInt, 2)(1)
        five[0][0][0][0] = JArray(JInt)(1)
        self.assertIsNone(collect(five))

    def testBufferByteOrder(self):
        ByteBuffer = jpype.JClass("java.nio.ByteBuffer")
        ByteOrder = jpype.JClass("java.nio.ByteOrder")
        for order in (ByteOrder.LITTLE_ENDIAN, ByteOrder.BIG_ENDIAN):
            bb = ByteBuffer.allocateDirect(16).order(order)
            for view, fmt in ((bb.asCharBuffer(), "H"), (bb.asShortBuffer(), "h"),
                              (bb.asIntBuffer(), "i"), (bb.asLongBuffer(), "q"),
                              (bb.asFloatBuffer(), "f"), (bb.asDoubleBuffer(), "d")):
                mv = memoryview(view)
                prefix = "<" if order == ByteOrder.LITTLE_ENDIAN else ">"
                self.assertEqual(mv.format, prefix + fmt, (str(order), fmt))

    def testRemoveShutdownHook(self):
        Thread = jpype.JClass("java.lang.Thread")
        runtime = jpype.java.lang.Runtime.getRuntime()
        hook = Thread()
        runtime.addShutdownHook(hook)
        self.assertTrue(runtime.removeShutdownHook(hook))
        # It is gone, so a second removal finds nothing to remove.
        self.assertFalse(runtime.removeShutdownHook(hook))
        # A thread that was never registered falls through to Java's own
        # Runtime, which reports that it was not registered.
        self.assertFalse(runtime.removeShutdownHook(Thread()))


class JPypeReferenceQueueTestCase(common.JPypeTestCase):

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.queue = jpype.JClass("org.jpype.ref.JPypeReferenceQueue").getInstance()

    def testQueueState(self):
        self.assertTrue(self.queue.isRunning())
        # Each live proxy holds a Python object until Java collects it.
        @jpype.JImplements("java.lang.Runnable")
        class Task:
            @jpype.JOverride
            def run(self):
                pass
        proxies = [JObject(Task(), "java.lang.Runnable") for i in range(20)]
        self.assertGreaterEqual(self.queue.getQueueSize(), len(proxies))

    def testRegisterRefIgnoresMissingCleanup(self):
        # A reference without a cleanup function is ignored, not held.
        System = jpype.JClass("java.lang.System")
        Thread = jpype.JClass("java.lang.Thread")
        # Let Java release what it can before the first read.  What is left
        # is held by live Python objects, so the size can no longer shrink
        # while the references are registered, and a bound of "no larger
        # than before" cannot be met by a release in between unless the
        # release is larger than the number of references registered.
        stable = 0
        last = -1
        for i in range(100):
            System.gc()
            Thread.sleep(20)
            size = self.queue.getQueueSize()
            stable = stable + 1 if size == last else 0
            last = size
            if stable >= 3:
                break
        objects = [jpype.JClass("java.lang.Object")() for i in range(500)]
        before = self.queue.getQueueSize()
        for obj in objects:
            self.queue.registerRef(obj, 1, 0)
        self.assertLessEqual(self.queue.getQueueSize(), before)
