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
import jpype
from jpype import JString, java, JArray, JClass
import sys
import time
import common


class AttributeTestCase(common.JPypeTestCase):

    # jpype.attr.ClassWithBuffer imports java.awt.image.BufferStrategy -
    # AWT isn't part of Android's platform API (see doc/android.rst), so
    # this fixture class is excluded from the Android build entirely (see
    # project/android/recipes/jpype1/__init__.py's postbuild_arch).
    @common.skipOnAndroid("java.awt.image.BufferStrategy not available on Android")
    def testWithBufferStrategy(self):
        j = JClass("jpype.attr.ClassWithBuffer")
        self.assertIsNone(j().bufferStrategy)

    def testCallOverloadedMethodWithCovariance(self):
        # This is a JDk5-specific problem.
        h = jpype.java.lang.StringBuffer()
        h.delete(0, 0)

    def testCallStaticString(self):
        h = JClass('jpype.attr.Test1')()
        v = h.testString(JString("abcd"), JString("efghi"))

        self.assertEqual(v[0], 'abcd')
        self.assertEqual(v[1], 'efghi')

    def testCallStaticUnicodeString(self):
        h = JClass('jpype.attr.Test1')()
        v = h.testString(JString(u"abcd"), JString(u"efghi"))

        self.assertEqual(v[0], 'abcd')
        self.assertEqual(v[1], 'efghi')

    def testCallString(self):
        v = JClass('jpype.attr.Test1').testStaticString("a", "b")
        self.assertEqual(v[0], 'a')
        self.assertEqual(v[1], 'b')

    def testCallUnicodeString(self):
        v = JClass('jpype.attr.Test1').testStaticString(u"a", u"b")
        self.assertEqual(v[0], 'a')
        self.assertEqual(v[1], 'b')

    def testCallStringWithNone(self):
        v = JClass('jpype.attr.Test1').testStaticString("a", None)
        self.assertEqual(v[0], 'a')
        self.assertIsNone(v[1])

    def testWithHolder(self):
        holder = JClass('jpype.attr.Holder')()
        holder.f = "ffff"
        self.assertEqual(holder.f, 'ffff')
        result = JClass('jpype.attr.Test1').testStaticHolder(holder)
        self.assertEqual(result, 'ffff')

    def testWithSubHolder(self):
        h2 = JClass('jpype.attr.SubHolder')()
        h2.f = "subholder"
        result = JClass('jpype.attr.Test1').testStaticHolder(h2)
        self.assertEqual(result, 'subholder')

    def testCallWithArray(self):
        h2 = JClass('jpype.attr.Test1')()
        StringArray = JArray(JString)
        v = StringArray(["Foo", "bar"])
        t = JClass('jpype.attr.Test1')()
        result = t.testStringArray(v)
        self.assertSequenceEqual(["Foo", "bar"], result)

    def testCallWithArrayMismatch(self):
        h2 = JClass('jpype.attr.Test1')()
        StringArray = JArray(JString)
        v = StringArray(["Foo", "bar"])
        t = JClass('jpype.attr.Test1')()
        result = t.testStringArray(v)
        self.assertFalse([1, 2] == result)
        self.assertFalse(result == [1, 2])
        self.assertTrue([1, 2] != result)
        self.assertTrue(result != [1, 2])

    def testGetStaticValue(self):
        self.assertEqual(str(JClass('jpype.attr.Test1').objectValue), "234")

    def testGetStaticByInstance(self):
        h = JClass('jpype.attr.Test1')()
        self.assertEqual(str(h.objectValue), "234")

    def testGetNonStatic(self):
        h = JClass('jpype.attr.Test1')()
        self.assertEqual(h.stringValue, "Foo")

    def testSetStaticValue(self):
        # objectValue exists once per JVM, so serialize the write/read/reset
        # across the threads running this test body.
        with common.staticFixtureLock:
            JClass('jpype.attr.Test1').objectValue = java.lang.Integer(43)
            self.assertEqual(str(JClass('jpype.attr.Test1').objectValue), "43")
            JClass('jpype.attr.Test1').reset()

    def testSetNonStaticValue(self):
        h = JClass('jpype.attr.Test1')()
        h.stringValue = "bar"
        self.assertEqual(h.stringValue, "bar")

    def testReturnSubClass(self):
        h = JClass('jpype.attr.Test1')()
        v = h.getSubClass()
        self.assertIsInstance(v, JClass('jpype.attr.SubHolder'))

    def testCallWithClass(self):
        h = JClass('jpype.attr.Test1')()
        h.callWithClass(java.lang.Comparable)

    def testCallSuperclassMethod(self):
        h = JClass('jpype.attr.Test2')()
        h.test2Method()
        h.test1Method()

    def testCallWithLong(self):
        h = JClass('jpype.attr.Test1')()
        if sys.version > '3':
            l = int(123)
        else:
            l = long(123)

        h.setByte(l)
        self.assertEqual(l, h.mByteValue)
        h.setShort(l)
        self.assertEqual(l, h.mShortValue)
        h.setInt(l)
        self.assertEqual(l, h.mIntValue)
        h.setLong(l)
        self.assertEqual(l, h.mLongValue)

    def testCallWithBigLong(self):
        h = JClass('jpype.attr.Test1')()
        if sys.version > '3':
            l = int(4398046511103)
        else:
            l = long(4398046511103)

        self.assertRaises(OverflowError, h.setByte, l)
        self.assertRaises(OverflowError, h.setShort, l)
        self.assertRaises(OverflowError, h.setInt, l)
        h.setLong(l)
        self.assertEqual(l, h.mLongValue)

    def testCallWithBigInt(self):
        h = JClass('jpype.attr.Test1')()
        if sys.version > '3' or sys.maxint > 2**31:
            l = int(4398046511103)
        else:
            l = long(4398046511103)

        self.assertRaises(OverflowError, h.setByte, l)
        self.assertRaises(OverflowError, h.setShort, l)
        self.assertRaises(OverflowError, h.setInt, l)
        h.setLong(l)
        self.assertEqual(l, h.mLongValue)

    def testSetBoolean(self):
        h = JClass('jpype.attr.Test1')()
        self.assertEqual(False, h.mBooleanValue)
        h.setBoolean(True)
        self.assertEqual(True, h.mBooleanValue)
        h.setBoolean(False)
        self.assertEqual(False, h.mBooleanValue)
        # just testing the status quo, not sure about if this is nice
        h.setBoolean(42)
        self.assertEqual(True, h.mBooleanValue)
        h.setBoolean(0)
        self.assertEqual(False, h.mBooleanValue)
        if sys.version > '3':
            l = int(4398046511103)
        else:
            l = long(4398046511103)
        h.setBoolean(l)
        self.assertEqual(True, h.mBooleanValue)
        if sys.version > '3':
            l = int(0)
        else:
            l = long(0)
        h.setBoolean(l)
        self.assertEqual(False, h.mBooleanValue)

    def testCreateDate(self):
        d = jpype.java.util.Date(1448799485000)
        self.assertEqual(1448799485000, d.getTime())

    def testCharAttribute(self):
        h = JClass('jpype.attr.Test1')()
        h.charValue = u'b'

        self.assertEqual(h.charValue, 'b')
        if sys.version < '3':
            exp_repr = "u'b'"
        else:
            exp_repr = "'b'"
        self.assertEqual(repr(h.charValue), exp_repr)

    def testGetPrimitiveType(self):
        Integer = jpype.JClass("java.lang.Integer")
        intType = Integer.TYPE

    def testDifferentiateClassAndObject(self):
        h = JClass('jpype.attr.Test1')()

        self.assertEqual(h.callWithSomething(
            JClass('jpype.attr.Test1')), u"Class")
        result = h.callWithSomething(jpype.JObject(JClass('jpype.attr.Test1'),
                                                   jpype.java.lang.Object))
        self.assertEqual(result, u"Object")

    def testToString(self):
        h = JClass('jpype.attr.Test1')()
        self.assertEqual(str(h), 'aaa')

    def testSuperToString(self):
        h = JClass('jpype.attr.Test2')()
        self.assertEqual(str(h), 'aaa')

