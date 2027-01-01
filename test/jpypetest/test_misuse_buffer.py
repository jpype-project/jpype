# *****************************************************************************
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
""" Buffers of unusual shape convert correctly or raise, and never crash. """
import ctypes
import subprocess
import sys
import jpype
from jpype.types import *
import common

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]


def _empty(ctype, *shape):
    """ A zero-length buffer of the given shape, built without numpy.

    ctypes arrays export their nested shape, and unlike memoryview.cast they
    may contain a zero-length axis.
    """
    for n in reversed(shape):
        ctype = ctype * n
    return ctype()


class ZeroDimensionalTestCase(common.JPypeTestCase):

    def testMemoryview(self):
        view = memoryview(b"\x05\x00\x00\x00").cast("i", shape=[])
        self.assertEqual(view.ndim, 0)
        with self.assertRaises(TypeError):
            JArray.of(view)

    @common.unittest.skipIf(np is None, "numpy required")
    def testNumpy(self):
        with self.assertRaises(TypeError):
            JArray.of(np.array(5))
        with self.assertRaises(TypeError):
            JArray.of(np.array(5.0))


class EmptyShapeTestCase(common.JPypeTestCase):
    """ A zero-length axis converts to an empty array of the right shape. """

    def testEmptyRows(self):
        arr = JArray.of(_empty(ctypes.c_int, 0, 3), JInt)
        self.assertEqual(len(arr), 0)
        self.assertEqual(str(arr.getClass().getName()), "[[I")

    def testEmptyMiddleAxis(self):
        arr = JArray.of(_empty(ctypes.c_int, 2, 0, 3), JInt)
        self.assertEqual(len(arr), 2)
        self.assertEqual(len(arr[0]), 0)
        self.assertEqual(len(arr[1]), 0)
        self.assertEqual(str(arr.getClass().getName()), "[[[I")

    def testEmptyColumns(self):
        arr = JArray.of(_empty(ctypes.c_double, 3, 0), JDouble)
        self.assertEqual(len(arr), 3)
        self.assertEqual(len(arr[0]), 0)
        self.assertEqual(str(arr.getClass().getName()), "[[D")

    def testNonEmptyUnaffected(self):
        arr = JArray.of(memoryview(bytes(range(24))).cast("i", shape=[2, 3]))
        expected = memoryview(bytes(range(24))).cast("i", shape=[2, 3]).tolist()
        self.assertEqual([list(r) for r in arr], expected)

    @common.unittest.skipIf(np is None, "numpy required")
    def testNumpy(self):
        self.assertEqual(len(JArray.of(np.zeros((0, 3), dtype="i4"))), 0)
        arr = JArray.of(np.zeros((2, 0, 3), dtype="f8"))
        self.assertEqual(len(arr), 2)
        self.assertEqual(len(arr[0]), 0)


# Child process for ArrayNoMemoryTestCase.  The limit leaves room for small
# allocations, but not for a copy of the array or the string.
_NO_MEMORY_SCRIPT = """
import os, resource, sys
import jpype
from jpype.types import *

resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
SIZE = 64 << 20
jpype.startJVM("-Xmx256m", "-XX:-CreateCoredumpOnCrash", convertStrings=False)


def attempt(name, action):
    with open("/proc/self/statm") as f:
        used = int(f.read().split()[0]) * os.sysconf("SC_PAGE_SIZE")
    old = resource.getrlimit(resource.RLIMIT_AS)
    resource.setrlimit(resource.RLIMIT_AS, (used + SIZE // 2, old[1]))
    try:
        action()
        result = "no error"
    except BaseException as ex:
        result = type(ex).__name__
    finally:
        resource.setrlimit(resource.RLIMIT_AS, old)
    print(name, result, flush=True)


if sys.argv[1] == "str":
    text = JString("x" * 1024).repeat(SIZE // 1024)
    attempt("str", lambda: str(text))
elif sys.argv[1] == "rows":
    array = JByte[64, SIZE // 64]
    attempt("rows", lambda: memoryview(array))
    print("then", memoryview(array).nbytes == SIZE, flush=True)
elif sys.argv[1] == "of":
    array = JArray(JInt)(SIZE // 4)
    attempt("of", lambda: jpype.JArray.of(array, JInt))
else:
    jtype = getattr(jpype.types, sys.argv[1])
    itemsize = int(sys.argv[2])
    array = JArray(jtype)(SIZE // itemsize)
    attempt(sys.argv[1], lambda: memoryview(array))
    view = memoryview(array)
    print("then", view.nbytes == SIZE, flush=True)
"""


