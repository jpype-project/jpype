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
from jpype import JClass, JImplements, JObject, JOverride, JProxy
import common


class UnboundProxyReceiverTestCase(common.JPypeTestCase):
    """An interface method called through the class, with a Python
    implementation as the receiver, e.g. ``Runnable.run(task)`` (#1639).
    The receiver is converted to a java.lang.reflect.Proxy."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.Runnable = JClass("java.lang.Runnable")
        self.Function = JClass("java.util.function.Function")
        self.IntUnaryOperator = JClass("java.util.function.IntUnaryOperator")
        self.Comparator = JClass("java.util.Comparator")
        self.Supplier = JClass("java.util.function.Supplier")

        @JImplements(self.Runnable)
        class Task:
            def __init__(self):
                self.calls = 0

            @JOverride
            def run(self):
                self.calls += 1

        @JImplements(self.Function)
        class Wrap:
            @JOverride
            def apply(self, x):
                return "<%s>" % x

        @JImplements(self.IntUnaryOperator)
        class Twice:
            @JOverride
            def applyAsInt(self, x):
                return 2 * x

        @JImplements(self.Comparator)
        class Order:
            @JOverride
            def compare(self, a, b):
                return (a > b) - (a < b)

            @JOverride
            def equals(self, other):
                return self is other

        @JImplements(self.Supplier)
        class Fails:
            @JOverride
            def get(self):
                raise ValueError("from python")

        self.Task, self.Wrap, self.Twice, self.Order, self.Fails = (
            Task, Wrap, Twice, Order, Fails)

    def testVoidReturn(self):
        task = self.Task()
        self.Runnable.run(task)
        self.assertEqual(task.calls, 1)

    def testObjectReturn(self):
        self.assertEqual(self.Function.apply(self.Wrap(), "x"), "<x>")

    def testPrimitiveReturn(self):
        self.assertEqual(self.IntUnaryOperator.applyAsInt(self.Twice(), 21), 42)

    def testPrimitiveArguments(self):
        self.assertEqual(self.Comparator.compare(self.Order(), 1, 2), -1)

    def testDefaultMethod(self):
        reverse = self.Comparator.reversed(self.Order())
        self.assertEqual(reverse.compare(1, 2), 1)
        both = self.Function.andThen(self.Wrap(), self.Wrap())
        self.assertEqual(both.apply("y"), "<<y>>")

    def testObjectMethod(self):
        # Called through Object, the method is Object's own, as for any
        # other class.
        task = self.Task()
        proxy = JObject(task, self.Runnable)
        text = str(JClass("java.lang.Object").toString(task))
        self.assertTrue(text.startswith(str(proxy.getClass().getName()) + "@"), text)

    def testExceptionPropagates(self):
        with self.assertRaisesRegex(ValueError, "from python"):
            self.Supplier.get(self.Fails())

    def testJProxyReceiver(self):
        task = self.Task()
        self.Runnable.run(JProxy(self.Runnable, inst=task))
        self.assertEqual(task.calls, 1)

    def testBoundCallUnchanged(self):
        task = self.Task()
        JObject(task, self.Runnable).run()
        self.assertEqual(task.calls, 1)

    def testNoneReceiver(self):
        # A null receiver keeps the direct call and its errors.
        with self.assertRaises(JClass("java.lang.NullPointerException")):
            self.Runnable.run(None)
        with self.assertRaises(JClass("java.lang.NullPointerException")):
            JClass("java.lang.String").length(None)
        with self.assertRaisesRegex(ValueError, "null object"):
            JClass("java.lang.Object").toString(None)

    def testLambdaReceiver(self):
        calls = []
        self.Runnable.run(lambda: calls.append(1))
        self.assertEqual(calls, [1])
        self.assertEqual(self.Function.apply(lambda x: x + "!", "a"), "a!")

    def testUnrelatedReceiverRejected(self):
        with self.assertRaises(TypeError):
            self.Runnable.run(object())


class ProxyCallsTestCase(common.JPypeTestCase):
    """Every argument and return kind of a call on a Python implemented
    proxy, for each way the receiver can arrive (#1639)."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.RC = RC = JClass("jpype.proxy.ProxyCalls")

        @JImplements(RC)
        class Impl:
            def __init__(self):
                self.voids = []

            @JOverride
            def callBoolean(self, v): return not v
            @JOverride
            def callByte(self, v): return v + 1
            @JOverride
            def callChar(self, v): return chr(ord(v) + 1)
            @JOverride
            def callShort(self, v): return v + 1
            @JOverride
            def callInt(self, v): return v + 1
            @JOverride
            def callLong(self, v): return v + 1
            @JOverride
            def callFloat(self, v): return v * 2
            @JOverride
            def callDouble(self, v): return v * 2
            @JOverride
            def callVoid(self, v): self.voids.append(v)
            @JOverride
            def callObject(self, v): return "<%s>" % v
            @JOverride
            def callArray(self, v): return list(reversed(v))
            @JOverride
            def callVarArgs(self, first, rest): return first + len(rest)
            @JOverride
            def callThrows(self, message): raise ValueError(message)

        self.Impl = Impl

    def receivers(self, impl):
        RC = self.RC
        unbound = {
            "python object": impl,
            "JProxy": JProxy(RC, inst=impl),
        }
        for name, recv in unbound.items():
            yield name, lambda method, *args, r=recv: getattr(RC, method)(r, *args)
        cast = JObject(impl, RC)
        yield "bound", lambda method, *args: getattr(cast, method)(*args)

    CASES = [
        ("callBoolean", (True,), False),
        ("callByte", (5,), 6),
        ("callChar", ("a",), "b"),
        ("callShort", (300,), 301),
        ("callInt", (41,), 42),
        ("callLong", (2**40,), 2**40 + 1),
        ("callFloat", (1.5,), 3.0),
        ("callDouble", (0.25,), 0.5),
        ("callObject", ("x",), "<x>"),
        ("callArray", ([1, 2, 3],), [3, 2, 1]),
        ("callVarArgs", (1, "a", "b"), 3),
        ("callDefault", (1,), 3),
    ]

    def testValues(self):
        impl = self.Impl()
        for name, call in self.receivers(impl):
            for method, args, expected in self.CASES:
                with self.subTest(receiver=name, method=method):
                    result = call(method, *args)
                    if method == "callArray":
                        result = list(result)
                    self.assertEqual(result, expected)

    def testVoid(self):
        impl = self.Impl()
        for i, (name, call) in enumerate(self.receivers(impl)):
            with self.subTest(receiver=name):
                self.assertIsNone(call("callVoid", i))
                self.assertEqual(impl.voids[-1], i)

    def testException(self):
        impl = self.Impl()
        for name, call in self.receivers(impl):
            with self.subTest(receiver=name):
                with self.assertRaisesRegex(ValueError, "boom"):
                    call("callThrows", "boom")

    @common.requireInstrumentation
    def testDirectCall(self):
        # A call on a proxy does not go through reflection: entering the
        # reflective call would raise while this fault is set.
        self.addCleanup(_jpype.fault, None)
        impl = self.Impl()
        # Run once first, so that creating wrapper classes (which makes
        # caller sensitive calls of its own) is done before the fault is set.
        for name, call in self.receivers(impl):
            for method, args, expected in self.CASES:
                call(method, *args)
        _jpype.fault("JPMethod::invokeCallerSensitive")
        for name, call in self.receivers(impl):
            for method, args, expected in self.CASES:
                with self.subTest(receiver=name, method=method):
                    call(method, *args)

    def testReturnedFromJava(self):
        # A proxy handed back by Java is unwrapped to the Python object.
        impl = self.Impl()
        self.assertIs(self.RC.identity(impl), impl)

    def testNoneReceiver(self):
        # As before 1.8: an object return reports the null receiver as
        # ValueError, anything else as NullPointerException.
        NPE = JClass("java.lang.NullPointerException")
        for method, args, _ in self.CASES:
            with self.subTest(method=method):
                error = ValueError if method in ("callObject", "callArray") else NPE
                with self.assertRaises(error):
                    getattr(self.RC, method)(None, *args)


# The handlers append to one static log in JavaProxies.
@common.threadUnsafe
class JavaProxyTestCase(common.JPypeTestCase):
    """Calls on a proxy created by java.lang.reflect.Proxy reach the proxy
    method with the same signature, which picks the Method its handler
    receives."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.JP = JClass("jpype.proxy.JavaProxies")
        self.Wide = JClass("jpype.proxy.JavaProxies$Wide")
        self.Narrow = JClass("jpype.proxy.JavaProxies$Narrow")
        self.Derived = JClass("jpype.proxy.JavaProxies$Derived")

    def call(self, f):
        self.JP.take()
        self.assertEqual(f(), "value")
        return self.JP.take()

    def testCovariantReturn(self):
        # Both interfaces declare get().  The handler receives the same
        # Method as for the matching call from Java: the String one for a
        # call resolving to the most specific return type.  (Which Method
        # the proxy passes for each is up to the JVM.)
        for order in ((self.Wide, self.Narrow), (self.Narrow, self.Wide)):
            p = self.JP.create(*order)
            narrow, wide = str(self.JP.viaNarrow(p)), str(self.JP.viaWide(p))
            with self.subTest(order=[i.__name__ for i in order]):
                self.assertEqual(self.call(lambda: p.get()), narrow)
                self.assertEqual(self.call(lambda: type(p).get(p)), narrow)
                self.assertEqual(self.call(lambda: self.Narrow.get(p)), narrow)
                self.assertEqual(self.call(lambda: self.Wide.get(p)), wide)

    def testNarrowestReturnChosen(self):
        # Of methods differing only in return type, the one with the most
        # specific return type is kept, whatever Class.getMethod returns
        # (on Android it can return the other).
        TM = JClass("org.jpype.manager.TypeManager")
        narrowest = TM.class_.getDeclaredMethod(
            "narrowestReturn", JClass("java.lang.reflect.Method"), JClass("java.util.List"))
        narrowest.setAccessible(True)
        methods = [m for m in self.JP.create(self.Wide, self.Narrow).getClass().getMethods()
                   if m.getName() == "get"]
        self.assertEqual(len(methods), 2)
        Arrays = JClass("java.util.Arrays")
        for chosen in methods:
            for order in (methods, methods[::-1]):
                result = narrowest.invoke(None, chosen, Arrays.asList(*order))
                self.assertEqual(str(result.getReturnType().getName()), "java.lang.String")

        # Only methods of the same name declared by the same class compete:
        # a narrower method inherited from elsewhere, or with another name,
        # does not replace the one Class.getMethod chose.
        wide = [m for m in methods if str(m.getReturnType().getName()) == "java.lang.Object"][0]
        others = Arrays.asList(self.Narrow.class_.getMethod("get"),
                               wide.getDeclaringClass().getMethod("toString"))
        self.assertEqual(narrowest.invoke(None, wide, others), wide)

    def testRedeclaredReturn(self):
        p = self.JP.create(self.Derived)
        self.assertEqual(self.call(lambda: p.get()), "Derived.get/String")
        self.assertEqual(self.call(lambda: type(p).get(p)), "Derived.get/String")

    def testNonPublicInterface(self):
        p = self.JP.hidden()
        self.JP.take()
        self.assertEqual(p.hidden(1), 2)
        self.assertEqual(self.JP.take(), "Hidden.hidden/int")

    def testStaticMethodOfOtherInterface(self):
        # A class does not inherit the static methods of its interfaces, so
        # one with the same signature does not hide the instance method,
        # whichever interface comes first.
        Static = JClass("jpype.proxy.JavaProxies$StaticGet")
        for order in ((Static, self.Narrow), (self.Narrow, Static),
                      (Static, self.Wide, self.Narrow)):
            p = self.JP.create(*order)
            with self.subTest(order=[i.__name__ for i in order]):
                self.assertEqual(self.call(lambda: p.get()), "Narrow.get/String")
                self.assertEqual(self.call(lambda: type(p).get(p)), "Narrow.get/String")
                self.assertEqual(self.call(lambda: self.Narrow.get(p)), "Narrow.get/String")
        self.assertEqual(Static.get(), "static")

    def testStaticMethodWithArgument(self):
        p = self.JP.staticAndHidden()
        self.JP.take()
        self.assertEqual(p.hidden(1), 2)
        self.assertEqual(self.JP.take(), "Hidden.hidden/int")

    def testProxyTarget(self):
        # Each method of a proxy class is called through the method it
        # implements, never the proxy class's own (Android's CheckJNI
        # rejects those).
        TypeManager = JClass("org.jpype.manager.TypeManager")
        target = TypeManager.class_.getDeclaredMethod(
            "proxyTarget", JClass("java.lang.Class"), JClass("java.lang.reflect.Method"))
        target.setAccessible(True)
        cls = self.JP.create(self.Wide, self.Narrow).getClass()
        expected = {
            ("get", "java.lang.Object"): self.Wide,
            ("get", "java.lang.String"): self.Narrow,
            ("equals", "boolean"): JClass("java.lang.Object"),
            ("hashCode", "int"): JClass("java.lang.Object"),
            ("toString", "java.lang.String"): JClass("java.lang.Object"),
        }
        found = set()
        for method in cls.getMethods():
            key = (str(method.getName()), str(method.getReturnType().getName()))
            if key not in expected:
                continue
            found.add(key)
            with self.subTest(method=key):
                result = target.invoke(None, cls, method)
                self.assertEqual(result.getDeclaringClass(), expected[key].class_)
                self.assertEqual(result.getReturnType(), method.getReturnType())
        self.assertEqual(found, set(expected))
