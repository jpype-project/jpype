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

    def dropOnThread(self, count, drop):
        """ Make Java objects and drop them on a thread that is not attached.

        Returns Java weak references to the objects, and whether the thread was
        attached at its end.
        """
        import threading
        import _jpype
        from java.lang import Object
        from java.lang.ref import WeakReference
        objects = [Object() for i in range(count)]
        refs = [WeakReference(obj) for obj in objects]
        attached = []

        def run():
            self.assertFalse(_jpype.isThreadAttachedToJVM())
            drop(objects)
            attached.append(_jpype.isThreadAttachedToJVM())

        thread = threading.Thread(target=run)
        thread.start()
        thread.join()
        return refs, attached[0]

    def assertCollected(self, refs):
        import time
        from java.lang import System
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            System.gc()
            if all(ref.get() is None for ref in refs):
                return
            time.sleep(0.01)
        self.fail("%d of %d objects were not released" % (
            sum(ref.get() is not None for ref in refs), len(refs)))

    def testReleaseOnUnattachedThread(self):
        # An object dropped on a thread that never used Java is released
        refs, attached = self.dropOnThread(100, lambda objects: objects.clear())
        self.assertFalse(attached)
        self.assertCollected(refs)

    def testNextCallReleases(self):
        # The next call to Java releases the objects, so the collection that
        # this call asks for takes them already.
        from java.lang import System
        refs, attached = self.dropOnThread(100, lambda objects: objects.clear())
        System.gc()
        self.assertEqual(sum(ref.get() is not None for ref in refs), 0)

    def testCollectOnUnattachedThread(self):
        # Any thread can run the garbage collector of Python
        import gc

        def drop(objects):
            for obj in objects:
                cycle = [obj]
                cycle.append(cycle)
            del obj, cycle
            objects.clear()
            gc.collect()

        # The thread may be attached now: after a collection JPype can ask
        # Java for one too.
        refs, attached = self.dropOnThread(100, drop)
        self.assertCollected(refs)

    def testReleaseOnDetachedThread(self):
        from java.lang import Object, Thread
        from java.lang.ref import WeakReference
        obj = Object()
        ref = WeakReference(obj)
        Thread.detach()
        try:
            del obj
            self.assertFalse(Thread.isAttached())
        finally:
            Thread.attachAsDaemon()
        self.assertCollected([ref])

    @common.skipOnAndroid("relies on the collections of a desktop JVM")
    def testReleaseWithoutJavaCalls(self):
        # The collections of Java alone free the objects, while Python makes
        # no call to Java.
        import time
        from java.lang import Runnable, System
        from java.lang.invoke import MethodHandles, MethodHandleProxies, MethodType
        from java.util.concurrent import Executors, TimeUnit
        handle = MethodHandles.publicLookup().findStatic(
            System, "gc", MethodType.methodType(jpype.JClass("java.lang.Void").TYPE))
        collect = MethodHandleProxies.asInterfaceInstance(Runnable, handle)
        executor = Executors.newSingleThreadScheduledExecutor()
        try:
            executor.scheduleWithFixedDelay(collect, 0, 20, TimeUnit.MILLISECONDS)
            refs, attached = self.dropOnThread(100, lambda objects: objects.clear())
            time.sleep(2)
            # This call would release them, but only for the next collection.
            self.assertIsNone(refs[0].get())
        finally:
            executor.shutdownNow()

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
