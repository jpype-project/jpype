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
import subrun
import unittest


class JClassTestCase(common.JPypeTestCase):
    """ Test for methods of JClass

    Should test:
    - ``__getattribute__`` against methods, fields, python methods, and python properties
    - ``__setattr__`` against fields, final fields, python private fields
    - ``class_`` property
    - ``mro``
    """

    def testGetAttrPyMethod(self):
        cls = JClass('java.util.Iterator')
        obj = JClass('java.util.ArrayList')()
        obj.add(123)
        # Static python methods should be the same when accessed as classes or objects
        self.assertEqual(obj.iterator().next(), cls.next(obj.iterator()))

    def testGetAttrStaticMethod(self):
        cls = JClass('java.lang.Long')
        obj = cls(10)
        # Static java methods should be the same when accessed as classes or objects
        self.assertEqual(cls.bitCount(123), obj.bitCount(123))

    def testGetAttrStaticField(self):
        cls = JClass('java.lang.String')
        obj = cls("foo")
        # Static fields should be the same when accessed as classes or objects
        self.assertEqual(cls.CASE_INSENSITIVE_ORDER,
                         obj.CASE_INSENSITIVE_ORDER)

    def testSetAttrPythonField(self):
        cls = JClass('java.lang.String')
        # Setting a private field on a Java class is allowed
        cls._allowed = 1
        with self.assertRaises(AttributeError):
            # Setting a public field on a Java class is forbidden
            cls.forbidden = 1

    def testSetAttrFinal(self):
        cls = JClass('java.lang.Long')
        with self.assertRaises(AttributeError):
            # Setting a final field is forbidden
            cls.SIZE = 1

    def testClass(self):
        cls = JClass('java.lang.Long')
        clsType = JClass('java.lang.Class')
        # Get class must return a java.lang.Class instance belonging to the class
        self.assertIsInstance(cls.class_, clsType)
        self.assertEqual(cls.class_.getSimpleName(), "Long")

    def testGetAttrProperty(self):
        cls = JClass('java.lang.RuntimeException')
        with self.assertRaises(AttributeError):
            value = cls.args

    def testSetAttrProperty(self):
        cls = JClass('java.lang.RuntimeException')
        with self.assertRaises(AttributeError):
            cls.args = 1

    def testGetAttrStaticField_2(self):
        cls = JClass('jpype.common.Fixture')
        cls.static_object_field = "fred"
        self.assertEqual(cls.static_object_field, "fred")

    def testSetAttrStaticField_3(self):
        cls = JClass('jpype.common.Fixture')
        cls.static_object_field = "fred"

    def testGetAttrField(self):
        cls = JClass('jpype.common.Fixture')
        with self.assertRaises(AttributeError):
            v = cls.object_field

    def testSetAttrField(self):
        cls = JClass('jpype.common.Fixture')
        with self.assertRaises(AttributeError):
            cls.object_field = "fred"

    def testGetAttrPrivateField(self):
        cls = JClass('jpype.common.Fixture')
        with self.assertRaises(AttributeError):
            v = cls.privateObjectField

    def testSetAttrPrivateField(self):
        cls = JClass('jpype.common.Fixture')
        with self.assertRaises(AttributeError):
            cls.private_object_field = "fred"

    def testGetAttrFinalField(self):
        cls = JClass('jpype.common.Fixture')
        with self.assertRaises(AttributeError):
            v = cls.final_object_field

    def testSetAttrFinalField(self):
        cls = JClass('jpype.common.Fixture')
        with self.assertRaises(AttributeError):
            cls.final_object_field = "fred"

    def testGetAttrStaticFinalField(self):
        cls = JClass('jpype.common.Fixture')
        self.assertEqual(cls.final_static_object_field,
                         "final static object field")

    def testSetAttrStaticFinalField(self):
        cls = JClass('jpype.common.Fixture')
        with self.assertRaises(AttributeError):
            cls.final_static_object_field = "bar"

    def testStaticMethod(self):
        cls = JClass('jpype.common.Fixture')
        cls.callStaticObject(JObject())

    def testPrivateStaticMethod(self):
        cls = JClass('jpype.common.Fixture')
        with self.assertRaises(AttributeError):
            cls.callPrivateStaticObject(JObject())

    def testMethod(self):
        cls = JClass('jpype.common.Fixture')
        with self.assertRaises(TypeError):
            cls.callObject(JObject())
        cls.callObject(cls(), JObject())

    def testPrivateMethod(self):
        cls = JClass('jpype.common.Fixture')
        with self.assertRaises(AttributeError):
            cls.callPrivateObject(JObject())

    def testProtectedMethod(self):
        cls = JClass('jpype.common.Fixture')
        with self.assertRaises(AttributeError):
            cls.callProtectedObject(JObject())

    def testJClassFail(self):
        with self.assertRaises(TypeError):
            cls = JClass("asdw.gqyr.jhnw")

    def testGetClassFromClass(self):
        cls = JClass('java.lang.Class')
        self.assertIsInstance(cls.class_, cls)

    def testGetClassFromInterface(self):
        intr = JClass('java.io.Serializable')
        cls = JClass('java.lang.Class')
        self.assertIsInstance(intr.class_, cls)

    def testInterfaceCtor(self):
        intr = JClass('java.io.Serializable')
        with self.assertRaises(TypeError):
            intr()

    def testJClassWithLoader(self):
        cl = JClass('java.lang.Class').class_.getClassLoader()
        self.assertIsInstance(
            JClass('java.lang.StringBuilder', loader=cl), JClass)

    @common.requireInstrumentation
    def testJavaConversionFault(self):
        _jpype.fault("JPClass::findJavaConversion")
        with self.assertRaisesRegex(SystemError, "fault"):
            print(jpype.java.lang.Class._canConvertToJava(None))

    def testJavaConversion(self):
        a = JString("a")
        self.assertEqual(
            jpype.java.lang.Class._canConvertToJava(object()), "none")
        self.assertEqual(
            jpype.java.lang.Class._canConvertToJava(a.getClass()), "exact")
        self.assertEqual(
            jpype.java.lang.Class._canConvertToJava(JString), "exact")

    def testInnerClass(self):
        # This tests for problems when the inner class implements the
        # outer interface which creates a race condition.  Success is
        # not throwing an exception
        test = JClass("jpype.types.InnerTest")()
        test.test()

    def testLookupGeneric(self):
        self.assertEqual(JClass('java.util.ArrayList<>'),
                         JClass("java.util.ArrayList"))

    def testLookupJNI(self):
        self.assertEqual(JClass('java/lang/Object'),
                         JClass("java.lang.Object"))

    def testLookupArray(self):
        self.assertEqual(JClass('int[]'), JArray(JInt))
        self.assertEqual(JClass('int[][]'), JArray(JInt, 2))
        self.assertEqual(JClass('int[][][]'), JArray(JInt, 3))
        self.assertEqual(JClass('java.lang.Object[][][]'), JArray(JObject, 3))

    def testLookupArrayJNI(self):
        self.assertEqual(JClass('[I'), JArray(JInt))
        self.assertEqual(JClass('[[J'), JArray(JLong, 2))
        self.assertEqual(JClass('[Ljava.lang.Object;'), JArray(JObject))
        self.assertEqual(JClass('[Ljava/lang/Object;'), JArray(JObject))

    def testClosed(self):
        with self.assertRaises(TypeError):
            class Q(JBoolean):
                pass
        with self.assertRaises(TypeError):
            class Q(JChar):
                pass
        with self.assertRaises(TypeError):
            class Q(JByte):
                pass
        with self.assertRaises(TypeError):
            class Q(JShort):
                pass
        with self.assertRaises(TypeError):
            class Q(JInt):
                pass
        with self.assertRaises(TypeError):
            class Q(JLong):
                pass
        with self.assertRaises(TypeError):
            class Q(JFloat):
                pass
        with self.assertRaises(TypeError):
            class Q(JDouble):
                pass

    def testAsArray(self):
        jo = JClass('java.lang.Object')
        self.assertEqual(jo[:], JArray(jo))
        self.assertEqual(jo[:][:], JArray(jo, 2))
        self.assertIsInstance(jo[5], JArray(jo))
        self.assertEqual(len(jo[5]), 5)
        self.assertIsInstance(jo[5, :], JArray(jo, 2))
        self.assertEqual(len(jo[5, :]), 5)
        with self.assertRaises(TypeError):
            self.assertEqual(jo[:, 5], JArray(jo, 2))
        with self.assertRaises(TypeError):
            jo['foo']

    def testCastEqual(self):
        jo = JClass('java.lang.Object')
        with self.assertRaises(TypeError):
            jo @= 5

    def testCanCast(self):
        String = JClass("java.lang.String")
        self.assertFalse(String._canCast(1))
        self.assertTrue(String._canCast("foo"))

    # org.jpype.unsatisfied.TestClass ships in test/jar/unsatisfied.jar,
    # loaded via desktop's addClassPath() - a capability removed on
    # Android (see doc/android.rst's "Removed JPype Services").
    @common.skipOnAndroid("addClassPath()-loaded test jars not available on Android")
    def testUnsatisfied(self):
        # This is testing what happens if a class fails to load properly due to
        # failures.  A partial loaded class can lead to crashes.
        with self.assertRaises(JClass("java.lang.NoClassDefFoundError")):
            JClass("org.jpype.unsatisfied.TestClass")


