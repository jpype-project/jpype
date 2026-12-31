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
import contextlib
import decimal
import fractions
import sys

from jpype import *
import _jpype
import common
import subrun


def _testMethod1():
    return 33


def _testMethod2():
    return 32


def _testMethod3():
    return "Foo"


class C:
    def testMethod1(self):
        return 43

    def testMethod2(self):
        return 42

    def testMethod3(self):
        return "Bar"

    def write(self, bytes, start, length):
        return bytes, start, length


class ThreadCallbackImpl:
    def __init__(self):
        self.values = []

    def notifyValue(self, val):
        self.values.append(val)


class ProxyTestCase(common.JPypeTestCase):

    def setUp(self):
        super(ProxyTestCase, self).setUp()
        self.package = JPackage("jpype.proxy")
        self._triggers = self.package.ProxyTriggers

    def testProxyDecl(self):
        d = {
            'testMethod1': _testMethod1,
            'testMethod2': _testMethod2,
        }
        itf1 = self.package.TestInterface1
        itf2 = self.package.TestInterface2
        proxy = JProxy(itf1, dict=d)
        proxy = JProxy([itf1], dict=d)
        proxy = JProxy([itf1, itf2], dict=d)
        proxy = JProxy("jpype.proxy.TestInterface1", dict=d)
        proxy = JProxy(["jpype.proxy.TestInterface1"], dict=d)

    def testNotImplemented(self):
        itf1 = self.package.TestInterface1
        proxy = JObject(JProxy(itf1, dict={}), itf1)
        with self.assertRaises(JClass("java.lang.NoSuchMethodError")):
            proxy.testMethod1()

    def testProxyRoundTrip(self):

        @JImplements(java.lang.Runnable)
        class MyRun(object):
            @JOverride
            def run(self):
                pass

        al = JClass('java.util.ArrayList')()
        runner = MyRun()
        al.add(runner)
        self.assertIs(al.get(0), runner)

    def testProxyFromProxyClassArray(self):
        # Proxy classes are final, but a JPype proxy taken back out of an
        # array of its own proxy class is still the Python object.
        @JImplements("java.lang.Runnable")
        class MyImpl:
            @JOverride
            def run(self):
                pass

        impl = MyImpl()
        obj = JObject(impl, "java.lang.Runnable")
        Array = JClass("java.lang.reflect.Array")
        arr = Array.newInstance(obj.getClass(), 1)
        Array.set(arr, 0, obj)
        self.assertIs(arr[0], impl)

    def testJImplementsPreservesMetadata(self):
        @JImplements(java.lang.Runnable)
        class MyRun(object):
            """My documented runnable."""
            @JOverride
            def run(self):
                """Run docs."""
                pass

        self.assertEqual(MyRun.__doc__, "My documented runnable.")
        self.assertEqual(MyRun.__name__, "MyRun")
        self.assertEqual(MyRun.__qualname__.split(".")[-1], "MyRun")
        self.assertEqual(MyRun.__module__, __name__)
        self.assertEqual(MyRun.run.__name__, "run")
        self.assertEqual(MyRun.run.__doc__, "Run docs.")
        self.assertEqual(MyRun.run.__qualname__.split(".")[-1], "run")

    def testProxyLeak(self):

        @JImplements(java.lang.Runnable)
        class MyRun(object):
            @JOverride
            def run(self):
                pass

        al = JClass('java.util.ArrayList')()
        runner = MyRun()
        al.add(runner)
        initial = sys.getrefcount(runner)
        for i in range(0, 10):
            self.assertIs(al.get(0), runner)
        final = sys.getrefcount(runner)
        self.assertEqual(initial, final)

    @common.requireInstrumentation
    def testProxyCreationFaultDoesNotLeak(self):
        # Regression test for a Py_INCREF(m_Instance) in JPProxy::getProxy()
        # (native/common/jp_proxy.cpp) with no exception-safety: the incref
        # models a reference that's supposed to be released by
        # releaseProxyPython(), but that release only ever fires via the
        # Java-side phantom-ref callback on m_Ref -- which never gets
        # created if java.lang.reflect.Proxy.newInstance() (or the
        # subsequent NewWeakGlobalRef) throws. Before the fix, any
        # exception there permanently leaked one reference to the proxy
        # instance.
        @JImplements(java.lang.Runnable)
        class MyRun(object):
            @JOverride
            def run(self):
                pass

        runner = MyRun()
        al = JClass('java.util.ArrayList')()
        # Initialize the proxy machinery (and the classes it needs) before
        # arming the fault.  A fault during a first-use class initialization
        # would leave that class permanently failed, so the retry below could
        # not succeed depending on test order.
        JClass('java.util.ArrayList')().add(MyRun())
        initial = sys.getrefcount(runner)

        # runner has never been passed to Java before, so this is its
        # first getProxy() call -- fault the very next JNI object-method
        # call, which lands on Proxy.newInstance() inside getProxy().
        _jpype.fault("JPJavaFrame::CallObjectMethodA")
        with self.assertRaisesRegex(SystemError, "fault"):
            al.add(runner)

        final = sys.getrefcount(runner)
        self.assertEqual(initial, final)

        # The proxy must still be usable normally afterward (this is not
        # testing the fault-handling itself, just that the leak, not the
        # feature, was what got fixed).
        al.add(runner)
        self.assertIs(al.get(0), runner)

    def testProxyDeclFail1(self):
        itf1 = self.package.TestInterface1
        # Missing required arguments
        with self.assertRaisesRegex(TypeError, "must be specified"):
            proxy = JProxy(itf1)

    def testProxyDeclFail2(self):
        itf1 = self.package.TestInterface1
        # Not a str, JClass, or str
        with self.assertRaisesRegex(TypeError, "is not a Java interface"):
            proxy = JProxy(int(1), dict={})

    def testProxyImplementsForm1(self):
        itf1 = self.package.TestInterface1
        itf2 = self.package.TestInterface2

        @JImplements(itf1)
        class MyImpl(object):
            @JOverride
            def testMethod1(self):
                pass

    def testDefault1(self):
        itf1 = self.package.TestInterface1

        @JImplements(itf1)
        class MyImpl(object):
            @JOverride
            def testMethod1(self):
                pass

        obj = itf1@MyImpl()
        self.assertEqual(obj.testDefault(), 1234)

    def testDefaultArg(self):
        # A default method that isn't overridden but takes an argument
        # must still fall through to the interface's default
        # implementation correctly. See #1256.
        itf1 = self.package.TestInterface1

        @JImplements(itf1)
        class MyImpl(object):
            @JOverride
            def testMethod1(self):
                pass

        obj = itf1@MyImpl()
        self.assertEqual(obj.testDefaultArg(41), 42)

    def testDefault2(self):
        itf1 = self.package.TestInterface1

        @JImplements(itf1)
        class MyImpl(object):
            @JOverride
            def testMethod1(self):
                pass

            @JOverride
            def testDefault(self):
                return 5678

        obj = itf1@MyImpl()
        self.assertEqual(obj.testDefault(), 5678)

    def testProxyImplementsForm2(self):
        itf1 = self.package.TestInterface1
        itf2 = self.package.TestInterface2

        @JImplements(itf1, itf2)
        class MyImpl(object):
            @JOverride
            def testMethod1(self):
                pass

            @JOverride
            def testMethod2(self):
                pass

            @JOverride
            def write(self):
                pass

    def testProxyImplementsForm3(self):
        @JImplements("jpype.proxy.TestInterface1")
        class MyImpl(object):
            @JOverride
            def testMethod1(self):
                pass

    def testProxyImplementsForm4(self):
        @JImplements("jpype.proxy.TestInterface1", "jpype.proxy.TestInterface2")
        class MyImpl(object):
            @JOverride
            def testMethod1(self):
                pass

            @JOverride
            def testMethod2(self):
                pass

            @JOverride
            def write(self):
                pass

    def testProxyImplementsFail1(self):
        with self.assertRaisesRegex(TypeError, "least one Java interface"):
            # Empty interfaces
            @JImplements()
            class MyImpl(object):
                @JOverride
                def testMethod1(self):
                    pass

    def testProxyImplementsFail2(self):
        with self.assertRaisesRegex(TypeError, "is not a Java interface"):
            # Wrong type
            @JImplements(int(1))
            class MyImpl(object):
                @JOverride
                def testMethod1(self):
                    pass

    def testProxyImplementsFail3(self):
        with self.assertRaisesRegex(NotImplementedError, "requires method"):
            # Missing implementation
            @JImplements("jpype.proxy.TestInterface1")
            class MyImpl(object):
                def testMethod1(self):
                    pass

    def testProxyImplementsFail4(self):
        with self.assertRaisesRegex(TypeError, "is not a Java interface"):
            # extends
            @JImplements("java.lang.StringBuilder")
            class MyImpl(object):
                def testMethod1(self):
                    pass

    def testProxyWithDict(self):
        d = {
            'testMethod1': _testMethod1,
            'testMethod2': _testMethod2,
        }
        itf1 = self.package.TestInterface1
        itf2 = self.package.TestInterface2
        proxy = JProxy([itf1, itf2], dict=d)

        result = self._triggers.testProxy(proxy)

        expected = ['Test Method1 = 33', 'Test Method2 = 32']
        self.assertSequenceEqual(result, expected)

    def testProxyWithDictInherited(self):
        d = {
            'testMethod2': _testMethod2,
            'testMethod3': _testMethod3,
        }
        itf3 = self.package.TestInterface3
        proxy = JProxy(itf3, dict=d)

        result = self._triggers.testProxy(proxy)

        expected = ['Test Method2 = 32', 'Test Method3 = Foo']
        self.assertSequenceEqual(result, expected)

    def testProxyWithInst(self):
        itf3 = self.package.TestInterface3
        c = C()
        proxy = JProxy(itf3, inst=c)

        result = self._triggers.testProxy(proxy)

        expected = ['Test Method2 = 42', 'Test Method3 = Bar']
        self.assertSequenceEqual(result, expected)

    def testProxyWithThread(self):
        itf = self.package.TestThreadCallback
        tcb = ThreadCallbackImpl()
        proxy = JProxy(itf, inst=tcb)

        self._triggers().testProxyWithThread(proxy)
        self.assertEqual(tcb.values, ['Waiting for thread start',
                                      '1', '2', '3',
                                      'Thread finished'])

    def testProxyWithArguments(self):
        itf2 = self.package.TestInterface2
        c = C()
        proxy = JProxy(itf2, inst=c)

        result = self._triggers().testCallbackWithParameters(proxy)

        bytes, start, length = result
        self.assertSequenceEqual(bytes, [1, 2, 3, 4])
        self.assertEqual(start, 12)
        self.assertEqual(length, 13)

    def testProxyWithMultipleInterface(self):
        itf1 = self.package.TestInterface1
        itf2 = self.package.TestInterface2
        c = C()
        proxy = JProxy([itf1, itf2], inst=c)

        try:
            result = self._triggers.testProxy(proxy)
        except Exception as ex:
            raise ex

        expected = ['Test Method1 = 43', 'Test Method2 = 42']
        self.assertSequenceEqual(result, expected)

    def testProxyWithMultipleInterfaceInherited(self):
        itf2 = self.package.TestInterface2
        itf3 = self.package.TestInterface3
        c = C()
        proxy = JProxy([itf2, itf3], inst=c)

        result = self._triggers().testCallbackWithParameters(proxy)

        bytes, start, length = result
        self.assertSequenceEqual(bytes, [1, 2, 3, 4])
        self.assertEqual(start, 12)
        self.assertEqual(length, 13)

    def testProxyJObjectCast(self):
        jrun = JClass('java.lang.Runnable')
        jobj = JClass("java.lang.Object")

        @JImplements(jrun)
        class MyClass(object):
            @JOverride
            def run(self):
                pass
        self.assertIsInstance(JObject(MyClass(), jrun), jrun)
        self.assertIsInstance(JObject(MyClass()), jobj)

    def testProxyConvert(self):
        # This was tests that arguments and "self" both
        # convert to the same object
        TestInterface5 = JClass("jpype.proxy.TestInterface5")
        ProxyTriggers = JClass("jpype.proxy.ProxyTriggers")

        @JImplements(TestInterface5)
        class Bomb(object):
            @JOverride
            def equals(self, other):
                return type(self) == type(other)

        b = Bomb()
        t = ProxyTriggers()
        self.assertTrue(t.testEquals(b))

    def testProxyBoth(self):
        myobj = object()
        def myimpl(x):
            self.assertEqual(myobj, x)
            return 33
        d = {
            'testMethod1': myimpl,
        }
        itf1 = self.package.TestInterface1
        jobj = itf1@JProxy(inst=myobj, dict=d, intf=itf1)
        self.assertEqual(jobj.testMethod1(), 33)

    def testValid(self):
        @JImplements("java.util.Comparator")
        class ValidComparator(object):
            @JOverride
            def compare(self, _o1, _o2):
                return 0

            @JOverride
            def equals(self, _obj):
                return True
        arr = JArray(JString)(["a", "b"])
        java.util.Arrays.sort(arr, ValidComparator())

    def testRaisePython(self):
        @JImplements("java.util.Comparator")
        class RaiseException(object):
            def __init__(self, exc):
                self.exc = exc

            @JOverride
            def compare(self, _o1, _o2):
                raise self.exc("nobody expects the Python exception!")

            @JOverride
            def equals(self, _obj):
                return True
        arr = JArray(JString)(["a", "b"])
        with self.assertRaises(TypeError):
            java.util.Arrays.sort(arr, RaiseException(TypeError))
        with self.assertRaises(ValueError):
            java.util.Arrays.sort(arr, RaiseException(ValueError))
        with self.assertRaises(SyntaxError):
            java.util.Arrays.sort(arr, RaiseException(SyntaxError))
        with self.assertRaises(java.lang.RuntimeException):
            java.util.Arrays.sort(
                arr, RaiseException(java.lang.RuntimeException))

    def testBad(self):
        @JImplements("java.util.Comparator")
        class TooManyParams(object):
            @JOverride
            def compare(self, _o1, _o2, _o3):
                return 0

            @JOverride
            def equals(self, _obj):
                return True

        @JImplements("java.util.Comparator")
        class TooFewParams(object):
            @JOverride
            def compare(self, _o1):
                return 0

            @JOverride
            def equals(self, _obj):
                return True

        arr = JArray(JString)(["a", "b"])
        with self.assertRaises(TypeError):
            java.util.Arrays.sort(arr, TooManyParams())
        with self.assertRaises(TypeError):
            java.util.Arrays.sort(arr, TooFewParams())

    def testUnwrap(self):
        fixture = JClass("jpype.common.Fixture")()

        @JImplements("java.io.Serializable")
        class Q(object):
            pass

        q = Q()
        self.assertEqual(JProxy.unwrap(q), q)
        q2 = fixture.callObject(q)
        self.assertEqual(JProxy.unwrap(q2), q)

        class R(object):
            pass
        r = R()
        s = JProxy("java.io.Serializable", inst=r)
        self.assertEqual(JProxy.unwrap(s), r)
        s2 = fixture.callObject(s)
        self.assertEqual(JProxy.unwrap(s2), r)

    def testConvert(self):
        fixture = JClass("jpype.common.Fixture")()

        class R(object):
            pass
        r = R()
        # Verify with not asked to auto convert it doesn't
        s = JProxy("java.io.Serializable", inst=r)
        s2 = fixture.callObject(s)
        self.assertEqual(s2, s)
        self.assertNotEqual(s2, r)

        # Verify that when asked to auto convert it does
        s = JProxy("java.io.Serializable", inst=r, convert=True)
        s2 = fixture.callObject(s)
        self.assertNotEqual(s2, s)
        self.assertEqual(s2, r)

    def testMethods(self):
        fixture = JClass("jpype.common.Fixture")()

        @JImplements("java.io.Serializable")
        class R(object):
            pass
        r = R()
        s = JObject(r)
        # Check if Java will be able to work with this object safely
        self.assertTrue(s.equals(s))
        self.assertIsInstance(s.getClass(), java.lang.Class)
        self.assertIsInstance(s.toString(), java.lang.String)
        self.assertIsInstance(s.hashCode(), int)

    def testMethods2(self):
        fixture = JClass("jpype.common.Fixture")()

        class R(object):
            pass
        r = JProxy("java.io.Serializable", inst=R())
        s = JObject(r)
        # Check if Java will be able to work with this object safely
        self.assertTrue(s.equals(s))
        self.assertIsInstance(s.getClass(), java.lang.Class)
        self.assertIsInstance(s.toString(), java.lang.String)
        self.assertIsInstance(s.hashCode(), int)

    def testToStringUsesStr(self):
        # Without a toString method, Java's toString() calls the
        # instance's __str__.
        @JImplements("java.util.function.DoubleUnaryOperator")
        class R(object):
            @JOverride
            def applyAsDouble(self, d):
                return d

            def __str__(self):
                return "R-str"
        s = JObject(R(), "java.util.function.DoubleUnaryOperator")
        self.assertEqual(s.toString(), "R-str")

    def testDeferredCheckingFailure(self):
        @JImplements("java.lang.Runnable", deferred=True)
        class MyImpl(object):
            pass

        with self.assertRaisesRegex(NotImplementedError, "requires method"):
            MyImpl()

    def testDeferredCheckingValid(self):
        @JImplements("java.lang.Runnable", deferred=True)
        class MyImpl(object):
            @JOverride
            def run(self):
                pass

        assert isinstance(MyImpl(), MyImpl)

    def testWeak(self):
        hc = java.lang.System.identityHashCode

        @JImplements("java.io.Serializable")
        class MyObj(object):
            pass

        def f():
            obj = MyObj()
            jobj = JObject(obj)
            i = hc(obj)
            return i, obj
        i0, obj = f()
        i1 = hc(obj)
        # These should be the same if unless the reference was broken
        self.assertEqual(i0, i1)

    def testFunctional(self):
        def SupplierFunc():
            return 561
        js = JObject(SupplierFunc, "java.util.function.Supplier")
        self.assertEqual(js.get(), 561)

    def testFunctionalLambda(self):
        js = JObject(lambda x: 2 * x, "java.util.function.DoubleUnaryOperator")
        self.assertEqual(js.applyAsDouble(1), 2.0)

    @common.requireInstrumentation
    def testFunctionalConversionFaultDoesNotLeak(self):
        # Regression test for JPConversionFunctional::convert()
        # (native/common/jp_functional.cpp): converting a plain Python
        # callable into a Java functional interface builds a fresh
        # PyJPProxy "self" by hand (tp_alloc, not going through
        # PyJPProxy_new), and the JPProxyFunctional constructor plus
        # getProxy() both do real JNI work that can throw. A manual
        # Py_INCREF/Py_DECREF-with-try/catch version of this leaked self
        # (and its incref'd target/dispatch refs) permanently on any
        # exception there -- fixed by wrapping self in this codebase's
        # own JPPyObject RAII instead of hand-rolling the equivalent.
        #
        # The successful path releases its extra references
        # asynchronously (the usual NativeReferenceQueue phantom-ref
        # cleanup, same as every other proxy in this file), not
        # immediately on del -- so this settles Python and Java GC before
        # comparing refcounts, same technique the leak-sweep
        # investigations elsewhere in this codebase use, rather than
        # checking immediately after the call.
        import gc
        import time

        def settle():
            gc.collect()
            runtime.gc()
            time.sleep(1.0)
            runtime.gc()
            gc.collect()

        def f(x):
            return 2 * x

        def warmup(x):
            return x

        # Initialize the functional interface before arming the fault: a fault
        # during first-use class initialization leaves the class permanently
        # failed, so the normal use after the fault would not be possible.
        JObject(warmup, "java.util.function.DoubleUnaryOperator")

        runtime = java.lang.Runtime.getRuntime()

        initial = sys.getrefcount(f)
        _jpype.fault("JPJavaFrame::CallObjectMethodA")
        with self.assertRaisesRegex(SystemError, "fault"):
            JObject(f, "java.util.function.DoubleUnaryOperator")
        settle()
        final = sys.getrefcount(f)
        self.assertEqual(initial, final)

        # Still usable normally afterward.
        js = JObject(f, "java.util.function.DoubleUnaryOperator")
        self.assertEqual(js.applyAsDouble(1), 2.0)

    def testBadImplements(self):
        with self.assertRaises(TypeError):
            @JImplements("java.lang.Runnable")
            def MyImpl(object):
                @JOverride
                def run(self):
                    pass

    def testInitCalledOnce(self):
        for deferred in (False, True):
            calls = []

            @JImplements("java.lang.Runnable", deferred=deferred)
            class R:
                def __init__(self, x, y=None):
                    calls.append((x, y))

                @JOverride
                def run(self):
                    pass

            R(1, y=2)
            self.assertEqual(calls, [(1, 2)], "deferred=%s" % deferred)

    def testInternal(self):
        with self.assertRaises(TypeError):
            _jpype._JProxy(None, None, None)
        with self.assertRaises(TypeError):
            _jpype._JProxy(None, None, [])
        with self.assertRaises(TypeError):
            _jpype._JProxy(None, None, [type])

    def testInternalHashCodeOfUnhashableTarget(self):
        # The hash error must surface as the original TypeError, not a
        # SystemError from returning a result with an exception set.
        proxy = _jpype._JProxy([], None, [JClass("java.lang.Runnable")])
        with self.assertRaises(TypeError):
            proxy.hashCode()

    # Free-threaded runs (pytest-run-parallel): this counts process-wide gc
    # objects, so once common.threadUnsafe is available on master, decorate
    # this test with it.
    def testInternalArgumentErrorsDoNotLeak(self):
        import gc
        gc.collect()
        # Hold strong references to proxies left over from earlier tests.
        # Their lifetime is otherwise tied to the Java side, which may
        # release them while the loop runs and make the count drop; pinned
        # here, the count can only change by what the loop itself leaks.
        before = [o for o in gc.get_objects() if type(o) is _jpype._JProxy]
        try:
            for _ in range(100):
                for bad in [(None, None, 5), (None, None, []),
                            (None, None, [1]), ()]:
                    with self.assertRaises(TypeError):
                        _jpype._JProxy(*bad)
            gc.collect()
            after = sum(1 for o in gc.get_objects()
                        if type(o) is _jpype._JProxy)
            self.assertEqual(len(before), after)
        finally:
            del before


    def testDeadWeakrefProxyIsNotAProxy(self):
        # isinstance() on a dead weakref.proxy raises, which must not be
        # read as "is a proxy" (#1657).  Runnable is used because no test
        # registers a conversion to it whose isinstance() check could raise
        # first.
        import gc
        import weakref

        class T:
            pass
        t = T()
        dead = weakref.proxy(t)
        del t
        gc.collect()
        try:
            with self.assertRaises(TypeError):
                JObject(dead, JClass("java.lang.Runnable"))
        finally:
            # Other tests call isinstance() on everything in
            # gc.get_objects(), which raises for a dead proxy.
            del dead

    def testClassClaimingProxyIsNotAProxy(self):
        # An object whose __class__ claims to be a proxy is not one (#1657).
        class Liar:
            @property  # type: ignore[misc]
            def __class__(self):
                return _jpype._JProxy
        with self.assertRaises(TypeError):
            JClass("java.lang.Thread")(Liar())

    def testConversionReturningFakeProxy(self):
        # A conversion that returns an object claiming to be a proxy must
        # not be read as one (#1657).
        class Marker:
            pass

        class Liar:
            @property  # type: ignore[misc]
            def __class__(self):
                return _jpype._JProxy

        # Registered on a test-only interface: conversions are global.
        @JConversion("jpype.proxy.TestInterface2", instanceof=Marker)
        def _convert(jcls, obj):
            return Liar()
        with self.assertRaises(TypeError):
            self._triggers().testCallbackWithParameters(Marker())


