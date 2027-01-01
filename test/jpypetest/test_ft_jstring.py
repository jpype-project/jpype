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
"""str() of a shared java.lang.String while its cached value is replaced.

PyJPValue_str caches the converted text in the instance dict under "_jstr".
It reads the cache with PyDict_GetItemString, a borrowed reference, and only
then increments it.  Any other thread replacing the entry in between frees
the value.  Two threads converting the same new string both store their own
result, so the second store replaces the first; the writer below makes the
replacement free the old value immediately, which turns the window into a
near certain crash.

Runs in its own interpreter: the failure mode is a crash.
"""
import os
import subprocess
import sys
import unittest

import common

_SCRIPT = r'''
import sys, threading, time, jpype
jpype.startJVM()
s = jpype.JClass("java.lang.String")("abc")
str(s)
cache = s.__dict__
stop = threading.Event()
errors = []

def writer():
    i = 0
    while not stop.is_set():
        cache["_jstr"] = "".join(["abc", str(i)])
        i += 1

def reader():
    try:
        while not stop.is_set():
            v = str(s)
            assert type(v) is str and v.startswith("abc"), type(v)
    except BaseException as ex:
        errors.append(repr(ex))

threads = [threading.Thread(target=writer)]
threads += [threading.Thread(target=reader) for _ in range(6)]
for t in threads:
    t.start()
time.sleep(float(sys.argv[1]))
stop.set()
for t in threads:
    t.join(30)
assert not errors, errors[:3]
print("NO CRASH", flush=True)
'''


@common.requireFreeThreaded
@common.threadUnsafe  # starts its own threads
class JStringStrCacheTest(unittest.TestCase):

    def testStrWhileCacheIsReplaced(self):
        env = dict(os.environ)
        env.pop("CLASSPATH", None)
        result = subprocess.run([sys.executable, "-c", _SCRIPT, "3"],
                                capture_output=True, text=True, timeout=120, env=env)
        output = (result.stdout + result.stderr)[-3000:]
        self.assertEqual(result.returncode, 0,
                         "crashed or failed (rc=%d):\n%s" % (result.returncode, output))
        self.assertIn("NO CRASH", result.stdout, output)


if __name__ == "__main__":
    unittest.main()
