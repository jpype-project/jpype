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
import os
import subprocess
import sys
import textwrap
import unittest

import jpype
from jpype import java, JProxy
from jpype.types import *
import common


def throwIOException():
    raise java.io.IOException("Test throw")


def throwByJavaException():
    JClass('jpype.exc.ExceptionTest').throwIOException()


class ExceptionTestCase(common.JPypeTestCase):
    def testExceptionThrown(self):
        ext = JClass('jpype.exc.ExceptionTest')
        try:
            ext.throwRuntime()
            self.fail()
        except JException as ex:
            self.assertIs(type(ex), java.lang.RuntimeException)
            self.assertEqual('Foo', ex.message())
            trace = ex.stacktrace()
            self.assertTrue(str(trace).startswith(
                'java.lang.RuntimeException: Foo'))

    def testThrowingToString(self):
        # The exception Java threw is reported even when its toString() or
        # getMessage() throws, and even when every toString() throws again
        # (#1704).  Its text falls back to the class name.
        for name in ("jpype.exc.BadToStringException",
                     "jpype.exc.BadToStringException$BadMessage",
                     "jpype.exc.BadToStringException$Always"):
            with self.subTest(name=name):
                cls = JClass(name)
                with self.assertRaises(cls) as cm:
                    cls.raise_()
                self.assertEqual(cm.exception.args, (name,))

    def testExceptionByJavaClass(self):
        ext = JClass('jpype.exc.ExceptionTest')
        try:
            ext.throwRuntime()
            self.fail()
        except java.lang.RuntimeException as ex:
            self.assertIs(type(ex), java.lang.RuntimeException)
            self.assertEqual('Foo', ex.message())
            trace = ex.stacktrace()
            self.assertTrue(str(trace).startswith(
                'java.lang.RuntimeException: Foo'))

    def testThrowException(self):
        exthrow = JClass('jpype.exc.ExceptionThrower')
        extest = JClass('jpype.exc.ExceptionTest')
        d = {"throwIOException": throwIOException, }
        p = JProxy(exthrow, dict=d)
        self.assertTrue(extest.delegateThrow(p))

    def testThrowException3(self):
        exthrow = JClass('jpype.exc.ExceptionThrower')
        extest = JClass('jpype.exc.ExceptionTest')
        d = {"throwIOException": throwByJavaException, }
        p = JProxy(exthrow, dict=d)

        self.assertTrue(extest.delegateThrow(p))

