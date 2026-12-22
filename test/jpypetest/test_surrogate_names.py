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
"""Unpaired UTF-16 surrogates in Java names (legal in class files and in
StackTraceElement) must not make a class unloadable or drop traceback frames.
"""
import pathlib
import shutil
import tempfile
import traceback
import unittest

import jpype
from jpype.types import *
import common
import subrun


def _jstr(s):
    # Built from a char[] so the lone surrogate survives the trip into Java.
    return JClass("java.lang.String")(JArray(JChar)(list(s)))


class SurrogateNamesTestCase(common.JPypeTestCase):

    def _throwWithFrames(self, names):
        ex = JClass("java.lang.RuntimeException")("boom")
        STE = JClass("java.lang.StackTraceElement")
        ex.setStackTrace(JArray(STE)(
            [STE("Outer", n, "Outer.java", i + 1) for i, n in enumerate(names)]))
        return ex

    def _frames(self, names):
        Supplier = JClass("java.util.function.Supplier")
        Optional = JClass("java.util.Optional")
        with self.assertRaises(JClass("java.lang.RuntimeException")) as cm:
            Optional.empty().orElseThrow(
                Supplier @ (lambda: self._throwWithFrames(names)))
        tb = cm.exception.__cause__.__traceback__
        return [f.name for f in traceback.extract_tb(tb)]

    def testFramesBaseline(self):
        self.assertEqual(self._frames(["a", "b", "c", "d"]),
                         ["Outer.d", "Outer.c", "Outer.b", "Outer.a"])

    def testBadFrameKeepsOthers(self):
        bad = r"\ud83dX"
        self.assertEqual(self._frames([_jstr("a\ud83dX"), "b", "c", "d"]),
                         ["Outer.d", "Outer.c", "Outer.b", "Outer.a" + bad])
        self.assertEqual(self._frames(["a", "b", _jstr("c\ud83dX"), "d"]),
                         ["Outer.d", "Outer.c" + bad, "Outer.b", "Outer.a"])
        self.assertEqual(self._frames(["a", "b", "c", _jstr("d\ud83dX")]),
                         ["Outer.d" + bad, "Outer.c", "Outer.b", "Outer.a"])

    def testExceptionMessageWithSurrogate(self):
        # Converting this exception used to abort the process with
        # "Fatal error in exception handling".
        NFE = JClass("java.lang.NumberFormatException")
        with self.assertRaises(NFE) as cm:
            JClass("java.lang.Integer").parseInt(_jstr("\ud83dX"))
        self.assertIn("\ud83dX", str(cm.exception))
        # The message is an ordinary Java string, so converting it with
        # str() is strict and rejects the unpaired surrogate.
        with self.assertRaises(UnicodeDecodeError):
            str(cm.exception.getMessage())
        # Formatting the traceback must not fail on the message either.
        text = "".join(traceback.format_exception(
            type(cm.exception), cm.exception, cm.exception.__traceback__))
        self.assertIn("NumberFormatException", text)

    def compile(self, name, source):
        """ Compile source with the running JVM's own compiler, so the class
        file is one this JVM can load whatever javac is on PATH. """
        compiler = JClass("javax.tools.ToolProvider").getSystemJavaCompiler()
        if compiler is None:
            self.skipTest("no system Java compiler")
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        src = tmp / (name + ".java")
        src.write_text(source, encoding="utf-8")
        rc = compiler.run(None, None, None, JArray(JString)(
            ["-encoding", "UTF-8", "-d", str(tmp), str(src)]))
        self.assertEqual(rc, 0)
        return tmp

    def surrogateClass(self, name, source):
        """ Compile source, whose method is named m followed by a CJK
        character, and load it with that character replaced by an unpaired
        surrogate (legal in a class file, not in Java source). """
        tmp = self.compile(name, source)
        # Same length in modified UTF-8, so the class file stays valid.
        cls = tmp / (name + ".class")
        data = cls.read_bytes()
        self.assertIn("\u4e2d".encode(), data)
        cls.write_bytes(data.replace("\u4e2d".encode(), b"\xed\xa0\xbd"))
        url = JClass("java.io.File")(str(tmp)).toURI().toURL()
        loader = JClass("java.net.URLClassLoader")(JArray(JClass("java.net.URL"))([url]))
        return JClass(name, loader=loader)

    def testClassWithSurrogateMethodName(self):
        C = self.surrogateClass("SurrogateName", (
            "public class SurrogateName {\n"
            "  public static int m\\u4e2d() { return 7; }\n"
            "  public static int other() { return 3; }\n"
            "}\n"))
        # One bad member does not hide the rest of the class.
        self.assertEqual(C.other(), 3)
        self.assertEqual(getattr(C, "m\ud83d")(), 7)

    def testSurrogateMethodOverloadError(self):
        C = self.surrogateClass("SurrogateArgs", (
            "public class SurrogateArgs {\n"
            "  public static int m\\u4e2d(int x) { return x; }\n"
            "}\n"))
        # The message names the method, so it carries the surrogate; it must
        # still be the TypeError a bad call gets, not a decoding error.
        with self.assertRaises(TypeError) as cm:
            getattr(C, "m\ud83d")("not an int")
        self.assertIn("m\ud83d", str(cm.exception))

    def testSetAttributeWithSurrogateName(self):
        C = self.surrogateClass("SurrogateSet", (
            "public class SurrogateSet {\n"
            "  public static int m\\u4e2d() { return 1; }\n"
            "}\n"))
        # A name that is not a field used to crash formatting the error.
        with self.assertRaises(AttributeError):
            setattr(C, "x\ud83d", 1)

    def testProxyImplementsSurrogateMethodName(self):
        I = self.surrogateClass("SurrogateIface", (
            "public interface SurrogateIface {\n"
            "  int m\\u4e2d();\n"
            "}\n"))
        proxy = jpype.JProxy(I, dict={"m\ud83d": lambda: 5})
        method = I.class_.getMethods()[0]
        self.assertEqual(method.invoke(proxy), 5)

    def methodWithSurrogateName(self):
        C = self.surrogateClass("SurrogateSpell", (
            "public class SurrogateSpell {\n"
            "  public static int m\\u4e2d(int x) { return x; }\n"
            "}\n"))
        return C, getattr(C, "m\ud83d")

    # A Java name reaches Python through several attributes.  Each must carry
    # the exact name that __name__ does, never U+FFFD and never an error.

    def testMethodNameAttribute(self):
        C, m = self.methodWithSurrogateName()
        self.assertEqual(m.__name__, "m\ud83d")

    def testMethodRepr(self):
        C, m = self.methodWithSurrogateName()
        self.assertEqual(repr(m), "<java method 'm\ud83d' of 'SurrogateSpell'>")

    def testMethodStr(self):
        C, m = self.methodWithSurrogateName()
        self.assertEqual(str(m), "SurrogateSpell.m\ud83d")

    def testMethodQualName(self):
        C, m = self.methodWithSurrogateName()
        self.assertEqual(m.__qualname__, "SurrogateSpell.m\ud83d")

    def testMethodDoc(self):
        C, m = self.methodWithSurrogateName()
        doc = m.__doc__
        self.assertIn("m\ud83d", doc)
        self.assertNotIn("\ufffd", doc)

    def fieldClass(self):
        return self.surrogateClass("SurrogateField", (
            "public class SurrogateField {\n"
            "  public static int f\\u4e2d = 11;\n"
            "  public int g\\u4e2d = 5;\n"
            "}\n"))

    def testFieldRepr(self):
        C = self.fieldClass()
        f = C.__dict__["f\ud83d"]
        self.assertEqual(repr(f), "<java field 'f\ud83d' of 'SurrogateField'>")

    def testFieldWrongInstanceError(self):
        # The error for a field used on the wrong object names the field.
        C = self.fieldClass()
        g = C.__dict__["g\ud83d"]
        with self.assertRaises(TypeError) as cm:
            g.__get__(JClass("java.lang.Object")(), C)
        self.assertIn("g\ud83d", str(cm.exception))

    def testFieldDeleteError(self):
        C = self.fieldClass()
        g = C.__dict__["g\ud83d"]
        with self.assertRaises(AttributeError) as cm:
            g.__delete__(C())
        self.assertIn("g\ud83d", str(cm.exception))

    def classWithSurrogateName(self):
        """ Define class K followed by a CJK character, with that character
        replaced by an unpaired surrogate, and return its wrapper. """
        tmp = self.compile("K\u4e2d", (
            "public class K\\u4e2d {\n"
            "  public static int one() { return 1; }\n"
            "  public static int f = 2;\n"
            "}\n"))
        loaderSrc = self.compile("DefLoader", (
            "public class DefLoader extends ClassLoader {\n"
            "  public Class<?> define(byte[] b) {\n"
            "    return defineClass(null, b, 0, b.length);\n"
            "  }\n"
            "}\n"))
        data = (tmp / "K\u4e2d.class").read_bytes()
        self.assertIn("\u4e2d".encode(), data)
        data = data.replace("\u4e2d".encode(), b"\xed\xa0\xbd")
        url = JClass("java.io.File")(str(loaderSrc)).toURI().toURL()
        loader = JClass("java.net.URLClassLoader")(JArray(JClass("java.net.URL"))([url]))
        defLoader = JClass("DefLoader", loader=loader)()
        cls = defLoader.define(JArray(JByte)(
            [b - 256 if b > 127 else b for b in data]))
        return cls, JClass(cls)

    def testClassWithSurrogateName(self):
        # The class's own name cannot be a Python type name as it is, so the
        # wrapper spells the surrogate out; the class still works.
        cls, C = self.classWithSurrogateName()
        self.assertEqual(C.one(), 1)
        self.assertEqual(C.__name__, "K\\ud83d")
        self.assertEqual(repr(C), "<java class 'K\\ud83d'>")
        # Asking for it again gives the same wrapper.
        self.assertIs(JClass(cls), C)

    def testClassDocWithSurrogateFieldName(self):
        C = self.fieldClass()
        doc = C.__doc__
        self.assertIn("f\ud83d", doc)
        self.assertIn("g\ud83d", doc)
        self.assertNotIn("\ufffd", doc)

    def testMethodDocOfClassWithSurrogateName(self):
        cls, C = self.classWithSurrogateName()
        doc = C.one.__doc__
        self.assertIn("K\\ud83d", doc)
        self.assertNotIn("\ufffd", doc)
        self.assertIn("K\\ud83d", C.__doc__)

    def surrogateTypes(self, sources, nested=()):
        """ Compile classes whose names hold the character U+4E2D, and define
        each in one loader with that character replaced by an unpaired
        surrogate, so classes defined later find the earlier ones by name.
        The names in nested are classes the sources compile to, which are
        defined before the sources.
        Returns a dict from the class name, with the surrogate spelled as
        \\ud83d, to the java.lang.Class. """
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        files = []
        for name, source in sources:
            src = tmp / (name + ".java")
            src.write_text(source, encoding="utf-8")
            files.append(str(src))
        compiler = JClass("javax.tools.ToolProvider").getSystemJavaCompiler()
        if compiler is None:
            self.skipTest("no system Java compiler")
        rc = compiler.run(None, None, None, JArray(JString)(
            ["-encoding", "UTF-8", "-d", str(tmp)] + files))
        self.assertEqual(rc, 0)
        loaderSrc = self.compile("DefLoader", (
            "public class DefLoader extends ClassLoader {\n"
            "  public Class<?> define(byte[] b) {\n"
            "    return defineClass(null, b, 0, b.length);\n"
            "  }\n"
            "}\n"))
        url = JClass("java.io.File")(str(loaderSrc)).toURI().toURL()
        loader = JClass("java.net.URLClassLoader")(JArray(JClass("java.net.URL"))([url]))
        defLoader = JClass("DefLoader", loader=loader)()
        classes = {}
        for name in list(nested) + [name for name, source in sources]:
            data = (tmp / (name + ".class")).read_bytes()
            data = data.replace("\u4e2d".encode(), b"\xed\xa0\xbd")
            cls = defLoader.define(JArray(JByte)(
                [b - 256 if b > 127 else b for b in data]))
            classes[name.replace("\u4e2d", "\\ud83d")] = cls
        return classes

    def typesAround(self, user):
        """ Classes P and E with a surrogate in the name, and a class that
        uses them; the user source is given P and E as written in Java. """
        sources = [
            ("P\u4e2d", "public interface P\u4e2d {}\n"),
            ("E\u4e2d", "public class E\u4e2d extends Exception {}\n"),
            ("User", user),
        ]
        classes = self.surrogateTypes(sources)
        return JClass(classes["User"])

    def testDocInterface(self):
        C = self.typesAround(
            "public abstract class User implements P\u4e2d {}\n")
        self.assertIn("P\\ud83d", C.__doc__)

    def testDocConstructorParameterAndException(self):
        C = self.typesAround(
            "public abstract class User {\n"
            "  public User(P\u4e2d p) throws E\u4e2d {}\n"
            "}\n")
        doc = C.__doc__
        self.assertIn("User(P\\ud83d)", doc)
        self.assertIn("E\\ud83d: from java", doc)

    def testDocMethodParameter(self):
        C = self.typesAround(
            "public abstract class User {\n"
            "  public abstract void take(P\u4e2d p);\n"
            "}\n")
        self.assertIn("void take(P\\ud83d)", C.take.__doc__)

    def testDocMethodReturnType(self):
        C = self.typesAround(
            "public abstract class User {\n"
            "  public abstract P\u4e2d give();\n"
            "}\n")
        doc = C.give.__doc__
        self.assertIn("P\\ud83d give()", doc)
        self.assertIn("  Returns:\n    P\\ud83d", doc)

    def testDocMethodException(self):
        C = self.typesAround(
            "public abstract class User {\n"
            "  public abstract void fail() throws E\u4e2d;\n"
            "}\n")
        self.assertIn("E\\ud83d: from java", C.fail.__doc__)

    # The class part of a member's name is spelled the way __name__ of the
    # class is, with the surrogate escaped.

    def testMethodReprOfClassWithSurrogateName(self):
        cls, C = self.classWithSurrogateName()
        self.assertEqual(repr(C.one), "<java method 'one' of 'K\\ud83d'>")

    def testMethodStrOfClassWithSurrogateName(self):
        cls, C = self.classWithSurrogateName()
        self.assertEqual(str(C.one), "K\\ud83d.one")

    def testMethodQualNameOfClassWithSurrogateName(self):
        cls, C = self.classWithSurrogateName()
        self.assertEqual(C.one.__qualname__, "K\\ud83d.one")

    def testFieldReprOfClassWithSurrogateName(self):
        cls, C = self.classWithSurrogateName()
        self.assertEqual(repr(C.__dict__["f"]), "<java field 'f' of 'K\\ud83d'>")

    def testWrapOuterClassWithSurrogateInnerClass(self):
        # Wrapping a class attaches its public inner classes by simple name;
        # a surrogate in that name must not make the outer class unusable.
        classes = self.surrogateTypes([("Outer", (
            "public class Outer {\n"
            "  public static class In\u4e2d {}\n"
            "  public static int one() { return 1; }\n"
            "}\n"))], nested=["Outer$In\u4e2d"])
        C = JClass(classes["Outer"])
        self.assertEqual(C.one(), 1)
        self.assertTrue(hasattr(C, "In\ud83d"))
        self.assertIs(getattr(C, "In\ud83d"), JClass(classes["Outer$In\\ud83d"]))

    def testMatchReportOfSurrogateParameterType(self):
        C = self.typesAround(
            "public abstract class User {\n"
            "  public static void take(P\u4e2d p) {}\n"
            "  public static P\u4e2d give() { return null; }\n"
            "}\n")
        report = C.take.matchReport(None)
        self.assertIn("(P\\ud83d)", report)
        self.assertNotIn("\ufffd", report)
        report = C.give.matchReport()
        self.assertIn("P\\ud83d (", report)

    def testCastErrorNamesSurrogateClass(self):
        cls, C = self.classWithSurrogateName()
        with self.assertRaises(TypeError) as cm:
            C._cast(42)
        self.assertIn("'K\\ud83d'", str(cm.exception))
        self.assertNotIn("\ufffd", str(cm.exception))
        # The object is a Java object, whose class is the surrogate one.
        with self.assertRaises(TypeError) as cm:
            JClass("java.lang.String")._cast(C())
        self.assertIn("'K\\ud83d'", str(cm.exception))
        self.assertNotIn("\ufffd", str(cm.exception))
        with self.assertRaises(TypeError) as cm:
            C._cast(JString("x"))
        self.assertIn("'K\\ud83d'", str(cm.exception))
        self.assertNotIn("\ufffd", str(cm.exception))


@subrun.TestCase
class SurrogateNamesConvertStringsTestCase(unittest.TestCase):
    """With convertStrings=True a Java name arrives as a Python str, and the
    documentation builders must take it as it is."""

    @classmethod
    def setUpClass(cls):
        cp = pathlib.Path(__file__).parent / "../classes"
        assert cp.exists()
        jpype.startJVM(classpath=cp.absolute(), convertStrings=True)

    def testClassDocConverted(self):
        C = jpype.JClass("jpype.str.Test")
        self.assertIsInstance(C.class_.getName(), str)
        self.assertIn("jpype.str.Test", C.__doc__)

    def testMethodDocConverted(self):
        C = jpype.JClass("jpype.str.Test")
        self.assertIn("jpype.str.Test", C.staticCall.__doc__)
