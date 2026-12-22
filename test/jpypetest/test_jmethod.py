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
import threading
import weakref
import functools
import inspect
import sys
import types

import _jpype
import common

import jpype
from jpype.types import JArray, JBoolean, JByte, JChar, JClass, JDouble, JFloat, JInt, JLong, JShort, JString

# Code from stackoverflow
# Reference http://stackoverflow.com/questions/13503079/how-to-create-a-copy-of-a-python-function


def copy_func(f):
    """Based on http://stackoverflow.com/a/6528148/190597 (Glenn Maynard)"""
    g = types.FunctionType(f.__code__, f.__globals__, name=f.__name__,
                           argdefs=f.__defaults__,
                           closure=f.__closure__)
    g.__kwdefaults__ = f.__kwdefaults__
    g = functools.update_wrapper(g, f)
    return g

class JMethodTestCase(common.JPypeTestCase):
    """ Test for methods of JMethod (_jpype._JMethod)

    This should test how well the object matches a Python3 function.
     * __self__: should appear on a bound, None otherwise.
     * __name__: should be set
     * __qualname__: should be set
     * __doc__: should be set
     * __annotations__: should give return type
     * __defaults__, __kwdefaults__, __code__, __globals__, __closure__: should
        be enough to "clone" the method.

    It should also be callable as a method, class method.

    Further inspect should work
     * inspect.getdoc() should match __doc__
     * inspect.signature() should work
     * inspect.isroutine() should be True

     We are not going to try to pretend to be Python2.
    """

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.cls = jpype.JClass('java.lang.String')
        self.obj = self.cls('foo')

    def testMethodSelf(self):
        self.assertEqual(self.cls.substring.__self__, None)
        self.assertEqual(self.obj.substring.__self__, self.obj)

    def testMethodName(self):
        self.assertEqual(self.cls.substring.__name__, "substring")
        self.assertEqual(self.obj.substring.__name__, "substring")

    def testMethodQualName(self):
        self.assertEqual(self.cls.substring.__qualname__,
                         "java.lang.String.substring")
        self.assertEqual(self.obj.substring.__qualname__,
                         "java.lang.String.substring")

    # Temporarily replaces the slot on the shared String.substring object.
    @common.threadUnsafe
    def testMethodDoc(self):
        self.assertIsInstance(self.cls.substring.__doc__, str)
        self.assertIsInstance(self.obj.substring.__doc__, str)
        d = self.cls.substring.__doc__
        self.cls.substring.__doc__ = None
        self.assertIsNone(self.cls.substring.__doc__)
        self.assertIsNone(self.obj.substring.__doc__)
        self.cls.substring.__doc__ = d

    def testMethodInspectDoc(self):
        self.assertIsInstance(inspect.getdoc(self.cls.substring), str)
        self.assertIsInstance(inspect.getdoc(self.obj.substring), str)
        self.assertIsInstance(inspect.getdoc(self.obj.format), str)

    # Temporarily replaces the slot on the shared String.substring object.
    @common.threadUnsafe
    def testMethodAnnotations(self):
        self.assertIsInstance(self.cls.substring.__annotations__, dict)
        self.assertIsNotNone(self.obj.substring.__annotations__)
        a = self.cls.substring.__annotations__
        d = {}
        self.cls.substring.__annotations__ = d
        self.assertEqual(self.cls.substring.__annotations__, d)
        self.cls.substring.__annotations__ = a
        self.assertIsNotNone(self.cls.substring.__annotations__)

        # This one will need to change in Python 3.8
        self.assertEqual(self.cls.substring.__annotations__[
                         "return"], self.cls)
        self.assertEqual(self.cls.trim.__annotations__[
                         "return"], self.cls)
        self.assertEqual(self.cls.getBytes.__annotations__, {})

    def testMethodInspectSignature(self):
        self.assertIsInstance(inspect.signature(
            self.cls.substring), inspect.Signature)
        self.assertIsInstance(inspect.signature(
            self.obj.substring), inspect.Signature)
        self.assertEqual(inspect.signature(
            self.obj.substring).return_annotation, self.cls)

    def testMethodNotFunctionType(self):
        # A Java method provides the function attributes, but is not a
        # Python function: FunctionType is final.
        self.assertFalse(isinstance(self.cls.substring, types.FunctionType))
        self.assertFalse(inspect.isfunction(self.obj.substring))

    def testMethodDescriptorAndSource(self):
        # Bound and unbound methods are method descriptors, and have no
        # Python source to show.
        self.assertTrue(inspect.ismethoddescriptor(self.cls.substring))
        self.assertTrue(inspect.ismethoddescriptor(self.obj.substring))
        with self.assertRaises(TypeError):
            inspect.getsource(self.cls.substring)
        with self.assertRaises(TypeError):
            inspect.getsource(self.obj.substring)

    def testMethodAutospecSignature(self):
        # A mock made from a Java method does not check the arguments.
        import unittest.mock
        mock = unittest.mock.create_autospec(self.obj.substring)
        self.assertEqual(str(inspect.signature(mock)), "(*args, **kwargs)")
        mock(1, 2, 3)
        mock.assert_called_once_with(1, 2, 3)

    def testMethodNoBuiltins(self):
        self.assertFalse(hasattr(self.cls.substring, "__builtins__"))
        self.assertFalse(hasattr(self.obj.substring, "__builtins__"))
        self.assertNotIn("__builtins__", dir(self.obj.substring))

    @common.unittest.skipIf(sys.version_info < (3, 12),
                            "__type_params__ exists on functions from 3.12")
    def testMethodNoTypeParams(self):
        # A function has __type_params__ from 3.12; a Java method does not.
        def f():
            pass
        self.assertTrue(hasattr(f, "__type_params__"))
        self.assertFalse(hasattr(self.cls.substring, "__type_params__"))
        self.assertFalse(hasattr(self.obj.substring, "__type_params__"))
        self.assertNotIn("__type_params__", dir(self.obj.substring))

    def testMethodPydocDescribe(self):
        # pydoc and help() do not describe a Java method as a function.
        # They name its type, _JMethod, or on newer Pythons (3.14 measured)
        # the kind of object it is, a method descriptor.
        import pydoc
        for m in (self.obj.substring, self.cls.substring):
            self.assertIn(pydoc.describe(m),
                          ("_JMethod", "method descriptor substring"))
        text = pydoc.plain(pydoc.render_doc(self.obj.substring))
        self.assertTrue("_JMethod in module _jpype" in text
                        or "method descriptor substring in module _jpype" in text, text[:200])
        self.assertNotIn("function substring", text)

    def testMethodNotConstructed(self):
        # Only JPype makes methods; one made from Python had no Java method
        # behind it.
        with self.assertRaises(TypeError):
            _jpype._JMethod()
        with self.assertRaises(TypeError):
            _jpype._JMethod.__new__(_jpype._JMethod)

    def testMethodAttributes(self):
        # Attributes can be set on a method, as on a function.
        m = self.obj.substring
        m.tag = 1
        self.assertEqual(m.tag, 1)
        self.assertEqual(vars(m), {"tag": 1})

    def testMethodOffsetsNotAttributes(self):
        # The slots that allow attributes and weak references are layout
        # details, not attributes of the method.
        m = self.obj.substring
        for name in ("__dictoffset__", "__weaklistoffset__"):
            self.assertNotIn(name, dir(m))
            self.assertFalse(hasattr(m, name))
        # They still work.
        m.tag = 1
        self.assertEqual(m.tag, 1)
        self.assertIs(weakref.ref(m)(), m)

    @common.unittest.skipIf(not hasattr(sys, "_is_gil_enabled") or
                            sys._is_gil_enabled(),
                            "needs a free-threaded interpreter running without the GIL")
    def testLazyFieldsThreaded(self):
        # The documentation, annotations and code are made on first use
        # and can be replaced, from any thread.
        errors = []
        finished = []

        def work(methods, kind):
            for m in methods:
                try:
                    if kind == 0:
                        m.__doc__
                        m.__annotations__
                        m.__code__
                    elif kind == 1:
                        m.__doc__ = "x"
                        m.__annotations__ = {}
                    else:
                        m.__doc__
                        m.__annotations__ = {"a": 1}
                        m.__code__
                except Exception as ex:
                    errors.append(repr(ex))
            finished.append(kind)

        for i in range(20):
            methods = [self.obj.substring for j in range(1000)]
            threads = [threading.Thread(target=work, args=(methods, k % 3))
                       for k in range(8)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(finished), 20 * 8)

    def testMethodInspectRoutine(self):
        self.assertTrue(inspect.isroutine(self.cls.substring))
        self.assertTrue(inspect.isroutine(self.obj.substring))

    def testMethodClassCall(self):
        self.assertEqual(self.cls.substring(self.obj, 1), "oo")

    def testMethodClassCallWierd(self):
        self.assertEqual(self.cls.substring("foo", 1), "oo")

    def testSliceReceiver(self):
        # A method called on an array slice runs on the array it views, as a
        # bound call and through the class.
        ja = JArray(JInt)([1, 2, 3, 4])
        view = ja[1:3]
        self.assertEqual(view.hashCode(), ja.hashCode())
        self.assertTrue(view.equals(ja))
        self.assertEqual(JClass("java.lang.Object").hashCode(view), ja.hashCode())

    def testMethodClassCallPrimitive(self):
        # A JPype primitive is boxed to become the receiver; its raw value
        # is not an object (#1694).  Object.toString is called nonvirtually
        # through its class, so it runs Object's own body on the box.
        Object = JClass("java.lang.Object")
        self.assertTrue(str(Object.toString(JInt(5))).startswith("java.lang.Integer@"))
        # Number.intValue is abstract, so the call reaches Double's.
        self.assertEqual(JClass("java.lang.Number").intValue(JDouble(2.5)), 2)
        # A primitive called on its own box class is boxed too.
        self.assertEqual(JClass("java.lang.Integer").intValue(JInt(5)), 5)
        self.assertEqual(JClass("java.lang.Double").doubleValue(JDouble(2.5)), 2.5)
        self.assertTrue(JClass("java.lang.Boolean").booleanValue(JBoolean(True)))
        self.assertEqual(JClass("java.lang.Character").charValue(JChar("a")), "a")
        self.assertEqual(JClass("java.lang.Integer").compareTo(JInt(5), 3), 1)

    def testMethodClassCallFail(self):
        with self.assertRaises(TypeError):
            self.cls.substring(1, 1)

    def testMethodCall(self):
        self.assertEqual(self.obj.substring(1), "oo")

    def testMethodClone(self):
        a = copy_func(self.cls.substring)
        self.assertEqual(a(self.obj, 1), "oo")
        a = copy_func(self.obj.substring)
        self.assertEqual(a(1), "oo")

    def testMethodDump(self):
        # This is replaced by doc, should be removed (or do something useful)
        self.assertIsInstance(jpype.JString(
            "foo").substring.matchReport(), str)

    @common.threadUnsafe
    def testMethodHelp(self):
        import io
        import contextlib
        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            help(jpype.JString("a").substring)
        s = f.getvalue()
        self.assertTrue("Java method dispatch" in s)
        self.assertTrue("substring(int)" in s)
        self.assertTrue("substring(int, int)" in s)

    @common.requireInstrumentation
    def testJMethod_get(self):
        fixture = JClass("jpype.common.Fixture")()
        _jpype.fault("PyJPMethod_get")
        with self.assertRaisesRegex(SystemError, "fault"):
            fixture.callInt(1)

    @common.requireInstrumentation
    def testJMethod_str(self):
        fixture = JClass("jpype.common.Fixture")()
        _jpype.fault("PyJPMethod_get")
        with self.assertRaisesRegex(SystemError, "fault"):
            str(fixture.callInt)

    @common.requireInstrumentation
    def testJMethod_str_2(self):
        Fixture = JClass("jpype.common.Fixture")
        fixture = Fixture()
        _jpype.fault("PyJPMethod_get")
        with self.assertRaisesRegex(SystemError, "fault"):
            repr(fixture.callInt)
        repr(Fixture.callInt)
        repr(fixture.callInt)

    @common.requireInstrumentation
    def testJMethod_selfFault(self):
        fixture = JClass("jpype.common.Fixture")()
        _jpype.fault("PyJPMethod_getSelf")
        with self.assertRaisesRegex(SystemError, "fault"):
            fixture.callInt.__self__

    @common.requireInstrumentation
    def testJMethod_nameFault(self):
        fixture = JClass("jpype.common.Fixture")()
        _jpype.fault("PyJPMethod_getName")
        with self.assertRaisesRegex(SystemError, "fault"):
            fixture.callInt.__name__

    @common.requireInstrumentation
    def testJMethod_qualnameFault(self):
        fixture = JClass("jpype.common.Fixture")()
        _jpype.fault("PyJPMethod_getQualName")
        with self.assertRaisesRegex(SystemError, "fault"):
            fixture.callInt.__qualname__

    @common.requireInstrumentation
    def testJMethod_annotationsFault(self):
        fixture = JClass("jpype.common.Fixture")()
        _jpype.fault("PyJPMethod_getAnnotations")
        with self.assertRaisesRegex(SystemError, "fault"):
            fixture.callInt.__annotations__

    @common.requireInstrumentation
    def testJMethod_docFault(self):
        fixture = JClass("jpype.common.Fixture")()
        _jpype.fault("PyJPMethod_getDoc")
        with self.assertRaisesRegex(SystemError, "fault"):
            fixture.callInt.__doc__
        _jpype.fault("PyJPMethod_setDoc")
        with self.assertRaisesRegex(SystemError, "fault"):
            fixture.callInt.__doc__ = None

    @common.requireInstrumentation
    def testJMethod_docFault_2(self):
        fixture = JClass("jpype.common.Fixture")()
        _jpype.fault("PyJPMethod_getCodeAttr")
        with self.assertRaisesRegex(SystemError, "fault"):
            fixture.callFloat.__code__

    @common.requireInstrumentation
    def testJMethod_beansFault(self):
        fixture = JClass("jpype.common.Fixture")()
        _jpype.fault("PyJPMethod_isBeanAccessor")
        with self.assertRaisesRegex(SystemError, "fault"):
            fixture.callInt._isBeanAccessor()
        _jpype.fault("PyJPMethod_isBeanMutator")
        with self.assertRaisesRegex(SystemError, "fault"):
            fixture.callInt._isBeanMutator()

    @common.requireInstrumentation
    def testJMethod_diagnosticsFault(self):
        fixture = JClass("jpype.common.Fixture")()
        _jpype.fault("PyJPMethod_matchReport")
        with self.assertRaisesRegex(SystemError, "fault"):
            fixture.callInt.matchReport()

    @common.requireInstrumentation
    def testJMethod_callFault(self):
        fixture = JClass("jpype.common.Fixture")()
        _jpype.fault("PyJPMethod_call")
        with self.assertRaisesRegex(SystemError, "fault"):
            fixture.callInt(1)

    def testJMethod_self(self):
        Fixture = JClass("jpype.common.Fixture")
        fixture = JClass("jpype.common.Fixture")()
        self.assertEqual(fixture.callInt.__self__, fixture)
        self.assertEqual(Fixture.callStaticInt.__self__, None)

    def testJMethod_name(self):
        fixture = JClass("jpype.common.Fixture")()
        self.assertIsInstance(fixture.callInt.__name__, str)
        self.assertEqual(fixture.callInt.__name__, 'callInt')

    def testJMethod_doc(self):
        fixture = JClass("jpype.common.Fixture")()
        self.assertIsInstance(fixture.callInt.__doc__, str)

    def testJMethod_annotations(self):
        fixture = JClass("jpype.common.Fixture")()
        self.assertIsInstance(fixture.callInt.__annotations__, dict)
        ann = fixture.callInt.__annotations__
        expected = {'arg0': JInt, 'return': JInt}
        self.assertEqual(ann, expected)

    def testJMethod_closure(self):
        fixture = JClass("jpype.common.Fixture")()
        self.assertNotEqual(fixture.callInt.__closure__, None)

    def testJMethod_code(self):
        fixture = JClass("jpype.common.Fixture")()

        def f():
            pass
        self.assertIsInstance(fixture.callInt.__code__, type(f.__code__))

    def testJMethod_defaults(self):
        fixture = JClass("jpype.common.Fixture")()
        self.assertEqual(fixture.callInt.__defaults__, None)

    def testJMethod_kwdefaults(self):
        fixture = JClass("jpype.common.Fixture")()
        self.assertEqual(fixture.callInt.__kwdefaults__, None)

    def testJMethod_globals(self):
        fixture = JClass("jpype.common.Fixture")()
        self.assertIsInstance(fixture.callInt.__globals__, dict)

    def testJMethod_qualname(self):
        fixture = JClass("jpype.common.Fixture")()
        self.assertIsInstance(fixture.callInt.__qualname__, str)
        self.assertEqual(fixture.callInt.__qualname__,
                         'jpype.common.Fixture.callInt')

    def testMatches(self):
        js = JClass("java.lang.String")()
        self.assertFalse(js.substring._matches(object()))
        self.assertTrue(js.substring._matches(1))
        self.assertTrue(js.substring._matches(1, 2))
        self.assertFalse(js.substring._matches(1, 2, 3))