#    This test is problematic as __name__ is a class property not an object property
#    def testExceptionPYEXCName(self):
#        e = self.jpype.exc.ChildTestException()
#        name = "jpype.exc.ChildTestException"
#        self.assertEqual(name, e.__name__)

    def testExceptionInstanceof(self):
        e = self.jpype.exc.ChildTestException()
        self.assertIsInstance(e, self.jpype.exc.ParentTestException)

    def testExceptionPYEXCInstanceof(self):
        e = self.jpype.exc.ChildTestException
        self.assertTrue(issubclass(e, self.jpype.exc.ParentTestException))

    def testThrowChildExceptionFromCatchJExceptionParentClass(self):
        try:
            self.jpype.exc.ExceptionTest.throwChildTestException()
            self.fail()
        except self.jpype.exc.ParentTestException as ex:
            self.assertIsInstance(ex, self.jpype.exc.ChildTestException)

    def testCause(self):
        cls = jpype.JClass("jpype.exc.ExceptionTest")
        try:
            cls.throwChain()
        except Exception as ex:
            ex1 = ex

        self.assertEqual(str(ex1.__cause__), "Java Exception")
        frame = ex1.__cause__.__traceback__
        expected = [
            'jpype.exc.ExceptionTest.throwChain',
            'jpype.exc.ExceptionTest.method1',
            'jpype.exc.ExceptionTest.method2',
        ]
        # Skip any leading frames that aren't part of this call chain - on
        # Android, Python's own execution thread genuinely originates from
        # real enclosing Java frames (the app's bootstrap Thread.run(),
        # unlike desktop where the JVM is embedded and has no such
        # caller), so the real trace legitimately starts a few frames
        # above throwChain there. Checking only that `expected` appears
        # as a contiguous, correctly-ordered run (wherever it starts)
        # verifies the same thing on both platforms.
        while frame and frame.tb_frame.f_code.co_name != expected[0]:
            frame = frame.tb_next
        i = 0
        while frame and i < len(expected):
            self.assertEqual(frame.tb_frame.f_code.co_name, expected[i])
            frame = frame.tb_next
            i += 1
        self.assertEqual(i, len(expected))

    def testCauseNoLineInfo(self):
        # #1178: frames without Java line-number info (e.g. from ASM-
        # generated classes) must report a real int for tb_lineno, not
        # None, or downstream tools that do arithmetic on it (like pytest's
        # own traceback formatting) crash with a TypeError.
        cls = jpype.JClass("jpype.exc.ExceptionTest")
        try:
            cls.throwNoLineInfo()
        except Exception as ex:
            ex1 = ex

        frame = ex1.__cause__.__traceback__
        self.assertIsNotNone(frame)
        self.assertIsInstance(frame.tb_lineno, int)
        # Must support arithmetic the way pytest's repr_traceback_entry does.
        self.assertEqual(frame.tb_lineno - 1, frame.tb_lineno - 1)

    def testIndexError(self):
        with self.assertRaises(IndexError):
            raise java.lang.IndexOutOfBoundsException("From Java")

    def testValueError(self):
        js = JObject(None, JString)
        with self.assertRaises(ValueError):
            js.substring(0)

    def testExcCtor(self):
        WE = jpype.JClass("jpype.exc.WierdException")
        with self.assertRaises(WE):
            WE.testThrow()
        try:
            WE.testThrow()
        except Exception as ex:
            ex1 = ex
        self.assertEqual(ex1.args, ("Got it",))

    @common.threadUnsafe
    def testExcCauseChained1(self):
        import jpype.imports
        try:
            from org.jpype.fail import BadInitializer  # type: ignore
        except Exception as ex:
            ex1 = ex
        self.assertIsInstance(ex1, ImportError)
        self.assertIsInstance(ex1.__cause__, JClass(
            "java.lang.ExceptionInInitializerError"))
        self.assertIsInstance(ex1.__cause__.__cause__, JClass(
            "java.lang.ArrayIndexOutOfBoundsException"))
        self.assertTrue(ex1.__cause__.__traceback__ is not None)
        self.assertTrue(ex1.__cause__.__cause__.__traceback__ is not None)

    @common.threadUnsafe
    def testExcCauseChained2(self):
        try:
            JClass('org.jpype.fail.BadInitializer2')
        except Exception as ex:
            ex1 = ex
        self.assertIsInstance(ex1, JClass(
            'java.lang.ExceptionInInitializerError'))
        self.assertIsInstance(ex1.__cause__.__cause__, JClass(
            "java.lang.ArrayIndexOutOfBoundsException"))
        self.assertTrue(ex1.__cause__.__traceback__ is not None)
        self.assertTrue(ex1.__cause__.__cause__.__traceback__ is not None)

    def testExpandStacktrace(self):
        Th = jpype.JClass('java.lang.Throwable')
        null = jpype.JObject(None, Th)
        # The next line should not fail
        Th._expandStacktrace(null)

    def testException(self):
        Th = jpype.JClass('java.lang.Throwable')('abc')
        self.assertEqual(str(Th), 'java.lang.Throwable: abc')

    # Before Python 3.12, next() on an exhausted iterator raises StopIteration
    # with PyErr_SetNone, leaving it pending without an instance.  JPype kept
    # the missing instance and crashed restoring it (#1612).
    def testBareExceptionFromProxy(self):
        def get():
            next(iter([]))
        supplier = JProxy("java.util.function.Supplier", dict={"get": get})
        with self.assertRaises(StopIteration):
            JClass("java.util.Optional").empty().orElseGet(supplier)

    def testBareExceptionFromConversion(self):
        class Number:
            def __index__(self):
                next(iter([]))
        with self.assertRaises(StopIteration):
            JInt(Number())

