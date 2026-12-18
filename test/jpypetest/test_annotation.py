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
from jpype import JClass
import common


class AnnotationTestCase(common.JPypeTestCase):

    def testAnnotationMethodCall(self):
        """Test issue #880: Annotation methods must use virtual JNI calls"""
        # Load the annotated class
        AnnotatedClass = JClass("jpype.annotation.AnnotatedClass")

        # Get the class object
        cls = AnnotatedClass.class_

        # Get the annotation
        TestAnnotation = JClass("jpype.annotation.TestAnnotation")
        annotation = cls.getAnnotation(TestAnnotation)

        # This should not crash - issue #880 was that calling annotation methods
        # used CallNonvirtual instead of CallVirtual, causing crashes on Android
        self.assertIsNotNone(annotation)
        value = annotation.value()
        self.assertEqual(value, "test")

        count = annotation.count()
        self.assertEqual(count, 100)


class ProxyClassMethodTestCase(common.JPypeTestCase):
    """An annotation is an instance of a generated proxy class.  The methods
    of that class are called through the methods they implement (ART
    rejects JNI calls through the ids of generated proxy methods) and always
    reach the invocation handler (#1639)."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.TA = JClass("jpype.annotation.TestAnnotation")
        cls = JClass("jpype.annotation.AnnotatedClass").class_
        self.a = cls.getAnnotation(self.TA)
        self.P = type(self.a)
        self.Object = JClass("java.lang.Object")

    def testIsProxyClass(self):
        self.assertTrue(JClass("java.lang.reflect.Proxy").isProxyClass(self.P.class_))

    def testInterfaceMethod(self):
        for call in (lambda: self.a.value(),
                     lambda: self.P.value(self.a),
                     lambda: self.TA.value(self.a)):
            self.assertEqual(call(), "test")
        self.assertEqual(self.P.count(self.a), 100)

    def testObjectMethodsReachHandler(self):
        text = str(self.a.toString())
        self.assertTrue(text.startswith("@jpype.annotation.TestAnnotation("), text)
        self.assertEqual(self.P.toString(self.a), text)
        self.assertEqual(self.P.hashCode(self.a), self.a.hashCode())
        self.assertTrue(self.P.equals(self.a, self.a))
        self.assertEqual(self.P.annotationType(self.a), self.TA.class_)

    def testObjectMethodThroughObject(self):
        # Called through Object, the method is Object's own.
        text = str(self.Object.toString(self.a))
        self.assertTrue(text.startswith(str(self.P.class_.getName()) + "@"), text)

    def testReceiverType(self):
        with self.assertRaises(TypeError):
            self.P.toString("not an annotation")
        with self.assertRaises(TypeError):
            self.P.value(JClass("java.lang.Object")())

    def testNullReceiver(self):
        with self.assertRaisesRegex(ValueError, "null object"):
            self.P.value(None)
        with self.assertRaises(JClass("java.lang.NullPointerException")):
            self.P.count(None)
