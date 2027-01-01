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
import subprocess
import sys
import jpype
import _jpype
from jpype.types import *
from jpype import JPackage, java
import common

class FieldsTestCase(common.JPypeTestCase):
    # Static fields exist once per JVM, so they cannot be made per-thread.
    # The fixture itself can, which keeps the instance-field checks concurrent;
    # the static-field sections below are serialized instead.
    obj = common.perThread(lambda: JClass("jpype.common.Fixture")())

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.cls = JClass("jpype.common.Fixture")

    def testBoolean(self):
        self.obj.bool_field = True
        self.assertTrue(self.obj.bool_field)
        self.assertTrue(self.obj.getBool())
        self.obj.bool_field = False
        self.assertFalse(self.obj.bool_field)
        self.assertFalse(self.obj.getBool())

        with common.staticFixtureLock:
            self.obj.static_bool_field = True
            self.assertTrue(self.obj.static_bool_field)
            self.assertTrue(self.cls.static_bool_field)
            self.obj.static_bool_field = False
            self.assertFalse(self.obj.static_bool_field)
            self.assertFalse(self.cls.static_bool_field)

            with self.assertRaises(AttributeError):
                self.cls.bool_field = True
            with self.assertRaises(AttributeError):
                self.cls.bool_field = False

            self.cls.static_bool_field = True
            self.assertTrue(self.cls.static_bool_field)
            self.assertTrue(self.cls.getStaticBool())
            self.cls.static_bool_field = False
            self.assertFalse(self.cls.static_bool_field)
            self.assertFalse(self.cls.getStaticBool())

    def testChar(self):
        self.obj.char_field = 'Q'
        self.assertEqual(self.obj.char_field, 'Q')
        self.assertEqual(self.obj.getChar(), 'Q')

        with common.staticFixtureLock:
            self.obj.static_char_field = 'S'
            self.assertEqual(self.obj.static_char_field, 'S')
            self.assertEqual(self.cls.static_char_field, 'S')
            self.assertEqual(self.obj.getStaticChar(), 'S')
            self.assertEqual(self.cls.getStaticChar(), 'S')

            with self.assertRaises(AttributeError):
                self.cls.char_field = 'U'
            with self.assertRaises(AttributeError):
                self.cls.char_field = 'V'

            self.cls.static_char_field = 'W'
            self.assertEqual(self.cls.static_char_field, 'W')
            self.assertEqual(self.obj.getStaticChar(), 'W')
            self.assertEqual(self.cls.getStaticChar(), 'W')

    def testByte(self):
        self.obj.byte_field = 34
        self.assertEqual(self.obj.byte_field, 34)
        self.assertEqual(self.obj.getByte(), 34)

        with common.staticFixtureLock:
            self.obj.static_byte_field = 36
            self.assertEqual(self.obj.static_byte_field, 36)
            self.assertEqual(self.cls.static_byte_field, 36)
            self.assertEqual(self.obj.getStaticByte(), 36)
            self.assertEqual(self.cls.getStaticByte(), 36)

            with self.assertRaises(AttributeError):
                self.cls.byte_field = 38
            with self.assertRaises(AttributeError):
                self.cls.byte_field = 39

            self.cls.static_byte_field = 40
            self.assertEqual(self.cls.static_byte_field, 40)
            self.assertEqual(self.obj.getStaticByte(), 40)
            self.assertEqual(self.cls.getStaticByte(), 40)

    def testShort(self):
        self.obj.short_field = 34
        self.assertEqual(self.obj.short_field, 34)
        self.assertEqual(self.obj.getShort(), 34)

        with common.staticFixtureLock:
            self.obj.static_short_field = 36
            self.assertEqual(self.obj.static_short_field, 36)
            self.assertEqual(self.cls.static_short_field, 36)
            self.assertEqual(self.obj.getStaticShort(), 36)
            self.assertEqual(self.cls.getStaticShort(), 36)

            with self.assertRaises(AttributeError):
                self.cls.short_field = 38
            with self.assertRaises(AttributeError):
                self.cls.short_field = 39

            self.cls.static_short_field = 40
            self.assertEqual(self.cls.static_short_field, 40)
            self.assertEqual(self.obj.getStaticShort(), 40)
            self.assertEqual(self.cls.getStaticShort(), 40)

    def testInt(self):
        self.obj.int_field = 34
        self.assertEqual(self.obj.int_field, 34)
        self.assertEqual(self.obj.getInt(), 34)

        with common.staticFixtureLock:
            self.obj.static_int_field = 36
            self.assertEqual(self.obj.static_int_field, 36)
            self.assertEqual(self.cls.static_int_field, 36)
            self.assertEqual(self.obj.getStaticInt(), 36)
            self.assertEqual(self.cls.getStaticInt(), 36)

            with self.assertRaises(AttributeError):
                self.cls.int_field = 38
            with self.assertRaises(AttributeError):
                self.cls.int_field = 39

            self.cls.static_int_field = 40
            self.assertEqual(self.cls.static_int_field, 40)
            self.assertEqual(self.obj.getStaticInt(), 40)
            self.assertEqual(self.cls.getStaticInt(), 40)

    def testLong(self):
        self.obj.long_field = 34
        self.assertEqual(self.obj.long_field, 34)
        self.assertEqual(self.obj.getLong(), 34)

        with common.staticFixtureLock:
            self.obj.static_long_field = 36
            self.assertEqual(self.obj.static_long_field, 36)
            self.assertEqual(self.cls.static_long_field, 36)
            self.assertEqual(self.obj.getStaticLong(), 36)
            self.assertEqual(self.cls.getStaticLong(), 36)

            with self.assertRaises(AttributeError):
                self.cls.long_field = 38
            with self.assertRaises(AttributeError):
                self.cls.long_field = 39

            self.cls.static_long_field = 40
            self.assertEqual(self.cls.static_long_field, 40)
            self.assertEqual(self.obj.getStaticLong(), 40)
            self.assertEqual(self.cls.getStaticLong(), 40)

    def testFloat(self):
        self.obj.float_field = 34
        self.assertEqual(self.obj.float_field, 34)
        self.assertEqual(self.obj.getFloat(), 34)

        with common.staticFixtureLock:
            self.obj.static_float_field = 36
            self.assertEqual(self.obj.static_float_field, 36)
            self.assertEqual(self.cls.static_float_field, 36)
            self.assertEqual(self.obj.getStaticFloat(), 36)
            self.assertEqual(self.cls.getStaticFloat(), 36)

            with self.assertRaises(AttributeError):
                self.cls.float_field = 38
            with self.assertRaises(AttributeError):
                self.cls.float_field = 39

            self.cls.static_float_field = 40
            self.assertEqual(self.cls.static_float_field, 40)
            self.assertEqual(self.obj.getStaticFloat(), 40)
            self.assertEqual(self.cls.getStaticFloat(), 40)

    def testDouble(self):
        self.obj.double_field = 34
        self.assertEqual(self.obj.double_field, 34)
        self.assertEqual(self.obj.getDouble(), 34)

        with common.staticFixtureLock:
            self.obj.static_double_field = 36
            self.assertEqual(self.obj.static_double_field, 36)
            self.assertEqual(self.cls.static_double_field, 36)
            self.assertEqual(self.obj.getStaticDouble(), 36)
            self.assertEqual(self.cls.getStaticDouble(), 36)

            with self.assertRaises(AttributeError):
                self.cls.double_field = 38
            with self.assertRaises(AttributeError):
                self.cls.double_field = 39

            self.cls.static_double_field = 40
            self.assertEqual(self.cls.static_double_field, 40)
            self.assertEqual(self.obj.getStaticDouble(), 40)
            self.assertEqual(self.cls.getStaticDouble(), 40)

    def testObject(self):
        self.obj.object_field = "Alice"
        self.assertEqual(self.obj.object_field, "Alice")
        self.assertEqual(self.obj.getObject(), "Alice")

        with common.staticFixtureLock:
            self.obj.static_object_field = "Bob"
            self.assertEqual(self.obj.static_object_field, "Bob")
            self.assertEqual(self.cls.static_object_field, "Bob")
            self.assertEqual(self.obj.getStaticObject(), "Bob")
            self.assertEqual(self.cls.getStaticObject(), "Bob")

            with self.assertRaises(AttributeError):
                self.cls.object_field = "Xena"
            with self.assertRaises(AttributeError):
                self.cls.object_field = "Gabrielle"

            self.cls.static_object_field = "Charlie"
            self.assertEqual(self.cls.static_object_field, "Charlie")
            self.assertEqual(self.obj.getStaticObject(), "Charlie")
            self.assertEqual(self.cls.getStaticObject(), "Charlie")

    def testDeleteStaticField(self):
        # Deleting a Java field used to crash the process.
        with common.staticFixtureLock:
            self.cls.static_int_field = 21
            with self.assertRaisesRegex(AttributeError, "can't be deleted"):
                del self.cls.static_int_field
            self.assertEqual(self.cls.static_int_field, 21)
            self.cls.static_object_field = "kept"
            with self.assertRaisesRegex(AttributeError, "can't be deleted"):
                delattr(self.cls, "static_object_field")
            self.assertEqual(self.cls.static_object_field, "kept")

    def testDeleteStaticFieldThroughInstance(self):
        with common.staticFixtureLock:
            self.cls.static_int_field = 22
            with self.assertRaisesRegex(AttributeError, "can't be deleted"):
                del self.obj.static_int_field
            self.assertEqual(self.cls.static_int_field, 22)

    def testDeleteInstanceField(self):
        self.obj.int_field = 23
        with self.assertRaisesRegex(AttributeError, "can't be deleted"):
            del self.obj.int_field
        self.assertEqual(self.obj.int_field, 23)

    def testDeleteFinalField(self):
        with self.assertRaisesRegex(AttributeError, "can't be deleted"):
            del self.cls.final_static_int_field
        with self.assertRaisesRegex(AttributeError, "can't be deleted"):
            del self.obj.final_int_field
        self.assertEqual(self.cls.final_static_int_field, 12345)
        self.assertEqual(self.obj.final_int_field, 67890)

    def testDeleteThroughDescriptor(self):
        field = type(self.obj).__dict__["int_field"]
        with self.assertRaisesRegex(AttributeError, "can't be deleted"):
            field.__delete__(self.obj)

    def testDeleteInheritedField(self):
        Integer = JClass("java.lang.Integer")
        with self.assertRaisesRegex(AttributeError, "can't be deleted"):
            del Integer.MAX_VALUE
        self.assertEqual(Integer.MAX_VALUE, 2147483647)

    def testDeleteClassAttribute(self):
        # class_ is set up by JPype, and deleting it also crashed.
        for cls in (self.cls, JClass("java.lang.Object"), JArray(JInt)):
            name = cls.class_.getName()
            with self.assertRaisesRegex(AttributeError, "can't be deleted"):
                del cls.class_
            self.assertEqual(cls.class_.getName(), name)

    @common.threadUnsafe
    def testUnderscoreStaticField(self):
        # A Java field whose name starts with "_" is still the Java field.
        old = self.cls._underscore_static_field
        try:
            self.cls._underscore_static_field = 9
            self.assertEqual(self.cls.getUnderscoreStatic(), 9)
            self.assertEqual(self.cls._underscore_static_field, 9)
            self.assertIsInstance(self.cls.__dict__["_underscore_static_field"],
                                  _jpype._JField)
        finally:
            self.cls._underscore_static_field = old

    def testUnderscoreInstanceFieldOnClass(self):
        with self.assertRaisesRegex(AttributeError, "not static"):
            self.cls._underscore_int_field = 1
        self.assertIsInstance(self.cls.__dict__["_underscore_int_field"],
                              _jpype._JField)

    def testUnderscoreMetaclassAttribute(self):
        # A Java field named like a JPype class attribute (_hints) must not
        # stop the class from loading.
        cls = JClass("jpype.common.HintsField")
        self.assertIsNotNone(cls._hints)
        self.assertEqual(cls.getValue(), "java")

    def testUnderscoreFieldDelete(self):
        with self.assertRaisesRegex(AttributeError, "can't be deleted"):
            del self.cls._underscore_static_field
        self.assertIsInstance(self.cls.__dict__["_underscore_static_field"],
                              _jpype._JField)

    def testUnderscoreFinalField(self):
        with self.assertRaisesRegex(AttributeError, "final"):
            self.cls._underscore_final_field = 1
        self.assertEqual(self.cls._underscore_final_field, 7)

    def testUnderscoreInstanceField(self):
        # A control: instances already set the Java field before classes did,
        # so this passes without the change.  An assignment through an
        # instance sets the Java field.
        self.obj._underscore_int_field = 11
        self.assertEqual(self.obj.getUnderscoreInt(), 11)

    @common.threadUnsafe
    def testUnderscorePythonAttribute(self):
        # Other "_" names are ordinary Python attributes of the class.
        try:
            self.cls._underscore_test = 1
            self.cls._underscore_test = 2
            self.assertEqual(self.cls._underscore_test, 2)
        finally:
            del self.cls._underscore_test
        self.assertFalse(hasattr(self.cls, "_underscore_test"))

    @common.threadUnsafe
    def testHotpatchDelete(self):
        field = getattr(self.cls, ".static_int_field")
        try:
            delattr(self.cls, ".static_int_field")
            self.assertNotIn("static_int_field", self.cls.__dict__)
        finally:
            setattr(self.cls, ".static_int_field", field)
        self.cls.static_int_field = 6
        self.assertEqual(self.cls.getStaticInt(), 6)

    @common.threadUnsafe
    def testHotpatchReadsStoredValue(self):
        field = getattr(self.cls, ".static_int_field")
        self.assertIsInstance(field, _jpype._JField)
        method = getattr(self.cls, ".getStaticObject")
        self.assertIsInstance(method, _jpype._JMethod)
        # Names stored on a base class are found too.
        Object = JClass("java.lang.Object")
        probe = object()
        try:
            setattr(Object, "._hotpatch_probe", probe)
            self.assertNotIn("_hotpatch_probe", self.cls.__dict__)
            self.assertIs(getattr(self.cls, "._hotpatch_probe"), probe)
        finally:
            delattr(Object, "._hotpatch_probe")

    @common.threadUnsafe
    def testHotpatchAlias(self):
        old = self.cls.static_long_field
        try:
            setattr(self.cls, ".alias", getattr(self.cls, ".static_long_field"))
            self.cls.alias = 17
            self.assertEqual(self.cls.static_long_field, 17)
            self.assertEqual(self.cls.alias, 17)
        finally:
            delattr(self.cls, ".alias")
            self.cls.static_long_field = old
        self.assertFalse(hasattr(self.cls, "alias"))

    @common.threadUnsafe
    def testHotpatchReplacesField(self):
        # A "." name stores the value itself, even over a Java field.
        field = getattr(self.cls, ".static_int_field")
        try:
            setattr(self.cls, ".static_int_field", "patched")
            self.assertEqual(self.cls.static_int_field, "patched")
        finally:
            setattr(self.cls, ".static_int_field", field)
        self.cls.static_int_field = 4
        self.assertEqual(self.cls.getStaticInt(), 4)

    @common.threadUnsafe
    def testHotpatchReplacesMethod(self):
        method = getattr(self.cls, ".getStaticObject")
        try:
            setattr(self.cls, ".getStaticObject", staticmethod(lambda: "python"))
            self.assertEqual(self.cls.getStaticObject(), "python")
        finally:
            setattr(self.cls, ".getStaticObject", method)
        self.cls.static_object_field = "java"
        self.assertEqual(self.cls.getStaticObject(), "java")

    def testHotpatchBadNames(self):
        with self.assertRaises(AttributeError):
            getattr(self.cls, ".")
        with self.assertRaises(AttributeError):
            setattr(self.cls, ".", 1)
        with self.assertRaises(AttributeError):
            getattr(self.cls, ".not_a_member")
        with self.assertRaisesRegex(AttributeError, "not_a_member"):
            delattr(self.cls, ".not_a_member")

    @common.threadUnsafe
    def testHotpatchTypeOfObject(self):
        # type(obj) is the class every object of that Java type shares, so a
        # patch made through it is seen by all of them.  For a lambda this is
        # the interface itself.
        Function = JClass("java.util.function.Function")
        first = Function.identity()
        second = Function.identity()
        self.assertIs(type(first), Function)
        self.assertIs(type(second), Function)
        try:
            setattr(type(first), "._hotpatch_shared", 5)
            self.assertEqual(getattr(type(second), "._hotpatch_shared"), 5)
            self.assertEqual(getattr(Function, "._hotpatch_shared"), 5)
        finally:
            delattr(type(first), "._hotpatch_shared")
        self.assertFalse(hasattr(Function, "._hotpatch_shared"))

    @common.threadUnsafe
    def testHotpatchOddNames(self):
        # Python attribute names may be any string, so only the first "." is
        # taken off and the rest is the name.
        probe = object()
        for name, stored in (("..x", ".x"), (".x.y", "x.y"), (". ", " ")):
            with self.subTest(name=name):
                try:
                    setattr(self.cls, name, probe)
                    self.assertIs(self.cls.__dict__[stored], probe)
                    self.assertIs(getattr(self.cls, name), probe)
                finally:
                    delattr(self.cls, name)
                self.assertNotIn(stored, self.cls.__dict__)

    @common.threadUnsafe
    def testUnderscoreInheritedField(self):
        # A "_" field declared in a base class is set on the base class, as a
        # field with any other name is.
        base = JClass("jpype.common.UnderscoreBase")
        sub = JClass("jpype.common.UnderscoreSub")
        old = base._inherited_field
        try:
            sub._inherited_field = 9
            self.assertEqual(base.getInherited(), 9)
            self.assertEqual(base._inherited_field, 9)
            self.assertEqual(sub._inherited_field, 9)
            self.assertNotIn("_inherited_field", sub.__dict__)
            with self.assertRaisesRegex(AttributeError, "can't be deleted"):
                del sub._inherited_field
        finally:
            base._inherited_field = old
        self.assertEqual(base.getInherited(), old)

    def testFieldNotFoundMessage(self):
        with self.assertRaisesRegex(AttributeError,
                                    "^Field 'no_such_field' is not found$"):
            self.cls.no_such_field = 1
        # The name is formatted as text, not as UTF-8 bytes.
        with self.assertRaisesRegex(AttributeError, "^Field 'caf\u00e9' is not found$"):
            setattr(self.cls, "caf\u00e9", 1)

    @common.threadUnsafe
    def testFieldNotFoundLoneSurrogate(self):
        # A name that cannot be encoded as UTF-8 is an AttributeError, not a
        # crash of the interpreter.
        code = ("import jpype\n"
                "jpype.startJVM()\n"
                "C = jpype.JClass('java.lang.Object')\n"
                "try:\n"
                "    setattr(C, chr(0xd800) + 'x', 1)\n"
                "except AttributeError as ex:\n"
                "    print('AttributeError', len(str(ex)))\n")
        p = subprocess.run([sys.executable, "-c", code],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("AttributeError", p.stdout)

    @common.threadUnsafe
    def testUnderscoreMetaclassDescriptorNames(self):
        # Java fields named like the data descriptors of every Python type
        # do not replace them: the type attribute is the one assigned.
        cls = JClass("jpype.common.DunderFields")
        old_name, old_doc = cls.__name__, cls.__doc__
        try:
            cls.__name__ = "renamed"
            cls.__doc__ = "redocumented"
            self.assertEqual(cls.__name__, "renamed")
            self.assertEqual(cls.__doc__, "redocumented")
            self.assertEqual(cls.class_.getField("__name__").get(None), "java name")
            self.assertEqual(cls.class_.getField("__doc__").get(None), "java doc")
        finally:
            cls.__name__ = old_name
            cls.__doc__ = old_doc


class FieldInstanceTestCase(common.JPypeTestCase):
    # A field descriptor used directly is given any object; JNI would read
    # or write through whatever it is given.

    def testGetPrimitive(self):
        fx = JClass('java.awt.Point').__dict__['x']
        with self.assertRaises(TypeError):
            fx.__get__(JInt(5))

    def testGetOtherClass(self):
        fx = JClass('java.awt.Point').__dict__['x']
        with self.assertRaises(TypeError):
            fx.__get__(JString("hello"))

    def testSetOtherClass(self):
        fx = JClass('java.awt.Point').__dict__['x']
        s = JString("hello")
        with self.assertRaises(TypeError):
            fx.__set__(s, 5)
        self.assertEqual(s, "hello")

    def testSubclassInstance(self):
        # An instance of a subclass holds the field.
        fx = JClass('java.awt.Rectangle').__dict__['x']
        caret = JClass('javax.swing.text.DefaultCaret')()
        fx.__set__(caret, 7)
        self.assertEqual(fx.__get__(caret), 7)

    def testUpcastInstance(self):
        # Checked against the object, not the type it is viewed as.
        Point = JClass('java.awt.Point')
        fx = Point.__dict__['x']
        p = JObject(Point(3, 4), JObject)
        self.assertEqual(fx.__get__(p), 3)
