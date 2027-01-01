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
import _jpype
import sys
import unittest
import jpype
from jpype.types import *
from jpype import JPackage
import common


class JPackageTestCase(common.JPypeTestCase):

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.jl = JPackage('java.lang')

    def testPackageCapsuleOwnedByModule(self):
        # The capsule holding the Java package's global reference is owned by
        # the module's dict alone, so it is released when the dict lets go of
        # it.  (This checks the ownership only; packages themselves are
        # cached for the life of the process.)
        pkg = JPackage("java.util")
        pkg.ArrayList
        capsule = pkg.__dict__["_jpackage"]
        other = object()
        holder = {"x": other}
        self.assertEqual(sys.getrefcount(capsule), sys.getrefcount(other))

    def testPackageReferenceReleased(self):
        # Dropping the capsule releases the package's Java object while the
        # JVM runs; dir() looks the package up again and makes a new one.
        pkg = JPackage("java.util.concurrent")
        self.assertIn("ConcurrentHashMap", dir(pkg))
        del pkg.__dict__["_jpackage"]
        self.assertIn("ConcurrentHashMap", dir(pkg))
        self.assertIn("_jpackage", pkg.__dict__)

    def testPackageReferenceReleaseFreesJavaObject(self):
        # Each dropped capsule must release its global reference, or the
        # package's Java object stays alive.  Count the live instances from
        # the JVM's own class histogram, which collects garbage first.
        ManagementFactory = JClass("java.lang.management.ManagementFactory")
        ObjectName = JClass("javax.management.ObjectName")
        server = ManagementFactory.getPlatformMBeanServer()
        name = ObjectName("com.sun.management:type=DiagnosticCommand")
        # The bean is missing on a JVM that does not provide it; that is the
        # one case that skips.  Any other failure is an error.
        if not server.isRegistered(name):
            raise unittest.SkipTest("no diagnostic command bean")

        found = []

        def live():
            hist = str(server.invoke(
                name, "gcClassHistogram",
                [JArray(JString)(0)], ["[Ljava.lang.String;"]))
            for line in hist.splitlines():
                fields = line.split()
                if fields and fields[-1] == "org.jpype.pkg.JPypePackage":
                    found.append(True)
                    return int(fields[1])
            return 0

        pkg = JPackage("java.util.concurrent.locks")
        dir(pkg)
        before = live()
        # The row must be found and hold the package's own object, or the
        # comparison below would pass with nothing measured.
        self.assertTrue(found, "no JPypePackage row in the class histogram")
        self.assertGreater(before, 0)
        for _ in range(100):
            del pkg.__dict__["_jpackage"]
            dir(pkg)
        after = live()
        self.assertLess(after - before, 10)

    def testCreate(self):
        self.assertEqual(self.jl.String, JClass('java.lang.String'))

    def testFail0(self):
        with self.assertRaises(TypeError):
            JPackage(1)

#    def testFail1(self):
#        #with self.assertRaises(RuntimeError):
#        jl = JPackage('java.nosuch')

    def testFail2(self):
        with self.assertRaises(AttributeError):
            self.jl.NoSuch

    def testFail3(self):
        with self.assertRaises(AttributeError):
            self.jl.bar

    def testStr(self):
        self.assertIsInstance(str(self.jl), str)
        self.assertEqual(str(self.jl), "java.lang")

    def testRepr(self):
        self.assertIsInstance(repr(self.jl), str)
        self.assertEqual(repr(self.jl), "<java package 'java.lang'>")

    def testCall(self):
        with self.assertRaises(TypeError):
            self.jl()

    def testDir(self):
        self.assertIsInstance(dir(self.jl), list)

    def testGetAttr(self):
        with self.assertRaises(TypeError):
            self.jl.__getattribute__(object())

    def testSetAttr(self):
        with self.assertRaises(TypeError):
            self.jl.__setattr__(object(), 1)

    def testInvalid(self):
        JL = JPackage("java.lng")
        with self.assertRaisesRegex(AttributeError, "Java package 'java.lng' is not valid"):
            getattr(JL, "foo")


