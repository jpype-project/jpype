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
        import time
        Executors = jpype.JClass("java.util.concurrent.Executors")
        TimeUnit = jpype.JClass("java.util.concurrent.TimeUnit")
        System = jpype.JClass("java.lang.System")
        IntArray = jpype.JArray(jpype.JInt)
        events = []
        freed = []

        class Methods(dict):
            def __del__(self):
                freed.append(1)

        def run():
            events.append("c")
            IntArray(range(10))[2:5]
            str(jpype.JString("x"))

        count = 400
        pool = Executors.newFixedThreadPool(8)
        try:
            futures = []
            for _ in range(count):
                events.append("m")
                futures.append(pool.submit(jpype.JProxy(
                    "java.lang.Runnable", dict=Methods(run=run))))
                self.assertEqual(list(IntArray(range(100))[10:13]), [10, 11, 12])
            deadline = time.monotonic() + 60
            i = 0
            while (not all(f.isDone() for f in futures) or not freed) \
                    and time.monotonic() < deadline:
                events.append("m")
                self.assertEqual(list(IntArray(range(100))[10:13]), [10, 11, 12])
                i += 1
                if i % 50 == 0:
                    System.gc()
            for f in futures:
                f.get()
        finally:
            pool.shutdown()
            pool.awaitTermination(60, TimeUnit.SECONDS)
        self.assertTrue(pool.isTerminated())
        self.assertEqual(events.count("c"), count)
        # The callbacks ran in between the main thread's work, not after it.
        switches = sum(1 for a, b in zip(events, events[1:]) if a != b)
        self.assertGreater(switches, 10)
        # Freeing proxies alongside the main thread's work is only exercised
        # if the JVM collected some; System.gc() is a request, not a promise.
        if not freed:
            self.skipTest("the JVM collected no proxies")
