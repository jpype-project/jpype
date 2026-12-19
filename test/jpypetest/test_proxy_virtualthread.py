# *****************************************************************************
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
"""Python proxies called from virtual threads (JDK 21 and later).

A call into Python goes through a native frame, which pins a virtual thread to
its carrier.  A callback that waits for another virtual thread therefore never
finishes when every carrier is pinned.  JPype runs the Python call on a platform
thread instead, and the virtual thread parks until it returns.
"""
import threading
import time
import unittest

import jpype
import subrun
from jpype import JImplements, JOverride


def _needVirtualThreads():
    if jpype.getJVMVersion()[0] < 21:
        raise unittest.SkipTest("virtual threads need JDK 21 or later")


def _classes():
    J = jpype.JClass
    return (J("java.lang.Thread"), J("java.util.concurrent.CountDownLatch"),
            J("java.util.concurrent.TimeUnit"), J("java.util.concurrent.Executors"))


def _reentrantRunner():
    """A Runnable whose Java code holds a monitor while it calls Python.

    The Java frame that holds the monitor has to be on the virtual thread
    itself, so the loop is a method handle proxied in Java, not a Python proxy.
    The callback takes the same monitor again.
    """
    J = jpype.JClass
    mutex = J("java.util.Collections").synchronizedList(J("java.util.ArrayList")())
    mutex.add("x")
    sizes = []

    @JImplements("java.util.function.Consumer")
    class Reenter:
        @JOverride
        def accept(self, item):
            sizes.append(int(mutex.size()))

    handle = J("java.lang.invoke.MethodHandles").lookup().findVirtual(
        J("java.util.List"), "forEach",
        J("java.lang.invoke.MethodType").methodType(
            J("java.lang.Void").TYPE, J("java.util.function.Consumer")))
    handle = handle.bindTo(mutex).bindTo(Reenter())
    runner = J("java.lang.invoke.MethodHandleProxies").asInterfaceInstance(
        J("java.lang.Runnable"), handle)
    return runner, sizes


def _joined(thread, seconds):
    Duration = jpype.JClass("java.time.Duration")
    return bool(thread.join(Duration.ofSeconds(seconds)))


@subrun.TestCase
class VirtualThreadHandoffTest(unittest.TestCase):
    """One carrier, so a pinned callback stops every other virtual thread."""

    @classmethod
    def setUpClass(cls):
        jpype.startJVM("-Djdk.virtualThreadScheduler.parallelism=1",
                       "-Djdk.virtualThreadScheduler.maxPoolSize=1")
        _needVirtualThreads()

    def testBlockedCallbackDoesNotPinTheCarrier(self):
        Thread, CountDownLatch, TimeUnit, _ = _classes()
        latch = CountDownLatch(1)
        result = {}

        @JImplements("java.lang.Runnable")
        class Waiter:
            @JOverride
            def run(self):
                t0 = time.time()
                result["released"] = bool(latch.await_(8, TimeUnit.SECONDS))
                result["waited"] = time.time() - t0

        @JImplements("java.lang.Runnable")
        class Releaser:
            @JOverride
            def run(self):
                latch.countDown()

        a = Thread.ofVirtual().start(Waiter())
        time.sleep(0.3)
        b = Thread.ofVirtual().start(Releaser())
        a.join()
        b.join()
        self.assertTrue(result["released"])
        self.assertLess(result["waited"], 4)

    def testCallbackRunsOnAPlatformThread(self):
        Thread, _, _, _ = _classes()
        seen = []

        @JImplements("java.lang.Runnable")
        class Probe:
            @JOverride
            def run(self):
                t = Thread.currentThread()
                seen.append((bool(t.isVirtual()), str(t.getName()), t.isDaemon()))

        Thread.ofVirtual().start(Probe()).join()
        self.assertEqual(len(seen), 1)
        virtual, name, daemon = seen[0]
        self.assertFalse(virtual)
        self.assertTrue(name.startswith("JPype-proxy-"), name)
        self.assertTrue(daemon)

    def testPlatformCallersStayOnTheirOwnThread(self):
        Thread, _, _, _ = _classes()
        seen = []

        @JImplements("java.lang.Runnable")
        class Probe:
            @JOverride
            def run(self):
                seen.append(str(Thread.currentThread().getName()))

        t = Thread.ofPlatform().name("caller-thread").start(Probe())
        t.join()
        self.assertEqual(seen, ["caller-thread"])

    def testNothingIsInheritedFromTheCaller(self):
        Thread, _, _, _ = _classes()
        ITL = jpype.JClass("java.lang.InheritableThreadLocal")
        itl = ITL()
        itl.set("caller value")
        seen = []

        @JImplements("java.lang.Runnable")
        class Probe:
            @JOverride
            def run(self):
                t = Thread.currentThread()
                seen.append((itl.get(), str(t.getThreadGroup().getName())))

        # The virtual thread inherits the value when it is created, so it
        # would be visible to a callback that ran on the calling thread.
        Thread.ofVirtual().start(Probe()).join()
        self.assertEqual(seen, [(None, "JPype-proxy")])

    def testContextClassLoaderIsTheCallers(self):
        Thread, _, _, _ = _classes()
        URLClassLoader = jpype.JClass("java.net.URLClassLoader")
        URL = jpype.JClass("java.net.URL")
        loader = URLClassLoader(jpype.JArray(URL)(0))
        seen = []

        @JImplements("java.lang.Runnable")
        class Probe:
            @JOverride
            def run(self):
                seen.append(Thread.currentThread().getContextClassLoader())

        # A virtual thread starts with the context class loader of its creator.
        main = Thread.currentThread()
        original = main.getContextClassLoader()
        main.setContextClassLoader(loader)
        try:
            Thread.ofVirtual().start(Probe()).join()
        finally:
            main.setContextClassLoader(original)
        self.assertEqual(len(seen), 1)
        self.assertTrue(seen[0].equals(loader))

    def testNestedCallsStayOnTheSameThread(self):
        Thread, _, _, Executors = _classes()
        seen = []

        @JImplements("java.lang.Runnable")
        class Inner:
            @JOverride
            def run(self):
                seen.append(str(Thread.currentThread().getName()))

        inner = Inner()

        @JImplements("java.lang.Runnable")
        class Outer:
            @JOverride
            def run(self):
                seen.append(str(Thread.currentThread().getName()))
                # Java code that calls another proxy from inside the callback.
                Executors.callable(inner).call()

        Thread.ofVirtual().start(Outer()).join()
        self.assertEqual(len(seen), 2)
        self.assertEqual(seen[0], seen[1])
        self.assertTrue(seen[0].startswith("JPype-proxy-"))

    def testExceptionReachesTheCaller(self):
        _, _, _, Executors = _classes()
        ExecutionException = jpype.JClass("java.util.concurrent.ExecutionException")

        @JImplements("java.util.concurrent.Callable")
        class Failing:
            @JOverride
            def call(self):
                raise ValueError("from python")

        pool = Executors.newVirtualThreadPerTaskExecutor()
        try:
            with self.assertRaises(ExecutionException) as cm:
                pool.submit(Failing()).get()
            # The Python exception arrives wrapped, as it does on any thread.
            self.assertEqual(str(cm.exception.getCause().getClass().getName()),
                             "org.jpype.PyExceptionProxy")
        finally:
            pool.shutdown()

    def testResultReachesTheCaller(self):
        _, _, _, Executors = _classes()

        @JImplements("java.util.concurrent.Callable")
        class Answer:
            @JOverride
            def call(self):
                return "forty two"

        pool = Executors.newVirtualThreadPerTaskExecutor()
        try:
            self.assertEqual(str(pool.submit(Answer()).get()), "forty two")
        finally:
            pool.shutdown()


