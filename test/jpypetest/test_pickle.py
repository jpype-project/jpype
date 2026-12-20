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
import io
import os
import pickle
import sys
import tempfile

import common
import jpype
from jpype import java
from jpype.pickle import JPickler, JUnpickler


def _newPickleFile():
    fd, name = tempfile.mkstemp(suffix=".pic")
    os.close(fd)
    return name


def dump(fname):
    with open(fname, "rb") as fd:
        data = fd.read()
    out = ["%02x" % i for i in data]
    print("Pickle fail", " ".join(out), file=sys.stderr)


class PickleTestCase(common.JPypeTestCase):
    # Every parallel copy of a test body runs on its own thread but shares
    # the TestCase instance, so a single fixed file name would be clobbered.
    # perThread gives each one a private temporary file instead.
    filename = common.perThread(_newPickleFile)

    def tearDown(self):
        for name in self.__dict__.get("_perthread_filename", {}).values():
            try:
                os.unlink(name)
            except OSError:
                pass

    def testString(self):
        try:
            s = java.lang.String("test")
            with open(self.filename, "wb") as fd:
                JPickler(fd).dump(s)
            with open(self.filename, "rb") as fd:
                s2 = JUnpickler(fd).load()
        except pickle.UnpicklingError:
            dump(self.filename)
        self.assertEqual(s, s2)

    def testString2(self):
        try:
            s1 = java.lang.String("test1")
            s2 = java.lang.String("test2")
            with open(self.filename, "wb") as fd:
                pickler = JPickler(fd)
                pickler.dump(s1)
                pickler.dump(s2)
            with open(self.filename, "rb") as fd:
                unpickler = JUnpickler(fd)
                s1_ = unpickler.load()
                s2_ = unpickler.load()

            self.assertEqual(s1, s1_)
            self.assertEqual(s2, s2_)
        except pickle.UnpicklingError:
            dump(self.filename)

    def testList(self):
        s = java.util.ArrayList()
        s.add("test")
        s.add("this")
        try:
            with open(self.filename, "wb") as fd:
                JPickler(fd).dump(s)
            with open(self.filename, "rb") as fd:
                s2 = JUnpickler(fd).load()
        except pickle.UnpicklingError:
            dump(self.filename)
        self.assertEqual(s2.get(0), "test")
        self.assertEqual(s2.get(1), "this")

    def testMixed(self):
        d = {"array": java.util.ArrayList(),
             "string": java.lang.String("food")}
        try:
            with open(self.filename, "wb") as fd:
                JPickler(fd).dump(d)
            with open(self.filename, "rb") as fd:
                d2 = JUnpickler(fd).load()
        except pickle.UnpicklingError:
            dump(self.filename)
        self.assertEqual(d2['string'], "food")
        self.assertIsInstance(d2['array'], java.util.ArrayList)

    def testMultiObject(self):
        """Regression test for https://github.com/jpype-project/jpype/issues/1201

        Issue occurs when a python object contains multiple java objects above
        a certain size. The issue occurs because of a buffer overflow in
        ``native/java/org/jpype/pickle/ByteBufferInputStream.java``.
        """
        JString = jpype.JClass("java.lang.String")
        composite_object = {"a": JString('A' * 512), "b": JString('B' * 512)}

        with open(self.filename, "wb") as fd:
            JPickler(fd).dump(composite_object)

        with open(self.filename, "rb") as fd:
            loaded_object = JUnpickler(fd).load()
        
        assert loaded_object['a'] == str(composite_object['a'])
        assert loaded_object['b'] == str(composite_object['b'])

    def testByteBufferInputStream(self):
        JByteBufferInputStream = jpype.JClass("org.jpype.pickle.ByteBufferInputStream")
        stream = JByteBufferInputStream()
        bb = jpype.JClass("java.nio.ByteBuffer").allocate(10)
        stream.put(b"abc")
        stream.put(b"def")

        assert stream.read() == ord('a')
        assert stream.read(bb.array()) == 5
        assert bytes(bb.array()) == b'bcdef\x00\x00\x00\x00\x00'

    def testFail(self):
        s = java.lang.Object()
        with self.assertRaises(java.io.NotSerializableException):
            with open(self.filename, "wb") as fd:
                JPickler(fd).dump(s)

    def _roundTrip(self, write):
        buf = io.BytesIO()
        pickler = JPickler(buf)
        write(pickler)
        buf.seek(0)
        return JUnpickler(buf)

    def testRedumpAfterClearMemo(self):
        # Without clear_memo, Java stores the second dump as a reference to
        # the first copy; after it, the object is written with its new state.
        lst = java.util.ArrayList()
        lst.add("a")

        def write(pickler):
            pickler.dump(lst)
            lst.add("b")
            pickler.clear_memo()
            pickler.dump(lst)
        unpickler = self._roundTrip(write)
        self.assertEqual(list(unpickler.load()), ["a"])
        self.assertEqual(list(unpickler.load()), ["a", "b"])

    def testRedumpKeepsSharingWithoutClearMemo(self):
        # Without clear_memo the second dump refers back to the first copy,
        # so both loads give the same object.
        lst = java.util.ArrayList()
        lst.add("a")

        def write(pickler):
            pickler.dump(lst)
            pickler.dump(lst)
        unpickler = self._roundTrip(write)
        first = unpickler.load()
        second = unpickler.load()
        identity = java.lang.System.identityHashCode
        self.assertEqual(identity(first), identity(second))

    def testSharedReferenceWithinOneDump(self):
        # Two Java objects in one pickle that share a third still share it
        # after loading.
        inner = java.util.ArrayList()
        a = java.util.ArrayList()
        b = java.util.ArrayList()
        a.add(inner)
        b.add(inner)

        def write(pickler):
            pickler.dump([a, b])
        a2, b2 = self._roundTrip(write).load()
        a2.get(0).add("x")
        self.assertEqual(list(b2.get(0)), ["x"])

    def testClearMemoBeforeAnyJavaObject(self):
        def write(pickler):
            pickler.clear_memo()
            pickler.dump(java.lang.String("x"))
            pickler.clear_memo()
            pickler.clear_memo()
            pickler.dump(java.lang.String("y"))
        unpickler = self._roundTrip(write)
        self.assertEqual(unpickler.load(), "x")
        self.assertEqual(unpickler.load(), "y")

    def testDumpAfterFailure(self):
        # A dump that fails leaves nothing behind: what was dumped before and
        # after it still loads, including a Java object referring to one
        # dumped before the failure.
        lst = java.util.ArrayList()
        lst.add("a")

        def write(pickler):
            pickler.dump(lst)
            with self.assertRaises(java.io.NotSerializableException):
                pickler.dump(java.lang.Thread())
            pickler.dump(java.lang.String("after"))
            pickler.dump(java.util.Collections.singletonList(lst))
        unpickler = self._roundTrip(write)
        self.assertEqual(list(unpickler.load()), ["a"])
        self.assertEqual(unpickler.load(), "after")
        self.assertEqual([list(x) for x in unpickler.load()], [["a"]])

    def testDumpAfterPartlyPackedFailure(self):
        # A dump that fails after packing other Java objects: Python drops
        # them, and later dumps still load, whether or not a dump had
        # succeeded before.
        Thread = java.lang.Thread
        for first in (False, True):
            with self.subTest(first=first):
                lst = java.util.ArrayList()
                lst.add("a")

                def write(pickler):
                    if not first:
                        pickler.dump(java.lang.String("before"))
                    with self.assertRaises(java.io.NotSerializableException):
                        pickler.dump([lst, Thread()])
                    with self.assertRaises(Exception):
                        pickler.dump([java.util.HashMap(), lambda: 0])
                    pickler.dump(lst)
                    pickler.dump(java.util.Collections.singletonList(lst))
                unpickler = self._roundTrip(write)
                if not first:
                    self.assertEqual(unpickler.load(), "before")
                self.assertEqual(list(unpickler.load()), ["a"])
                self.assertEqual([list(x) for x in unpickler.load()], [["a"]])

    def testDecoderDefaultLookup(self):
        # Without a class loader (as on Android) the decoder uses
        # ObjectInputStream's own lookup.
        Encoder = jpype.JClass("org.jpype.pickle.Encoder")
        Decoder = jpype.JClass("org.jpype.pickle.Decoder")
        Item = jpype.JClass("jpype.serial.SerializationTest")
        for decoder in (Decoder(), Decoder(None)):
            # A test class: the boot class loader would not find it.
            data = Encoder().pack(Item())
            self.assertIsInstance(decoder.unpack(data), Item)

    def testPrimitiveClass(self):
        # Class.forName() does not take primitive type names, so the class
        # loader cannot find int.class; the default lookup does.
        lst = java.util.ArrayList()
        lst.add(java.lang.Integer.TYPE)
        unpickler = self._roundTrip(lambda pickler: pickler.dump(lst))
        self.assertEqual(unpickler.load().get(0), java.lang.Integer.TYPE)

    def testClassAddedAfterStart(self):
        # A class from a path added with addClassPath() after the JVM
        # started is found when loading.
        import pathlib
        import tempfile
        try:
            compiler = jpype.JClass("javax.tools.ToolProvider").getSystemJavaCompiler()
        except Exception:
            compiler = None
        if compiler is None:
            self.skipTest("no system Java compiler")
        with tempfile.TemporaryDirectory() as d:
            src = pathlib.Path(d) / "latepickle" / "Item.java"
            src.parent.mkdir()
            src.write_text("package latepickle;\n"
                           "public class Item implements java.io.Serializable {\n"
                           "  public int value = 7;\n"
                           "}\n")
            out = pathlib.Path(d) / "classes"
            out.mkdir()
            rc = compiler.run(None, None, None, jpype.JArray(jpype.JString)(
                [str(src), "-d", str(out)]))
            self.assertEqual(rc, 0)
            jpype.addClassPath(out.absolute())
            item = jpype.JClass("latepickle.Item")()
            item.value = 9
            unpickler = self._roundTrip(lambda pickler: pickler.dump(item))
            self.assertEqual(unpickler.load().value, 9)