#       def testStringToConversion(self):
#               try:
#                       jpype.ConversionConfig.string = False
#                       for i in range(1):
#                               h = JClass('jpype.attr.Test1')()
#
#                               start = time.time();
#                               for j in range(10):
#                                       ts = h.getBigString()
#                               stop = time.time()
#                               print ts.__class__, (stop-start), 'ms'
#
#                               # for comparison ... convert a string to JStrng and back
#                               s = "".join([" "]*1024*1024*5)
#                               start = time.time()
#                               js = JString(s)
#                               stop = time.time()
#                               print "converted to JString in", (stop-start), 'ms', len(s)
#
#                               start = time.time()
#                               cs = str(JString(s))
#                               print cs
#                               print "converted to String in", (stop-start), 'ms', len(cs), cs
#               finally:
#                       jpype.ConversionConfig.string = True

    def testComplexMethodOvlerloading(self):
        c = JClass('jpype.attr.TestOverloadC')()
        self.assertEqual(c.foo(1), "foo(int) in C: 1")
        self.assertEqual(c.foo(), "foo() in A")

    # Loop count below scales with Runtime.freeMemory(), tuned for a
    # desktop JVM's heap - ART reports a much larger figure for the same
    # physical device (its heap-growth model differs fundamentally from a
    # fixed-heap desktop JVM), blowing the iteration count up to where a
    # single on-device run measured well past two minutes without
    # finishing even one full pass. Not a JPype bug: the thing under test
    # (a passed-in object isn't kept alive past the call) isn't in
    # question, this is purely the stress loop's sizing assumption not
    # transferring to ART's memory model.
    @common.threadUnsafe
    @common.skipOnAndroid("loop count scales with Runtime.freeMemory(), impractically large under ART's heap model")
    def testPassedObjectGetsCleanedUp(self):
        import platform
        if platform.python_implementation() == 'PyPy':
            raise common.unittest.SkipTest(
                'PyPy memory model does not pass test')

        h = JClass('jpype.attr.Test1')()
        # Allocate more than twice the largest heap the JVM can grow to,
        # so it runs out of memory if an object passed to Java is kept
        # alive.  Sizing by maxMemory() bounds the loop on every runtime,
        # including ART, whose freeMemory() is not a fixed heap's.
        rt = jpype.java.lang.Runtime.getRuntime()
        heap = rt.maxMemory()
        if heap == jpype.java.lang.Long.MAX_VALUE:
            raise common.unittest.SkipTest("the JVM reports no heap limit")
        chunk = max(1024 * 1024, min(100 * 1024 * 1024, heap // 8))
        byte_buffer = jpype.JClass('java.nio.ByteBuffer')

        def allocate_then_free():
            inst = byte_buffer.allocate(chunk)
            h.callWithSomething(inst)
        for x in range(2 * heap // chunk + 1):
            allocate_then_free()

    def testSyntheticMethod(self):
        h = jpype.JClass('jpype.attr.SyntheticMethods$GenericImpl')()
        h.foo(jpype.java.util.ArrayList())
