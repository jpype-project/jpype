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
"""Concurrent first creation of a Java package object.

PyJPPackage_new caches every package by name and returns the cached object,
so ``JPackage(name) is JPackage(name)``.  The lookup and the insertion are two
separate dictionary operations: threads that miss the cache together each
build an object and the last insertion wins, so the callers hold different
package objects for one name (and the parent's attribute cache may keep yet
another one).
"""
import itertools
import os
import subprocess
import sys
import unittest

import _jpype
import common

_names = itertools.count()


@common.threadUnsafe  # starts its own threads
class PackageFirstUseTest(common.JPypeTestCase):

    def testConcurrentFirstCreationGivesOnePackage(self):
        failures = []
        for trial in range(300):
            # Packages are only validated on attribute access, so any fresh
            # name exercises the first-creation path.
            name = "ftpkg%d_%d" % (next(_names), trial)
            got = common.runConcurrently(lambda i: _jpype._JPackage(name),
                                         count=8)
            distinct = len({id(p) for p in got})
            if distinct != 1 or _jpype._JPackage(name) is not got[0]:
                failures.append((trial, distinct))
        self.assertEqual(failures, [],
                         "one package name gave several package objects "
                         "(trial, distinct objects)")


class PackageReinitTest(common.JPypeTestCase):

    def testLookupKeepsPackageState(self):
        # The cached package is returned by JPackage(name); the inherited
        # module.__init__ must not run on it again and reset what was set.
        name = "ftreinit%d" % next(_names)
        pkg = _jpype._JPackage(name)
        pkg.__doc__ = "kept"
        self.assertIs(_jpype._JPackage(name), pkg)
        self.assertEqual(pkg.__doc__, "kept")


_REINIT_SCRIPT = r'''
import sys, threading, time, _jpype
stop = threading.Event()

def lookup():
    while not stop.is_set():
        # A fresh str each time, so the name is not an interned constant.
        _jpype._JPackage("".join(["java.", "util"]))

threads = [threading.Thread(target=lookup) for _ in range(3)]
for t in threads:
    t.start()
time.sleep(float(sys.argv[1]))
stop.set()
for t in threads:
    t.join(30)
print("NO CRASH", flush=True)
'''


@common.requireFreeThreaded
@common.threadUnsafe  # starts its own threads
class PackageConcurrentLookupTest(unittest.TestCase):
    """Looking up one cached package from several threads.

    Runs in its own interpreter: the expected failure mode is a crash.
    """

    def testConcurrentLookupOfCachedPackage(self):
        env = dict(os.environ)
        env.pop("CLASSPATH", None)
        result = subprocess.run(
            [sys.executable, "-c", _REINIT_SCRIPT, "4"],
            capture_output=True, text=True, timeout=120, env=env)
        output = (result.stdout + result.stderr)[-3000:]
        self.assertEqual(result.returncode, 0,
                         "crashed or failed (rc=%d):\n%s" % (result.returncode, output))
        self.assertIn("NO CRASH", result.stdout, output)


_ATTR_SCRIPT = r'''
import sys, threading, time, jpype, _jpype
jpype.startJVM()
pkg = _jpype._JPackage("java.util")
stop = threading.Event()

def writer():
    while not stop.is_set():
        # A plain module attribute assignment replaces the dict entry and
        # frees the previous value.
        setattr(pkg, "ftattr", [object()])

def reader():
    while not stop.is_set():
        # PyJPPackage_getattro reads the module dict with a borrowed
        # reference (PyDict_GetItem) before incrementing it.
        value = getattr(pkg, "ftattr", None)
        assert value is None or type(value) is list, type(value)

threads = [threading.Thread(target=writer) for _ in range(2)]
threads += [threading.Thread(target=reader) for _ in range(6)]
for t in threads:
    t.start()
time.sleep(float(sys.argv[1]))
stop.set()
for t in threads:
    t.join(30)
print("NO CRASH", flush=True)
'''


@common.requireFreeThreaded
@common.threadUnsafe  # starts its own threads
class PackageAttributeReplaceTest(unittest.TestCase):
    """Reading a package attribute while another thread replaces it.

    Runs in its own interpreter: the expected failure mode is a crash.
    """

    def testGetAttributeWhileAttributeIsReplaced(self):
        env = dict(os.environ)
        env.pop("CLASSPATH", None)
        result = subprocess.run(
            [sys.executable, "-c", _ATTR_SCRIPT, "4"],
            capture_output=True, text=True, timeout=120, env=env)
        output = (result.stdout + result.stderr)[-3000:]
        self.assertEqual(result.returncode, 0,
                         "crashed or failed (rc=%d):\n%s" % (result.returncode, output))
        self.assertIn("NO CRASH", result.stdout, output)