class JClassLambdaTestCase(common.JPypeTestCase):
    """ A lambda is wrapped as its functional interface, not as the hidden
    synthetic class the JVM generates for it. """

    def testLambdaIsItsInterface(self):
        Function = jpype.JClass("java.util.function.Function")
        f = Function.identity()
        self.assertIs(type(f), Function)
        self.assertNotIn("Lambda", type(f).__name__)

    def testDifferentLambdasShareOneType(self):
        Function = jpype.JClass("java.util.function.Function")
        UnaryOperator = jpype.JClass("java.util.function.UnaryOperator")
        self.assertIs(type(Function.identity()), type(Function.identity()))
        self.assertIs(type(UnaryOperator.identity()), UnaryOperator)

    def testLambdaStillWorks(self):
        Function = jpype.JClass("java.util.function.Function")
        f = Function.identity()
        self.assertEqual(f.apply("x"), "x")
        self.assertIsInstance(f, Function)

    def testRegularClassesUnaffected(self):
        # A synthetic or hidden-looking name must not matter for ordinary
        # classes, only for lambda proxies.
        ArrayList = jpype.JClass("java.util.ArrayList")
        self.assertIs(type(ArrayList()), ArrayList)


class JClassFinalTestCase(common.JPypeTestCase):

    def testExtendFinalClass(self):
        # java.lang.String is final: creating a subclass must fail rather
        # than silently produce a class whose Java base cannot be extended.
        String = jpype.JClass("java.lang.String")
        with self.assertRaisesRegex(TypeError, "Cannot extend final class"):
            class Sub(String, internal=True):
                pass

    def testExtendFinalBoxedClass(self):
        with self.assertRaisesRegex(TypeError, "Cannot extend final class"):
            class Sub(jpype.JClass("java.lang.Integer"), internal=True):
                pass

    def testExtendNonFinalClass(self):
        # A non-final class is still a valid base.
        Base = jpype.JClass("java.lang.Number")
        class Sub(Base, internal=True):
            pass
        self.assertIn(Base, Sub.__mro__)


