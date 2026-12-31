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
from jpype import java
import common
import gc
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch
import pathlib
import subrun
import unittest
try:
    import numpy as np
except ImportError:
    pass


class CustomizerTestCase(common.JPypeTestCase):
    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.fixture = JClass('jpype.common.Fixture')()

    @common.threadUnsafe
    def testSticky(self):
        @jpype.JImplementationFor("jpype.override.A")
        class _A:
            @jpype.JOverride(sticky=True, rename="remove_")
            def remove(self, obj):
                pass

        A = jpype.JClass("jpype.override.A")
        B = jpype.JClass("jpype.override.B")
        self.assertEqual(A.remove, _A.remove)
        self.assertEqual(B.remove, _A.remove)
        self.assertEqual(str(A.remove_), "jpype.override.A.remove")
        self.assertEqual(str(B.remove_), "jpype.override.B.remove")

    @common.threadUnsafe
    def testStickyInheritanceAndInterfaceDepth(self):
        # General correctness coverage for sticky methods across an
        # inheritance chain and an interface extended farther down than
        # the customizer's target (I1 extends I0): every class - whether
        # it redeclares remove() itself or only inherits it - gets its
        # own correctly-captured original, and calling remove() reaches
        # the right Java implementation either way.
        #
        # This also covers https://github.com/jpype-project/jpype/issues/1473:
        # two independent sticky customizers registered for the same
        # target before any class in the hierarchy is created (e.g.
        # jpype's own built-in _JList for java.util.List, plus a second,
        # user-supplied List customizer - the actual shape of the
        # original report) get merged into one sticky list and applied
        # together in a single pass. The second customizer's capture must
        # not treat the first customizer's wrapper as "the real
        # original": that made the wrapper call itself once installed,
        # recursing without bound. Both customizers have to be registered
        # up front, in the same test, before IBase (or anything derived
        # from it) is created - once a class exists, a later registration
        # is not retroactively re-applied to it.
        @jpype.JImplementationFor("jpype.override.Overrides.I0")
        class _I0a:
            @jpype.JOverride(sticky=True, rename="remove_")
            def remove(self, obj):
                return self.remove_(obj) + 100

        @jpype.JImplementationFor("jpype.override.Overrides.I0")
        class _I0b:
            @jpype.JOverride(sticky=True, rename="remove_")
            def remove(self, obj):
                return self.remove_(obj) + 1000

        # A *different* target (I1, farther down than I0) with its own
        # sticky customizer, using the same rename as I0's - the "diamond"
        # case: ISubIface below reaches I0 both directly (extends IBase)
        # and through I1 (implements I1), so it ends up processed by both
        # I0's merged sticky pass and I1's separate one.
        @jpype.JImplementationFor("jpype.override.Overrides.I1")
        class _I1x:
            @jpype.JOverride(sticky=True, rename="remove_")
            def remove(self, obj):
                return self.remove_(obj) + 100000

        IBase = jpype.JClass("jpype.override.Overrides.IBase")
        ISub = jpype.JClass("jpype.override.Overrides.ISub")
        ISubIface = jpype.JClass("jpype.override.Overrides.ISubIface")
        ISubOverride = jpype.JClass("jpype.override.Overrides.ISubOverride")

        # Last customizer applied wins for the visible method (consistent
        # with JImplementationFor's documented conflict resolution for
        # ordinary members) - but remove_ must still be the true Java
        # original (1), not _I0a's wrapper. Before the fix, remove_ ended
        # up aliased to _I0a's wrapper and this recursed instead of
        # returning 1001.
        self.assertEqual(IBase().remove(None), 1001)
        self.assertEqual(str(IBase.remove_), "jpype.override.Overrides.IBase.remove")
        # Inherits IBase's real implementation - no override anywhere.
        # Does not implement I1, so unaffected by _I1x.
        self.assertEqual(ISub().remove(None), 1001)
        self.assertEqual(str(ISub.remove_), "jpype.override.Overrides.ISub.remove")
        # Inherits IBase's real implementation while also implementing a
        # sub-interface (I1) of the customizer's target (I0) - both I0's
        # pass and I1's pass apply, and the true original still survives
        # both without recursing: 1 (true original) + 100000 (I1's, the
        # last-applied wrapper in MRO order).
        self.assertEqual(ISubIface().remove(None), 100001)
        self.assertEqual(str(ISubIface.remove_), "jpype.override.Overrides.ISubIface.remove")
        # Redeclares remove() (own original 2) despite also implementing
        # I1 - still gets its own fresh rename, surviving both passes:
        # 2 + 100000.
        self.assertEqual(ISubOverride().remove(None), 100002)
        self.assertEqual(str(ISubOverride.remove_), "jpype.override.Overrides.ISubOverride.remove")

    @common.threadUnsafe
    def testStickyMismatchedRenameStack(self):
        # Three sticky customizers stacked on the same target, the last
        # using a *different* rename than the first two. The first two
        # compose safely (same shape as
        # testStickyInheritanceAndInterfaceDepth's double-customizer
        # case). The third cannot safely recover the true original under
        # its own rename - cls's own dict no longer holds an unwrapped
        # _JMethod by the time it runs, and the fix intentionally leaves
        # a mismatched rename target unset rather than guessing (guessing
        # wrong reintroduces #1473's recursion for the common case, same
        # rename reused across customizers). The result is a clean
        # AttributeError instead of a hang or wrong answer; no in-tree
        # customizer stacks mismatched renames today.
        @jpype.JImplementationFor("jpype.override.Overrides.IStack")
        class _StackA:
            @jpype.JOverride(sticky=True, rename="remove_")
            def remove(self, obj):
                return self.remove_(obj) + 100

        @jpype.JImplementationFor("jpype.override.Overrides.IStack")
        class _StackB:
            @jpype.JOverride(sticky=True, rename="remove_")
            def remove(self, obj):
                return self.remove_(obj) + 1000

        @jpype.JImplementationFor("jpype.override.Overrides.IStack")
        class _StackC:
            @jpype.JOverride(sticky=True, rename="orig_remove")
            def remove(self, obj):
                return self.orig_remove(obj) + 10000

        IStackImpl = jpype.JClass("jpype.override.Overrides.IStackImpl")

        # remove_ (StackA/StackB's rename) still correctly holds the true
        # original, untouched by StackC's mismatched rename attempt.
        self.assertEqual(str(IStackImpl.remove_), "jpype.override.Overrides.IStackImpl.remove")
        self.assertIsNone(IStackImpl.__dict__.get("orig_remove"))
        with self.assertRaises(AttributeError):
            IStackImpl().remove(None)

    def testStickyRetroactive(self):
        # A sticky method registered after the JVM started also reaches the
        # classes that already exist, not only the ones created later
        # (#1644).
        ILate = jpype.JClass("jpype.override.Overrides.ILate")
        ILateImpl = jpype.JClass("jpype.override.Overrides.ILateImpl")
        ILateOverride = jpype.JClass("jpype.override.Overrides.ILateOverride")

        class PythonDefined(ILateImpl, internal=True):
            pass

        class PythonOverride(ILateOverride, internal=True):
            def remove(self, obj):
                return 3
        own = PythonOverride.__dict__["remove"]
        seen = []

        @jpype.JImplementationFor("jpype.override.Overrides.ILate")
        class _Late:
            def __jclass_init__(cls):
                # Hooks run before the sticky methods are installed, as
                # for a class created later.
                seen.append((cls, isinstance(cls.__dict__.get("remove"), jpype.JMethod)))

            @jpype.JOverride(sticky=True, rename="remove_")
            def remove(self, obj):
                return self.remove_(obj) + 100

        ILateSub = jpype.JClass("jpype.override.Overrides.ILateSub")
        self.assertEqual(ILateImpl().remove(None), 101)
        self.assertEqual(ILateOverride().remove(None), 102)
        self.assertEqual(ILateSub().remove(None), 101)
        # A class defined in Python inherits the sticky method, but keeps a
        # method it defines itself, as when registered up front.
        self.assertIs(PythonDefined.remove, _Late.__dict__["remove"])
        self.assertIs(PythonOverride.__dict__["remove"], own)
        for cls in (ILate, ILateImpl, ILateOverride, ILateSub):
            self.assertIs(cls.__dict__["remove"], _Late.__dict__["remove"])
            self.assertEqual(str(cls.remove_), cls.__name__ + ".remove")
        self.assertIn((ILateImpl, True), seen)
        self.assertIn((ILateOverride, True), seen)
        self.assertIn((ILateSub, True), seen)

    # Pins the run-once behaviour.  It passes without the once-only guard,
    # because no class is created while the walk runs; the test that fails
    # without the guard is testJClassInitRunsOnceWhenHookLoadsClass.
    def testStickyRetroactiveStacked(self):
        # Several sticky customizers registered after the classes exist
        # give the result they give when registered up front (see
        # testStickyMismatchedRenameStack): the last of equal renames wins
        # and the true original survives under the rename; a different
        # rename leaves its target unset.  Each customizer's hook runs once
        # per class.
        name = "jpype.override.Overrides.ILateStack"
        ILateStack = jpype.JClass(name)
        ILateStackImpl = jpype.JClass(name + "Impl")
        seen = {}

        def hook(tag):
            def init(cls):
                seen[(tag, cls.__name__)] = seen.get((tag, cls.__name__), 0) + 1
            return init

        @jpype.JImplementationFor(name)
        class _LateA:
            __jclass_init__ = hook("A")

            @jpype.JOverride(sticky=True, rename="remove_")
            def remove(self, obj):
                return self.remove_(obj) + 100

        self.assertEqual(ILateStackImpl().remove(None), 101)

        @jpype.JImplementationFor(name)
        class _LateB:
            __jclass_init__ = hook("B")

            @jpype.JOverride(sticky=True, rename="remove_")
            def remove(self, obj):
                return self.remove_(obj) + 1000

        self.assertEqual(ILateStackImpl().remove(None), 1001)

        @jpype.JImplementationFor(name)
        class _LateC:
            __jclass_init__ = hook("C")

            @jpype.JOverride(sticky=True, rename="orig_remove")
            def remove(self, obj):
                return self.orig_remove(obj) + 10000

        ILateStackSub = jpype.JClass(name + "Sub")
        for cls in (ILateStack, ILateStackImpl, ILateStackSub):
            self.assertIs(cls.__dict__["remove"], _LateC.__dict__["remove"])
            self.assertEqual(str(cls.remove_), cls.__name__ + ".remove")
            self.assertIsNone(cls.__dict__.get("orig_remove"))
        for cls in (ILateStackImpl, ILateStackSub):
            with self.assertRaises(AttributeError):
                cls().remove(None)
        for tag in "ABC":
            for cls in (ILateStack, ILateStackImpl, ILateStackSub):
                self.assertEqual(seen.get((tag, cls.__name__)), 1,
                                 (tag, cls.__name__))

    # Pins the run-once behaviour.  It passes without the once-only guard,
    # because no class is created while the walk runs; the test that fails
    # without the guard is testJClassInitRunsOnceWhenHookLoadsClass.
    def testJClassInitRunsOnceRetroactive(self):
        # A hook registered after the classes exist runs exactly once for
        # each class: the target, a class that already exists, and a class
        # created afterward.
        name = "jpype.override.Overrides.IHookCount"
        IHookCount = jpype.JClass(name)
        IHookCountImpl = jpype.JClass(name + "Impl")
        seen = []

        @jpype.JImplementationFor(name)
        class _Count:
            def __jclass_init__(cls):
                seen.append(cls)

            @jpype.JOverride(sticky=True, rename="remove_")
            def remove(self, obj):
                return self.remove_(obj) + 100

        IHookCountSub = jpype.JClass(name + "Sub")
        for cls in (IHookCount, IHookCountImpl, IHookCountSub):
            self.assertEqual(seen.count(cls), 1, cls.__name__)
        self.assertEqual(len(seen), 3)
        self.assertEqual(IHookCountSub().remove(None), 101)

    def testJClassInitRunsOnceWhenHookLoadsClass(self):
        # A class created by the hook while the existing classes are being
        # customized is found by the walk as well as by its own creation.
        # The hook must still run once for it.
        name = "jpype.override.Overrides.IHookLoad"
        IHookLoad = jpype.JClass(name)
        IHookLoadImpl = jpype.JClass(name + "Impl")
        seen = []

        @jpype.JImplementationFor(name)
        class _Load:
            def __jclass_init__(cls):
                seen.append(cls.__name__)
                if cls.__name__ == IHookLoad.__name__:
                    jpype.JClass(name + "Sub")

        self.assertEqual(sorted(seen), [IHookLoad.__name__,
                                        IHookLoadImpl.__name__,
                                        name + "Sub"])

    @common.threadUnsafe
    def testRetroactiveCustomizerComposition(self):
        # https://github.com/jpype-project/jpype/issues/1476
        #
        # A second customizer for a target jpype has already instantiated
        # registers through a different path (_applyCustomizerPost,
        # "retroactive" registration) than a customizer registered before
        # any class exists. That path used to overwrite the target's
        # __jclass_init__ outright instead of chaining it with whatever
        # was already installed there (by an earlier registration, up
        # front or itself retroactive) - silently dropping the earlier
        # registration's sticky methods *and* explicit __jclass_init__
        # hooks, but only for classes created *after* the retroactive
        # registration (classes that already existed kept working, which
        # is what made this easy to miss).
        hook_calls = []

        @jpype.JImplementationFor("jpype.override.Overrides.IRetro")
        class _RetroA:
            def __jclass_init__(cls):
                hook_calls.append(('A', cls.__name__))

            @jpype.JOverride(sticky=True, rename="removeA_")
            def remove(self, obj):
                return self.removeA_(obj) + 100

        # Forces the retroactive path for the next registration: IRetro
        # (and IRetroImpl, its only implementer so far) already exist by
        # the time _RetroB below registers.
        IRetroImpl = jpype.JClass("jpype.override.Overrides.IRetroImpl")
        self.assertEqual(IRetroImpl().remove(None), 101)

        hook_calls.clear()

        @jpype.JImplementationFor("jpype.override.Overrides.IRetro")
        class _RetroB:
            def __jclass_init__(cls):
                hook_calls.append(('B', cls.__name__))

            @jpype.JOverride(sticky=True, rename="removeB_")
            def remove(self, obj):
                return self.removeB_(obj) + 1000

        hook_calls.clear()
        # Created only now, after _RetroB's retroactive registration -
        # the case that lost _RetroA's contribution entirely before the
        # fix.
        IRetroSub = jpype.JClass("jpype.override.Overrides.IRetroSub")

        # Both hooks fired for IRetroSub specifically - neither the
        # up-front (_RetroA) nor the retroactive (_RetroB) registration
        # was silently dropped.
        self.assertIn(('A', 'jpype.override.Overrides.IRetroSub'), hook_calls)
        self.assertIn(('B', 'jpype.override.Overrides.IRetroSub'), hook_calls)
        # _RetroA's sticky rename survives for IRetroSub too - before the
        # fix this was never set at all for a class created after the
        # retroactive registration.
        self.assertEqual(str(IRetroSub.removeA_), "jpype.override.Overrides.IRetroSub.remove")

    @staticmethod
    def _splitSubclasses(found):
        # Classes defined in Python with a Java base ("class Sub(Number,
        # internal=True)", as other tests do) have no Java class of their
        # own, as in 1.7.1.  Everything else in the walk is a Java class.
        java, python = [], []
        for cls in found:
            try:
                cls.class_
                java.append(cls)
            except AttributeError:
                python.append(cls)
        return java, python

    def assertNoCompanion(self, python):
        # The hidden companions were named after their only base and
        # defined in jpype's own modules; a class defined in Python code
        # has its own name and the module it was written in.
        for cls in python:
            self.assertNotEqual([base.__name__ for base in cls.__bases__],
                                [cls.__name__], cls)
            self.assertNotIn(cls.__module__.split(".")[0], ("jpype", "_jpype"), cls)

    def testSubclassesHaveJavaSlot(self):
        # Every Java type reachable through __subclasses__() is a real Java
        # class, so class_ works on each one (#1637).
        jpype.JClass("java.lang.Thread")
        # An anonymous Java subclass gets a shared "$Anonymous" type that
        # stands in for its parent class.
        jpype.JClass("jpype.types.VirtualTest").getCharAnonExtends()

        class PythonDefined(jpype.JClass("java.lang.Number"), internal=True):
            pass
        todo, found = [jpype.JClass("java.lang.Object")], set()
        while todo:
            for sub in todo.pop().__subclasses__():
                if sub not in found:
                    found.add(sub)
                    todo.append(sub)
        java, python = self._splitSubclasses(found)
        self.assertIn(PythonDefined, python)
        self.assertNoCompanion(python)
        names = [cls.__name__ for cls in java]
        self.assertIn("java.lang.Number", names)
        # Classes from different loaders may share a name.
        identity = jpype.JClass("java.lang.System").identityHashCode
        keys = [(cls.__name__, identity(cls.class_.getClassLoader()))
                for cls in java]
        self.assertEqual(len(keys), len(set(keys)))
        anonymous = [cls for cls in java if cls.__name__.endswith("$Anonymous")]
        self.assertIn("jpype.types.VirtualTest.ClassCharSupplier$Anonymous",
                      [cls.__name__ for cls in anonymous])
        for cls in java:
            if cls in anonymous:
                self.assertEqual(cls.__bases__, (jpype.JClass(cls.class_),))
            else:
                self.assertIs(jpype.JClass(cls.class_), cls)
        # The hidden types JPype builds instances with are left out above,
        # but class_ still names the class they stand in for.

    # One class of each kind.  The first group is given a hidden concrete
    # companion type used to create instances; the second is not.
    WITH_COMPANION = [
        "java.lang.Object",                     # root
        "java.lang.String",                     # final class
        "java.util.ArrayList",                  # ordinary class
        "java.lang.Number",                     # abstract class
        "java.lang.Runnable",                   # interface
        "java.util.List",                       # interface with a customizer
        "java.util.concurrent.TimeUnit",        # enum
        "java.lang.Thread$State",               # nested enum
        "java.lang.Character$UnicodeBlock",     # nested class
        "jpype.common.Fixture",                 # harness class
    ]
    WITHOUT_COMPANION = [
        "java.lang.Integer",                    # boxed
        "java.lang.Throwable",                  # throwable
        "java.lang.IllegalArgumentException",   # exception
        "[Ljava.lang.Object;",                  # object array
        "[I",                                   # primitive array
    ]

    @staticmethod
    def _companions(cls):
        return [sub for sub in type.__subclasses__(cls)
                if sub.__name__ == cls.__name__ and sub.__bases__ == (cls,)]

    def testCompanionPerKind(self):
        # Each kind is checked separately, so a kind that builds its
        # companion differently can't hide behind another (#1637).
        def set_class(comp, cls):
            with self.assertRaises(AttributeError):
                comp.class_ = cls.class_

        checks = {
            "__subclasses__": lambda comp, cls: self.assertNotIn(comp, cls.__subclasses__()),
            "__name__": lambda comp, cls: self.assertEqual(comp.__name__, cls.__name__),
            "class_": lambda comp, cls: self.assertEqual(comp.class_, cls.class_),
            "JClass": lambda comp, cls: self.assertIs(jpype.JClass(comp), cls),
            "_hints": lambda comp, cls: self.assertIs(comp._hints, cls._hints),
            "__doc__": lambda comp, cls: self.assertEqual(comp.__doc__, cls.__doc__),
            "[:]": lambda comp, cls: self.assertEqual(comp[:], cls[:]),
            "[n]": lambda comp, cls: self.assertIs(type(comp[2]), type(cls[2])),
            "issubclass": lambda comp, cls: self.assertTrue(issubclass(comp, cls)),
            "_canConvertToJava": lambda comp, cls: self.assertEqual(
                comp._canConvertToJava(None), cls._canConvertToJava(None)),
            "_canCast": lambda comp, cls: self.assertEqual(comp._canCast(None), cls._canCast(None)),
            "_convertToJava": lambda comp, cls: self.assertIs(
                type(comp._convertToJava(None)), type(cls._convertToJava(None))),
            "_cast": lambda comp, cls: self.assertIs(type(comp._cast(None)), type(cls._cast(None))),
            # Last: on a broken build this assigns the missing slot and would
            # hide failures in the checks above.
            "class_ setter": set_class,
        }
        for name in self.WITH_COMPANION:
            cls = jpype.JClass(name)
            hidden = self._companions(cls)
            with self.subTest(name=name):
                self.assertEqual(len(hidden), 1)
            for comp in hidden:
                for check, test in checks.items():
                    # Rendering java.lang.Object's javadoc changes what is
                    # rendered for classes read later, which test_javadoc
                    # depends on.
                    if check == "__doc__" and name == "java.lang.Object":
                        continue
                    with self.subTest(name=name, check=check):
                        test(comp, cls)
        for name in self.WITHOUT_COMPANION:
            with self.subTest(name=name):
                cls = jpype.JClass(name)
                self.assertEqual(self._companions(cls), [])
                for sub in cls.__subclasses__():
                    self.assertIs(jpype.JClass(sub.class_), sub)

    def testCompanionCustomizeReachesClass(self):
        cls = jpype.JClass("jpype.common.Fixture")
        comp = self._companions(cls)[0]
        comp._customize("_issue1637", 1637)
        self.assertEqual(cls.__dict__["_issue1637"], 1637)
        self.assertNotIn("_issue1637", comp.__dict__)

    # Registers a customizer for java.lang.Number, which is process wide;
    # each thread would also see the other threads' PythonDefined classes.
    @common.threadUnsafe
    def testRetroactiveClassInitSeesNoCompanion(self):
        # A __jclass_init__ registered after the JVM started is applied to
        # the existing subclasses, and none of them is a hidden companion
        # (#1637).
        jpype.JClass("java.lang.Integer")

        class PythonDefined(jpype.JClass("java.lang.Number"), internal=True):
            pass
        seen = []

        @jpype.JImplementationFor("java.lang.Number")
        class _Probe:
            def __jclass_init__(self):
                seen.append(self)

        self.assertIn(jpype.JClass("java.lang.Number"), seen)
        self.assertIn(jpype.JClass("java.lang.Integer"), seen)
        java, python = self._splitSubclasses(seen)
        self.assertIn(PythonDefined, python)
        self.assertNoCompanion(python)
        for cls in java:
            self.assertIs(jpype.JClass(cls.class_), cls)


