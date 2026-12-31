"""
Tests for class loader handling.

This test suite verifies that JPype correctly handles classes loaded through
different mechanisms and with explicit class loaders. It includes regression
tests for bug #992 where enum types implementing interfaces could not be passed
to methods when loaded by different class loaders.

The tests verify:
- Normal class loading through JPype works correctly
- Enums implementing interfaces can be used in method calls
- Explicit class loader specification works (JClass with loader parameter)
- Class.forName() with explicit loader works
- Multiple access patterns (direct, valueOf, JPackage) are consistent
"""
from pathlib import Path
import tempfile
import threading
import sys
import jpype
import common


class ClassLoaderTestCase(common.JPypeTestCase):

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.RoleType = jpype.JClass('jpype.enumtest.RoleType')
        self.TestInterface = jpype.JClass('jpype.enumtest.TestInterface')
        self.Enumerator = jpype.JClass('jpype.enumtest.Enumerator')

    def testEnumImplementsInterface(self):
        """Test that enum implementing an interface is recognized"""
        role = self.RoleType.MASTER
        self.assertIsInstance(role, self.Enumerator)
        self.assertEqual(role.getName(), "Master")
        self.assertEqual(role.getValue(), 0)

    def testEnumDirectFieldAccess(self):
        """Test passing enum accessed via direct field access"""
        test_obj = self.TestInterface()
        role = self.RoleType.MASTER
        test_obj.setRole(role)
        self.assertEqual(test_obj.getRoleAsString(), "Master")

    def testEnumValueOf(self):
        """Test passing enum accessed via valueOf"""
        test_obj = self.TestInterface()
        role = self.RoleType.valueOf("SLAVE")
        test_obj.setRole(role)
        self.assertEqual(test_obj.getRoleAsString(), "Slave")

    def testEnumJPackageAccess(self):
        """Test passing enum accessed via JPackage"""
        test_obj = self.TestInterface()
        role = jpype.JPackage("jpype.enumtest").RoleType.MASTER
        test_obj.setRole(role)
        self.assertEqual(test_obj.getRoleAsString(), "Master")

    def testEnumMultipleAccesses(self):
        """Test that multiple accesses of the same enum value work correctly"""
        test_obj = self.TestInterface()
        # Access the same enum value multiple times
        for i in range(3):
            role = self.RoleType.MASTER
            test_obj.setRole(role)
            self.assertEqual(test_obj.getRoleAsString(), "Master")

    def testEnumFreshClassLoading(self):
        """Test that enum works even with fresh JClass calls"""
        test_obj = self.TestInterface()
        # Force fresh class lookups
        for i in range(3):
            RoleType_fresh = jpype.JClass('jpype.enumtest.RoleType')
            role = RoleType_fresh.SLAVE
            test_obj.setRole(role)
            self.assertEqual(test_obj.getRoleAsString(), "Slave")

    def testEnumClassIdentity(self):
        """Test that enum classes from different access paths are identical"""
        role1 = self.RoleType.MASTER
        role2 = self.RoleType.valueOf("MASTER")
        role3 = jpype.JPackage("jpype.enumtest").RoleType.MASTER

        # All should be equal
        self.assertEqual(role1, role2)
        self.assertEqual(role1, role3)

        # Their Java classes should be the same
        self.assertEqual(role1.getClass(), role2.getClass())
        self.assertEqual(role1.getClass(), role3.getClass())

    def testNestedEnumDirectAccess(self):
        """Test nested enum (static inner class) direct access"""
        Example = jpype.JClass('jpype.enumtest.Example')
        value1 = Example.ExampleEnum.VALUE1
        # Should not be None (as reported in bug)
        self.assertIsNotNone(value1)
        Example.takeEnum(value1)

    def testNestedEnumAfterValueOf(self):
        """Test that nested enum works correctly after valueOf is called"""
        Example = jpype.JClass('jpype.enumtest.Example')
        # Call valueOf first
        value2 = Example.ExampleEnum.valueOf("VALUE2")
        self.assertIsNotNone(value2)
        Example.takeEnum(value2)
        # Now try direct access
        value1 = Example.ExampleEnum.VALUE1
        self.assertIsNotNone(value1)
        Example.takeEnum(value1)

    # ClassLoader.getSystemClassLoader() returns a boot-loader stub with
    # no dex visibility on Android - unlike desktop, where it happens to
    # be the same object as the app's own classloader (see doc/android.rst).
    @common.skipOnAndroid("ClassLoader.getSystemClassLoader() has no dex visibility on Android")
    def testEnumWithExplicitClassLoader(self):
        """Test loading enum through explicit class loader (solution for bug #992)"""
        # Get the system class loader
        ClassLoader = jpype.JClass('java.lang.ClassLoader')
        system_loader = ClassLoader.getSystemClassLoader()

        # Load the enum class with explicit loader
        RoleType_loaded = jpype.JClass('jpype.enumtest.RoleType', loader=system_loader)
        test_obj = self.TestInterface()

        # Should work fine
        role = RoleType_loaded.valueOf("MASTER")
        test_obj.setRole(role)
        self.assertEqual(test_obj.getRoleAsString(), "Master")

    @common.skipOnAndroid("ClassLoader.getSystemClassLoader() has no dex visibility on Android")
    def testEnumWithForName(self):
        """Test loading enum using Class.forName with loader (alternative solution)"""
        Class = jpype.JClass('java.lang.Class')
        ClassLoader = jpype.JClass('java.lang.ClassLoader')

        # Get the system class loader
        system_loader = ClassLoader.getSystemClassLoader()

        # Load class using forName with specific loader
        RoleTypeClass = Class.forName('jpype.enumtest.RoleType', True, system_loader)

        # Access enum constant through reflection
        role = RoleTypeClass.getField("SLAVE").get(None)
        self.assertIsNotNone(role)

        # Should work with methods expecting this enum type
        test_obj = self.TestInterface()
        test_obj.setRole(role)
        self.assertEqual(test_obj.getRoleAsString(), "Slave")

    @common.skipOnAndroid("URLClassLoader can't define JVM bytecode on Android")
    def testMissingMemberDependency(self):
        # A class whose members fail to load must fail every time, not be
        # cached without members after the first failure (#1705).
        MissingDependency = jpype.JClass('jpype.classloader.MissingDependency')
        needs = MissingDependency.load()
        for attempt in range(2):
            with self.subTest(attempt=attempt):
                with self.assertRaises(jpype.JClass('java.lang.NoClassDefFoundError')):
                    jpype.JClass(needs)

    @common.skipOnAndroid("URLClassLoader can't define JVM bytecode on Android")
    def testMissingMemberDependencyRetry(self):
        # Once the missing class can be loaded the same class must load with
        # its members, not stay without them (#1705).
        MissingDependency = jpype.JClass('jpype.classloader.MissingDependency')
        loader = MissingDependency.newLoader()
        needs = MissingDependency.late(loader)
        NoClassDefFoundError = jpype.JClass('java.lang.NoClassDefFoundError')
        for attempt in range(2):
            with self.subTest(attempt=attempt):
                with self.assertRaises(NoClassDefFoundError):
                    jpype.JClass(needs)
        loader.refuse = False
        cls = jpype.JClass(needs)
        self.assertIn("ok", dir(cls))
        self.assertEqual(cls().ok(), 1)

    @common.skipOnAndroid("URLClassLoader can't define JVM bytecode on Android")
    def testMissingMemberDependencyBoundedGrowth(self):
        # The members built before a load failure are discarded.  They hold
        # global references to the reflected fields and constructors, so
        # keeping them until shutdown keeps those alive too (about 15 kB for
        # each failed attempt on this class).
        runtime = jpype.JClass('java.lang.Runtime').getRuntime()
        System = jpype.JClass('java.lang.System')

        def live():
            for _ in range(3):
                System.gc()
            return (int(runtime.totalMemory()) - int(runtime.freeMemory())) // 1024  # kB

        MissingDependency = jpype.JClass('jpype.classloader.MissingDependency')
        needs = MissingDependency.load()
        NoClassDefFoundError = jpype.JClass('java.lang.NoClassDefFoundError')

        def attempt():
            with self.assertRaises(NoClassDefFoundError):
                jpype.JClass(needs)

        for _ in range(100):  # let the one-time setup settle
            attempt()
        before = live()
        for _ in range(2000):
            attempt()
        growth = live() - before
        # Queued until shutdown this holds about 30000 kB.
        self.assertLess(growth, 8000)