class JClassInitializeTestCase(common.JPypeTestCase):
    """ JClass(name, initialize=False) must not run the static initializer. """

    def _compile(self, name, tparams=""):
        # A fresh class per test: initialization happens once per class.
        import pathlib
        import shutil
        import tempfile
        # Android has no javax.tools; a JRE may have no compiler.
        try:
            ToolProvider = jpype.JClass("javax.tools.ToolProvider")
        except TypeError:
            self.skipTest("no javax.tools")
        compiler = ToolProvider.getSystemJavaCompiler()
        if compiler is None:
            self.skipTest("no system Java compiler")
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        src = pathlib.Path(d) / "initprobe" / (name + ".java")
        src.parent.mkdir()
        src.write_text(
            "package initprobe;\n"
            "public class %s%s {\n"
            "  public static int sfield = 3;\n"
            "  public int ifield = 4;\n"
            "  static { System.setProperty(\"initprobe.%s\", \"ran\"); }\n"
            "  public static int method() { return 5; }\n"
            "  public static class Inner {\n"
            "    public static int ifield = 7;\n"
            "    static { System.setProperty(\"initprobe.%sInner\", \"ran\"); }\n"
            "  }\n"
            "}\n" % (name, tparams, name, name))
        out = pathlib.Path(d) / "classes"
        out.mkdir()
        rc = compiler.run(None, None, None, jpype.JArray(jpype.JString)(
            [str(src), "-d", str(out)]))
        self.assertEqual(rc, 0)
        jpype.addClassPath(out.absolute())
        return "initprobe." + name

    def _ran(self, name, inner=False):
        key = "initprobe." + name.split(".")[-1] + ("Inner" if inner else "")
        return jpype.JClass("java.lang.System").getProperty(key) is not None

    def testDefaultInitializes(self):
        name = self._compile("InitDefault")
        jpype.JClass(name)
        self.assertTrue(self._ran(name))

    def testNoLoader(self):
        name = self._compile("InitNoLoader")
        cls = jpype.JClass(name, initialize=False)
        self.assertFalse(self._ran(name))
        # Using the class initializes it, and its members still work.
        self.assertEqual(cls.sfield, 3)
        self.assertTrue(self._ran(name))
        self.assertEqual(cls.method(), 5)
        self.assertEqual(cls().ifield, 4)

    def testWithLoader(self):
        name = self._compile("InitLoader")
        # Classes added with addClassPath() live in the JPype class loader.
        cls = jpype.JClass(name, loader=_jpype.JPypeClassLoader,
                           initialize=False)
        self.assertFalse(self._ran(name))
        self.assertEqual(cls.method(), 5)
        self.assertTrue(self._ran(name))

    def testStaticMethodInitializes(self):
        name = self._compile("InitMethod")
        cls = jpype.JClass(name, initialize=False)
        self.assertFalse(self._ran(name))
        cls.method()
        self.assertTrue(self._ran(name))

    def testNotFound(self):
        with self.assertRaises(TypeError):
            jpype.JClass("initprobe.DoesNotExist", initialize=False)

    def testInnerClassDotted(self):
        # Inner classes written with dots are not found by Class.forName.
        name = self._compile("InitInner")
        cls = jpype.JClass(name + ".Inner", initialize=False)
        self.assertFalse(self._ran(name))
        self.assertFalse(self._ran(name, inner=True))
        self.assertEqual(cls.ifield, 7)
        self.assertTrue(self._ran(name, inner=True))

    def testJniStyleName(self):
        name = self._compile("InitSlash")
        cls = jpype.JClass(name.replace(".", "/"), initialize=False)
        self.assertFalse(self._ran(name))
        self.assertEqual(cls.method(), 5)
        self.assertTrue(self._ran(name))

    def testArrayName(self):
        name = self._compile("InitArray")
        cls = jpype.JClass(name + "[]", initialize=False)
        self.assertFalse(self._ran(name))
        self.assertEqual(cls.class_.getComponentType().getName(), name)
        self.assertFalse(self._ran(name))

    def testGenericName(self):
        name = self._compile("InitGeneric", "<T>")
        cls = jpype.JClass(name + "<java.lang.String>", initialize=False)
        self.assertFalse(self._ran(name))
        self.assertEqual(cls.method(), 5)
        self.assertTrue(self._ran(name))

    def testGenericNameInitializesByDefault(self):
        name = self._compile("InitGenericDefault", "<T>")
        jpype.JClass(name + "<java.lang.String>")
        self.assertTrue(self._ran(name))

    def testPrimitiveName(self):
        self.assertEqual(jpype.JClass("int", initialize=False), jpype.JInt)

    def testNameStillInitializesByDefault(self):
        # The names above initialize the class when it is not asked not to.
        name = self._compile("InitDotted")
        jpype.JClass(name + ".Inner")
        self.assertTrue(self._ran(name, inner=True))


