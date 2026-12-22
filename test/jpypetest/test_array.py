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
import sysconfig
import _jpype
import jpype
from jpype.types import *
from jpype import JPackage, java
import common

# ctypes callbacks installed as a buffer slot by testArrayOfExporterFailingWithoutError
# are kept for the life of the process.  The test restores the slot in a finally
# block, so the type no longer names a callback after it; either the restore or
# this list removes the danger of a dangling slot, and the list is a
# belt-and-braces keepalive.
_keepAliveGetBuffer: list = []
try:
    import numpy as np
except ImportError:
    pass


class ArrayTestCase(common.JPypeTestCase):

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.VALUES = [12234, 1234, 234, 1324, 424, 234, 234, 142, 5, 251, 242, 35, 235, 62,
                       1235, 46, 245132, 51, 2, 3, 4]

    @common.requireInstrumentation
    def testJPArray_init(self):
        _jpype.fault("PyJPArray_init")
        with self.assertRaisesRegex(SystemError, "fault"):
            JArray(JInt)(5)
        _jpype.fault("PyJPModule_getContext")
        with self.assertRaisesRegex(SystemError, "fault"):
            JArray(JInt)(5)

    def testJPArray_initExc(self):
        with self.assertRaises(TypeError):
            _jpype._JArray("foo")
        with self.assertRaises(TypeError):
            JArray(JInt)(JArray(JDouble)([1, 2]))
        with self.assertRaises(TypeError):
            JArray(JInt)(JString)
        with self.assertRaises(ValueError):
            JArray(JInt)(-1)
        with self.assertRaises(ValueError):
            JArray(JInt)(10000000000)
        with self.assertRaises(TypeError):
            JArray(JInt)(object())
        self.assertEqual(len(JArray(JInt)(0)), 0)
        self.assertEqual(len(JArray(JInt)(10)), 10)
        self.assertEqual(len(JArray(JInt)([1, 2, 3])), 3)
        self.assertEqual(len(JArray(JInt)(JArray(JInt)([1, 2, 3]))), 3)

        class badlist(list):
            def __len__(self):
                return -1
        with self.assertRaises(ValueError):
            JArray(JInt)(badlist([1, 2, 3]))

    @common.requireInstrumentation
    def testJPArray_repr(self):
        ja = JArray(JInt)(5)
        _jpype.fault("PyJPArray_repr")
        with self.assertRaisesRegex(SystemError, "fault"):
            repr(ja)

    @common.requireInstrumentation
    def testJPArray_len(self):
        ja = JArray(JInt)(5)
        _jpype.fault("PyJPArray_len")
        with self.assertRaisesRegex(SystemError, "fault"):
            len(ja)
        _jpype.fault("PyJPModule_getContext")
        with self.assertRaisesRegex(SystemError, "fault"):
            len(ja)

    @common.requireInstrumentation
    def testJPArray_getArrayItem(self):
        ja = JArray(JInt)(5)
        _jpype.fault("PyJPArray_getArrayItem")
        with self.assertRaisesRegex(SystemError, "fault"):
            print(ja[0])
        _jpype.fault("PyJPModule_getContext")
        with self.assertRaisesRegex(SystemError, "fault"):
            print(ja[0])

    def testJPArray_getArrayItemExc(self):
        ja = JArray(JInt)(5)
        with self.assertRaises(TypeError):
            ja[object()]
        with self.assertRaises(ValueError):
            ja[slice(0, 0, 0)]
        self.assertEqual(len(JArray(JInt)(5)[4:1]), 0)

    @common.requireInstrumentation
    def testJPArray_assignSubscript(self):
        ja = JArray(JInt)(5)
        _jpype.fault("PyJPArray_assignSubscript")
        with self.assertRaisesRegex(SystemError, "fault"):
            ja[0:2] = 1
        _jpype.fault("PyJPArray_assignSubscript")
        with self.assertRaisesRegex(SystemError, "fault"):
            ja[0] = 1
        _jpype.fault("PyJPModule_getContext")
        with self.assertRaisesRegex(SystemError, "fault"):
            ja[0:2] = 1

    def testJPArray_assignSubscriptExc(self):
        ja = JArray(JInt)(5)
        with self.assertRaises(ValueError):
            del ja[0:2]
        with self.assertRaises(ValueError):
            ja[slice(0, 0, 0)] = 1

    @common.requireInstrumentation
    def testJPArray_getBuffer(self):
        _jpype.fault("PyJPArray_getBuffer")
        with self.assertRaisesRegex(SystemError, "fault"):
            ja = JArray(JInt, 2)(5)
            m = memoryview(ja)
            # codeql[py/unnecessary-delete]
            del m

    @common.requireInstrumentation
    def testJPArrayPrimitive_getBuffer(self):
        _jpype.fault("PyJPArrayPrimitive_getBuffer")

        def f():
            ja = JArray(JInt)(5)
            m = memoryview(ja)
            # codeql[py/unnecessary-delete]
            del m
        with self.assertRaisesRegex(SystemError, "fault"):
            f()
        with self.assertRaises(BufferError):
            memoryview(JArray(JInt, 2)([[1, 2], [1], [1, 2, 3]]))
        _jpype.fault("PyJPModule_getContext")
        with self.assertRaisesRegex(SystemError, "fault"):
            f()

    @common.requireInstrumentation
    def testJPArray_null(self):
        _jpype.fault("PyJPArray_init.null")
        null = JArray(JInt)(object())
        with self.assertRaises(ValueError):
            len(null)
        with self.assertRaises(ValueError):
            null[0]
        with self.assertRaises(ValueError):
            null[0] = 1
        with self.assertRaises(ValueError):
            memoryview(null)
        null = JArray(JObject)(object())
        with self.assertRaises(ValueError):
            memoryview(null)
        _jpype.fault("PyJPModule_getContext")
        with self.assertRaisesRegex(SystemError, "fault"):
            memoryview(null)
        # Not exercisable: a Java slot left unassigned this way is
        # indistinguishable from a legitimate Java null once the wrapper's
        # class comes from its type rather than per-instance storage (see
        # PyJPValue_getJValue in pyjp_value.cpp), so the raw C-level str()
        # no longer errors here (JArray's own __str__ override still does).
        self.assertEqual(_jpype._JObject.__str__(null), 'null')
        self.assertEqual(hash(null), hash(None))

    @common.requireInstrumentation
    def testJPArrayNew(self):
        ja = JArray(JInt)
        _jpype.fault("JPArray::JPArray")
        with self.assertRaisesRegex(SystemError, "fault"):
            ja(5)
        j = ja(5)
        _jpype.fault("JPArray::JPArraySlice")
        with self.assertRaisesRegex(SystemError, "fault"):
            j[0:2:1]

    @common.requireInstrumentation
    def testJArrayClassConvertToVector(self):
        Path = JClass("java.nio.file.Paths")
        _jpype.fault("JPArrayClass::convertToJavaVector")
        with self.assertRaisesRegex(SystemError, "fault"):
            Path.get("foo", "bar")

    @common.requireInstrumentation
    def testJArrayGetJavaConversion(self):
        ja = JArray(JInt)
        _jpype.fault("JPArrayClass::findJavaConversion")
        with self.assertRaisesRegex(SystemError, "fault"):
            ja._canConvertToJava(object())

    @common.requireInstrumentation
    def testJArrayConvertToPythonObject(self):
        jl = JClass('java.util.ArrayList')()
        jl.add(JArray(JInt)(3))
        _jpype.fault("JPArrayClass::convertToPythonObject")
        with self.assertRaisesRegex(SystemError, "fault"):
            jl.get(0)

    def testReadArray(self):
        t = JClass("jpype.array.TestArray")()
        self.assertNotIsInstance(t, JPackage)

        self.assertCountEqual(self.VALUES, t.i)

        self.assertEqual(t.i[0], self.VALUES[0])
        self.assertCountEqual(self.VALUES[1:-2], t.i[1:-2])

    def testEmptyObjectArray(self):
        ''' Test for strange crash reported in bug #1089302'''
        Test2 = jpype.JPackage('jpype.array').Test2
        test = Test2()
        test.test(test.getValue())

    def testWriteArray(self):
        t = JClass("jpype.array.TestArray")()
        self.assertNotIsInstance(t, JPackage)

        t.i[0] = 32
        self.assertEqual(t.i[0], 32)

        t.i[1:3] = (33, 34)
        self.assertEqual(t.i[1], 33)
        self.assertEqual(t.i[2], 34)

        self.assertCountEqual(t.i[:5], (32, 33, 34, 1324, 424))

    def testObjectArraySimple(self):
        a = JArray(java.lang.String, 1)(2)
        a[1] = "Foo"
        self.assertEqual("Foo", a[1])

    def testIterateArray(self):
        t = JClass("jpype.array.TestArray")()
        self.assertFalse(isinstance(t, JPackage))

        for i in t.i:
            self.assertNotEqual(i, 0)

    def testGetSubclass(self):
        t = JClass("jpype.array.TestArray")()
        v = t.getSubClassArray()
        self.assertTrue(isinstance(v[0], jpype.java.lang.Integer))

    def testGetArrayAsObject(self):
        t = JClass("jpype.array.TestArray")()
        v = t.getArrayAsObject()

    def testJArrayPythonTypes(self):
        self.assertEqual(jpype.JArray(
            object).class_.getComponentType(), JClass('java.lang.Object'))
        self.assertEqual(jpype.JArray(
            float).class_.getComponentType(), JClass('java.lang.Double').TYPE)
        self.assertEqual(jpype.JArray(
            str).class_.getComponentType(), JClass('java.lang.String'))
        self.assertEqual(jpype.JArray(
            type).class_.getComponentType(), JClass('java.lang.Class'))

    def testObjectArrayInitial(self):
        l1 = java.util.ArrayList()
        l1.add(0)
        l2 = java.util.ArrayList()
        l2.add(42)
        l3 = java.util.ArrayList()
        l3.add(13)
        jarr = jpype.JArray(java.util.ArrayList, 1)([l1, l2, l3])

        self.assertEqual(l1, jarr[0])
        self.assertEqual(l2, jarr[1])
        self.assertEqual(l3, jarr[2])

    @common.requireNumpy
    def testSetFromNPByteArray(self):
        import numpy as np
        n = 100
        a = np.random.randint(-128, 127, size=n).astype(np.byte)
        jarr = jpype.JArray(jpype.JByte)(n)
        jarr[:] = a
        self.assertCountEqual(a, jarr)

    def testArrayCtor1(self):
        jobject = jpype.JClass('java.lang.Object')
        jarray = jpype.JArray(jobject)
        self.assertTrue(issubclass(jarray, jpype.JArray))
        self.assertTrue(isinstance(jarray(10), jpype.JArray))

    def testArrayCtor2(self):
        jobject = jpype.JClass('java.util.List')
        jarray = jpype.JArray(jobject)
        self.assertTrue(issubclass(jarray, jpype.JArray))
        self.assertTrue(isinstance(jarray(10), jpype.JArray))

    def testArrayCtor3(self):
        jarray = jpype.JArray("java.lang.Object")
        self.assertTrue(issubclass(jarray, jpype.JArray))
        self.assertTrue(isinstance(jarray(10), jpype.JArray))

    def testArrayCtor4(self):
        jarray = jpype.JArray(jpype.JObject)
        self.assertTrue(issubclass(jarray, jpype.JArray))
        self.assertTrue(isinstance(jarray(10), jpype.JArray))

    def testArrayCtor5(self):
        jarray0 = jpype.JArray("java.lang.Object")
        jarray = jpype.JArray(jarray0)
        self.assertTrue(issubclass(jarray, jpype.JArray))
        self.assertTrue(isinstance(jarray(10), jpype.JArray))

    def testObjectNullArraySlice(self):
        # Check for bug in 0.7.0
        array = jpype.JArray(jpype.JObject)([None, ])
        self.assertEqual(tuple(array[:]), (None,))

    def testJArrayBadType(self):
        class Bob(object):
            pass
        with self.assertRaises(TypeError):
            jpype.JArray(Bob)

    def testJArrayBadSlice(self):
        ja = JArray(JObject)(5)
        with self.assertRaises(TypeError):
            ja[dict()] = 1

    def testJArrayBadAssignment(self):
        ja = JArray(JObject)(5)
        with self.assertRaises(TypeError):
            ja[1:3] = dict()

    def testJArrayIncorrectSliceLen(self):
        a = JArray(JObject)(10)
        b = JArray(JObject)(10)
        with self.assertRaises(ValueError):
            a[1:3] = b[1:4]

    def testTemporarySequenceItems(self):
        # Items made on demand by __getitem__ are only owned by the call
        # that fetched them; they must stay alive while converted (#1693).
        # Without that, the item is freed first, and reading it fails or
        # crashes.
        class Index:
            def __init__(self, v):
                self.v = v

            def __index__(self):
                return self.v

        class Seq:
            def __len__(self):
                return 3

            def __getitem__(self, i):
                if i >= 3:
                    raise IndexError
                return Index(10 + i)

        for t in (JByte, JShort, JInt, JLong):
            with self.subTest(type=t.__name__):
                a = JArray(t)(3)
                a[:] = Seq()
                self.assertEqual(list(a), [10, 11, 12])
                self.assertEqual(list(JArray(t)(Seq())), [10, 11, 12])

    def testJArrayConstructFromSlice(self):
        # Test that constructing a new JArray from a sliced JArray
        # correctly creates an array with the slice length, not the full array length
        ja = JArray(JDouble)([1, 2, 3, 4, 5, 6])

        # Test basic slice [0:3]
        sliced = ja[0:3]
        self.assertEqual(list(sliced), [1.0, 2.0, 3.0])
        new_array = JArray(JDouble)(sliced)
        self.assertEqual(list(new_array), [1.0, 2.0, 3.0])
        self.assertEqual(len(new_array), 3)

        # Test slice with different range [2:5]
        sliced2 = ja[2:5]
        self.assertEqual(list(sliced2), [3.0, 4.0, 5.0])
        new_array2 = JArray(JDouble)(sliced2)
        self.assertEqual(list(new_array2), [3.0, 4.0, 5.0])
        self.assertEqual(len(new_array2), 3)

        # Test slice with step [::2]
        sliced3 = ja[::2]
        self.assertEqual(list(sliced3), [1.0, 3.0, 5.0])
        new_array3 = JArray(JDouble)(sliced3)
        self.assertEqual(list(new_array3), [1.0, 3.0, 5.0])
        self.assertEqual(len(new_array3), 3)

        # Test with other types
        ja_int = JArray(JInt)([10, 20, 30, 40, 50])
        sliced_int = ja_int[1:4]
        new_array_int = JArray(JInt)(sliced_int)
        self.assertEqual(list(new_array_int), [20, 30, 40])
        self.assertEqual(len(new_array_int), 3)

    def testJArrayIndexOutOfBounds(self):
        a = JArray(JObject)(10)
        with self.assertRaises(IndexError):
            a[50] = 1
        with self.assertRaises(IndexError):
            a[-50] = 1

    def testJArrayBadItem(self):
        a = JArray(JObject)(10)

        class Larry(object):
            pass
        with self.assertRaises(TypeError):
            a[1] = Larry()

    def testJArrayCopyRange(self):
        a = JArray(JObject)(['a', 'b', 'c', 'd', 'e', 'f'])
        a[1:4] = ['x', 'y', 'z']
        self.assertEqual(list(a), ['a', 'x', 'y', 'z', 'e', 'f'])

    def checkArrayOf(self, jtype, dtype, mn=None, mx=None):
        if mn and mx:
            a = np.random.randint(mn, mx, size=100, dtype=dtype)
        else:
            a = np.random.random(100).astype(dtype)
        ja = JArray.of(a)
        self.assertIsInstance(ja, JArray(jtype))
        self.assertEqual(len(ja), 100)
        self.assertTrue(np.all(a == ja))

        a = np.reshape(a, (20, 5))
        ja = JArray.of(a)
        self.assertIsInstance(ja, JArray(jtype, 2))
        self.assertEqual(len(ja), 20)
        self.assertEqual(len(ja[0]), 5)
        self.assertTrue(np.all(a == ja))

        a = np.reshape(a, (5, 2, 10))
        ja = JArray.of(a)
        self.assertIsInstance(ja, JArray(jtype, 3))
        self.assertEqual(len(ja), 5)
        self.assertEqual(len(ja[0]), 2)
        self.assertEqual(len(ja[0][0]), 10)
        self.assertTrue(np.all(a == ja))
        self.assertTrue(np.all(a[1, :, :] == JArray.of(a[1, :, :])))
        self.assertTrue(np.all(a[2::2, :, :] == JArray.of(a[2::2, :, :])))
        self.assertTrue(np.all(a[:, :, 4:-2] == JArray.of(a[:, :, 4:-2])))

    def checkArrayOfCast(self, jtype, dtype):
        a = np.random.randint(0, 1, size=100, dtype=np.bool_)
        ja = JArray.of(a, dtype=jtype)
        self.assertIsInstance(ja, JArray(jtype))
        self.assertTrue(np.all(a.astype(dtype) == ja))

        a = np.random.randint(0, 2 * 8 - 1, size=100, dtype=np.uint8)
        ja = JArray.of(a, dtype=jtype)
        self.assertIsInstance(ja, JArray(jtype))
        self.assertTrue(np.all(a.astype(dtype) == ja))

        a = np.random.randint(-2 * 7, 2 * 7 - 1, size=100, dtype=np.int8)
        ja = JArray.of(a, dtype=jtype)
        self.assertIsInstance(ja, JArray(jtype))
        self.assertTrue(np.all(a.astype(dtype) == ja))

        a = np.random.randint(0, 2 * 16 - 1, size=100, dtype=np.uint16)
        ja = JArray.of(a, dtype=jtype)
        self.assertIsInstance(ja, JArray(jtype))
        self.assertTrue(np.all(a.astype(dtype) == ja))

        a = np.random.randint(-2 * 15, 2 * 15 - 1, size=100, dtype=np.int16)
        ja = JArray.of(a, dtype=jtype)
        self.assertIsInstance(ja, JArray(jtype))
        self.assertTrue(np.all(a.astype(dtype) == ja))

        a = np.random.randint(0, 2 * 32 - 1, size=100, dtype=np.uint32)
        ja = JArray.of(a, dtype=jtype)
        self.assertIsInstance(ja, JArray(jtype))
        self.assertTrue(np.all(a.astype(dtype) == ja))

        a = np.random.randint(-2 * 31, 2 * 31 - 1, size=100, dtype=np.int32)
        ja = JArray.of(a, dtype=jtype)
        self.assertIsInstance(ja, JArray(jtype))
        self.assertTrue(np.all(a.astype(dtype) == ja))

        a = np.random.randint(0, 2 * 64 - 1, size=100, dtype=np.uint64)
        ja = JArray.of(a, dtype=jtype)
        self.assertIsInstance(ja, JArray(jtype))
        self.assertTrue(np.all(a.astype(dtype) == ja))

        a = np.random.randint(-2 * 63, 2 * 63 - 1, size=100, dtype=np.int64)
        ja = JArray.of(a, dtype=jtype)
        self.assertIsInstance(ja, JArray(jtype))
        self.assertTrue(np.all(a.astype(dtype) == ja))

    @common.unittest.skipIf(sys.version_info < (3, 12), "__buffer__ needs Python 3.12")
    def testArrayOfAfterRefusedBufferRequest(self):
        # JArray.of asks for the most general buffer first; an exporter that
        # refuses it must still be asked for the simpler ones.
        import inspect

        class NoIndirect:
            def __init__(self):
                self.data = bytearray(b"\x01\x00\x00\x00\x02\x00\x00\x00")

            def __buffer__(self, flags):
                if flags & inspect.BufferFlags.INDIRECT == inspect.BufferFlags.INDIRECT:
                    raise BufferError("indirect buffers not supported")
                return memoryview(self.data).cast("i")

        self.assertEqual(list(JArray.of(NoIndirect())), [1, 2])

    def testArrayOfReportsWhyBufferWasRefused(self):
        m = memoryview(b"abc")
        m.release()
        with self.assertRaises(TypeError) as cm:
            JArray.of(m)
        self.assertIsInstance(cm.exception.__cause__, ValueError)

    @common.unittest.skipIf(sys.version_info < (3, 12), "__buffer__ needs Python 3.12")
    def testArrayOfInterruptedBufferRequest(self):
        class Interrupted:
            def __buffer__(self, flags):
                raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            JArray.of(Interrupted())

    @common.unittest.skipIf(sys.version_info < (3, 12), "__buffer__ needs Python 3.12")
    def testArrayOfInterruptStillPropagatesOnEachBufferRequest(self):
        # Pins behaviour that JArray.of() already has: an interrupt is not a
        # refusal, so it comes back to the caller whichever of the three
        # requests raises it.  The loop in arrayFromBuffer lets it through,
        # and the change that routes the other buffer probes through
        # JPPyBuffer::clearRefusal() does not touch that loop, so this test
        # does not fail without that change.
        import inspect
        flagsOf = inspect.BufferFlags

        def request(flags):
            if flags & flagsOf.INDIRECT == flagsOf.INDIRECT:
                return 1
            if flags & flagsOf.STRIDES == flagsOf.STRIDES:
                return 2
            return 3

        for probe in (1, 2, 3):
            for exc in (KeyboardInterrupt, SystemExit):
                class Exporter:
                    def __buffer__(self, flags):
                        if request(flags) < probe:
                            raise BufferError("refused")
                        raise exc

                with self.subTest(probe=probe, exc=exc.__name__):
                    with self.assertRaises(exc):
                        JArray.of(Exporter())

    @common.unittest.skipIf(sys.version_info < (3, 12), "__buffer__ needs Python 3.12")
    def testPrimitiveArrayFromSequenceBufferInterrupt(self):
        # The typed array constructors and slice assignment ask the exporter
        # for a buffer before falling back to the sequence protocol.  A
        # refusal falls back; an interrupt is not a refusal.
        def exporter(exc):
            class Exporter:
                def __len__(self):
                    return 3

                def __getitem__(self, i):
                    return 1

                def __buffer__(self, flags):
                    raise exc
            return Exporter()

        for jtype in (JBoolean, JByte, JShort, JInt, JLong, JFloat, JDouble):
            for exc in (KeyboardInterrupt, SystemExit):
                with self.subTest(jtype=jtype.__name__, exc=exc.__name__, via="constructor"):
                    with self.assertRaises(exc):
                        JArray(jtype)(exporter(exc))
                with self.subTest(jtype=jtype.__name__, exc=exc.__name__, via="slice"):
                    ja = JArray(jtype)(3)
                    with self.assertRaises(exc):
                        ja[:] = exporter(exc)
            with self.subTest(jtype=jtype.__name__, via="refusal"):
                self.assertEqual(list(JArray(jtype)(exporter(BufferError("refused")))),
                                 [jtype(1)] * 3)

    @common.unittest.skipIf(sys.version_info < (3, 12), "__buffer__ needs Python 3.12")
    def testBufferArgumentInterrupt(self):
        # Matching a Python object against a primitive array parameter asks
        # it for a buffer.  An interrupt raised there reaches the caller
        # instead of becoming "No matching overloads".
        class Exporter:
            def __init__(self, exc):
                self.exc = exc

            def __len__(self):
                return 3

            def __getitem__(self, i):
                return 1

            def __buffer__(self, flags):
                raise self.exc

        Arrays = JClass("java.util.Arrays")
        for exc in (KeyboardInterrupt, SystemExit):
            with self.subTest(exc=exc.__name__, via="method"):
                with self.assertRaises(exc):
                    Arrays.toString(Exporter(exc))
            with self.subTest(exc=exc.__name__, via="cast"):
                with self.assertRaises(exc):
                    JObject(Exporter(exc), JArray(JInt))
        # A refusal still falls back to the sequence protocol, both through
        # the constructor and when matching a method argument.
        self.assertEqual(str(Arrays.toString(JArray(JInt)(Exporter(BufferError("refused"))))), "[1, 1, 1]")
        IntBuffer = JClass("java.nio.IntBuffer")
        with self.subTest(via="refused method argument"):
            buf = IntBuffer.wrap(Exporter(BufferError("refused")))
            self.assertEqual(buf.capacity(), 3)
            self.assertEqual([buf.get(i) for i in range(3)], [1, 1, 1])
        for exc in (KeyboardInterrupt, SystemExit):
            with self.subTest(exc=exc.__name__, via="interrupted method argument"):
                with self.assertRaises(exc):
                    IntBuffer.wrap(Exporter(exc))

    @common.unittest.skipIf(sys.implementation.name != "cpython", "needs CPython type layout")
    @common.unittest.skipIf(hasattr(sys, "gettotalrefcount"), "a debug build asserts on this exporter")
    @common.unittest.skipIf(bool(sysconfig.get_config_var("Py_GIL_DISABLED")),
                            "type layout differs on free-threaded builds")
    def testArrayOfExporterFailingWithoutError(self):
        # An exporter that returns failure without setting an exception
        # breaks the buffer protocol.  It is a refusal with no reason to
        # report, and the result is the usual TypeError, not a SystemError.
        import ctypes

        class Broken:
            pass

        word = ctypes.sizeof(ctypes.c_void_p)
        # tp_name and tp_basicsize identify the layout before it is written to.
        tp_name = ctypes.c_char_p.from_address(id(Broken) + 3 * word).value
        tp_basicsize = ctypes.c_ssize_t.from_address(id(Broken) + 4 * word).value
        if tp_name != b"Broken" or tp_basicsize != Broken.__basicsize__:
            self.skipTest("unrecognised type object layout")
        # tp_as_buffer is the 21st field of a type object; the first field
        # of a PyBufferProcs is bf_getbuffer.
        as_buffer = ctypes.c_void_p.from_address(id(Broken) + 20 * word).value
        self.assertTrue(as_buffer)
        getbuffer = ctypes.PYFUNCTYPE(ctypes.c_int, ctypes.py_object, ctypes.c_void_p, ctypes.c_int)(
            lambda obj, view, flags: -1)
        # The type keeps pointing at the callback, so it must outlive the
        # test; the slot is also put back as it was.
        _keepAliveGetBuffer.append(getbuffer)
        slot = ctypes.c_void_p.from_address(as_buffer)
        original = slot.value
        slot.value = ctypes.cast(getbuffer, ctypes.c_void_p).value
        try:
            with self.assertRaises(TypeError) as cm:
                JArray.of(Broken())
            self.assertIn("buffer protocol for 'Broken' not supported", str(cm.exception))
            self.assertIsNone(cm.exception.__cause__)
            with self.assertRaises(TypeError):
                JArray.of(Broken(), JInt)
        finally:
            slot.value = original

    @common.requireNumpy
    def testArrayOfBoolean(self):
        self.checkArrayOf(JBoolean, np.bool_, 0, 1)

    @common.requireNumpy
    def testArrayOfByte(self):
        self.checkArrayOf(JByte, np.int8, -2**7, 2**7 - 1)

    @common.requireNumpy
    def testArrayOfShort(self):
        self.checkArrayOf(JShort, np.int16, -2**15, 2**15 - 1)

    @common.requireNumpy
    def testArrayOfInt(self):
        self.checkArrayOf(JInt, np.int32, -2**31, 2**31 - 1)

    @common.requireNumpy
    def testArrayOfLong(self):
        self.checkArrayOf(JLong, np.int64, -2**63, 2**63 - 1)

    @common.requireNumpy
    def testArrayOfFloat(self):
        self.checkArrayOf(JFloat, np.float32)

    @common.requireNumpy
    def testArrayOfDouble(self):
        self.checkArrayOf(JDouble, np.float64)

    @common.requireNumpy
    def testArrayOfBooleanCast(self):
        self.checkArrayOfCast(JBoolean, np.bool_)

    @common.requireNumpy
    def testArrayOfByteCast(self):
        self.checkArrayOfCast(JByte, np.int8)

    @common.requireNumpy
    def testArrayOfShortCast(self):
        self.checkArrayOfCast(JShort, np.int16)

    @common.requireNumpy
    def testArrayOfIntCast(self):
        self.checkArrayOfCast(JInt, np.int32)

    @common.requireNumpy
    def testArrayOfLongCast(self):
        self.checkArrayOfCast(JLong, np.int64)

    @common.requireNumpy
    def testArrayOfFloatCast(self):
        self.checkArrayOfCast(JFloat, np.float32)

    @common.requireNumpy
    def testArrayOfDoubleCast(self):
        self.checkArrayOfCast(JDouble, np.float64)

    @common.requireNumpy
    def testArrayOfExc(self):
        a = np.random.randint(0, 2 * 8 - 1, size=1, dtype=np.uint8)
        with self.assertRaises(TypeError):
            JArray.of(a)
        a = np.random.randint(0, 2 * 16 - 1, size=1, dtype=np.uint16)
        with self.assertRaises(TypeError):
            JArray.of(a)
        a = np.random.randint(0, 2 * 32 - 1, size=1, dtype=np.uint32)
        with self.assertRaises(TypeError):
            JArray.of(a)
        a = np.random.randint(0, 2 * 64 - 1, size=1, dtype=np.uint64)
        with self.assertRaises(TypeError):
            JArray.of(a)

    @common.requireInstrumentation
    def testArrayOfFaults(self):
        b = bytes([1, 2, 3])
        _jpype.fault("JPJavaFrame::assemble")
        with self.assertRaisesRegex(SystemError, "fault"):
            JArray.of(b, JInt)
        _jpype.fault("JPBooleanType::newMultiArray")
        with self.assertRaisesRegex(SystemError, "fault"):
            JArray.of(b, JBoolean)
        _jpype.fault("JPCharType::newMultiArray")
        with self.assertRaisesRegex(SystemError, "fault"):
            JArray.of(b, JChar)
        _jpype.fault("JPByteType::newMultiArray")
        with self.assertRaisesRegex(SystemError, "fault"):
            JArray.of(b, JByte)
        _jpype.fault("JPShortType::newMultiArray")
        with self.assertRaisesRegex(SystemError, "fault"):
            JArray.of(b, JShort)
        _jpype.fault("JPIntType::newMultiArray")
        with self.assertRaisesRegex(SystemError, "fault"):
            JArray.of(b, JInt)
        _jpype.fault("JPLongType::newMultiArray")
        with self.assertRaisesRegex(SystemError, "fault"):
            JArray.of(b, JLong)
        _jpype.fault("JPFloatType::newMultiArray")
        with self.assertRaisesRegex(SystemError, "fault"):
            JArray.of(b, JFloat)
        _jpype.fault("JPDoubleType::newMultiArray")
        with self.assertRaisesRegex(SystemError, "fault"):
            JArray.of(b, JDouble)

    def testJArrayDimTooBig(self):
        with self.assertRaises(ValueError):
            jpype.JArray(jpype.JInt, 10000)

    def testJArrayDimWrong(self):
        with self.assertRaises(TypeError):
            jpype.JArray(jpype.JInt, 1.5)

    def testJArrayArgs(self):
        with self.assertRaises(TypeError):
            jpype.JArray(jpype.JInt, 1, 'f')

    def testJArrayTypeBad(self):
        class John(object):
            pass
        with self.assertRaises(TypeError):
            jpype.JArray(John)

    @common.requireNumpy
    def testZeroArray(self):
        ls = []
        ja = JArray(JInt)(ls)
        self.assertEqual(len(ja), 0)
        na = np.array(ja)
        self.assertEqual(len(ja), 0)
        ja = JArray(JString)(ls)
        with self.assertRaisesRegex(BufferError, "not primitive array"):
            memoryview(ja)
        self.assertEqual(len(ja), 0)
        na = np.array(ja)
        self.assertEqual(len(ja), 0)
        ja = JArray(JInt, 2)([[], [1]])
        with self.assertRaisesRegex(BufferError, "not rectangular"):
            memoryview(ja)
        ja = JArray(JInt, 2)([[1], []])
        with self.assertRaisesRegex(BufferError, "not rectangular"):
            memoryview(ja)

    def testLengthProperty(self):
        ja = JArray(JInt)([1, 2, 3])
        self.assertEqual(ja.length, len(ja))

    def test2DArrayBuffer(self):
        # Rectangular 2D primitive array -> memoryview success path. Each
        # JPXXXType::copyElements/getBufferFormat is exercised once per
        # element type (the collection-constructor branch of JPArrayView,
        # native/common/jp_array.cpp) -- distinct from a 1D array's
        # memoryview (which uses getView/releaseView instead) and from the
        # ragged/zero-length error paths covered elsewhere in this file.
        for jtype in (JBoolean, JByte, JShort, JInt, JLong, JFloat, JDouble):
            ja = JArray(jtype, 2)([[1, 2], [3, 4]])
            m = memoryview(ja)
            self.assertEqual(m.ndim, 2)
            del m
        # JChar's setArrayRange takes str-length-1 items, not plain ints.
        ja = JArray(JChar, 2)([['a', 'b'], ['c', 'd']])
        m = memoryview(ja)
        self.assertEqual(m.ndim, 2)
        del m

    def test1DArrayBuffer(self):
        # 1D primitive array -> memoryview success path for every element
        # type (JPXXXType::getView/releaseView/getBufferFormat/getItemSize).
        # test_buffer.py's testToMemoryview only exercises JInt.
        for jtype in (JBoolean, JByte, JShort, JInt, JLong, JFloat, JDouble):
            ja = JArray(jtype)([1, 2, 3, 4])
            m = memoryview(ja)
            self.assertEqual(len(m), 4)
            del m
        ja = JArray(JChar)(['a', 'b', 'c', 'd'])
        m = memoryview(ja)
        self.assertEqual(len(m), 4)
        del m

    def testArraySetItemAllTypes(self):
        # Single-index element assignment (setArrayItem, distinct from the
        # slice-assignment path setArrayRange covers) for every primitive
        # type -- boolean/char had no leak-target coverage of this at all,
        # int/short/long only via their own per-type testArraySetOutOfBounds.
        for jtype, value in ((JBoolean, True), (JByte, 5), (JShort, 5),
                             (JInt, 5), (JLong, 5), (JFloat, 5.0),
                             (JDouble, 5.0)):
            ja = JArray(jtype)(3)
            ja[1] = value
            self.assertEqual(ja[1], value)
        ja = JArray(JChar)(3)
        ja[1] = 'x'
        self.assertEqual(ja[1], 'x')

    def testShortcut(self):
        # Test for odd bug introduced in 1.0.0
        # This is unlikely to be reintroduced, but we can check anyway.
        # The class of when created using the shortcut should always match the type created using the old method

        # Check primitives
        self.assertEqual(JBoolean[5].getClass(), JArray(JBoolean)(5).getClass())
        self.assertEqual(JChar[5].getClass(), JArray(JChar)(5).getClass())
        self.assertEqual(JByte[5].getClass(), JArray(JByte)(5).getClass())
        self.assertEqual(JShort[5].getClass(), JArray(JShort)(5).getClass())
        self.assertEqual(JInt[5].getClass(), JArray(JInt)(5).getClass())
        self.assertEqual(JFloat[5].getClass(), JArray(JFloat)(5).getClass())
        self.assertEqual(JDouble[5].getClass(), JArray(JDouble)(5).getClass())

        # Check Objects
        self.assertEqual(JString[5].getClass(), JArray(JString)(5).getClass())
        self.assertEqual(JObject[5].getClass(), JArray(JObject)(5).getClass())
        self.assertEqual(JClass[5].getClass(), JArray(JClass)(5).getClass())

        # Test multidimensional
        self.assertEqual(JDouble[5, 5].getClass(), JArray(JDouble, 2)(5).getClass())
        self.assertEqual(JObject[5, 5].getClass(), JArray(JObject, 2)(5).getClass())

    def testJArrayIndex(self):
        with self.assertRaises(TypeError):
            jpype.JArray[10]

    def testJArrayGeneric(self):
        self.assertEqual(type(JObject[1]), JArray[JObject])

    def testJArrayGeneric_Init(self):
        Arrays = JClass("java.util.Arrays")
        self.assertTrue(Arrays.equals(JObject[0], JArray[JObject](0)))

    def testJArrayInvalidGeneric(self):
        with self.assertRaises(TypeError):
            jpype.JArray[object]

    def testJArrayGenericJClass(self):
        self.assertEqual(type(JClass[0]), JArray[JClass])

    def testJArrayJavaClass(self):
        self.assertEqual(type(JObject[0]), JArray[JObject.class_])

    def testJArrayProtocol(self):
        from collections.abc import Sequence
        a = jpype.JInt[5]
        self.assertTrue(isinstance(a, Sequence))

    def testJArrayConcat(self):
        a = jpype.JInt[5]
        with self.assertRaises(TypeError):
            b = a + a

    def testJArrayRepeat(self):
        a = jpype.JInt[5]
        with self.assertRaises(TypeError):
            b = a * 3

    @common.requireNumpy
    def testNumpyBool2dArray(self):
        """Regression test for numpy 2.3"""
        np_array = np.array([[True, False], [False, True]])
        bool_2d = JArray(JBoolean, dims=2)(np_array)
        np.testing.assert_array_equal(np_array, bool_2d)