@subrun.TestCase
class VirtualThreadHandoffReentrancyTest(unittest.TestCase):
    """The documented cost of the handoff.

    This has its own JVM because the caller stays blocked for good.  On JDK 23
    and earlier a virtual thread that waits while holding a monitor is pinned to
    its carrier, so with one carrier it would stop every test that follows.
    """

    @classmethod
    def setUpClass(cls):
        jpype.startJVM()
        _needVirtualThreads()

    def testLockHeldByTheCallerIsNotReentrant(self):
        # The documented cost of the handoff: the callback runs on another
        # thread, so the monitor the caller holds is not reentrant for it and
        # neither side continues.  jpype.virtual.handoff=false is the way out.
        Thread, _, _, _ = _classes()
        runner, sizes = _reentrantRunner()
        thread = Thread.ofVirtual().start(runner)
        self.assertFalse(_joined(thread, 2))
        self.assertEqual(sizes, [])


@subrun.TestCase
class VirtualThreadHandoffDisabledTest(unittest.TestCase):
    """The property turns the handoff off: the callback runs on the carrier."""

    @classmethod
    def setUpClass(cls):
        jpype.startJVM("-Djpype.virtual.handoff=false")
        _needVirtualThreads()

    def testCallbackRunsOnTheVirtualThread(self):
        Thread, _, _, _ = _classes()
        seen = []

        @JImplements("java.lang.Runnable")
        class Probe:
            @JOverride
            def run(self):
                seen.append(bool(Thread.currentThread().isVirtual()))

        Thread.ofVirtual().start(Probe()).join()
        self.assertEqual(seen, [True])


    def testReentrantLockingWorksOnTheCallingThread(self):
        Thread, _, _, _ = _classes()
        runner, sizes = _reentrantRunner()
        thread = Thread.ofVirtual().start(runner)
        self.assertTrue(_joined(thread, 8))
        self.assertEqual(sizes, [1])


@subrun.TestCase
class VirtualThreadHandoffLimitTest(unittest.TestCase):
    """jpype.virtual.max_threads fails a call rather than stalling."""

    @classmethod
    def setUpClass(cls):
        jpype.startJVM("-Djpype.virtual.max_threads=1")
        _needVirtualThreads()

    def testCallsOverTheLimitFail(self):
        Thread, CountDownLatch, TimeUnit, Executors = _classes()
        ExecutionException = jpype.JClass("java.util.concurrent.ExecutionException")
        entered = threading.Event()
        gate = CountDownLatch(1)

        @JImplements("java.util.concurrent.Callable")
        class Blocking:
            @JOverride
            def call(self):
                entered.set()
                gate.await_(8, TimeUnit.SECONDS)
                return "done"

        @JImplements("java.util.concurrent.Callable")
        class Quick:
            @JOverride
            def call(self):
                return "quick"

        pool = Executors.newVirtualThreadPerTaskExecutor()
        try:
            first = pool.submit(Blocking())
            self.assertTrue(entered.wait(8))
            second = pool.submit(Quick())
            with self.assertRaises(ExecutionException) as cm:
                second.get()
            self.assertIn("in flight", str(cm.exception))
            gate.countDown()
            self.assertEqual(str(first.get()), "done")
            # The count was released, so a later call is accepted again.
            self.assertEqual(str(pool.submit(Quick()).get()), "quick")
        finally:
            gate.countDown()
            pool.shutdown()


if __name__ == "__main__":
    unittest.main()