@subrun.TestCase(individual=True)
class TestProxyDefinitionWithoutJVM(common.JPypeTestCase):
    def setUp(self):
        # Explicitly *don't* call the parent setUp as this would start the JVM.
        pass

    @contextlib.contextmanager
    def assertRaisesJVMNotRunning(self):
        with self.assertRaisesRegex(
                RuntimeError, "Java Virtual Machine is not running"):
            yield

    def testDeferredCheckingNeedsJVM(self):
        @JImplements("java.lang.Runnable", deferred=True)
        class MyImpl(object):
            pass

        with self.assertRaisesJVMNotRunning():
            MyImpl()

    def testNotDeferredChecking(self):
        with self.assertRaisesJVMNotRunning():
            @JImplements("java.lang.Runnable", deferred=False)
            class MyImpl(object):
                pass

    def testDeferredDefault(self):
        with self.assertRaisesJVMNotRunning():
            @JImplements("java.lang.Runnable")
            class MyImpl(object):
                pass

    def testValidDeferredJVMNotRunning(self):
        @JImplements("java.lang.Runnable", deferred=True)
        class MyImpl(object):
            @JOverride
            def run(self):
                pass

        with self.assertRaisesJVMNotRunning():
            MyImpl()

    def testValidDeferredJVMRunning(self):
        @JImplements("java.lang.Runnable", deferred=True)
        class MyImpl(object):
            @JOverride
            def run(self):
                pass

        startJVM()
        assert isinstance(MyImpl(), MyImpl)

    def testDeferredPreservesMetadata(self):
        @JImplements("java.lang.Runnable", deferred=True)
        class MyImpl(object):
            """My deferred runnable."""
            @JOverride
            def run(self):
                """Run docs."""
                pass

        self.assertEqual(MyImpl.__doc__, "My deferred runnable.")
        self.assertEqual(MyImpl.__name__, "MyImpl")
        self.assertEqual(MyImpl.__module__, __name__)
        self.assertEqual(MyImpl.run.__name__, "run")
        self.assertEqual(MyImpl.run.__doc__, "Run docs.")
        self.assertEqual(MyImpl.run.__qualname__.split(".")[-1], "run")


