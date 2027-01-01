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
import gc
import subprocess
import sys
import sysconfig
import threading
import time
import unittest
import jpype
import _jpype
import common
import subrun


class GCReflectionTestCase(common.JPypeTestCase):
    """Python collections forced by Java collections."""

    def testCallbackRegisteredOnce(self):
        names = [getattr(c, "__name__", "") for c in gc.callbacks]
        self.assertEqual(names.count("_collect"), 1)

    def testStats(self):
        stats = _jpype.gcStats()
        self.assertEqual(set(stats), {"current", "java", "python", "max",
                                      "min", "triggered"})
        for value in stats.values():
            self.assertIsInstance(value, int)
            self.assertGreaterEqual(value, 0)
        self.assertGreaterEqual(stats["max"], stats["min"])
        before = stats["triggered"]
        gc.collect()
        self.assertGreaterEqual(_jpype.gcStats()["triggered"], before)

    def testForcedCollectionsAreThrottled(self):
        # Java garbage alone used to force a full Python collection for
        # nearly every Java collection, which left Python threads in the
        # collector most of the time when the Python heap was large (#1506).
        #
        # Only the collections that Java forces are throttled.  They run on
        # the reference queue thread, so time only collections on other
        # threads than this one.  Collections that this thread's own
        # allocations cause, and the System.gc() that the _collect callback
        # may run when one ends, are outside the throttle and their cost
        # depends on the machine; counting them made the test flaky (#1592).
        main = threading.get_ident()
        forced = []
        started = {}

        def callback(phase, info):
            tid = threading.get_ident()
            if tid == main:
                return
            if phase == "start":
                started[tid] = time.perf_counter()
            elif tid in started:
                forced.append(time.perf_counter() - started.pop(tid))

        heap = [[i, str(i), {i: [i]}] for i in range(200000)]
        gc.collect()
        Array = jpype.JClass("java.lang.reflect.Array")
        byte = jpype.JClass("java.lang.Byte").TYPE
        gc.callbacks.append(callback)
        try:
            # Run for at least 2 s, and on until Java has forced a couple
            # of collections: after a slow forced collection (Windows, a
            # busy agent, an earlier test) the throttle's cool down alone
            # can cover 2 s.  The bound below holds for any run length.
            t0 = time.perf_counter()
            while True:
                Array.newInstance(byte, 1 << 20)
                elapsed = time.perf_counter() - t0
                if elapsed >= 2.0 and len(forced) >= 2 or elapsed >= 20.0:
                    break
            wall = time.perf_counter() - t0
        finally:
            gc.callbacks.remove(callback)
        del heap
        if not forced:
            self.skipTest("Java forced no Python collection in %.1f s" % wall)
        # The throttle keeps forced collections to about one part in five of
        # the wall time; without it they take nearly all of it.
        self.assertLess(sum(forced), 0.5 * wall)


@subrun.TestCase
class GCMemoryTriggerTest(unittest.TestCase):
    """Growth of the process past the collection limit runs a Java
    collection.  This needs a fresh JVM so that the limit is the one set
    when the JVM started."""

    @classmethod
    def setUpClass(cls):
        jpype.startJVM(convertStrings=False)

    # Known failure on free-threaded Python, also with the GIL on (1.8): the
    # growth does not reach the collection limit there.  The wheel tests
    # deselect it for the same reason (.github/scripts/run_wheel_tests.py).
    @unittest.skipIf(sysconfig.get_config_var("Py_GIL_DISABLED"),
                     "memory growth trigger is a known failure on free-threaded Python")
    def testGrowthRunsJavaCollection(self):
        gc.collect()
        before = _jpype.gcStats()["triggered"]
        hold = []
        for step in range(12):
            # Sizes below the malloc mmap threshold, so that they are visible
            # to every platform's measure of memory use.
            hold.append([bytes([i % 250 + 1]) * 65536 for i in range(100)])
            gc.collect()
        self.assertGreater(_jpype.gcStats()["triggered"], before)
        del hold


# Child process for GCCallbackErrorTest.  The Java heap is full, so a new
# thread can't be attached to the JVM, and the memory of the process has grown
# past the collection limit, so the end of a Python collection asks for a Java
# one.
_FULL_HEAP_SCRIPT = """
import gc, threading, weakref
import jpype
from jpype.types import JArray, JByte

jpype.startJVM("-Xmx32m", "-XX:-CreateCoredumpOnCrash")
OutOfMemoryError = jpype.JClass("java.lang.OutOfMemoryError")
gc.disable()
gc.collect()
hold = []
for size in (1 << 20, 1 << 12, 64):
    try:
        while True:
            hold.append(JArray(JByte)(size))
    except OutOfMemoryError:
        pass
grown = [bytes(100000) for _ in range(1000)]
thread = threading.Thread(target=gc.collect)
thread.start()
thread.join()
hold.clear()


class Cycle:
    pass


cycle = Cycle()
cycle.me = cycle
ref = weakref.ref(cycle)
del cycle
gc.collect()
print("FREED" if ref() is None else "KEPT", flush=True)
"""


class GCCallbackErrorTest(unittest.TestCase):
    """An error while the gc callback asks for a Java collection must not
    reach Python's collector: that ends the process, or the collector stays
    marked as running and never frees a cycle again."""

    def testCollectorWorksAfterError(self):
        p = subprocess.run([sys.executable, "-c", _FULL_HEAP_SCRIPT],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("FREED", p.stdout)
        self.assertNotIn("_collect", p.stderr)
