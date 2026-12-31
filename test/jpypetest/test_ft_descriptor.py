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
"""Setting an attribute while the class attribute is being replaced.

PyJPValue_setattro (and PyJPClass_setattro, which is not exercised here) look
the descriptor up with PyJP_GetAttrDescriptor, which takes a borrowed reference from the type
dictionary (PyDict_GetItem) and increments it afterwards.  Without a GIL,
another thread replacing that dictionary entry (``cls._customize``, a
retroactive customizer, or a plain class attribute assignment) can free the
object in between, so the setter increments and calls freed memory.

Runs in its own interpreter: the expected failure mode is a crash.
"""
import os
import subprocess
import sys
import unittest

import common

SCRIPT = r'''
import sys, threading, time, jpype
jpype.startJVM()
cls = jpype.JClass("java.util.ArrayList")
obj = cls()
stop = threading.Event()
errors = []
# The attribute must exist before the assigning threads start, or one of them
# can run first and fail with a missing field.
cls._customize("ftprop", property(lambda self: 1, lambda self, value: None))

def replace():
    def fset(self, value):
        pass
    while not stop.is_set():
        cls._customize("ftprop", property(lambda self: 1, fset))

def assign(target):
    try:
        while not stop.is_set():
            # Goes through PyJPValue_setattro / PyJPClass_setattro.
            setattr(target, "ftprop", 1)
    except BaseException as ex:
        errors.append(repr(ex))
        stop.set()

threads = [threading.Thread(target=replace) for _ in range(2)]
threads += [threading.Thread(target=assign, args=(obj,)) for _ in range(6)]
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
class DescriptorReplaceTest(unittest.TestCase):

    def testSetAttributeWhileClassAttributeIsReplaced(self):
        env = dict(os.environ)
        env.pop("CLASSPATH", None)
        result = subprocess.run(
            [sys.executable, "-c", SCRIPT, "4"],
            capture_output=True, text=True, timeout=120, env=env)
        output = (result.stdout + result.stderr)[-3000:]
        self.assertEqual(result.returncode, 0,
                         "crashed or failed (rc=%d):\n%s" % (result.returncode, output))
        self.assertIn("NO CRASH", result.stdout, output)