class JPackageLargeClassTestCase(common.JPypeTestCase):
    """ Public classes with a very large constant pool or a very long string
    constant must still be listed (their sizes overflow a signed short). """

    def testLargeClassesAreListed(self):
        import pathlib
        import shutil
        import tempfile
        compiler = jpype.JClass("javax.tools.ToolProvider").getSystemJavaCompiler()
        if compiler is None:
            self.skipTest("no system Java compiler")
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        pkg = pathlib.Path(d) / "src" / "bigpkg"
        pkg.mkdir(parents=True)
        (pkg / "Small.java").write_text("package bigpkg;\npublic class Small {}\n")
        # A 40000 byte UTF8 constant: its length does not fit a signed short
        (pkg / "BigString.java").write_text(
            "package bigpkg;\npublic class BigString {\n"
            "  public static final String S = \"%s\";\n}\n" % ("x" * 40000))
        # Each distinct int constant adds a field name and a constant: more
        # than 32767 constant pool entries in total
        fields = "".join("  public static final int f%d = %d;\n" % (i, 100000 + i)
                         for i in range(17000))
        (pkg / "ManyConst.java").write_text(
            "package bigpkg;\npublic class ManyConst {\n%s}\n" % fields)
        out = pathlib.Path(d) / "classes"
        out.mkdir()
        rc = compiler.run(None, None, None, jpype.JArray(jpype.JString)(
            [str(p) for p in pkg.glob("*.java")] + ["-d", str(out)]))
        self.assertEqual(rc, 0)
        jpype.addClassPath(out.absolute())
        self.assertEqual(sorted(dir(jpype.JPackage("bigpkg"))),
                         ["BigString", "ManyConst", "Small"])


class JPackageKeywordNameTestCase(common.JPypeTestCase):
    """ Classes named like a mangled keyword (``pass_``) must be reachable. """

    def testKeywordLikeClassNames(self):
        import pathlib
        import shutil
        import tempfile
        compiler = jpype.JClass("javax.tools.ToolProvider").getSystemJavaCompiler()
        if compiler is None:
            self.skipTest("no system Java compiler")
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        pkg = pathlib.Path(d) / "src" / "kwpkg"
        pkg.mkdir(parents=True)
        # "pass_" is a real class name; "lambda" is a keyword shown as "lambda_"
        for name, value in (("pass_", 1), ("lambda", 2)):
            (pkg / (name + ".java")).write_text(
                "package kwpkg;\npublic class %s { public static int v() { return %d; } }\n"
                % (name, value))
        out = pathlib.Path(d) / "classes"
        out.mkdir()
        rc = compiler.run(None, None, None, jpype.JArray(jpype.JString)(
            [str(p) for p in pkg.glob("*.java")] + ["-d", str(out)]))
        self.assertEqual(rc, 0)
        jpype.addClassPath(out.absolute())

        package = jpype.JPackage("kwpkg")
        self.assertEqual(sorted(dir(package)), ["lambda_", "pass_"])
        # Everything listed by dir() is reachable
        self.assertEqual(package.pass_.v(), 1)
        self.assertEqual(package.lambda_.v(), 2)
        # ... including through import
        __import__("jpype.imports")
        from kwpkg import pass_, lambda_  # type: ignore
        self.assertEqual(pass_.v(), 1)
        self.assertEqual(lambda_.v(), 2)


def _makeScanJars(count):
    """Write ``count`` jars, each holding its own package with one subpackage."""
    import os
    import tempfile
    import zipfile
    # Left in place: the JVM keeps the jars open, so Windows can't delete them.
    root = tempfile.mkdtemp(prefix="jpype-scan-")
    names = []
    for i in range(count):
        name = "jpypescan%d" % i
        jar = os.path.join(root, name + ".jar")
        with zipfile.ZipFile(jar, "w") as z:
            z.writestr(name + "/", "")
            z.writestr(name + "/inner/", "")
            z.writestr(name + "/inner/data.txt", "x")
        jpype.addClassPath(jar)
        names.append(name)
    return names


@common.threadUnsafe  # starts its own threads
class JPackageConcurrentScanTestCase(common.JPypeTestCase):
    """Listing packages from many jars in several threads at once.

    Package scans open a file system per jar and close the oldest once more
    than 8 are open.  A path one thread obtained must stay valid until it has
    read it, and two threads must not open the same jar's file system twice.
    """

    names = None

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        if JPackageConcurrentScanTestCase.names is None:
            JPackageConcurrentScanTestCase.names = _makeScanJars(12)

    def testConcurrentPackageScan(self):
        names = self.names

        def worker(index):
            for k in range(40):
                name = names[(index * 5 + k) % len(names)]
                self.assertIn("inner", dir(JPackage(name)))
            return True

        self.assertTrue(all(common.runConcurrently(worker, 8)))
