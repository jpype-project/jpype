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
from jpype import JClass, JProxy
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

    def testInterfaceAccessorRunsOverride(self):
        self.assertEqual(self.Itf.m(self.Overrides()), "Overrides.m")
        self.assertEqual(self.Itf.m(self.Derived()), "Derived.m")

    def testInterfaceAccessorRunsDefaultWhenNotOverridden(self):
        self.assertEqual(self.Itf.m(self.Inherits()), "Itf.m")

    def testInheritedDefaultAccessorIsVirtual(self):
        # Inherits does not declare m, so Inherits.m is the interface method.
        self.assertEqual(self.Inherits.m(self.Derived()), "Derived.m")
        self.assertEqual(self.Inherits.m(self.Inherits()), "Itf.m")

    def testOverridingClassAccessorUsesItsOwnBody(self):
        # A method a class declares itself keeps the non-virtual accessor.
        self.assertEqual(self.Overrides.m(self.Overrides()), "Overrides.m")

    def testAbstractAccessorIsVirtual(self):
        self.assertEqual(self.Itf.abs(self.Overrides()), "Overrides.abs")

    def testProxyOverridingDefault(self):
        class Impl:
            def m(self):
                return "python m"

            def abs(self):
                return "python abs"
        px = JProxy(self.Itf, inst=Impl())
        self.assertEqual(self.Itf.m(px), "python m")

    def testStaticInterfaceMethodHasNoReceiver(self):
        # A static interface method is not called virtually: there is no
        # receiver to dispatch on.
        self.assertEqual(self.Itf.s(), "Itf.s")
        self.assertEqual(self.Inherits.s(), "Itf.s")
        with self.assertRaises(TypeError):
            self.Itf.s(self.Inherits())