@subrun.TestCase(individual=True)
class JClassInitializeCallbackTestCase(unittest.TestCase):
    """ The first use of a member of an uninitialized class runs its static
    initializer.  The initializer here waits for a second Java thread that
    calls back into Python, so it can only finish if the GIL is released
    while the member is resolved.  A fresh JVM for each test, because a
    class is initialized once."""

    def _probe(self):
        jpype.startJVM(convertStrings=False)
        # Android has no javax.tools; a JRE may have no compiler.
        try:
            ToolProvider = jpype.JClass("javax.tools.ToolProvider")
        except TypeError:
            self.skipTest("no javax.tools")
        compiler = ToolProvider.getSystemJavaCompiler()
        if compiler is None:
            self.skipTest("no system Java compiler")
        import pathlib
        import shutil
        import tempfile
        d = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        pkg = d / "initcb"
        pkg.mkdir()
        (pkg / "Hook.java").write_text(
            "package initcb;\n"
            "public class Hook { public static Runnable task; }\n")
        (pkg / "Waits.java").write_text(
            "package initcb;\n"
            "public class Waits {\n"
            "  public static int sfield = 3;\n"
            "  public Waits() {}\n"
            "  static {\n"
            "    Thread t = new Thread(Hook.task);\n"
            "    t.start();\n"
            "    try { t.join(); } catch (InterruptedException ex) {}\n"
            "  }\n"
            "  public static int method() { return 5; }\n"
            "}\n")
        out = d / "classes"
        out.mkdir()
        rc = compiler.run(None, None, None, jpype.JArray(jpype.JString)(
            [str(pkg / "Hook.java"), str(pkg / "Waits.java"),
             "-d", str(out)]))
        self.assertEqual(rc, 0)
        jpype.addClassPath(out.absolute())

        self.calls = []

        @jpype.JImplements("java.lang.Runnable")
        class Task:
            @jpype.JOverride
            def run(task):
                self.calls.append(1)
        self.task = Task()
        jpype.JClass("initcb.Hook").task = self.task
        return jpype.JClass("initcb.Waits", initialize=False)

    def testStaticMethod(self):
        cls = self._probe()
        self.assertEqual(cls.method(), 5)
        self.assertEqual(self.calls, [1])

    def testStaticField(self):
        cls = self._probe()
        self.assertEqual(cls.sfield, 3)
        self.assertEqual(self.calls, [1])

    def testConstructor(self):
        # Pins the ordering only: the constructor already released the GIL
        # before resolving its id, so this passes without the hang fix.
        cls = self._probe()
        cls()
        self.assertEqual(self.calls, [1])