@subrun.TestCase(individual=True)
class CustomizerFreshJVMTestCase(unittest.TestCase):
    """ Customizers registered right after startJVM, each test in a new JVM.

    A customizer for java.lang.Object reaches every class created later, so
    these run outside the shared test JVM (#1637).
    """

    def setUp(self):
        jpype.startJVM()

    def testNoNullJavaSlotAmongSubclasses(self):
        gc.collect()
        todo, found = [jpype.JClass("java.lang.Object")], set()
        while todo:
            for sub in todo.pop().__subclasses__():
                if sub not in found:
                    found.add(sub)
                    todo.append(sub)
        self.assertTrue(found)
        null = [sub for sub in found if not hasattr(sub, "class_")]
        self.assertEqual(null, [])

    def testRetroactiveClassInitOnObject(self):
        jpype.JClass("java.lang.Thread")
        failed, seen = [], []

        @jpype.JImplementationFor("java.lang.Object")
        class _Probe:
            def __jclass_init__(self):
                seen.append(self)
                try:
                    self.class_
                except AttributeError as error:
                    failed.append((self, error))

        self.assertIn(jpype.JClass("java.lang.Object"), seen)
        self.assertIn(jpype.JClass("java.lang.Thread"), seen)
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(failed, [])
        # The hook also runs for classes created after the registration.
        seen.clear()
        ArrayDeque = jpype.JClass("java.util.ArrayDeque")
        self.assertIn(ArrayDeque, seen)
        self.assertEqual(failed, [])


