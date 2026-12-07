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

    @common.requireInstrumentation
    def testCauseFrameFailureKeepsChain(self):
        # If one frame of a Java stack cannot be converted, it is left out
        # and the frames on either side of it are kept, without leaking the
        # ones already built (#1652).
        import gc
        import types
        cls = jpype.JClass("jpype.exc.ExceptionTest")

        def names():
            try:
                cls.throwChain()
            except Exception as ex:
                tb = ex.__cause__.__traceback__
            out = []
            while tb is not None:
                out.append(tb.tb_frame.f_code.co_name)
                tb = tb.tb_next
            return out

        def tracebacks():
            gc.collect()
            return sum(1 for o in gc.get_objects()
                       if type(o) is types.TracebackType)
        full = names()
        # method2 is the innermost frame, built first; method1 is in between.
        for name in ('jpype.exc.ExceptionTest.method2',
                     'jpype.exc.ExceptionTest.method1'):
            self.assertIn(name, full)
            before = tracebacks()
            _jpype.fault("tb_create:" + name)
            try:
                partial = names()
                for _ in range(50):
                    names()
            finally:
                _jpype.fault(None)
            self.assertEqual(partial, [n for n in full if n != name])
            self.assertLess(tracebacks() - before, 10)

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


@common.unittest.skipUnless(hasattr(__import__("signal"), "setitimer"), "needs setitimer")
class SignalDuringJavaExceptionTestCase(common.JPypeTestCase):

    def testSignalHandlerWins(self):
        # A signal arrives while Java is blocked, then the Java call throws.
        # The signal handler's exception is raised, not the Java one.
        import signal

        class Alarm(Exception):
            pass

        def handler(signum, frame):
            raise Alarm()
        old = signal.signal(signal.SIGALRM, handler)
        try:
            future = JClass("java.util.concurrent.CompletableFuture")()
            TimeUnit = JClass("java.util.concurrent.TimeUnit")
            signal.setitimer(signal.ITIMER_REAL, 0.05)
            with self.assertRaises(Alarm):
                future.get(500, TimeUnit.MILLISECONDS)  # TimeoutException
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, old)