class JClassGenericWrapperTestCase(common.JPypeTestCase):
    # JInterface, JArray and JException stand for a group of Java classes
    # and have no single Java class behind them.  The class methods
    # used to dereference that missing class and crash the process.

    def testNoJavaClass(self):
        for cls in (jpype.JInterface, jpype.JArray, jpype.JException):
            with self.subTest(cls=cls.__name__):
                with self.assertRaisesRegex(AttributeError, "not a specific Java class"):
                    cls._hints
                self.assertFalse(hasattr(cls, "_hints"))
                for method in (cls._cast, cls._canCast,
                               cls._canConvertToJava, cls._convertToJava):
                    with self.assertRaisesRegex(TypeError, "not a specific Java class"):
                        method(1)
                with self.assertRaisesRegex(TypeError, "not a specific Java class"):
                    cls @ 1

    def testSetHints(self):
        # AttributeError, as for a class whose hints are already set.
        for cls in (jpype.JInterface, jpype.JArray, jpype.JException):
            with self.subTest(cls=cls.__name__):
                with self.assertRaisesRegex(AttributeError, "not a specific Java class"):
                    cls._hints = None

    def testValueBeforeClass(self):
        # "value @ cls" reaches the cast slot with the value first.
        for cls in (jpype.JObject, JClass("java.lang.String"), jpype.JInterface):
            with self.subTest(cls=cls.__name__):
                with self.assertRaisesRegex(TypeError, "unsupported operand"):
                    1 @ cls
                with self.assertRaisesRegex(TypeError, "unsupported operand"):
                    "a" @ cls

    def testValueBeforePackage(self):
        # The package "@" slot had the same reversed-operand crash.
        java = jpype.JPackage("java")
        for value in (1, "a", []):
            with self.assertRaisesRegex(TypeError, "unsupported operand"):
                value @ java

    def testCastStillWorks(self):
        self.assertEqual(JClass("java.lang.Object") @ JString("a"), "a")
        self.assertIsInstance(jpype.JObject @ JString("a"), jpype.JObject)
        self.assertIsNotNone(jpype.JObject._hints)

    def testIndexKeepsReference(self):
        # Indexing a wrapper with no Java class released the index object,
        # so repeating JArray[JInt] eventually freed JInt.
        import sys
        item = JClass("java.lang.String")
        before = sys.getrefcount(item)
        for _ in range(100):
            jpype.JArray[item]
        for cls in (jpype.JInterface, jpype.JException):
            for _ in range(100):
                try:
                    cls[item]
                except (AttributeError, TypeError):
                    pass
        self.assertEqual(sys.getrefcount(item), before)