@subrun.TestCase(individual=True)
class CustomizerRegistrationTestCase(unittest.TestCase):
    def testRegistrationAfterPreHookIsApplied(self):
        jpype.startJVM()
        name = "java.util.concurrent.Exchanger"
        hints_type = jpype._jcustomizer.JClassHints
        original = hints_type.applyInitializer
        reached_post = Event()
        resume = Event()
        initialized = []

        def wait_at_post(hints, cls):
            if cls.__name__ == name:
                reached_post.set()
                self.assertTrue(resume.wait(5), "class creation did not resume")
            return original(hints, cls)

        def register():
            @jpype.JImplementationFor(name)
            class Late:
                def lateMethod(self):
                    return "late"

                def __jclass_init__(cls):
                    initialized.append(cls)

                    @jpype.JImplementationFor(name)
                    class FromInitializer:
                        def anotherMethod(self):
                            return "initialized"


        with patch.object(hints_type, 'applyInitializer', wait_at_post):
            with ThreadPoolExecutor(max_workers=2) as pool:
                future = pool.submit(jpype.JClass, name)
                try:
                    self.assertTrue(reached_post.wait(5), "post hook not reached")
                    pool.submit(register).result(timeout=5)
                finally:
                    resume.set()
                cls = future.result(timeout=5)

        self.assertEqual(cls().lateMethod(), "late")
        self.assertEqual(initialized, [cls])
        self.assertEqual(cls().anotherMethod(), "initialized")