class ProxyReturnConversionTestCase(common.JPypeTestCase):
    """ A proxy return value is converted like a method argument: implicit
    conversions are accepted, explicit (narrowing) ones are not. """

    def _proxy(self, interface, method, value):
        # Calling through the Java object makes the return value go through
        # the Java return-type conversion; the Python object would not.
        namespace = {method: JOverride(lambda self: value)}
        return JObject(JImplements(interface)(type("P", (), namespace))())

    def testFloatToIntRejected(self):
        for value in (1.5, 2.0):
            proxy = self._proxy("java.util.function.IntSupplier", "getAsInt", value)
            with self.assertRaises(TypeError, msg=repr(value)):
                proxy.getAsInt()

    def testFloatToOtherIntegralRejected(self):
        for interface, method in (("java.util.function.LongSupplier", "getAsLong"),
                                  ("java.util.function.BooleanSupplier", "getAsBoolean")):
            proxy = self._proxy(interface, method, 1.5)
            with self.assertRaises(TypeError, msg=interface):
                getattr(proxy, method)()

    def testLibraryFloatToIntRejected(self):
        np = __import__("pytest").importorskip("numpy")
        proxy = self._proxy("java.util.function.IntSupplier", "getAsInt", np.float64(1.5))
        with self.assertRaises(TypeError):
            proxy.getAsInt()

    def testIntegralToIntAccepted(self):
        for value in (5, True, JInt(7)):
            proxy = self._proxy("java.util.function.IntSupplier", "getAsInt", value)
            self.assertEqual(proxy.getAsInt(), int(value))

    def testWideningAccepted(self):
        # int -> double and float -> double are implicit, as for arguments.
        for value in (3, 1.5, JInt(2)):
            proxy = self._proxy("java.util.function.DoubleSupplier", "getAsDouble", value)
            self.assertEqual(proxy.getAsDouble(), float(value))
        proxy = self._proxy("java.util.function.LongSupplier", "getAsLong", 2 ** 40)
        self.assertEqual(proxy.getAsLong(), 2 ** 40)

    def testLambdaFloatToIntRejected(self):
        # A Python callable passed as a functional interface is a proxy too.
        # True division gives a float even when the result is whole.
        half = JObject(lambda x: x / 2, "java.util.function.IntUnaryOperator")
        with self.assertRaises(TypeError):
            half.applyAsInt(4)
        half = JObject(lambda x: x // 2, "java.util.function.IntUnaryOperator")
        self.assertEqual(half.applyAsInt(4), 2)

    def testReferenceReturnsAccepted(self):
        proxy = self._proxy("java.util.function.Supplier", "get", "text")
        self.assertEqual(proxy.get(), "text")
        proxy = self._proxy("java.util.function.Supplier", "get", None)
        self.assertIsNone(proxy.get())

    def testNumpyBoolToIntegralRejected(self):
        # NumPy before 2.3 gives bool_ an __index__, but it is not an integer.
        np = __import__("pytest").importorskip("numpy")
        for interface, method in (("java.util.function.IntSupplier", "getAsInt"),
                                  ("java.util.function.LongSupplier", "getAsLong"),
                                  ("jpype.types.VirtualTest$ShortSupplier", "get"),
                                  ("jpype.types.VirtualTest$ByteSupplier", "get")):
            proxy = self._proxy(interface, method, np.bool_(True))
            with self.assertRaisesRegex(TypeError, "explicit conversion", msg=interface):
                getattr(proxy, method)()
        proxy = self._proxy("java.util.function.BooleanSupplier", "getAsBoolean", np.bool_(True))
        self.assertTrue(proxy.getAsBoolean())

    def _assertBoxedReturnRejected(self, value):
        for name in ("Integer", "Long", "Short", "Byte"):
            proxy = self._proxy("jpype.proxy.ReturnTypes$%sSupplier" % name, "get", value)
            with self.assertRaisesRegex(TypeError, "explicit conversion", msg=(name, value)):
                proxy.get()

    def testBoxedReturnNumberRejected(self):
        self._assertBoxedReturnRejected(decimal.Decimal("1.5"))
        self._assertBoxedReturnRejected(fractions.Fraction(3, 2))

    def testBoxedReturnNumpyRejected(self):
        np = __import__("pytest").importorskip("numpy")
        self._assertBoxedReturnRejected(np.float32(1.5))
        self._assertBoxedReturnRejected(np.bool_(True))

    def testBoxedReturnIntAccepted(self):
        for name in ("Integer", "Long", "Short", "Byte"):
            proxy = self._proxy("jpype.proxy.ReturnTypes$%sSupplier" % name, "get", 5)
            self.assertEqual(proxy.get(), 5)

    def testArrayReturn(self):
        np = __import__("pytest").importorskip("numpy")
        interface = "jpype.proxy.ReturnTypes$IntArraySupplier"
        for value in ([1.5, 2.5], np.array([1.5, 2.5])):
            proxy = self._proxy(interface, "get", value)
            with self.assertRaises(TypeError, msg=repr(value)):
                proxy.get()
        for value in ([1, 2], np.array([1, 2])):
            proxy = self._proxy(interface, "get", value)
            self.assertEqual(list(proxy.get()), [1, 2])
