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
# the interpreter still runs, and the gc.collect() above would crash on it.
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
