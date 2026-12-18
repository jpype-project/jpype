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
import gc
import sys
import sysconfig
import types
import typing
import weakref

import _jpype
import jpype
from jpype.types import *
import common


class MethodLifetimeTestCase(common.JPypeTestCase):
    # A bound Java method is a _JMethod, which derives from Python's
    # function type and so has its weak reference and attribute slots.

    def testWeakrefCleared(self):
        # The weak reference was never cleared, so it pointed at freed
        # memory once the method was gone.
        fired = []
        for _ in range(200):
            m = JString("a").length
            r = weakref.ref(m, lambda ref: fired.append(1))
            del m
            gc.collect()
            self.assertIsNone(r())
        self.assertEqual(len(fired), 200)

    def testAttributesReleased(self):
        class Big:
            pass
        m = JString("a").length
        big = Big()
        alive = weakref.ref(big)
        m.x = big
        del big, m
        gc.collect()
        self.assertIsNone(alive())

    def testModuleReleased(self):
        class Module:
            pass
        m = JString("a").length
        mod = Module()
        alive = weakref.ref(mod)
        # _JMethod's own __module__ hides function's, so set it directly.
        types.FunctionType.__dict__["__module__"].__set__(m, mod)
        del mod, m
        gc.collect()
        self.assertIsNone(alive())

    @common.unittest.skipIf(sys.version_info < (3, 12), "needs __type_params__")
    def testTypeParamsReleased(self):
        class Bound:
            pass
        m = JString("a").length
        bound = Bound()
        alive = weakref.ref(bound)
        m.__type_params__ = (typing.TypeVar("T", bound=bound),)
        del bound, m
        gc.collect()
        self.assertIsNone(alive())


# Free-threaded builds count a heap type's instance references per thread,
# which sys.getrefcount doesn't show, so the check would pass either way.
@common.unittest.skipIf(sysconfig.get_config_var("Py_GIL_DISABLED"),
                        "type references aren't visible on free-threaded builds")
class TypeReferenceTestCase(common.JPypeTestCase):
    # Instances of a heap type hold a reference to the type.  These types
    # have their own dealloc, which never gave it back.

    def assertNoTypeLeak(self, typ, make):
        for _ in range(10):
            make()
        gc.collect()
        before = sys.getrefcount(typ)
        for _ in range(1000):
            make()
        gc.collect()
        self.assertLess(sys.getrefcount(typ) - before, 10)

    def testMethod(self):
        s = JString("a")
        self.assertNoTypeLeak(_jpype._JMethod, lambda: s.length)

    def testArray(self):
        IntArray = JArray(JInt)
        self.assertNoTypeLeak(IntArray, lambda: IntArray(3))

    def testClassHints(self):
        self.assertNoTypeLeak(_jpype._JClassHints, _jpype._JClassHints)

    def testMonitor(self):
        o = JClass("java.lang.Object")()
        self.assertNoTypeLeak(_jpype._JMonitor, lambda: jpype.synchronized(o))

    def testBuffer(self):
        ByteBuffer = JClass("java.nio.ByteBuffer")
        bb = ByteBuffer.allocateDirect(8)
        self.assertIsInstance(bb, _jpype._JBuffer)
        self.assertNoTypeLeak(type(bb), lambda: ByteBuffer.allocateDirect(8))
