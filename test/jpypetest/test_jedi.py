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
import sys
import jpype
import common
import types
import functools
import inspect


have_jedi = False
try:
    import jedi
    have_jedi = (common.version(jedi.__version__) > (0, 14))
except:
    pass

# jedi keeps global caches and is not thread-safe.
@common.threadUnsafe
class JediTestCase(common.JPypeTestCase):
    """Test tab completion on JPype objects
    """

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        if common.fast:
            raise common.unittest.SkipTest("fast")
        self.cls = jpype.JClass('java.lang.String')
        self.obj = self.cls('foo')

    @common.unittest.skipUnless(have_jedi, "jedi not available")
    def testCompleteClass(self):
        src = 'self.obj.con'
        script = jedi.Interpreter(src, [locals()])
        compl = [i.name for i in script.complete()]
        self.assertEqual(compl, ['concat', 'contains', 'contentEquals'])

    @common.unittest.skipUnless(have_jedi, "jedi not available")
    def testCompleteMethod(self):
        src = 'self.obj.substring(1).con'
        script = jedi.Interpreter(src, [locals()])
        compl = [i.name for i in script.complete()]
        self.assertEqual(compl, ['concat', 'contains', 'contentEquals'])

    @common.unittest.skipUnless(have_jedi, "jedi not available")
    def testCompleteField(self):
        src = 'self.obj.CASE_INSENSITIVE_ORDER.wa'
        script = jedi.Interpreter(src, [locals()])
        compl = [i.name for i in script.complete()]
        self.assertEqual(compl, ['wait'])

    @common.unittest.skipUnless(have_jedi, "jedi not available")
    def testCompleteMethodField(self):
        src = 'self.obj.substring(1).CAS'
        script = jedi.Interpreter(src, [locals()])
        compl = [i.name for i in script.complete()]
        self.assertEqual(compl, ['CASE_INSENSITIVE_ORDER'])

    @staticmethod
    def _access():
        # The jedi module JPype registers its descriptor types with.
        import importlib
        import jpype._core
        for name in jpype._core._JEDI_ACCESS_MODULES:
            try:
                return importlib.import_module(name)
            except ImportError:
                pass
        raise common.unittest.SkipTest("unknown jedi layout")

    @common.unittest.skipUnless(have_jedi, "jedi not available")
    def testCompleteWithoutUnsafeExecutions(self):
        # Without unsafe executions jedi reads only the descriptors listed in
        # ALLOWED_DESCRIPTOR_ACCESS, so completing past a Java method call
        # or field needs JPype's types there.
        import jedi.settings
        import jpype._core
        if not hasattr(jedi.settings, "allow_unsafe_interpreter_executions"):
            raise common.unittest.SkipTest("jedi has no safe mode")
        # This module imports jedi after jpype, so register explicitly.
        jpype._core._register_jedi()
        Point = jpype.JClass("java.awt.Point")
        names = {"obj": self.obj, "String": self.cls, "p": Point(1, 2),
                 "Map": jpype.JClass("java.util.Map")}
        cases = {
            "obj.con": ["concat", "contains", "contentEquals"],
            "obj.substring(1).con": ["concat", "contains", "contentEquals"],
            "String.CASE_INSENSITIVE_ORDER.compare": ["compare"],
            "obj.substring.__nam": ["__name__"],
            "p.x.bit_le": ["bit_length"],
            "p.getLocation().getX().is_int": ["is_integer"],
            "Map.Entry.comparingByK": ["comparingByKey"],
        }
        saved = jedi.settings.allow_unsafe_interpreter_executions
        jedi.settings.allow_unsafe_interpreter_executions = False
        try:
            # jedi 0.19.2 completes nothing in this mode on Python 3.15, not
            # even on a str; that is jedi's limit, not JPype's.
            plain = jedi.Interpreter("s.upp", [{"s": "abc"}]).complete()
            if [c.name for c in plain] != ["upper"]:
                raise common.unittest.SkipTest(
                    "jedi's safe mode does not work on this Python")
            for src, expected in cases.items():
                with self.subTest(src=src):
                    script = jedi.Interpreter(src, [names])
                    self.assertEqual([c.name for c in script.complete()], expected)
        finally:
            jedi.settings.allow_unsafe_interpreter_executions = saved

    @common.unittest.skipUnless(have_jedi, "jedi not available")
    def testRegisterAddsTypesOnce(self):
        # Registering again, e.g. from another thread, must not add the
        # types a second time.
        import _jpype
        import jpype._core
        access = self._access()
        jpype._core._register_jedi()
        jpype._core._register_jedi()
        allowed = access.ALLOWED_DESCRIPTOR_ACCESS
        self.assertEqual(allowed.count(_jpype._JMethod), 1)
        self.assertEqual(allowed.count(_jpype._JField), 1)

    @common.unittest.skipUnless(have_jedi, "jedi not available")
    def testRegisterFromThreads(self):
        # Concurrent registrations must neither lose nor duplicate types.
        import threading
        import _jpype
        import jpype._core
        access = self._access()
        barrier = threading.Barrier(8)

        def register():
            barrier.wait()
            jpype._core._register_jedi()

        threads = [threading.Thread(target=register) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        allowed = access.ALLOWED_DESCRIPTOR_ACCESS
        self.assertEqual(allowed.count(_jpype._JMethod), 1)
        self.assertEqual(allowed.count(_jpype._JField), 1)

    def testRegisterOtherJediLayouts(self):
        # Other jedi versions keep the list elsewhere or not at all; these
        # are simulated, so no particular jedi has to be installed.
        from unittest import mock
        import _jpype
        import jpype._core
        new, old = jpype._core._JEDI_ACCESS_MODULES

        def module(**attrs):
            m = types.ModuleType("fake_jedi_access")
            m.__dict__.update(attrs)
            return m

        with self.subTest("jedi 0.12 to 0.15"):
            fake = module(ALLOWED_DESCRIPTOR_ACCESS=(int,))
            with mock.patch.dict(sys.modules, {new: None, old: fake}):
                jpype._core._register_jedi()
                jpype._core._register_jedi()
            self.assertEqual(fake.ALLOWED_DESCRIPTOR_ACCESS,
                             (int, _jpype._JMethod, _jpype._JField, _jpype._JInnerClass))
        with self.subTest("list missing"):
            fake = module()
            with mock.patch.dict(sys.modules, {new: fake, old: None}):
                jpype._core._register_jedi()
            self.assertFalse(hasattr(fake, "ALLOWED_DESCRIPTOR_ACCESS"))
        with self.subTest("no jedi"):
            with mock.patch.dict(sys.modules, {new: None, old: None}):
                jpype._core._register_jedi()   # must not raise
