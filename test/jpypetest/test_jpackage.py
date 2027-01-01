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
import importlib
import os
import shutil
import sys
import tempfile
import threading
import unittest

import _jpype
import jpype
from jpype.types import *
from jpype import JPackage
import common
import subrun


class JPackageTestCase(common.JPypeTestCase):

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.jl = JPackage('java.lang')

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

    def testConcurrentLookup(self):
        # These calls release the GIL, so they overlap on every build.
        names = self.names
        manager = jpype.JClass("org.jpype.pkg.JPypePackageManager")
        package = jpype.JClass("org.jpype.pkg.JPypePackage")

        def worker(index):
            for k in range(40):
                name = names[(index * 5 + k) % len(names)]
                if index % 2:
                    self.assertTrue(manager.isPackage(name))
                else:
                    self.assertIn("inner", list(package(name).getContents()))
            return True

        self.assertTrue(all(common.runConcurrently(worker, 8)))


@subrun.TestCase(individual=True)
class JPackageLoaderLockTestCase(unittest.TestCase):
    """A package lookup in two threads with a class loader that takes a lock.

    One thread has the lock of the loader and looks up a package while the
    other is in the loader and waits for that lock.
    """

    classes = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "classes")

    def setUp(self):
        jpype.startJVM("-Djava.system.class.loader=jpype.classloader.LockingClassLoader",
                       classpath=[self.classes])
        self.loader = jpype.JClass("jpype.classloader.LockingClassLoader")
        self.manager = jpype.JClass("org.jpype.pkg.JPypePackageManager")
        self.package = jpype.JClass("org.jpype.pkg.JPypePackage")

    def check(self, lookup, other=None, lateness=(False, True)):
        if other is None:
            # This package is in a jar
            def other():
                self.manager.isPackage("org.jpype")

        for late in lateness:
            self.loader.watch("jpype/attr", late)
            first = threading.Thread(target=lookup, daemon=True)

            def holder():
                with jpype.synchronized(self.loader.LOCK):
                    first.start()
                    self.loader.entered.await_()
                    other()

            second = threading.Thread(target=holder, daemon=True)
            second.start()
            second.join(5)
            self.assertFalse(second.is_alive(), "hangs with late=%s" % late)
            first.join(5)
            self.assertFalse(first.is_alive(), "hangs with late=%s" % late)

    @common.requireAscii
    def testIsPackage(self):
        self.check(lambda: self.manager.isPackage("jpype.attr"))

    @common.requireAscii
    def testCreate(self):
        self.check(lambda: self.package("jpype.attr"))

    @common.requireAscii
    def testPythonIsPackage(self):
        self.check(lambda: _jpype.isPackage("jpype.attr"),
                   lambda: _jpype.isPackage("org.jpype"))

    @common.requireAscii
    def testImport(self):
        import jpype.imports
        found = []

        def lookup():
            # Forget the package, also in the parent
            sys.modules.pop("jpype_attr.attr", None)
            parent = importlib.import_module("jpype_attr")
            parent.__dict__.pop("attr", None)
            found.append(importlib.import_module("jpype_attr.attr"))

        jpype.imports.registerDomain("jpype_attr", alias="jpype")
        self.check(lookup, lambda: _jpype.isPackage("org.jpype"))
        self.assertEqual(len(found), 2)

    @common.requireAscii
    def testGetAttr(self):
        found = []

        def lookup():
            # An attribute is looked up in Java only once
            package = JPackage("jpype")
            package.__dict__.pop("attr", None)
            found.append(package.attr)

        self.check(lookup, lambda: getattr(JPackage("org"), "jpype"))
        self.assertEqual(found, [JPackage("jpype.attr")] * 2)

    @common.requireAscii
    def testDir(self):
        found = []

        def lookup():
            # The Java package is made once for each Python object
            package = JPackage("jpype.attr")
            package.__dict__.pop("_jpackage", None)
            found.append("Test1" in dir(package))

        self.check(lookup, lambda: dir(JPackage("org.jpype")))
        self.assertEqual(found, [True] * 2)

    @common.requireAscii
    def testDirAfterClassPathChange(self):
        package = JPackage("jpype.attr")
        dir(package)
        found = []

        def lookup():
            # The package is scanned again once the class path has changed
            jpype.addClassPath(os.path.join(self.classes, "jpype"))
            found.append("Test1" in dir(package))

        self.check(lookup, lambda: dir(JPackage("org.jpype")))
        self.assertEqual(found, [True] * 2)

    def checkShutdown(self, lookup):
        """ The JVM shuts down during the lookup. """
        found = []

        def work():
            try:
                lookup()
            except jpype.JVMNotRunning as ex:
                found.append(type(ex))

        self.loader.holdUntilShutdown()
        self.loader.watch("jpype/attr", False)
        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        self.loader.entered.await_()
        jpype.shutdownJVM()
        worker.join(5)
        self.assertEqual(found, [jpype.JVMNotRunning])

    @common.requireAscii
    def testShutdownInIsPackage(self):
        self.checkShutdown(lambda: _jpype.isPackage("jpype.attr"))

    @common.requireAscii
    def testShutdownInGetAttr(self):
        self.checkShutdown(lambda: JPackage("jpype").attr)

    @common.requireAscii
    def testShutdownInPackage(self):
        self.checkShutdown(lambda: dir(JPackage("jpype.attr")))

    @common.requireAscii
    def testShutdownInDir(self):
        package = JPackage("jpype.attr")
        dir(package)
        # The package is scanned again once the class path has changed
        jpype.addClassPath(os.path.join(self.classes, "jpype"))
        self.checkShutdown(lambda: dir(package))

    @common.requireAscii
    def testContentsAfterClassPathChange(self):
        package = self.package("jpype.attr")
        before = list(package.getContents())
        after = []

        def lookup():
            # The package is scanned again once the class path has changed
            jpype.addClassPath(os.path.join(self.classes, "jpype"))
            after.append(list(package.getContents()))

        self.check(lookup)
        self.assertIn("Test1", before)
        self.assertEqual(after, [before, before])

    @common.requireAscii
    def testContentsWhileScanned(self):
        # A thread that lists the package while another scans it again must
        # not get the old contents.
        package = self.package("jpype.attr")
        self.assertNotIn("added", list(package.getContents()))
        found = []

        def contents():
            found.append("added" in list(package.getContents()))

        tmp = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(tmp, "jpype", "attr", "added"))
            for late in (False, True):
                jpype.addClassPath(tmp)
                self.check(contents, contents, [late])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(found, [True] * 4)