class KeywordArgumentTestCase(common.JPypeTestCase):
    # Java has no keyword arguments; they used to be dropped silently.

    def testMethod(self):
        s = JString("hello")
        with self.assertRaisesRegex(TypeError, "keyword"):
            s.substring(1, bogus=2)
        with self.assertRaisesRegex(TypeError, "keyword"):
            s.length(x=1)
        self.assertEqual(s.substring(1), "ello")

    def testStaticMethod(self):
        Integer = JClass("java.lang.Integer")
        with self.assertRaisesRegex(TypeError, "keyword"):
            Integer.parseInt("12", radix=8)
        with self.assertRaisesRegex(TypeError, "keyword"):
            Integer.parseInt(s="12")
        self.assertEqual(Integer.parseInt("12"), 12)

    def testEmptyKeywords(self):
        self.assertEqual(JString("hello").substring(1, **{}), "ello")
        self.assertEqual(JClass("java.lang.StringBuilder")("ab", **{}).length(), 2)

    def testConstructor(self):
        StringBuilder = JClass("java.lang.StringBuilder")
        with self.assertRaisesRegex(TypeError, "keyword"):
            StringBuilder("abc", capacity=10)
        with self.assertRaisesRegex(TypeError, "keyword"):
            JClass("java.lang.Object")(x=1)
        self.assertEqual(str(StringBuilder("abc")), "abc")

    def testCustomizerInit(self):
        # A customizer can add an __init__ that takes keyword arguments,
        # which object.__new__ allows too.
        @jpype.JImplementationFor("jpype.common.KeywordInit")
        class _KeywordInit:
            def __init__(self, value, scale=1):
                self.value = value * scale

        KeywordInit = JClass("jpype.common.KeywordInit")
        self.assertEqual(KeywordInit(3, scale=2).value, 6)
        self.assertEqual(KeywordInit(3).value, 3)

    def testUnboundMethod(self):
        String = JClass("java.lang.String")
        with self.assertRaisesRegex(TypeError, r"java\.lang\.String\.substring\(\) takes no keyword"):
            String.substring(JString("hello"), 1, bogus=2)

    def testStringFactory(self):
        with self.assertRaisesRegex(TypeError, "keyword"):
            JString("hello", bogus=1)

    def testArray(self):
        with self.assertRaisesRegex(TypeError, "keyword"):
            JArray(JInt)([1, 2], bogus=1)
        with self.assertRaisesRegex(TypeError, "keyword"):
            JArray(JInt, 2)(3, bogus=1)

    def testPrimitives(self):
        Integer = JClass("java.lang.Integer")
        for factory, value in ((JInt, 1), (JShort, 1), (JDouble, 1.0),
                               (Integer, 1), (JClass("java.lang.Double"), 1.0),
                               (JBoolean, True), (JClass("java.lang.Boolean"), True),
                               (JChar, "a"), (JClass("java.lang.Character"), "a")):
            with self.subTest(factory=factory), self.assertRaises(TypeError):
                factory(value, bogus=1)
        # int() and float() keywords still apply to the Python conversion.
        self.assertEqual(JInt("12", base=8), 10)
        self.assertEqual(Integer("12", base=8), 10)

    def testExceptionConstructor(self):
        # The Java constructor must not run for a call that is rejected.
        KeywordException = JClass("jpype.common.KeywordException")
        before = KeywordException.created
        with self.assertRaisesRegex(TypeError, "keyword"):
            KeywordException("message", bogus=1)
        self.assertEqual(KeywordException.created, before)
        KeywordException("message")
        KeywordException("message", **{})
        self.assertEqual(KeywordException.created, before + 2)

    def testExceptionCustomizerInit(self):
        # A customizer __init__ may take keyword arguments, as for objects.
        seen = []

        @jpype.JImplementationFor("jpype.common.KeywordExceptionInit")
        class _KeywordExceptionInit:
            def __init__(self, message, scale=1):
                seen.append(scale)

        KeywordExceptionInit = JClass("jpype.common.KeywordExceptionInit")
        KeywordExceptionInit("message", scale=2)
        KeywordExceptionInit("message")
        self.assertEqual(seen, [2, 1])

    def testEmptyKeywordsFactories(self):
        Integer = JClass("java.lang.Integer")
        self.assertEqual(JInt(1, **{}), 1)
        self.assertEqual(JDouble(1.5, **{}), 1.5)
        self.assertEqual(Integer(1, **{}), 1)
        self.assertEqual(JChar("a", **{}), "a")
        self.assertTrue(JBoolean(True, **{}))
        self.assertEqual(len(JArray(JInt)([1, 2], **{})), 2)

    def testKeywordsWithoutPositional(self):
        for factory in (JInt, JLong, JByte, JFloat, JShort, JDouble,
                        JClass("java.math.BigInteger")):
            with self.subTest(factory=factory), self.assertRaises(TypeError):
                factory(bogus=1)

    def testArrayCopyKeywords(self):
        existing = JArray(JInt)([1, 2, 3])
        with self.assertRaisesRegex(TypeError, "keyword"):
            JArray(JInt)(existing, bogus=1)
        self.assertEqual(len(JArray(JInt)(existing)), 3)


class JMethodCodeTestCase(common.JPypeTestCase):

    # The recursion limit is process wide; threads restoring each other's
    # 150 would leave it there for later tests.
    @common.threadUnsafe
    def testCodeAtRecursionLimit(self):
        # Building the code object can fail at the recursion limit; that
        # error is raised, and a later access works.
        s = JString('x')

        def probe(d):
            if d:
                return probe(d - 1)
            return s.length.__code__
        old = sys.getrecursionlimit()
        sys.setrecursionlimit(150)
        try:
            for d in range(150):
                try:
                    probe(d)
                except RecursionError:
                    pass
        finally:
            sys.setrecursionlimit(old)
        self.assertIsNotNone(s.length.__code__)