@unittest.skipIf(common.isAndroid(), "can't start a process")
class ConversionFailureTestCase(unittest.TestCase):
    """A Java exception that can't be made into its Python form raises another
    Python exception.  It must not end the process."""

    def _run(self, body, *args):
        classes = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "classes")
        script = ("import jpype\njpype.startJVM(*%r, classpath=[%r])\n" % (args, classes)
                  + textwrap.dedent(body))
        result = subprocess.run([sys.executable, "-c", script], text=True,
                                capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout.split()

    def testHeapFull(self):
        out = self._run("""
            FullHeap = jpype.JClass("jpype.exc.FullHeap")
            def name(f):
                try:
                    f()
                except BaseException as ex:
                    return type(ex).__name__
            # The first call of a method needs memory
            FullHeap.free()
            FullHeap.throwUnseen(False)
            FullHeap.fill()
            memory = name(FullHeap.allocate)
            unseen = name(lambda: FullHeap.throwUnseen(True))
            FullHeap.free()
            print(memory, unseen, name(lambda: FullHeap.throwUnseen(True)))
            """, "-Xmx24m")
        # The class of the second one can't be made while the heap is full
        self.assertEqual(out, ["java.lang.OutOfMemoryError"] * 2
                         + ["jpype.exc.UnseenException"])

    def testCallbackWithHeapFull(self):
        # Java has no room for the exception that carries the Python error
        out = self._run("""
            FullHeap = jpype.JClass("jpype.exc.FullHeap")
            FullHeap.free()
            @jpype.JImplements("java.lang.Runnable")
            class Callback:
                @jpype.JOverride
                def run(self):
                    FullHeap.fill()
                    raise ValueError("lost")
            thread = jpype.JClass("java.lang.Thread")(Callback())
            try:
                thread.run()
            except BaseException as ex:
                name = type(ex).__name__
            FullHeap.free()
            print(name)
            """, "-Xmx24m")
        self.assertEqual(out, ["java.lang.OutOfMemoryError"])

    def testCustomizerFailsWithHeapFull(self):
        out = self._run("""
            @jpype.JImplementationFor("java.lang.OutOfMemoryError")
            class Customizer:
                def __init__(self, *args):
                    raise ValueError("customizer")
            FullHeap = jpype.JClass("jpype.exc.FullHeap")
            FullHeap.free()
            FullHeap.throwUnseen(False)
            FullHeap.fill()
            try:
                FullHeap.throwUnseen(True)
            except ValueError as ex:
                print(ex)
            """, "-Xmx24m")
        self.assertEqual(out, ["customizer"])

    def testPythonError(self):
        # A customizer raises where the class is made or where the exception is
        for method in ("__jclass_init__", "__init__"):
            with self.subTest(method=method):
                out = self._run("""
                    @jpype.JImplementationFor("jpype.exc.UnseenException")
                    class Customizer:
                        def %s(self, *args):
                            raise ValueError("customizer")
                    try:
                        jpype.JClass("jpype.exc.FullHeap").throwUnseen(True)
                    except ValueError as ex:
                        print(ex)
                    """ % method)
                self.assertEqual(out, ["customizer"])


class CauseCycleTestCase(common.JPypeTestCase):
    # Java lets causes form a cycle (initCause only refuses the exception
    # itself).  Following such a chain used to loop forever, growing memory.

    def cycle(self, n):
        excs = [java.lang.Exception(str(i)) for i in range(n)]
        for i, ex in enumerate(excs):
            ex.initCause(excs[(i + 1) % n])
        return excs

    def causes(self, ex):
        out = []
        while ex is not None and len(out) < 20:
            out.append(str(ex.getMessage()) if hasattr(ex, "getMessage") else None)
            ex = ex.__cause__
        return out

    def testExpandTwoCycle(self):
        a, b = self.cycle(2)
        a._expandStacktrace()
        self.assertEqual(self.causes(a), ["0", "1"])

    def testExpandThreeCycle(self):
        a, b, c = self.cycle(3)
        a._expandStacktrace()
        self.assertEqual(self.causes(a), ["0", "1", "2"])

    def testCycleNotIncludingFirst(self):
        a, b, c = (java.lang.Exception(str(i)) for i in range(3))
        a.initCause(b)
        b.initCause(c)
        c.initCause(b)
        a._expandStacktrace()
        self.assertEqual(self.causes(a), ["0", "1", "2"])

    def testLongChain(self):
        excs = [java.lang.Exception(str(i)) for i in range(1200)]
        for i in range(len(excs) - 1):
            excs[i].initCause(excs[i + 1])
        excs[0]._expandStacktrace()
        depth, ex = 0, excs[0]
        while ex is not None:
            depth, ex = depth + 1, ex.__cause__
        self.assertEqual(depth, 1000)

    def testCycleFailsCleanly(self):
        # Run one cycle in a child process, so a regression is reported as
        # a failure rather than taking the whole test run down.
        import subprocess
        import sys
        script = (
            "import jpype; jpype.startJVM();"
            "E = jpype.java.lang.Exception; a = E('a'); b = E('b');"
            "a.initCause(b); b.initCause(a); a._expandStacktrace(); print('done')")
        result = subprocess.run([sys.executable, "-c", script],
                                capture_output=True, text=True, timeout=30)
        self.assertIn("done", result.stdout, result.stderr)

    def testRaisedFromJava(self):
        a, b = self.cycle(2)
        CompletableFuture = JClass("java.util.concurrent.CompletableFuture")
        with self.assertRaises(JClass("java.util.concurrent.CompletionException")) as cm:
            CompletableFuture.failedFuture(a).join()
        # CompletionException, the "Java Exception" marker, then a and b.
        self.assertEqual(self.causes(cm.exception)[2:], ["0", "1"])

    def testRaisedExceptionInCycle(self):
        # Java throws an exception that is itself part of the cycle.
        a, b = self.cycle(2)
        Optional = JClass("java.util.Optional")
        with self.assertRaises(java.lang.Exception) as cm:
            Optional.empty().orElseThrow(lambda: a)
        self.assertEqual(str(cm.exception.getMessage()), "0")
        # a, the "Java Exception" marker, then b, stopping before a again.
        self.assertEqual(self.causes(cm.exception.__cause__.__cause__), ["1"])


class StackTraceTestCase(common.JPypeTestCase):

    def _thrown(self):
        # An exception thrown from Java code, so it has Java frames.
        with self.assertRaises(JException) as cm:
            JClass("java.lang.Integer").parseInt("not a number")
        inner = cm.exception
        self.assertGreater(len(inner.getStackTrace()), 0)
        return inner

    def testEmptyEnclosingTrace(self):
        # An enclosing exception whose trace was cleared (or never filled in)
        # must not break extracting the cause's frames.
        ctx = JClass("org.jpype.JPypeContext").getInstance()
        inner = self._thrown()
        outer = JClass("java.lang.RuntimeException")("outer", inner)
        outer.setStackTrace(JArray(JClass("java.lang.StackTraceElement"))(0))
        frames = ctx.getStackTrace(inner, outer)
        self.assertEqual(len(frames), 4 * len(inner.getStackTrace()))

    def testEnclosingTraceTrimsCommonFrames(self):
        ctx = JClass("org.jpype.JPypeContext").getInstance()
        inner = self._thrown()
        self.assertEqual(len(ctx.getStackTrace(inner, None)),
                         4 * len(inner.getStackTrace()))
        # An enclosing trace starting at the cause's first frame leaves
        # nothing unique.
        self.assertEqual(len(ctx.getStackTrace(inner, inner)), 0)
