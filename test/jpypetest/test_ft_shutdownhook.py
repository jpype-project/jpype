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
"""Shutdown hooks registered from several threads at once.

java.lang.Runtime.addShutdownHook is redirected to
JPypeContext.addShutdownHook, which appends to a plain ArrayList.  Without
the GIL the Java calls of several Python threads run in parallel, so
concurrent appends are lost and those hooks never run.

Runs in its own interpreter so the registered hooks cannot leak into other
tests (every hook is removed again before the JVM shuts down).
"""
import os
import subprocess
import sys
import unittest

import common

_SCRIPT = r'''
import threading, jpype
jpype.startJVM()
Runtime = jpype.JClass("java.lang.Runtime").getRuntime()
Thread = jpype.JClass("java.lang.Thread")
N, M = 8, 500
hooks = [[Thread() for _ in range(M)] for _ in range(N)]
barrier = threading.Barrier(N)
errors = []

def add(i):
    barrier.wait()
    try:
        for t in hooks[i]:
            Runtime.addShutdownHook(t)
    except BaseException as ex:
        errors.append(repr(ex))

threads = [threading.Thread(target=add, args=(i,)) for i in range(N)]
for t in threads:
    t.start()
for t in threads:
    t.join(30)
lost = sum(1 for row in hooks for t in row if not Runtime.removeShutdownHook(t))
print("RESULT errors=%r lost=%d of %d" % (errors[:2], lost, N * M), flush=True)
'''


@common.threadUnsafe  # starts its own threads
class ShutdownHookRegistrationTest(unittest.TestCase):

    def testConcurrentRegistrationKeepsEveryHook(self):
        env = dict(os.environ)
        env.pop("CLASSPATH", None)
        result = subprocess.run([sys.executable, "-c", _SCRIPT],
                                capture_output=True, text=True, timeout=120, env=env)
        output = (result.stdout + result.stderr)[-3000:]
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("RESULT errors=[] lost=0 ", result.stdout, output)


if __name__ == "__main__":
    unittest.main()