class JPypeClassLoaderAddURLTestCase(common.JPypeTestCase):
    """addURL accepts URLs that are not local files (#1627)."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        # A fresh loader, so the shared context loader is left untouched.
        self.loader = jpype.JClass("org.jpype.JPypeClassLoader")(None)
        self.URL = jpype.JClass("java.net.URL")

    def testHttpURL(self):
        url = self.URL("http://example.invalid/some.jar")
        code = self.loader.getCode()
        self.loader.addURL(url)
        self.assertIn(url, list(self.loader.getURLs()))
        # The package cache must still be refreshed for a URL that is not
        # scanned.
        self.assertNotEqual(self.loader.getCode(), code)

    def testJarURL(self):
        url = self.URL("jar:file:/no/such/file.jar!/")
        code = self.loader.getCode()
        self.loader.addURL(url)
        self.assertIn(url, list(self.loader.getURLs()))
        self.assertNotEqual(self.loader.getCode(), code)

    @common.unittest.skipIf(sys.platform == "win32",
                            "a UNC path on Windows, which would look up the host")
    def testFileURLWithAuthority(self):
        url = self.URL("file://somehost/some/file.jar")
        self.loader.addURL(url)
        self.assertIn(url, list(self.loader.getURLs()))

    def testFileURLWithQuery(self):
        # Not a path on any platform.
        url = self.URL("file:/some/file.jar?q=1")
        self.loader.addURL(url)
        self.assertIn(url, list(self.loader.getURLs()))

    def testFileURLStillChangesCode(self):
        # A control: a local file URL behaved this way before the change, so
        # this passes on the old code.  The http and jar tests above are the
        # ones that pin the cache refresh for URLs that are not scanned.
        code = self.loader.getCode()
        self.loader.addURL(self.URL("file:/no/such/file.jar"))
        self.assertNotEqual(self.loader.getCode(), code)


class ClassPathConcurrencyTestCase(common.JPypeTestCase):

    @common.threadUnsafe
    def testConcurrentClassPathUpdateIsSerialized(self):
        """getClassPath must not observe a half-applied addClassPath."""
        from jpype import _classpath

        class BlockingList(list):
            def __init__(self):
                super().__init__()
                self.entered = threading.Event()
                self.release = threading.Event()

            def append(self, item):
                self.entered.set()
                if not self.release.wait(10):
                    raise RuntimeError("test did not release addClassPath")
                super().append(item)

        paths = BlockingList()
        previous = _classpath._CLASSPATHS
        _classpath._CLASSPATHS = paths
        writer = None
        reader = None
        result = []
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "late"
                path.mkdir()
                writer = threading.Thread(
                    target=jpype.addClassPath, args=(path,))
                writer.start()
                self.assertTrue(
                    paths.entered.wait(10),
                    "addClassPath did not reach its classpath update")

                reader = threading.Thread(
                    target=lambda: result.append(jpype.getClassPath()))
                reader.start()
                reader.join(0.2)
                self.assertTrue(
                    reader.is_alive(),
                    "getClassPath did not wait for addClassPath")
        finally:
            paths.release.set()
            if writer is not None:
                writer.join(10)
            if reader is not None:
                reader.join(10)
            _classpath._CLASSPATHS = previous

        self.assertFalse(writer.is_alive())
        self.assertFalse(reader.is_alive())
        self.assertIn(str(path), result[0])
