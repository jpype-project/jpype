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
import sys
import logging
import time
import common
import subrun


def haveJImports():
    try:
        import jpype.imports
        return True
    except ImportError:
        return False


def isJavaClass(tp):
    return isinstance(tp, jpype.JClass)


def isJavaEnum(tp):
    return issubclass(tp, jpype.JClass('java.lang.Enum'))


class ImportsTestCase(common.JPypeTestCase):

    @common.unittest.skipUnless(haveJImports(), "jpype.imports not available")
    def testImportPackage(self):
        import java.lang
        self.assertTrue(isJavaClass(java.lang.String))

    @common.unittest.skipUnless(haveJImports(), "jpype.imports not available")
    def testImportClass(self):
        from java.lang import String
        self.assertTrue(isJavaClass(String))

    @common.unittest.skipUnless(haveJImports(), "jpype.imports not available")
    def testImportClassAs(self):
        from java.lang import String as Str
        self.assertTrue(isJavaClass(Str))

    @common.unittest.skipUnless(haveJImports(), "jpype.imports not available")
    def testImportClassMultiple(self):
        from java.lang import Number, Integer, Double
        self.assertTrue(isJavaClass(Number))
        self.assertTrue(isJavaClass(Integer))
        self.assertTrue(isJavaClass(Double))

    @common.unittest.skipUnless(haveJImports(), "jpype.imports not available")
    def testImportStatic(self):
        from java.lang.ProcessBuilder import Redirect
        self.assertTrue(isJavaClass(Redirect))

    @common.unittest.skipUnless(haveJImports(), "jpype.imports not available")
    def testImportInner(self):
        from java.lang import Character
        self.assertTrue(isJavaClass(Character.UnicodeScript))

    @common.unittest.skipUnless(haveJImports(), "jpype.imports not available")
    def testImportInnerEnum(self):
        from java.lang import Character
        self.assertTrue(isJavaEnum(Character.UnicodeScript))

    def testImportFail(self):
        with self.assertRaises(ImportError):
            from java.lang import NotThere

    def testAlias1(self):
        jpype.imports.registerDomain("jpypex", alias="jpype")
        from jpypex.common import Fixture  # type: ignore
        self.assertEqual(Fixture, jpype.JClass("jpype.common.Fixture"))

    def testAlias2(self):
        jpype.imports.registerDomain("commonx", alias="jpype.common")
        from commonx import Fixture as Fixture2  # type: ignore
        self.assertEqual(Fixture2, jpype.JClass("jpype.common.Fixture"))

    def testAliasBad(self):
        jpype.imports.registerDomain("brokenx", alias="jpype.broken")
        with self.assertRaises(ImportError):
            from brokenx import Fixture as Fixture2  # type: ignore

    @common.threadUnsafe
    def testInitializerErrorTopLevel(self):
        # A class imported directly from a top level domain must report
        # initializer errors as ImportError like any other package.
        jpype.imports.registerDomain("badinitx", alias="jpype.badinittop")
        with self.assertRaisesRegex(ImportError, "due to initializer error"):
            from badinitx import BadInitA  # type: ignore
        with self.assertRaisesRegex(ImportError, "earlier initializer error"):
            from badinitx import BadInitA  # type: ignore

    @common.threadUnsafe
    def testInitializerErrorSubpackage(self):
        jpype.imports.registerDomain("jpypex", alias="jpype")
        with self.assertRaisesRegex(ImportError, "due to initializer error"):
            from jpypex.badinitsub import BadInitB  # type: ignore
        with self.assertRaisesRegex(ImportError, "earlier initializer error"):
            from jpypex.badinitsub import BadInitB  # type: ignore

    def testIsPackage(self):
        import java.lang
        self.assertIsInstance(java, jpype.JPackage)
        self.assertIsInstance(java.lang, jpype.JPackage)
        self.assertFalse(isinstance(java.lang.Class, jpype.JPackage))
        self.assertTrue(issubclass(type(java.lang), jpype.JPackage))

    def testMRJar(self):
        import org.jpype.mrjar as mrjar  # type: ignore
        u = dir(mrjar)
        self.assertTrue("A" in u)
        self.assertTrue("B" in u)
        self.assertTrue("sub" in u)

    @common.threadUnsafe
    def testAddClassPath(self):
        import pathlib
        import org.jpype as ojp
        self.assertFalse("late" in dir(ojp))
        with self.assertRaises(ImportError):
            import org.jpype.late as late  # type: ignore

        late_jar_path = pathlib.Path(__file__).parent / "../jar/late/late.jar"
        assert late_jar_path.exists()
        jpype.addClassPath(late_jar_path.absolute())
        import org.jpype.late as late
        self.assertTrue("Test" in dir(late))
        t = late.Test()
        self.assertTrue(t.field == 5)
        self.assertTrue(t.method() == "Yes")

    @common.threadUnsafe
    def testAddClassPathInnerClassDotted(self):
        # A dotted inner-class name must resolve through the JPype class
        # loader, so it works for a class path added after startup too.
        import pathlib
        import tempfile
        compiler = jpype.JClass("javax.tools.ToolProvider").getSystemJavaCompiler()
        if compiler is None:
            self.skipTest("no system Java compiler")
        with tempfile.TemporaryDirectory() as d:
            src = pathlib.Path(d) / "lateinner" / "Outer.java"
            src.parent.mkdir()
            src.write_text("package lateinner;\n"
                           "public class Outer {\n"
                           "  public static class Inner {\n"
                           "    public static int value() { return 7; }\n"
                           "    public static class Deep { public static int value() { return 9; } }\n"
                           "  }\n"
                           "}\n")
            out = pathlib.Path(d) / "classes"
            out.mkdir()
            rc = compiler.run(None, None, None, jpype.JArray(jpype.JString)(
                [str(src), "-d", str(out)]))
            self.assertEqual(rc, 0)
            jpype.addClassPath(out.absolute())
            self.assertEqual(jpype.JClass("lateinner.Outer$Inner").value(), 7)
            self.assertEqual(jpype.JClass("lateinner.Outer.Inner").value(), 7)
            self.assertEqual(jpype.JClass("lateinner.Outer.Inner.Deep").value(), 9)

    @common.threadUnsafe
    def testAddClassPathLateJdbcDriver(self):
        # A JDBC driver added to the classpath after the JVM has started
        # must still be discoverable by java.sql.DriverManager, even
        # though DriverManager's own ServiceLoader-based provider scan only
        # runs once, at its first use (see #914).
        import pathlib
        DriverManager = jpype.JClass("java.sql.DriverManager")
        SQLException = jpype.JClass("java.sql.SQLException")
        url = "jdbc:latedriver:test"
        with self.assertRaises(SQLException):
            DriverManager.getDriver(url)

        jar_path = pathlib.Path(__file__).parent / "../jars/latedriver/latedriver.jar"
        assert jar_path.exists(), "run `ant -f test/build.xml latedriver-jar` first"
        jpype.addClassPath(jar_path.absolute())
        driver = DriverManager.getDriver(url)
        self.assertEqual(str(driver.getClass().getName()),
                          "org.jpype.latedriver.LateDriver")

    def testStar(self):
        import importstar

    def testMissing(self):
        import org
        self.assertTrue("missing" in dir(org.jpype))


@subrun.TestCase
class ImportsBeforeCase(common.unittest.TestCase):
    def setUp(self):
        self.jvmpath = jpype.getDefaultJVMPath()

    def testPre(self):
        with self.assertRaises(ImportError):
            import java
        with self.assertRaises(ImportError):
            import java.lang
