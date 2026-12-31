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
from jpype import JClass, JImplements, JOverride, JProxy
import common


class InterfaceCallTestCase(common.JPypeTestCase):
    """Function accessors call interface methods virtually (user guide,
    "Get attribute"), except static interface methods, which have no
    receiver."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.Itf = JClass("jpype.interfacecall.Itf")
        self.Inherits = JClass("jpype.interfacecall.Inherits")
        self.Overrides = JClass("jpype.interfacecall.Overrides")
        self.Derived = JClass("jpype.interfacecall.Derived")
        self.Sub = JClass("jpype.interfacecall.Sub")
        self.AbstractBase = JClass("jpype.interfacecall.AbstractBase")
        self.Concrete = JClass("jpype.interfacecall.Concrete")

    def testInterfaceAccessorRunsOverride(self):
        self.assertEqual(self.Itf.m(self.Overrides()), "Overrides.m")
        self.assertEqual(self.Itf.m(self.Derived()), "Derived.m")

    def testInterfaceAccessorRunsDefaultWhenNotOverridden(self):
        # A control: no override exists, so a virtual and a non-virtual call
        # give the same answer.
        self.assertEqual(self.Itf.m(self.Inherits()), "Itf.m")

    def testInheritedDefaultAccessorIsVirtual(self):
        # Inherits does not declare m, so Inherits.m is the interface method.
        self.assertEqual(self.Inherits.m(self.Derived()), "Derived.m")
        self.assertEqual(self.Inherits.m(self.Inherits()), "Itf.m")

    def testOverridingClassAccessorUsesItsOwnBody(self):
        # A method a class declares itself keeps the non-virtual accessor: a
        # subclass that overrides it is hidden, as the user guide says.
        self.assertEqual(self.Overrides.m(self.Sub()), "Overrides.m")
        self.assertEqual(self.Sub.m(self.Sub()), "Sub.m")

    def testAbstractAccessorIsVirtual(self):
        self.assertEqual(self.Itf.abs(self.Overrides()), "Overrides.abs")
        # The interface clause already makes the call above virtual.  An
        # abstract method of a class has no body to call non-virtually, so
        # only the abstract clause separates this one.
        self.assertEqual(self.AbstractBase.name(self.Concrete()), "Concrete.name")

    def testProxyOverridingDefault(self):
        class Impl:
            def m(self):
                return "python m"

            def abs(self):
                return "python abs"
        # This pins the interface clause: the receiver is a Python proxy and
        # the method is the interface's own default.  The proxy-method clause
        # is pinned by testProxyClassAccessorIsVirtual.
        px = JProxy(self.Itf, inst=Impl())
        self.assertEqual(self.Itf.m(px), "python m")

    def testProxyClassAccessorIsVirtual(self):
        # An accessor on the generated proxy class itself: its methods have
        # no body, and only a virtual call reaches the invocation handler.
        # The class is not an interface, so only the proxy-method clause
        # separates this from the nonvirtual call, which would run the
        # interface's default body instead of the handler.
        @JImplements("java.lang.reflect.InvocationHandler")
        class Handler:
            @JOverride
            def invoke(self, proxy, method, args):
                return "handler " + str(method.getName())
        Proxy = JClass("java.lang.reflect.Proxy")
        px = Proxy.newProxyInstance(self.Itf.class_.getClassLoader(),
                                    [self.Itf.class_], Handler())
        self.assertTrue(Proxy.isProxyClass(px.getClass()))
        self.assertEqual(type(px).m(px), "handler m")

    def testStaticInterfaceMethodHasNoReceiver(self):
        # A static interface method is not called virtually: there is no
        # receiver to dispatch on.  It is called on the interface only, as
        # Java does not inherit it.
        self.assertEqual(self.Itf.s(), "Itf.s")