class ArrayBoundsTestCase(common.JPypeTestCase):

    def testSliceOf2dBuffer(self):
        # The buffer of a slice of a 2-D array was read one slice-start too
        # far along, giving shifted values and reading past the copy.
        a = JArray(JInt, 2)([[1, 2], [3, 4], [5, 6], [7, 8]])
        self.assertEqual(memoryview(a[1:]).cast("B").cast("i").tolist(),
                         [3, 4, 5, 6, 7, 8])
        self.assertEqual(memoryview(a[2:3]).cast("B").cast("i").tolist(),
                         [5, 6])
        self.assertEqual(memoryview(a[::2]).cast("B").cast("i").tolist(),
                         [1, 2, 5, 6])

    @common.requireNumpy
    def testSliceOf2dNumpy(self):
        a = JArray(JDouble, 2)([[1, 2], [3, 4], [5, 6]])
        self.assertEqual(np.asarray(a[1:]).tolist(), [[3, 4], [5, 6]])
        self.assertEqual(np.asarray(a[-1:]).tolist(), [[5, 6]])

    def testIndexBeyondInt(self):
        # A Python index that doesn't fit a Java int used to wrap around.
        a = JArray(JInt)([10, 20, 30])
        for i in (2**32, 2**32 + 1, -2**32, 2**31, -2**31 - 1):
            with self.assertRaises(IndexError):
                a[i]
            with self.assertRaises(IndexError):
                a[i] = 99
        self.assertEqual(list(a), [10, 20, 30])
        o = JArray(JObject)([1, 2])
        with self.assertRaises(IndexError):
            o[2**32]

    def testSizeBeyondInt(self):
        # String[2**32 + 3] used to make an array of length 3.
        String = JClass("java.lang.String")
        for n in (2**32 + 3, 2**31, 2**70):
            with self.assertRaises(ValueError):
                String[n]
            with self.assertRaises(ValueError):
                String[n, 2]
        self.assertEqual(len(String[3]), 3)
        self.assertEqual(len(String[2, 3]), 2)

    def testHugeSliceStep(self):
        # A step beyond a Java int wrapped around; 2**32 became 0 and
        # divided by zero.
        a = JArray(JInt)([10, 20, 30])
        self.assertEqual(list(a[::2**32]), [10])
        self.assertEqual(list(a[::2**32 + 1]), [10])
        self.assertEqual(list(a[::-(2**32 + 1)]), [30])
        self.assertEqual(list(a[::2**31]), [10])
        self.assertEqual(list(a[::-2**31]), [30])
        self.assertEqual(list(a[::2**63 - 1]), [10])
        a[::2**32] = [9]
        self.assertEqual(list(a), [9, 20, 30])

    def testHugeNegativeSize(self):
        String = JClass("java.lang.String")
        with self.assertRaises(ValueError):
            String[-2**32 + 3]

    @common.requireNumpy
    def testBufferShapeBeyondInt(self):
        # A numpy dimension beyond a Java int was truncated; a broadcast
        # array then wrote billions of elements into a short Java array.
        with self.assertRaises(ValueError):
            JArray.of(np.broadcast_to(np.int32(7), (2**32 + 2,)))
        with self.assertRaises(ValueError):
            JArray.of(np.zeros((2**32 + 1, 0), np.int32))


