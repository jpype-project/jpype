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
"""Recreating the Java object of a long lived Python proxy.

A Python proxy remembers its Java instance through a JNI weak global
reference (JPProxy::getProxy).  Once Java has collected that instance the
next conversion creates a new one.  The weak global reference of the
collected instance must be deleted at that point; a cleared weak reference
still occupies a JNI handle slot until DeleteWeakGlobalRef, so a proxy that
is converted, dropped and converted again would otherwise use one more slot
per cycle for as long as the proxy lives.

The number of allocated JNI weak handles is read from HotSpot's GC phase
log ("JNI Weak ... Total"), which counts cleared slots as well as live ones.
Runs in its own interpreter so it has a JVM with that log enabled; the test
is skipped on a JVM that does not report the count.
"""
import os
import subprocess
import sys
import tempfile
import unittest

import common

_SCRIPT = r'''
import os, re, sys, time, jpype
log, cycles = sys.argv[1], int(sys.argv[2])
jpype.startJVM("-Xmx128m", "-XX:+UseG1GC",
               "-Xlog:gc+phases=debug:file=" + log,
               ignoreUnrecognized=True, convertStrings=False)
System = jpype.JClass("java.lang.System")
Runnable = jpype.JClass("java.lang.Runnable")
PATTERN = re.compile(r"JNI Weak .*\n.* Dead .*\n.* Total .*Sum: (\d+)")

def weakHandles():
    """Allocated JNI weak handles as seen by the most recent collection."""
    System.gc()
    for attempt in range(40):
        # A JVM that ignores -Xlog never creates the file.
        text = open(log).read() if os.path.exists(log) else ""
        found = PATTERN.findall(text)
        if found:
            return int(found[-1])
        time.sleep(0.05)
    return -1

proxy = jpype.JProxy(Runnable, dict={"run": lambda: None})

def cycle():
    # Convert, drop the only Java reference, and let Java collect it.
    obj = jpype.JObject(proxy, Runnable)
    ident = int(System.identityHashCode(obj))
    del obj
    System.gc()
    return ident

cycle()
before = weakHandles()
distinct = len(set(cycle() for i in range(cycles)))
after = weakHandles()
print("RESULT before=%d after=%d distinct=%d cycles=%d"
      % (before, after, distinct, cycles), flush=True)
'''

_CYCLES = 300


@common.threadUnsafe  # starts its own interpreter and JVM
class ProxyWeakReferenceTest(unittest.TestCase):

    @common.skipOnAndroid("starts its own interpreter and JVM")
    def testRecreatedJavaObjectReleasesOldWeakReference(self):
        env = dict(os.environ)
        # The child chooses its own collector and needs explicit collections.
        for name in ("CLASSPATH", "JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS"):
            env.pop(name, None)
        with tempfile.TemporaryDirectory() as tmp:
            # -Xlog separates its fields with ":", so a Windows path with a
            # drive letter is not usable; write to a relative name instead.
            result = subprocess.run(
                [sys.executable, "-c", _SCRIPT, "gc.log", str(_CYCLES)],
                capture_output=True, text=True, timeout=300, env=env,
                cwd=tmp)
        output = (result.stdout + result.stderr)[-3000:]
        self.assertEqual(result.returncode, 0, output)
        fields = dict(item.split("=") for item in
                      result.stdout.split("RESULT ")[-1].split())
        before, after = int(fields["before"]), int(fields["after"])
        distinct = int(fields["distinct"])
        if before < 0 or after < 0:
            self.skipTest("JVM does not report JNI weak handle counts")
        # The scenario is only meaningful if Java really collected the
        # instance between conversions (identity hashes may rarely collide).
        self.assertGreater(distinct, _CYCLES * 3 // 4,
                           "Java instance was not recreated: " + output)
        # One leaked handle per cycle gives a growth of _CYCLES; without the
        # leak the count does not grow at all.  The margin only allows for
        # unrelated handles the JVM itself may create meanwhile.
        self.assertLess(after - before, _CYCLES // 10,
                        "JNI weak global references leaked: " + output)


if __name__ == "__main__":
    unittest.main()
