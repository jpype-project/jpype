import jpype
from jpype import JChar, JClass, JFloat, JInt, JLong, JObject, JShort
import common


class BoxingEdgeCaseTestCase(common.JPypeTestCase):
    """Test edge cases for boxed type conversions"""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.EdgeCaseTest = JClass("jpype.boxing.EdgeCaseTest")

    def testObjectParameter(self):
        """Test that Python int can be passed to Object parameter"""
        # This should work - Python int should convert to Long which is an Object
        result = self.EdgeCaseTest.acceptObject(42)
        self.assertEqual(result, "Object:Long")

    def testMixedPrimitiveAndBoxed(self):
        """Test overload with both primitive int and boxed Integer"""
        # Python int should prefer primitive int over boxed Integer
        result = self.EdgeCaseTest.mixed(42)
        self.assertEqual(result, "int:42")

        # Explicit JInt should still work
        result = self.EdgeCaseTest.mixed(JInt(42))
        self.assertEqual(result, "int:42")

    def testObjectVsBoxed(self):
        """Test that boxed type is preferred over Object for Python int"""
        # Python int should prefer Integer over Object
        result = self.EdgeCaseTest.objectVsBoxed(42)
        self.assertEqual(result, "Integer")

    def testAmbiguousBoxedOverload(self):
        """Test that ambiguous boxed overloads still require explicit cast"""
        # This should be ambiguous and fail
        with self.assertRaises(TypeError) as context:
            self.EdgeCaseTest.ambiguous(42)
        self.assertIn("ambiguous", str(context.exception).lower())

        # But explicit casts should work
        result = self.EdgeCaseTest.ambiguous(JInt(42))
        self.assertEqual(result, "Integer:42")
        result = self.EdgeCaseTest.ambiguous(JLong(42))
        self.assertEqual(result, "Long:42")


class BoxedOverloadTestCase(common.JPypeTestCase):
    """Java calls the more general overload if it boxes to another class."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.cls = JClass("jpype.boxing.BoxedOverload")

    def call(self, value):
        return " ".join(str(f(value)) for f in (
            self.cls.LongNumber.f, self.cls.IntegerObject.f, self.cls.FloatObject.f,
            self.cls.BooleanObject.f, self.cls.CharacterObject.f, self.cls.Packed.f))

    def testInt(self):
        # Twice, as the choice for one int is not right for another.
        for _ in range(2):
            self.assertEqual(self.call(1), self.cls.javaInt())
            self.assertEqual(self.call(2**40), self.cls.javaLong())

    def testJavaValue(self):
        self.assertEqual(self.call(JInt(1)), self.cls.javaInt())
        self.assertEqual(self.call(JLong(2**40)), self.cls.javaLong())
        self.assertEqual(self.call(JShort(1)), self.cls.javaShort())

    def testOther(self):
        calls = [self.cls.LongNumber.f(1.5), self.cls.FloatObject.f(1.5), self.cls.FloatObject.f(JFloat(1.5)),
                 self.cls.IntegerObject.f(True), self.cls.BooleanObject.f(True),
                 self.cls.CharacterObject.f("a"), self.cls.CharacterObject.f(JChar("a"))]
        self.assertEqual(" ".join(str(s) for s in calls), self.cls.javaOther())

    @common.requireNumpy
    def testNumpy(self):
        import numpy as np
        self.assertEqual(self.call(np.int32(1)), self.cls.javaInt())
        self.assertEqual(self.call(np.int64(1)), self.cls.javaLong())
        self.assertEqual(self.call(np.int16(1)), self.cls.javaShort())
        self.assertEqual(self.cls.LongNumber.f(np.int8(1)), "Number")
        self.assertEqual(self.cls.FloatObject.f(np.float32(1.5)), "Float")

    def testNoBoxInJava(self):
        """Java has no type for this int, and Object would take only 64 bits."""
        self.assertEqual(self.cls.FloatObject.f(2**70), "Float")

    def testNotRounded(self):
        self.assertEqual(self.cls.Two.f(1, 2**24 + 1), "Long, int 16777217")
        for value in (2**53 + 1, 2**60 + 1, -2**53 - 1):
            try:
                self.assertEqual(self.cls.Three.f(value), "Object")
            except TypeError:
                pass

    def testNotBoolean(self):
        """An error is better than a boolean."""
        with self.assertRaises((TypeError, OverflowError)):
            self.cls.Truth().f(2**63, 2**31)

    def testNotChanged(self):
        """An overload that is left out must not let one win that changes the int."""
        for name, args, java in (("ToFloat", (2**24 + 1, 1), "Number, Object"),
                                 ("ToBoolean", (1, JClass("java.lang.Long")(1)), "Object, Long"),
                                 ("ToChar", (1, JInt(1)), "Number, Number")):
            with self.subTest(name=name):
                try:
                    self.assertEqual(getattr(self.cls, name)().f(*args), java)
                except TypeError:
                    pass

    def checkNoJavaType(self, value):
        self.assertEqual(self.cls.LongNumber.f(value), "Number")
        for cls in (self.cls.IntegerObject, self.cls.FloatObject, self.cls.BooleanObject, self.cls.CharacterObject):
            self.assertEqual(cls.f(value), "Object")

    def testIndex(self):
        """Java has no type for this, so it is not boxed to a narrower one."""
        calls = []

        class Index:
            def __index__(self):
                calls.append(self)
                return 200
        self.checkNoJavaType(Index())
        # The choice does not run the method.
        self.assertEqual(len(calls), 5)

    @common.requireNumpy
    def testNumpyNoJavaType(self):
        import numpy as np
        self.checkNoJavaType(np.uint8(200))
        self.checkNoJavaType(np.array(200))
        self.assertEqual(self.cls.BooleanObject.f(np.bool_(True)), "Boolean")
        self.assertEqual(self.cls.FloatObject.f(np.bool_(True)), "Object")
        # Object does not take these.
        for value in (np.array(1.5), np.uint64(2**63)):
            self.assertEqual(self.cls.FloatObject.f(value), "Float")

    @common.requireNumpy
    def testSecond(self):
        import numpy as np
        self.assertEqual(self.cls.Second.f(1, 1), "Long, Long")
        self.assertEqual(self.cls.Second.f(JLong(1), 1), "Long, Object")
        self.assertEqual(self.cls.Second.f(np.uint8(200), 1), "Long, Long")

    def testNoneInJava(self):
        self.assertEqual(self.cls.Neither.f(1, 1), "Long, Long")

    def testOrder(self):
        """A call does not depend on the one before it."""
        def call():
            try:
                return str(self.cls.Order.f(2**40, "a"))
            except TypeError:
                return "ambiguous"
        first = call()
        self.assertEqual(self.cls.Order.f(1, "a"), "Object, CharSequence")
        self.assertEqual(call(), first)

    def testTypeVariable(self):
        """The other method may not take the value in Java."""
        self.assertEqual(self.cls.OfString().f(1), "Long")
        self.assertEqual(JClass("java.lang.Double")(1.0).compareTo(1), 0)
