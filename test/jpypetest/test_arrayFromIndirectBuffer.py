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
"""
JArray.of() on an indirect buffer, one whose elements are reached through
pointers (a suboffset on an axis).  CPython's _testbuffer builds these with
ND_PIL.  Every element of such a buffer has to be located through its own
pointer; stepping by the stride from the first element reads other memory.
"""
import jpype
import common

try:
    from _testbuffer import ndarray, ND_PIL, ND_WRITABLE  # type: ignore[import-not-found]
    has_testbuffer = True
except ImportError:
    has_testbuffer = False

# (format, Java primitive, items)
CASES = [
    ('?', 'JBoolean', [True, False, True, True, False, True]),
    ('b', 'JByte', [1, 2, 3, 4, 5, 6]),
    ('h', 'JShort', [1, 2, 3, 4, 5, 6]),
    ('i', 'JInt', [1, 2, 3, 4, 5, 6]),
    ('q', 'JLong', [1, 2, 3, 4, 5, 6]),
    ('f', 'JFloat', [1.5, 2.5, 3.5, 4.5, 5.5, 6.5]),
    ('d', 'JDouble', [1.5, 2.5, 3.5, 4.5, 5.5, 6.5]),
]


class ArrayFromIndirectBufferTestCase(common.JPypeTestCase):
    def setUp(self):
        common.JPypeTestCase.setUp(self)
        if not has_testbuffer:
            self.skipTest("_testbuffer not available")

    def testOneDimensional(self):
        for fmt, name, items in CASES:
            with self.subTest(format=fmt):
                x = ndarray(items[:3], shape=[3], flags=ND_PIL | ND_WRITABLE, format=fmt)
                self.assertEqual(x.suboffsets, (0,))
                ja = jpype.JArray.of(x, getattr(jpype, name))
                self.assertEqual(list(ja), x.tolist())

    def testOneDimensionalDefaultType(self):
        x = ndarray([1, 2, 3], shape=[3], flags=ND_PIL | ND_WRITABLE, format='i')
        self.assertEqual(list(jpype.JArray.of(x)), [1, 2, 3])

    def testTwoDimensional(self):
        for fmt, name, items in CASES:
            with self.subTest(format=fmt):
                x = ndarray(items, shape=[2, 3], flags=ND_PIL | ND_WRITABLE, format=fmt)
                ja = jpype.JArray.of(x, getattr(jpype, name))
                self.assertEqual([list(r) for r in ja], x.tolist())
