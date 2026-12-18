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
import common


class JCallerSensitiveCase(common.JPypeTestCase):
    """ Test for caller sensitive methods.

    Java uses a special pattern to deal with the security manager.  It
    uses the stack to find the callers class and then decides if the
    call is permitted.  But when we call from JNI there is no class.
    Thus, we need a special caller pattern which proxies to Java and
    then calls the method.

    This alternative method has to be tested against all of the
    different patterns (static, member), returning (void, primitive, object),
    called with (nothing, object, primitive, many, varargs)

    Unfortunately, the actual problematic method in Java is private,
    so we can't get to it directly.  Thus will will perform indirect tests.

    For now we do not support caller sensitive constructors.
    """

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        if not jpype.getJVMVersion() > (1, 8, 0):
            raise common.unittest.SkipTest

        self.Class = jpype.JClass("jpype.method.Caller")
        self.obj = self.Class()

    def testCallStatic(self):
        self.assertIsInstance(self.Class.callObjectStatic(), self.Class)

    def testCallStaticAsMember(self):
        self.assertIsInstance(self.obj.callObjectStatic(), self.Class)

    def testCallMember(self):
        self.assertIsInstance(self.obj.callObjectMember(), self.Class)

    def testCallMemberFromClass(self):
        self.assertIsInstance(
            self.Class.callObjectMember(self.obj), self.Class)

    def testCallVoidStatic(self):
        self.assertEqual(self.Class.callVoidStatic(), None)

    def testCallVoidStaticAsMember(self):
        self.assertEqual(self.obj.callVoidStatic(), None)

    def testCallVoidMemberFromClass(self):
        self.assertEqual(self.Class.callVoidMember(self.obj), None)

    def testCallIntegerStatic(self):
        self.assertEqual(self.Class.callIntegerStatic(), 123)

    def testCallIntegerMember(self):
        self.assertEqual(self.obj.callIntegerMember(), 123)

    def testCallIntegerStaticAsMember(self):
        self.assertEqual(self.obj.callIntegerStatic(), 123)

    def testCallIntegerMemberFromClass(self):
        self.assertEqual(self.Class.callIntegerMember(self.obj), 123)

    def testArgs(self):
        self.assertEqual(self.obj.callArgs(1, 2), 2)

    def testArgsFromClass(self):
        self.assertEqual(self.Class.callArgs(self.obj, 1, 2), 2)

    def testPrimitive(self):
        self.assertEqual(self.obj.callArg1(123), 123)

    def testPrimitiveFromClass(self):
        self.assertEqual(self.Class.callArg1(self.obj, 125), 125)

    def testVarArgs(self):
        self.assertEqual(tuple(self.obj.callVarArgs(1, 2, 3)), (2, 3))

    def testVarArgsFromClass(self):
        self.assertEqual(
            tuple(self.Class.callVarArgs(self.obj, 1, 2, 3)), (2, 3))

    def testDeclaredMethod(self):
        self.assertIsInstance(jpype.java.lang.Object.class_.getDeclaredMethod(
            'wait'), jpype.java.lang.reflect.Method)

    def testStackWalker1(self):
        with self.assertRaises(jpype.java.lang.IllegalCallerException):
            self.obj.callStackWalker1()

    def testStackWalker2(self):
        self.assertEqual(self.obj.callStackWalker2(), jpype.JClass(
            jpype.java.lang.Class.forName("org.jpype.Reflector0")).class_)

    PRIMITIVES = [
        ("callBoolean", True, False),
        ("callByte", 5, 6),
        ("callChar", "a", "b"),
        ("callShort", 300, 301),
        ("callArg1", 41, 41),
        ("callLong", 2**40, 2**40 + 1),
        ("callFloat", 1.5, 3.0),
        ("callDouble", 0.25, 0.5),
    ]

    def testPrimitiveKinds(self):
        for method, value, expected in self.PRIMITIVES:
            with self.subTest(method=method, receiver="bound"):
                self.assertEqual(getattr(self.obj, method)(value), expected)
            with self.subTest(method=method, receiver="class"):
                self.assertEqual(getattr(self.Class, method)(self.obj, value), expected)

    def testStaticPrimitive(self):
        self.assertEqual(self.Class.callLongStatic(2**40), 2**40 + 1)
        self.assertEqual(self.obj.callLongStatic(2**40), 2**40 + 1)

    def testArray(self):
        self.assertEqual(list(self.obj.callArray([1, 2, 3])), [1, 2, 3])

    def testVarArgsEmpty(self):
        self.assertEqual(tuple(self.obj.callVarArgs(1)), ())

    def testThrows(self):
        with self.assertRaisesRegex(jpype.JClass("java.lang.IllegalStateException"), "boom"):
            self.obj.callThrows("boom")

    @common.requireInstrumentation
    def testReflectivePath(self):
        # Entering the reflective call raises while this fault is set.
        self.addCleanup(_jpype.fault, None)
        calls = [
            ("static", lambda: self.Class.callLongStatic(1)),
            ("static as member", lambda: self.obj.callLongStatic(1)),
            ("bound", lambda: self.obj.callLong(1)),
            ("class", lambda: self.Class.callLong(self.obj, 1)),
            ("null", lambda: self.Class.callLong(None, 1)),
        ]
        for name, call in calls:
            with self.subTest(call=name):
                _jpype.fault("JPMethod::invokeCallerSensitive")
                with self.assertRaisesRegex(SystemError, "fault"):
                    call()

    def testNullReceiver(self):
        # The same errors as a call made directly through JNI.
        NPE = jpype.JClass("java.lang.NullPointerException")
        for receiver in (None, jpype.JObject(None, self.Class)):
            with self.subTest(receiver=receiver):
                with self.assertRaises(NPE):
                    self.Class.callIntegerMember(receiver)
                with self.assertRaises(NPE):
                    self.Class.callVoidMember(receiver)
                with self.assertRaises(NPE):
                    self.Class.callLong(receiver, 1)
                with self.assertRaisesRegex(ValueError, "null object"):
                    self.Class.callObjectMember(receiver)