@subrun.TestCase(individual=True)
class CustomizerFailedInitTestCase(unittest.TestCase):
    """ A class whose customizer fails stays failed for the life of the JVM,
    so each test runs in a new JVM (the class would otherwise show up as a
    failed subclass in tests that walk every class).
    """

    def setUp(self):
        root = pathlib.Path(__file__).parent.resolve()
        jpype.addClassPath(root / "../classes")
        jpype.startJVM()

    @staticmethod
    def _frames(ex):
        n, tb = 0, ex.__traceback__
        while tb is not None:
            n, tb = n + 1, tb.tb_next
        return n

    @staticmethod
    def _names(ex):
        names, tb = [], ex.__traceback__
        while tb is not None:
            names.append(tb.tb_frame.f_code.co_name)
            tb = tb.tb_next
        return names

    def testFailedInitializerIsRaisedAgain(self):
        # A class whose customizer raises is not left half-built: the first
        # error is kept and raised again by every later lookup.
        @jpype.JImplementationFor("jpype.customizer.FailedInit.Failing")
        class _Failing:
            def __jclass_init__(cls):
                raise RuntimeError("customizer failed")

        # Caught by hand: assertRaises drops the traceback.
        errors = []
        for _ in range(4):
            try:
                JClass("jpype.customizer.FailedInit$Failing")
            except RuntimeError as ex:
                errors.append(ex)
        self.assertEqual(len(errors), 4)
        first, later = errors[0], errors[1:]
        for err in later:
            self.assertIs(type(err), type(first))
            self.assertEqual(str(err), "customizer failed")
            # A copy, so the stored error's traceback doesn't grow with every
            # lookup; it still shows the frames of the failed customizer.
            self.assertIsNot(err, first)
            self.assertIn("__jclass_init__", self._names(err))
        self.assertIn("__jclass_init__", self._names(first))
        self.assertEqual(len({self._frames(err) for err in later}), 1)

    def testFailedInnerInitializerFailsTheOuterClass(self):
        # The outer class attaches its inner classes, so it fails with the
        # same error rather than being built without one of them.
        @jpype.JImplementationFor("jpype.customizer.FailedInit.Parent.Child")
        class _Child:
            def __jclass_init__(cls):
                raise ValueError("child failed")

        with self.assertRaisesRegex(ValueError, "child failed") as first:
            JClass("jpype.customizer.FailedInit$Parent")
        with self.assertRaisesRegex(ValueError, "child failed"):
            JClass("jpype.customizer.FailedInit$Parent")
        with self.assertRaisesRegex(ValueError, "child failed"):
            JClass("jpype.customizer.FailedInit$Parent$Child")

    def testFailedInitializerNotCopyable(self):
        # An error that can't be copied is raised as a RuntimeError chained
        # to it.
        class KeywordOnly(Exception):
            def __init__(self, *, code):
                Exception.__init__(self, "code %d" % code)

        @jpype.JImplementationFor("jpype.customizer.FailedInit.Failing")
        class _Failing:
            def __jclass_init__(cls):
                raise KeywordOnly(code=3)

        with self.assertRaises(KeywordOnly) as first:
            JClass("jpype.customizer.FailedInit$Failing")
        with self.assertRaisesRegex(RuntimeError, "failed to initialize") as second:
            JClass("jpype.customizer.FailedInit$Failing")
        self.assertIs(second.exception.__cause__, first.exception)

    def testFailedClassIsSkippedInOverloads(self):
        # A failed class can't be converted to, so a call that matches another
        # overload still works.
        @jpype.JImplementationFor("jpype.customizer.FailedInit.Candidate")
        class _Candidate:
            def __jclass_init__(cls):
                raise RuntimeError("candidate failed")

        with self.assertRaisesRegex(RuntimeError, "candidate failed"):
            JClass("jpype.customizer.FailedInit$Candidate")
        User = JClass("jpype.customizer.FailedInitUser")
        self.assertEqual(str(User.pick("x")), "object")
