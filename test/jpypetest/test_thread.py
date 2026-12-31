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
import jpype
import common
import pytest

from jpype.imports import *


class ThreadTestCase(common.JPypeTestCase):

    @pytest.mark.filterwarnings("ignore::jpype.JPypeDeprecationWarning")
    def testAttach(self):
        # Make sure we are attached to start the test
        jpype.attachThreadToJVM()
        self.assertTrue(jpype.isThreadAttachedToJVM())

        # Detach from the thread
        jpype.detachThreadFromJVM()
        self.assertFalse(jpype.isThreadAttachedToJVM())

        # Reattach to the thread
        jpype.attachThreadToJVM()
        self.assertTrue(jpype.isThreadAttachedToJVM())

        # Detach again
        jpype.detachThreadFromJVM()
        self.assertFalse(jpype.isThreadAttachedToJVM())

        # Call a Java method which will cause it to attach automatically
        s = jpype.JString("foo")
        self.assertTrue(jpype.isThreadAttachedToJVM())

    def testProxyCleanupKeepsThreadDetached(self):
        # Freeing a proxy on a detached thread must not attach it again (#1502)
        import sys
        import time
        import java
        Runnable = jpype.JClass("java.lang.Runnable")
        proxy = jpype.JProxy(Runnable, dict(run=lambda: None))
        count = sys.getrefcount(proxy)
        jpype.JObject(proxy, Runnable)
        # Wait for Java to collect its side and release its reference
        deadline = time.monotonic() + 10
        while sys.getrefcount(proxy) > count and time.monotonic() < deadline:
            java.lang.System.gc()
            time.sleep(0.01)
        if sys.getrefcount(proxy) > count:
            self.skipTest("Java did not release the proxy")
        java.lang.Thread.detach()
        try:
            del proxy
            self.assertFalse(java.lang.Thread.isAttached())
        finally:
            java.lang.Thread.attachAsDaemon()

    @pytest.mark.filterwarnings("ignore::jpype.JPypeDeprecationWarning")
    def testAttachTwiceRegistersAutoDetachOnce(self):
        # Attaching an already-attached thread a second time without an
        # intervening detach must not re-register the auto-detach TLS
        # destructor a second time (native/common/jp_context.cpp's
        # registerAutoDetach() skips re-registering if a value is already
        # set for this thread) -- this is a no-op, not a leak or a
        # double-detach-at-exit hazard, but exercises a branch no other
        # test reaches.
        jpype.attachThreadToJVM()
        self.assertTrue(jpype.isThreadAttachedToJVM())
        jpype.attachThreadToJVM()
        self.assertTrue(jpype.isThreadAttachedToJVM())
        jpype.detachThreadFromJVM()
        self.assertFalse(jpype.isThreadAttachedToJVM())

    def testAttachNew(self):
        import java
        # Detach the thread
        java.lang.Thread.detach()
        self.assertFalse(java.lang.Thread.isAttached())

        # Attach as a main thread
        java.lang.Thread.attach()
        self.assertTrue(java.lang.Thread.isAttached())
        self.assertFalse(java.lang.Thread.currentThread().isDaemon())

        # Detach the thread
        java.lang.Thread.detach()
        self.assertFalse(java.lang.Thread.isAttached())

        # Attach as a daemon thread
        java.lang.Thread.attachAsDaemon()
        self.assertTrue(java.lang.Thread.isAttached())
        self.assertTrue(java.lang.Thread.currentThread().isDaemon())

    def testAutoDetachAfterManualDetach(self):
        # Regression test for the auto-detach-on-thread-exit fix
        # (native/common/jp_context.cpp): a thread that calls into Java
        # with no prior attachThreadToJVM() gets implicitly attached
        # (JPContext::getEnv()), and that implicit attach registers a
        # per-thread TLS destructor that auto-detaches when the thread
        # exits, in case the thread never detaches itself. If a thread
        # DOES explicitly call detachThreadFromJVM() before exiting, the
        # TLS bookkeeping must be cleared too -- otherwise the
        # auto-detach destructor fires again on thread exit and tries to
        # detach an already-detached thread a second time. This proves
        # that sequence (auto-attach, then a real user detach, then
        # thread exit) does not crash, hang, or otherwise corrupt the
        # JVM's thread accounting for threads started afterward.
        import threading
        import java
        N = 20
        results = [None] * N

        def worker(i):
            # Implicit ("auto") attach: first call into Java on this
            # brand-new native thread, no explicit attach first.
            jpype.JString("worker")
            attached_after_auto_attach = java.lang.Thread.isAttached()
            # Explicit user detach.
            java.lang.Thread.detach()
            attached_after_manual_detach = java.lang.Thread.isAttached()
            results[i] = (attached_after_auto_attach, attached_after_manual_detach)
            # Thread exits here -- the TLS auto-detach destructor runs
            # next, and must be a no-op since the manual detach above
            # already cleared its bookkeeping.

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(N)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)
            self.assertFalse(t.is_alive())

        for r in results:
            self.assertEqual(r, (True, False))

        # The JVM must still be fully functional after all N threads
        # auto-attached, explicitly detached, and exited (each exit
        # running the now-inert auto-detach destructor).
        self.assertEqual(str(jpype.JString("still alive")), "still alive")

    def testJavaThreadCallbackDoesNotLeakTypes(self):
        # Each callback from a Java thread runs on a fresh Python thread
        # state.  Allocating Java-backed objects there must not leave a heap
        # type behind per callback (#1576).
        import gc
        from java.lang import Object
        from java.util import ArrayList
        from java.util.concurrent import Executors

        @jpype.JImplements("java.util.concurrent.Callable")
        class Task:
            @jpype.JOverride
            def call(self):
                Object()
                jpype.JString("a")
                jpype.JArray(jpype.JInt)(1)
                return None

        def run(n):
            tasks = ArrayList()
            task = Task()
            for _ in range(n):
                tasks.add(task)
            for future in executor.invokeAll(tasks):
                future.get()

        def countTypes():
            gc.collect()
            return sum(1 for o in gc.get_objects() if isinstance(o, type))

        executor = Executors.newSingleThreadExecutor()
        try:
            run(10)  # warm up caches and lazily created classes
            before = countTypes()
            n = 500
            run(n)
            self.assertLess(countTypes() - before, n // 10)
        finally:
            executor.shutdown()

    def testJavaThreadsCallProxyWhileMainWorks(self):
        # Java pool threads call Python proxies, and Java releases proxies
        # it no longer holds, while the main thread keeps doing JNI work
        # (#1452, #1649).
        import threading
        import time
        Executors = jpype.JClass("java.util.concurrent.Executors")
        TimeUnit = jpype.JClass("java.util.concurrent.TimeUnit")
        System = jpype.JClass("java.lang.System")
        IntArray = jpype.JArray(jpype.JInt)
        lock = threading.RLock()
        events = []
        inflight = [0]
        # For each proxy the JVM released, how many callbacks were running.
        freed = []
        # What each pool-thread callback computed.
        slices = []

        class Methods(dict):
            def __del__(self):
                with lock:
                    freed.append(inflight[0])

        def run():
            with lock:
                events.append("c")
                inflight[0] += 1
            try:
                slices.append(list(IntArray(range(10))[2:5]))
                str(jpype.JString("x"))
                # Give up the GIL so other callbacks, the main thread and
                # the release of finished proxies overlap this one.
                time.sleep(0.001)
            finally:
                with lock:
                    inflight[0] -= 1

        def mainWork():
            with lock:
                events.append("m")
            self.assertEqual(list(IntArray(range(100))[10:13]), [10, 11, 12])

        count = 400
        pool = Executors.newFixedThreadPool(8)
        try:
            futures = []
            for i in range(count):
                futures.append(pool.submit(jpype.JProxy(
                    "java.lang.Runnable", dict=Methods(run=run))))
                mainWork()
                if i % 20 == 0:
                    System.gc()
            # Keep the main thread busy, and keep asking the JVM to release
            # proxies, until the callbacks finish. The wait is bounded: the
            # JVM is only asked to release proxies, never guaranteed to.
            deadline = time.monotonic() + 60
            i = 0
            while not all(f.isDone() for f in futures) \
                    and time.monotonic() < deadline:
                mainWork()
                i += 1
                if i % 10 == 0:
                    System.gc()
            self.assertTrue(all(f.isDone() for f in futures),
                            "the proxy callbacks did not finish")
            for f in futures:
                f.get(60, TimeUnit.SECONDS)
        finally:
            pool.shutdown()
            pool.awaitTermination(60, TimeUnit.SECONDS)
        self.assertTrue(pool.isTerminated())
        self.assertEqual(events.count("c"), count)
        self.assertEqual(slices, [[2, 3, 4]] * count)
        # The callbacks ran in between the main thread's work, not after it.
        switches = sum(1 for a, b in zip(events, events[1:]) if a != b)
        self.assertGreater(switches, 10)
        # The point of the test: Java released a proxy while other Java
        # threads were calling into Python. System.gc() is a request, not a
        # promise. HotSpot honours it, so there a run that released nothing,
        # or only released after every callback had finished, is a failure:
        # the regression this test exists for would otherwise show as a skip,
        # which reads as a pass. Another JVM may collect later or never, and
        # is skipped.
        # HotSpot names itself "OpenJDK 64-Bit Server VM" or "Java
        # HotSpot(TM) ... VM"; OpenJ9 and ART do not use these names.
        if not freed:
            msg = "the JVM released no proxies"
        elif not any(freed):
            msg = "no proxy was released during a callback"
        else:
            return
        vm = str(System.getProperty("java.vm.name"))
        if any(n in vm for n in ("HotSpot", "Server VM", "Client VM")):
            # HotSpot started with a collector that never collects (Epsilon)
            # or with explicit collection disabled ignores System.gc() as
            # well, so nothing is released and the test cannot see the
            # regression there. Measured with JDK 21: both options end in
            # "the JVM released no proxies".
            options = " ".join(str(o) for o in jpype.JClass(
                "java.lang.management.ManagementFactory"
            ).getRuntimeMXBean().getInputArguments())
            # Only the enabled forms count: "-XX:-UseEpsilonGC" turns Epsilon
            # off and must still fail. A JVM flags file (-XX:Flags=) or a
            # JAVA_OPTIONS_FILE is not among the input arguments, so options
            # set there are not seen and leave a loud failure, not a skip.
            disabling = ("-XX:+UseEpsilonGC", "-XX:+DisableExplicitGC")
            if any(o in options.split() for o in disabling):
                self.skipTest(msg + ": the JVM options disable collection")
            self.fail(msg)
        self.skipTest(msg)
