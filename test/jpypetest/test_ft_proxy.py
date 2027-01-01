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
"""Concurrent first conversion of one Python proxy to Java.

A Python proxy is backed by one Java proxy instance, created lazily on the
first conversion (JPProxy::getProxy) and remembered through a weak global
reference.  Two threads converting the same proxy at the same time must get
the same Java object; otherwise identity-based Java code (IdentityHashMap,
==, synchronized, listener removal) sees two different objects.
"""
import jpype
import common


@common.threadUnsafe  # starts its own threads
class ProxyFirstConversionTest(common.JPypeTestCase):

    def testConcurrentFirstConversionGivesOneJavaObject(self):
        Collections = jpype.JClass("java.util.Collections")
        IdentityHashMap = jpype.JClass("java.util.IdentityHashMap")
        Runnable = jpype.JClass("java.lang.Runnable")
        failures = []
        for trial in range(200):
            proxy = jpype.JProxy(Runnable, dict={"run": lambda: None})
            seen = Collections.synchronizedSet(
                Collections.newSetFromMap(IdentityHashMap()))
            # Each add() converts the proxy; the set holds the Java objects
            # strongly, so the weak reference cannot legitimately expire.
            common.runConcurrently(lambda i: seen.add(proxy), count=8)
            if seen.size() != 1:
                failures.append((trial, int(seen.size())))
        self.assertEqual(failures, [],
                         "one Python proxy became several Java objects "
                         "(trial, distinct objects)")