class ArrayFromCtypesTestCase(common.JPypeTestCase):
    # A ctypes array exports a buffer without strides, which means C
    # contiguous.

    def cases(self):
        import ctypes
        return [
            (JBoolean, ctypes.c_bool, [True, False, True]),
            (JByte, ctypes.c_int8, [1, -2, 3]),
            (JShort, ctypes.c_int16, [1, -2, 3]),
            (JInt, ctypes.c_int32, [1, -2, 3]),
            (JLong, ctypes.c_int64, [1, -2, 3]),
            (JFloat, ctypes.c_float, [1.5, -2.5, 3.5]),
            (JDouble, ctypes.c_double, [1.5, -2.5, 3.5]),
        ]

    def testConstruct(self):
        for jtype, ctype, values in self.cases():
            with self.subTest(jtype=jtype):
                a = JArray(jtype)((ctype * 3)(*values))
                self.assertEqual(list(a), values)

    def testSliceAssign(self):
        for jtype, ctype, values in self.cases():
            with self.subTest(jtype=jtype):
                a = JArray(jtype)(5)
                a[1:4] = (ctype * 3)(*values)
                self.assertEqual(list(a[1:4]), values)

    def testMultiDimensional(self):
        import ctypes
        c = ((ctypes.c_int32 * 2) * 3)((1, 2), (3, 4), (5, 6))
        a = JArray(JInt, 2)(c)
        self.assertEqual([list(r) for r in a], [[1, 2], [3, 4], [5, 6]])

    def testCallArgument(self):
        import ctypes
        buf = JClass("java.nio.IntBuffer").wrap((ctypes.c_int32 * 3)(1, 2, 3))
        self.assertEqual(list(buf.array()), [1, 2, 3])
