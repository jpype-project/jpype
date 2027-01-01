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
import platform
import subprocess
import sys
import unittest

# A conversion callback whose thread is force-unwound (as CPython does to
# threads during finalization) must park before the converter's arguments
# are released; otherwise the unwinding thread decrefs an object it no
# longer owns.  pthread_exit gives the same unwind on glibc.
CHILD = r'''
import sys, os, threading, time, ctypes, weakref, gc, jpype
from jpype import JImplements, JOverride, JConversion
jpype.startJVM()
holder, info, died, tids, ev = {}, {}, [], [], threading.Event()

class Foo:
    pass

pe = ctypes.CDLL(None).pthread_exit
pe.argtypes = [ctypes.c_void_p]
@JConversion("java.lang.CharSequence", instanceof=Foo)
def conv(jcls, obj):
    tids.append(threading.get_native_id())
    ev.set()
    pe(None)
    return "abc"
@JImplements("java.lang.Runnable")
class R:
    @JOverride
    def run(self):
        holder["f"] = f = Foo()
        info["w"] = weakref.ref(f, lambda r: died.append(1))
        jpype.JString("abcd").contains(f)

t = jpype.JClass("java.lang.Thread")(R())
t.setDaemon(True)
t.start()
if not ev.wait(10):
    print("NODATA", flush=True)
    os._exit(3)
# Wait until the callback thread has demonstrably reached the unwind (it is
# blocked or gone for 0.3 s straight).  A fixed sleep would let a runner too
# slow to have unwound the thread report PARKED without the fix.
stat = "/proc/self/task/%d/stat" % tids[0]
if os.path.isdir("/proc/self/task"):
    deadline, since = time.time() + 20, None
    while time.time() < deadline:
        try:
            with open(stat) as f:
                state = f.read().rsplit(")", 1)[1].split()[0]
        except OSError:
            state = "S"
        if state in "SD":
            since = since or time.time()
            if time.time() - since >= 0.3:
                break
        else:
            since = None
        time.sleep(0.02)
else:
    time.sleep(1.5)
# Drop the only other owner: the parked thread's frame must still keep the
# object alive.  An extra release by the unwinding thread frees it here.
del holder["f"]
gc.collect()
print("PARKED" if not died and t.isAlive() else "UNWOUND", flush=True)
os._exit(0)
'''


# From 3.14 Python parks such a thread itself and never ends it with
# pthread_exit, so this can't happen.  The GC now reads the frames of every
# thread, some of which are on the C stack.  The test unwinds that stack while
# the interpreter still runs, and the gc.collect() above can crash on it.
@unittest.skipIf(sys.version_info >= (3, 14), "Python does not unwind threads")
@unittest.skipIf(platform.libc_ver()[0] != "glibc", "needs glibc pthread_exit")
@unittest.skipIf(sys.platform in ("win32", "android") or
                 hasattr(sys, "getandroidapilevel"), "not supported here")
class ProxyUnwindParkTest(unittest.TestCase):
    def test_unwind_parks_before_args_released(self):
        p = subprocess.Popen([sys.executable, "-c", CHILD],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True)
        try:
            out, _ = p.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            raise
        self.assertEqual(p.returncode, 0, out[-600:])
        self.assertIn("PARKED", out, out[-600:])


# A __del__ runs on the thread that releases Python objects for Java.  It is
# still asleep when the interpreter finalizes, and wakes before the process
# ends, so Python ends the thread inside the __del__.
DEL_CHILD = r'''
import gc, sys, threading, time
import jpype, jpype.config
# The thread is not stopped at exit
jpype.config.onexit = False
jpype.startJVM()
inDel = threading.Event()
where = []

class SlowDel:
    def __del__(self, sleep=time.sleep):
        where.append(threading.current_thread() is threading.main_thread())
        inDel.set()
        sleep(1)

@jpype.JImplements("java.lang.Runnable")
class Target(SlowDel):
    @jpype.JOverride
    def run(self):
        pass

def make():
    jpype.JObject(Target(), "java.lang.Runnable")

def released():
    # Without the GIL, Python may run a __del__ on the thread that made the
    # object, as long as that thread is alive.
    thread = threading.Thread(target=make)
    thread.start()
    thread.join()

def collected():
    obj = SlowDel()
    obj.cycle = obj

# Only Java may collect the cycle
gc.collect()
gc.set_threshold(0)
%s()
System = jpype.JClass("java.lang.System")
for _ in range(200):
    System.gc()
    if inDel.wait(0.1):
        break
assert where == [False], where

class KeepFinalizing:
    def __del__(self, sleep=time.sleep):
        sleep(2)
        print("finalized", flush=True)

sys.last_value = KeepFinalizing()
'''


@unittest.skipIf(platform.libc_ver()[0] != "glibc", "needs glibc pthread_exit")
@unittest.skipIf(hasattr(sys, "getandroidapilevel"), "not supported here")
class SlowDelAtExitTest(unittest.TestCase):

    def _run(self, name):
        p = subprocess.run([sys.executable, "-c", DEL_CHILD % name],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stdout[-600:])
        self.assertIn("finalized", p.stdout)

    def testReleasedByJava(self):
        self._run("released")

    def testCollectedForJava(self):
        self._run("collected")
