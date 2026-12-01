# *****************************************************************************
#
#   Licensed under the Apache License, Version 2.0 (the "License");
#   you may not use this file except in compliance with the License.
#   You may obtain a copy of the License at
#
#          http://www.apache.org/licenses/LICENSE-2.0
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
"""Error-path and reference-ownership checks for the C extension."""
import sys

import _jpype
import jpype
from jpype.types import JArray, JBoolean
import common


class _ProbeMe:
    def __len__(self):
        return 0

    def __getitem__(self, i):
        raise IndexError(i)


class _BadBool:
    def __bool__(self):
        raise ValueError("no truth value")


class PyJPRefsTestCase(common.JPypeTestCase):

    def testProbeCacheHitDoesNotLeak(self):
        obj = _ProbeMe()
        first = _jpype.probe(obj)
        cached = _jpype._cache[_ProbeMe]
        del first
        before = sys.getrefcount(cached)
        for _ in range(100):
            _jpype.probe(obj)
        self.assertEqual(sys.getrefcount(cached), before)

    def testJBooleanBoolRaises(self):
        with self.assertRaisesRegex(ValueError, "no truth value"):
            JBoolean(_BadBool())

    def testArrayOfShapelessBufferObjectDtype(self):
        Integer = jpype.JClass("java.lang.Integer")
        arr = JArray.of(bytearray(b"\x01\x02\x03"), Integer)
        self.assertIsInstance(arr, JArray(Integer))
        self.assertEqual(list(arr), [1, 2, 3])