# Child process for ArrayNoMemoryTestCase.  Some JVMs leave a Java exception
# behind when they return null, so this replaces the JNI function of each case
# by one that does.  The numbers are the positions in the JNI function table.
_PENDING_SCRIPT = """
import ctypes
import jpype
from jpype.types import *

jpype.startJVM("-XX:-CreateCoredumpOnCrash", convertStrings=False)
Ptr = ctypes.c_void_p
vm, env, count = Ptr(), Ptr(), ctypes.c_int()
ctypes.CDLL(jpype.getDefaultJVMPath()).JNI_GetCreatedJavaVMs(
    ctypes.byref(vm), 1, ctypes.byref(count))


def table(interface):
    return ctypes.cast(interface, ctypes.POINTER(ctypes.POINTER(Ptr)))[0]


GetEnv = ctypes.CFUNCTYPE(ctypes.c_int, Ptr, Ptr, ctypes.c_int)(table(vm)[6])
GetEnv(vm, ctypes.byref(env), 0x00010008)
jni = table(env)
FindClass = ctypes.CFUNCTYPE(Ptr, Ptr, ctypes.c_char_p)(jni[6])
ThrowNew = ctypes.CFUNCTYPE(ctypes.c_int, Ptr, Ptr, ctypes.c_char_p)(jni[14])


def attempt(name, index, exception, action):
    original = jni[index]

    @ctypes.CFUNCTYPE(Ptr, Ptr, Ptr, Ptr)
    def fail(env, obj, copied):
        jni[index] = original
        ThrowNew(env, FindClass(env, exception), b"the text")
        return None

    jni[index] = ctypes.cast(fail, Ptr).value
    try:
        action()
        result = "no error"
    except BaseException as ex:
        result = "%s: %s" % (type(ex).__name__, ex)
    finally:
        jni[index] = original
    print(name, result, flush=True)


full = b"java/lang/OutOfMemoryError"
other = b"java/lang/IllegalStateException"
array = JArray(JInt)([1, 2, 3])
text = JString("abc")
attempt("view", 187, full, lambda: memoryview(array))
attempt("str", 169, full, lambda: str(text))
attempt("of", 222, full, lambda: jpype.JArray.of(bytearray(3), JByte))
attempt("view", 187, other, lambda: memoryview(array))
attempt("str", 169, other, lambda: str(JString("def")))
attempt("of", 222, other, lambda: jpype.JArray.of(bytearray(3), JByte))
print("then", memoryview(array).nbytes, str(text), flush=True)
"""


# Child process for ArrayNoMemoryTestCase: a full Java heap.  The list of the
# rows that the view needs is larger than any space that is left.
_FULL_HEAP_SCRIPT = """
import jpype
from jpype.types import *

jpype.startJVM("-Xmx32m", "-XX:-CreateCoredumpOnCrash")
OutOfMemoryError = jpype.JClass("java.lang.OutOfMemoryError")
array = JInt[200000, 1]
hold = []
for size in (1 << 20, 1 << 16):
    try:
        while True:
            hold.append(JArray(JByte)(size))
    except OutOfMemoryError:
        pass
try:
    memoryview(array)
    result = "no error"
except BaseException as ex:
    result = type(ex).__name__
hold.clear()
print("rows", result, flush=True)
"""


@common.unittest.skipUnless(sys.platform == "linux", "limits the address space as on Linux")
class ArrayNoMemoryTestCase(common.unittest.TestCase):
    """The JVM returns null when it has no memory to copy an array or a
    string.  That is a MemoryError; using the null ends the process."""

    def run_child(self, *args, script=_NO_MEMORY_SCRIPT):
        p = subprocess.run([sys.executable, "-c", script] + list(args),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout.split("\n")

    def testView(self):
        for name, size in (("JBoolean", 1), ("JByte", 1), ("JChar", 2), ("JShort", 2),
                           ("JInt", 4), ("JLong", 8), ("JFloat", 4), ("JDouble", 8)):
            with self.subTest(jtype=name):
                out = self.run_child(name, str(size))
                self.assertEqual(out[:2], [name + " MemoryError", "then True"])

    def testViewOfRows(self):
        # The rows are copied into one block that JPype allocates.
        self.assertEqual(self.run_child("rows")[:2], ["rows MemoryError", "then True"])

    def testString(self):
        self.assertEqual(self.run_child("str")[0], "str MemoryError")

    def testArrayOf(self):
        # The buffer is asked for in several formats; this is no refusal.
        self.assertEqual(self.run_child("of")[0], "of MemoryError")

    def testPendingException(self):
        memory = "MemoryError: The JVM has no memory for a copy: the text"
        other = "java.lang.IllegalStateException: java.lang.IllegalStateException: the text"
        out = self.run_child(script=_PENDING_SCRIPT)
        self.assertEqual(out[:3], ["view " + memory, "str " + memory, "of " + memory])
        # Any other Java exception stays what it is.
        self.assertEqual(out[3:6], ["view BufferError: Java array view failed",
                                    "str " + other, "of " + other])
        self.assertEqual(out[6], "then 12 abc")

    def testViewOfRowsFullHeap(self):
        self.assertEqual(self.run_child(script=_FULL_HEAP_SCRIPT)[0], "rows MemoryError")
