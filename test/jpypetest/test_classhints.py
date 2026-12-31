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
import common
import sys


class MyImpl(object):
    def blah(self):
        pass


class ClassProxy:
    def __init__(self, proxy):
        self.proxy = proxy


class ArrayProxy:
    def __init__(self, proxy):
        self.proxy = proxy


class StringProxy:
    def __init__(self, proxy):
        self.proxy = proxy


class ClassHintsTestCase(common.JPypeTestCase):

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.Custom = jpype.JClass("jpype.classhints.Custom")
        self.ClassHintsTest = jpype.JClass("jpype.classhints.ClassHintsTest")

        @jpype.JImplements("jpype.classhints.Custom")
        class MyCustom(object):
            def __init__(self, arg):
                self.arg = arg
        self.MyCustom = MyCustom

    def testCharSequence(self):
        Instant = jpype.JClass("java.time.Instant")
        s = "2019-12-21T05:26:13.223189Z"
        self.assertTrue(str(Instant.parse(s)), s)

    def testInstant(self):
        import datetime
        if sys.version_info.major == 3 and sys.version_info.minor < 12:
            now = datetime.datetime.utcnow()
        else:
            now = datetime.datetime.now(datetime.UTC)
        Instant = jpype.JClass("java.time.Instant")
        self.assertIsInstance(jpype.JObject(now, Instant), Instant)

    def testInstantAwareDatetime(self):
        import datetime
        Instant = jpype.JClass("java.time.Instant")
        tz = datetime.timezone(datetime.timedelta(hours=5))
        dt = datetime.datetime(2024, 1, 1, 12, tzinfo=tz)
        self.assertEqual(str(jpype.JObject(dt, Instant)), "2024-01-01T07:00:00Z")

    def testInstantNaiveIsUtc(self):
        import datetime
        Instant = jpype.JClass("java.time.Instant")
        dt = datetime.datetime(2024, 1, 1, 12)
        self.assertEqual(str(jpype.JObject(dt, Instant)), "2024-01-01T12:00:00Z")

    def testInstantMicrosecondsExact(self):
        import datetime
        Instant = jpype.JClass("java.time.Instant")
        for us, expected in [(1, "2024-01-01T00:00:00.000001Z"),
                             (123457, "2024-01-01T00:00:00.123457Z"),
                             (999999, "2024-01-01T00:00:00.999999Z")]:
            dt = datetime.datetime(2024, 1, 1, 0, 0, 0, us)
            self.assertEqual(str(jpype.JObject(dt, Instant)), expected)

    def testInstantBeforeEpoch(self):
        import datetime
        Instant = jpype.JClass("java.time.Instant")
        dt = datetime.datetime(1969, 12, 31, 23, 59, 59, 500000)
        self.assertEqual(str(jpype.JObject(dt, Instant)), "1969-12-31T23:59:59.500Z")

    def testInstantDatetimeSubclass(self):
        # Subclasses of datetime, such as pandas.Timestamp, convert too.
        import datetime

        class MyDatetime(datetime.datetime):
            pass
        Instant = jpype.JClass("java.time.Instant")
        dt = MyDatetime(2024, 1, 1, 12)
        self.assertEqual(str(jpype.JObject(dt, Instant)), "2024-01-01T12:00:00Z")

    def testConvertExactRejectsSubclass(self):
        # exact= accepts only the type itself (#1654).
        class Base:
            pass

        class Derived(Base):
            pass
        cht = self.ClassHintsTest

        @jpype.JConversion(self.Custom, exact=Base)
        def BaseToCustom(jcls, obj):
            return self.MyCustom(obj)
        base = Base()
        cht.call(base)
        self.assertIs(cht.input.arg, base)
        with self.assertRaises(TypeError):
            cht.call(Derived())

    def testConvertExactRejectsProtocol(self):
        # exact= with a runtime checkable Protocol does not accept objects
        # that merely have its attributes (#1654).
        from typing import Protocol, runtime_checkable

        @runtime_checkable
        class Shaped(Protocol):
            def shape_1654(self):
                ...

        class HasShape:
            def shape_1654(self):
                pass
        self.assertIsInstance(HasShape(), Shaped)

        @jpype.JConversion(self.Custom, exact=Shaped)
        def ShapedToCustom(jcls, obj):
            return self.MyCustom(obj)
        with self.assertRaises(TypeError):
            self.ClassHintsTest.call(HasShape())

    def testConvertInstanceofErrorRaises(self):
        # An error from isinstance() is raised, not taken as a match.
        # Conversions are global, so it only fails during this test.
        failing = [True]

        class Failing(type):
            def __instancecheck__(cls, obj):
                if failing[0]:
                    raise LookupError("isinstance failed")
                return False

        class Marker(metaclass=Failing):
            pass
        called = []

        @jpype.JConversion(self.Custom, instanceof=Marker)
        def MarkerToCustom(jcls, obj):
            called.append(obj)
            return self.MyCustom(obj)
        try:
            with self.assertRaisesRegex(LookupError, "isinstance failed"):
                self.ClassHintsTest.call(object())
            with self.assertRaisesRegex(LookupError, "isinstance failed"):
                self.Custom._canConvertToJava(object())
        finally:
            failing[0] = False
        self.assertEqual(called, [])

    def testConvertExcludesErrorRaises(self):
        # An error from isinstance() in excludes= is raised, not taken as
        # a match.  Conversions are global, so it only fails during this
        # test; the excludes= stays registered on Custom afterwards, where
        # its __instancecheck__ returns False.
        failing = [True]

        class Failing(type):
            def __instancecheck__(cls, obj):
                if failing[0]:
                    raise LookupError("isinstance failed")
                return False

        class Marker(metaclass=Failing):
            pass
        jpype.JConversion(self.Custom, excludes=Marker)
        try:
            with self.assertRaisesRegex(LookupError, "isinstance failed"):
                self.ClassHintsTest.call(object())
            with self.assertRaisesRegex(LookupError, "isinstance failed"):
                self.Custom._canConvertToJava(object())
        finally:
            failing[0] = False

    def testConvertExcludesErrorBeatsOtherOverload(self):
        # e(Number) accepts an object with __index__, so the call could
        # succeed without e(Excluded).  The error from isinstance() in
        # excludes= must still be raised, not left pending behind a
        # result, which Python reports as a SystemError.  Conversions are
        # global, so it only fails during this test; the excludes= stays
        # registered on Excluded afterwards, where its __instancecheck__
        # returns False.
        Excluded = jpype.JClass("jpype.overloads.DispatchCache$Excluded")
        Contents = jpype.JClass("jpype.overloads.DispatchCache$Contents")
        failing = [True]

        class Failing(type):
            def __instancecheck__(cls, obj):
                if failing[0]:
                    raise LookupError("isinstance failed")
                return False

        class Marker(metaclass=Failing):
            pass

        class Indexed:
            def __index__(self):
                return 1
        jpype.JConversion(Excluded, excludes=Marker)
        try:
            with self.assertRaisesRegex(LookupError, "isinstance failed"):
                Contents.e(Indexed())
        finally:
            failing[0] = False
        self.assertEqual(Contents.e(Indexed()), "e(Number)")

    def testPath(self):
        import pathlib
        JPath = jpype.JClass("java.nio.file.Path")
        self.assertIsInstance(jpype.JObject(
            pathlib.Path(__file__).absolute(), JPath), JPath)

    def testFile(self):
        import pathlib
        JFile = jpype.JClass("java.io.File")
        self.assertIsInstance(jpype.JObject(
            pathlib.Path(__file__).absolute(), JFile), JFile)

    @common.threadUnsafe
    def testConvertExact(self):
        cht = self.ClassHintsTest
        with self.assertRaises(TypeError):
            cht.call("hello")

        @jpype.JConversion(self.Custom, exact=str)
        def StrToCustom(jcls, args):
            return self.MyCustom(args)

        cht.call("hello")
        self.assertIsInstance(cht.input, self.MyCustom)
        self.assertEqual(cht.input.arg, "hello")

    @common.threadUnsafe
    def testConvertAttribute(self):
        cht = self.ClassHintsTest
        with self.assertRaises(TypeError):
            cht.call(MyImpl())

        @jpype.JConversion(self.Custom, attribute="blah")
        def StrToCustom(jcls, args):
            return self.MyCustom(args)

        cht.call(MyImpl())
        self.assertIsInstance(cht.input, self.MyCustom)
        self.assertIsInstance(cht.input.arg, MyImpl)

    @common.threadUnsafe  # registers a process-wide conversion
    def testClassCustomizer(self):

        @jpype.JConversion("java.lang.Class", instanceof=ClassProxy)
        def ClassCustomizer(jcls, obj):
            return obj.proxy

        hints = jpype.JClass('java.lang.Class')._conversionInfo()
        self.assertTrue(ClassProxy in hints.implicit)

    @common.threadUnsafe  # registers a process-wide conversion
    def testArrayCustomizer(self):

        @jpype.JConversion(jpype.JInt[:], instanceof=ArrayProxy)
        def ArrayCustomizer(jcls, obj):
            return obj.proxy

        hints = jpype.JClass(jpype.JInt[:])._conversionInfo()
        self.assertTrue(ArrayProxy in hints.implicit)

    @common.threadUnsafe  # registers a process-wide conversion
    def testStringCustomizer(self):

        @jpype.JConversion("java.lang.String", instanceof=StringProxy)
        def STringCustomizer(jcls, obj):
            return obj.proxy

        hints = jpype.JClass("java.lang.String")._conversionInfo()
        self.assertTrue(StringProxy in hints.implicit)