class JCallerSensitiveInterfaceCase(common.JPypeTestCase):
    """A Python implementation of an interface whose methods are caller
    sensitive, called bound and with the Python object as the receiver of
    an unbound call (#1639)."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        if not jpype.getJVMVersion() > (1, 8, 0):
            raise common.unittest.SkipTest
        self.Intf = Intf = jpype.JClass("jpype.method.CallerInterface")

        @jpype.JImplements(Intf)
        class Impl:
            def __init__(self):
                self.voids = 0

            @jpype.JOverride
            def callInt(self, v):
                return v + 1

            @jpype.JOverride
            def callObject(self, v):
                return "<%s>" % v

            @jpype.JOverride
            def callVoid(self):
                self.voids += 1

        self.impl = Impl()

    def receivers(self):
        Intf = self.Intf
        for name, recv in (("python object", self.impl),
                           ("JProxy", jpype.JProxy(Intf, inst=self.impl))):
            yield name, lambda method, *args, r=recv: getattr(Intf, method)(r, *args)
        bound = jpype.JObject(self.impl, Intf)
        yield "bound", lambda method, *args: getattr(bound, method)(*args)

    @common.requireInstrumentation
    def testReflectivePath(self):
        # Entering the reflective call raises while this fault is set.
        self.addCleanup(_jpype.fault, None)
        for name, call in self.receivers():
            for method, args in (("callInt", (1,)), ("callDefault", (1,))):
                with self.subTest(receiver=name, method=method):
                    _jpype.fault("JPMethod::invokeCallerSensitive")
                    with self.assertRaisesRegex(SystemError, "fault"):
                        call(method, *args)
        with self.assertRaisesRegex(SystemError, "fault"):
            _jpype.fault("JPMethod::invokeCallerSensitive")
            self.Intf.callInt(None, 1)

    def testValues(self):
        for name, call in self.receivers():
            with self.subTest(receiver=name):
                self.assertEqual(call("callInt", 41), 42)
                self.assertEqual(call("callObject", "x"), "<x>")
                self.assertEqual(call("callDefault", 1), 3)
                before = self.impl.voids
                self.assertIsNone(call("callVoid"))
                self.assertEqual(self.impl.voids, before + 1)

    def testNullReceiver(self):
        with self.assertRaises(jpype.JClass("java.lang.NullPointerException")):
            self.Intf.callInt(None, 1)
        with self.assertRaisesRegex(ValueError, "null object"):
            self.Intf.callObject(None, "x")
