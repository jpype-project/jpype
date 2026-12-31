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
import subrun
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import unittest
import common

# test dir jpype/test
root = Path(__file__).parent.parent
cp_p = (root / "classes").absolute()
test_jar_p = (root / "jar").absolute()
assert cp_p.exists()
assert test_jar_p.exists()
cp = str(cp_p)
test_jar = str(test_jar_p)


def _javaMajorVersion(jvmpath):
    """Major version of the JDK that owns jvmpath, from its ``release`` file.

    Needed before the JVM starts, when jpype.getJVMVersion() is not available.
    Returns None if the file cannot be found.
    """
    import re
    for parent in Path(jvmpath).resolve().parents:
        release = parent / "release"
        if release.is_file():
            m = re.search(r'JAVA_VERSION="(\d+)(?:\.(\d+))?',
                          release.read_text())
            if m:
                major = int(m.group(1))
                return int(m.group(2)) if major == 1 else major
    return None


@subrun.TestCase(individual=True)
class StartJVMCase(unittest.TestCase):
    def setUp(self):
        self.jvmpath = jpype.getDefaultJVMPath()

    def testStartup(self):
        with self.assertRaises(OSError):
            jpype.startJVM(convertStrings=False)
            jpype.startJVM(convertStrings=False)

    def testRestart(self):
        """restarts are forbidden."""
        with self.assertRaises(OSError):
            jpype.startJVM(convertStrings=False)
            jpype.shutdownJVM()
            jpype.startJVM(convertStrings=False)

    def testInvalidArgsFalse(self):
        with self.assertRaises(RuntimeError):
            jpype.startJVM(
                "-for_sure_InVaLiD",
                ignoreUnrecognized=False, convertStrings=False,
            )

    def testInvalidArgsTrue(self):
        jpype.startJVM(
            "-for_sure_InVaLiD",
            ignoreUnrecognized=True,
            convertStrings=False,
        )

    def testClasspathArgKeyword(self):
        jpype.startJVM(classpath=cp, convertStrings=False)
        assert jpype.JClass('jpype.array.TestArray') is not None

    def testClasspathArgList(self):
        jpype.startJVM(
            classpath=[cp],
            convertStrings=False,
        )
        assert jpype.JClass('jpype.array.TestArray') is not None

    def testClasspathArgListEmpty(self):
        jpype.startJVM(
            classpath=[cp, ''],
            convertStrings=False,
        )
        assert jpype.JClass('jpype.array.TestArray') is not None

    def testClasspathArgDef(self):
        jpype.startJVM('-Djava.class.path=%s' % cp, convertStrings=False)
        assert jpype.JClass('jpype.array.TestArray') is not None

    def testClasspathArgPath(self):
        jpype.startJVM(classpath=Path(cp), convertStrings=False)
        assert jpype.JClass('jpype.array.TestArray') is not None

    def testClasspathArgPathList(self):
        jpype.startJVM(classpath=[Path(cp)], convertStrings=False)
        assert jpype.JClass('jpype.array.TestArray') is not None

    def testClasspathArgGlob(self):
        jpype.startJVM(classpath=os.path.join(cp, '..', 'jar', 'mrjar*'))
        assert jpype.JClass('org.jpype.mrjar.A') is not None

    def testClasspathTwice(self):
        with self.assertRaises(TypeError):
            jpype.startJVM('-Djava.class.path=%s' %
                            cp, classpath=cp, convertStrings=False)

    def testClasspathBadType(self):
        with self.assertRaises(TypeError):
            jpype.startJVM(classpath=1, convertStrings=False)

    def testJVMPathArg_Str(self):
        jpype.startJVM(self.jvmpath, classpath=cp, convertStrings=False)
        assert jpype.JClass('jpype.array.TestArray') is not None

    def testJVMPathArg_None(self):
        # It is allowed to pass None as a JVM path
        jpype.startJVM(
            None,  # type: ignore
            classpath=cp,
        )
        assert jpype.JClass('jpype.array.TestArray') is not None

    def testJVMPathArg_NoArgs(self):
        jpype.startJVM(
            classpath=cp,
        )
        assert jpype.JClass('jpype.array.TestArray') is not None

    def testJVMPathArg_Path(self):
        with self.assertRaises(TypeError):
            jpype.startJVM(
                # Pass a path as the first argument. This isn't supported (this is
                # reflected in the type definition), but the fact that it "works"
                # gives rise to this test.
                Path(self.jvmpath),  # type: ignore
                convertStrings=False,
            )

    def testJVMPathKeyword_str(self):
        jpype.startJVM(
            classpath=cp,
            jvmpath=self.jvmpath,
            convertStrings=False,
        )
        assert jpype.JClass('jpype.array.TestArray') is not None

    def testJVMPathKeyword_Path(self):
        jpype.startJVM(jvmpath=Path(self.jvmpath), classpath=cp, convertStrings=False)
        assert jpype.JClass('jpype.array.TestArray') is not None

    def testPathTwice(self):
        with self.assertRaises(TypeError):
            jpype.startJVM(self.jvmpath, jvmpath=self.jvmpath)

    def testBadKeyword(self):
        with self.assertRaises(TypeError):
            jpype.startJVM(invalid=True)  # type: ignore

    def testNonASCIIPath(self):
        """Test that paths with non-ASCII characters are handled correctly.
        Regression test for https://github.com/jpype-project/jpype/issues/1194
        """
        jpype.startJVM(jvmpath=Path(self.jvmpath), classpath=f"{test_jar}/unicode_à😎/sample_package.jar")
        cl = jpype.JClass("java.lang.ClassLoader").getSystemClassLoader()
        self.assertEqual(type(cl), jpype.JClass("org.jpype.JPypeClassLoader"))
        assert dir(jpype.JPackage('org.jpype.sample_package')) == ['A', 'B']


    def testPlusAndSpecialCharsPath(self):
        """Test that classpath directories containing "+", "&", "=", or "#"
        are handled correctly.
        Regression test for https://github.com/jpype-project/jpype/issues/1413
        """
        jpype.startJVM(jvmpath=Path(self.jvmpath),
                        classpath=f"{test_jar}/plus+path&has=special#chars/sample_package.jar")
        assert dir(jpype.JPackage('org.jpype.sample_package')) == ['A']

    def testOldStyleNonASCIIPath(self):
        """Test that paths with non-ASCII characters are handled correctly.
        Regression test for https://github.com/jpype-project/jpype/issues/1194
        """
        jpype.startJVM(f"-Djava.class.path={test_jar}/unicode_à😎/sample_package.jar", jvmpath=Path(self.jvmpath))
        cl = jpype.JClass("java.lang.ClassLoader").getSystemClassLoader()
        self.assertEqual(type(cl), jpype.JClass("org.jpype.JPypeClassLoader"))
        assert dir(jpype.JPackage('org.jpype.sample_package')) == ['A', 'B']

    def testNonASCIIPathWithSystemClassLoader(self):
        with self.assertRaises(ValueError):
            jpype.startJVM(
                "-Djava.system.class.loader=jpype.startup.TestSystemClassLoader",
                jvmpath=Path(self.jvmpath),
                classpath=f"{test_jar}/unicode_à😎/sample_package.jar"
            )

    def testOldStyleNonASCIIPathWithSystemClassLoader(self):
        with self.assertRaises(ValueError):
            jpype.startJVM(
                self.jvmpath,
                "-Djava.system.class.loader=jpype.startup.TestSystemClassLoader",
                f"-Djava.class.path={test_jar}/unicode_à😎/sample_package.jar"
            )

    @common.requireAscii
    def testASCIIPathWithSystemClassLoader(self):
        jpype.startJVM(
            "-Djava.system.class.loader=jpype.startup.TestSystemClassLoader",
            jvmpath=Path(self.jvmpath),
            classpath=cp
        )
        classloader = jpype.JClass("java.lang.ClassLoader").getSystemClassLoader()
        test_classLoader = jpype.JClass("jpype.startup.TestSystemClassLoader")
        self.assertEqual(type(classloader), test_classLoader)
        assert dir(jpype.JPackage('jpype.startup')) == ['TestSystemClassLoader']

    def testUnsupportedClassVersionMessage(self):
        """If org.jpype.jar can't be loaded because it was compiled for a
        newer Java than the running JVM supports, startJVM must surface
        the underlying UnsupportedClassVersionError rather than the
        generic, uninformative "Can't find org.jpype.jar support
        library" message. Regression test for
        https://github.com/jpype-project/jpype/issues/1312

        Does not touch the real, installed org.jpype.jar: that file is
        shared with every other test process (this test itself runs in
        its own subrun subprocess, but the real jar is still the one
        every *other* concurrently-running worker's JVM has open) -
        in-place mutation of it was fine on Linux but reliably failed on
        Windows with "Access is denied" replacing a file another
        process still has open. Instead, this builds a private one-class
        jar with the same corrupted org/jpype/JPypeClassLoader.class and
        passes it via classpath= - _core.py's startJVM() always appends
        the real support_lib to the *end* of the classpath
        (java_class_path.append(support_lib)), so a same-named class
        earlier in the classpath shadows it and the JVM resolves
        org.jpype.JPypeClassLoader from the corrupted private jar
        instead, without the real org.jpype.jar ever being touched.

        The shadow jar's own directory is cleaned up with
        ignore_errors=True, not tempfile.TemporaryDirectory()'s default
        strict cleanup: on Windows, the JVM keeps a file handle open on
        any classpath jar it mapped for classloading for the remaining
        lifetime of this process, even one whose load ultimately failed
        with UnsupportedClassVersionError - the file can't be deleted
        until this subrun subprocess exits, so a strict rmtree here
        always failed with "used by another process" on Windows CI.
        """
        import zipfile
        import tempfile
        import shutil

        support_lib = Path(jpype.__file__).resolve(
        ).parent.parent / "org.jpype.jar"
        entry = "org/jpype/JPypeClassLoader.class"
        with zipfile.ZipFile(support_lib, 'r') as zin:
            data = bytearray(zin.read(entry))
        # Class file bytes 4-8 (big endian) hold the major version.
        # Set it far beyond anything a real JVM will ever support so
        # loading it always fails with UnsupportedClassVersionError.
        data[6] = 0xFF
        data[7] = 0xFF
        tmp_dir = tempfile.mkdtemp()
        try:
            shadow_jar = os.path.join(tmp_dir, "shadow.jar")
            with zipfile.ZipFile(shadow_jar, 'w') as zout:
                zout.writestr(entry, bytes(data))

            with self.assertRaises(RuntimeError) as cm:
                jpype.startJVM(classpath=[shadow_jar], convertStrings=False)
            self.assertNotEqual(
                str(cm.exception), "Can't find org.jpype.jar support library")
            # Class file major 0xFFFF; Java versions are major - 44.
            self.assertRegex(str(cm.exception), r"older than required Java version 65491$")
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    @common.requireAscii
    def testOldStyleASCIIPathWithSystemClassLoader(self):
        jpype.startJVM(
            self.jvmpath,
            "-Djava.system.class.loader=jpype.startup.TestSystemClassLoader",
            f"-Djava.class.path={cp}"
        )
        classloader = jpype.JClass("java.lang.ClassLoader").getSystemClassLoader()
        test_classLoader = jpype.JClass("jpype.startup.TestSystemClassLoader")
        self.assertEqual(type(classloader), test_classLoader)
        assert dir(jpype.JPackage('jpype.startup')) == ['TestSystemClassLoader']

    @common.requireAscii
    def testDefaultSystemClassLoader(self):
        # we introduce no behavior change unless absolutely necessary
        jpype.startJVM(jvmpath=Path(self.jvmpath))
        cl = jpype.JClass("java.lang.ClassLoader").getSystemClassLoader()
        self.assertNotEqual(type(cl), jpype.JClass("org.jpype.JPypeClassLoader"))

    def testServiceWithNonASCIIPath(self):
        jpype.startJVM(
            self.jvmpath,
            "-Djava.locale.providers=SPI,CLDR",
            classpath=f"{test_jar}/unicode_à😎/service.jar",
        )
        ZoneId = jpype.JClass("java.time.ZoneId")
        ZoneRulesException = jpype.JClass("java.time.zone.ZoneRulesException")
        try:
            ZoneId.of("JpypeTest/Timezone")
        except ZoneRulesException:
            self.fail("JpypeZoneRulesProvider not loaded")

    def testShutdown(self):
        jpype.startJVM(self.jvmpath, classpath=cp)
        # Install a coverage hook
        instance = jpype.JClass("org.jpype.JPypeContext").getInstance()
        jpype.JClass("jpype.common.OnShutdown").addCoverageHook(instance)

        # Shutdown
        jpype.shutdownJVM()

        # Check that shutdown does not raise
        jpype._core._JTerminate()

    def testNativeAccessEnabledByDefault(self):
        # #1310: on JDK 21+, native access should be enabled by default so
        # that JPype's System.load() doesn't print a restricted-method
        # warning, without the caller having to pass the flag themselves.
        jpype.startJVM(self.jvmpath, classpath=cp)
        if jpype.getJVMVersion()[0] >= 21:
            module = jpype.JClass("org.jpype.JPypeContext").class_.getModule()
            self.assertTrue(module.isNativeAccessEnabled())

    def testNativeAccessUserOverrideNotDuplicated(self):
        # A caller-supplied --enable-native-access option should not be
        # dropped or duplicated by the default we add.  The final check
        # separates the unfixed code from the fix only before JDK 21: from 21
        # on, the unfixed code passed the option on as well.
        jpype.startJVM(self.jvmpath, "--enable-native-access=ALL-UNNAMED",
                        classpath=cp)
        if jpype.getJVMVersion()[0] >= 21:
            module = jpype.JClass("org.jpype.JPypeContext").class_.getModule()
            self.assertTrue(module.isNativeAccessEnabled())
        # The option reaches the JVM once on every JDK (#1647).  Before 21
        # JPype can't tell the version, so it also asks the JVM to ignore
        # unrecognized options: JDK 17 to 20 apply it, and an older JDK starts
        # anyway (it still lists the option, but doesn't act on it).
        mx = jpype.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean()
        passed = [str(a) for a in mx.getInputArguments()
                  if str(a).startswith("--enable-native-access")]
        self.assertEqual(passed, ["--enable-native-access=ALL-UNNAMED"])

    def testNativeAccessUnrecognizedOptionPolicy(self):
        # Passing --enable-native-access also makes the JVM ignore every other
        # option it does not recognize, but only on a JDK not known to be 21
        # or later; on 21+ a bad option still stops the JVM from starting.
        major = _javaMajorVersion(self.jvmpath)
        if major is None:
            self.skipTest("cannot tell the JDK version before starting")
        args = ("--enable-native-access=ALL-UNNAMED", "-Xbogus")
        if major >= 21:
            with self.assertRaisesRegex(RuntimeError, "Unable to start JVM"):
                jpype.startJVM(self.jvmpath, *args, classpath=cp)
        else:
            jpype.startJVM(self.jvmpath, *args, classpath=cp)
            mx = jpype.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean()
            self.assertIn("-Xbogus", [str(a) for a in mx.getInputArguments()])


# Shared by the scripts below: run func on a new thread and wait for it.
_RUN = """
import threading
import jpype
import _jpype

def run(func):
    thread = threading.Thread(target=func, daemon=True)
    thread.start()
    thread.join(60)
    assert not thread.is_alive(), "thread did not finish"
"""

# A thread which asks while the second half of the startup, the Python one, is
# half done, both early in it and at its last step.
_HALF_STARTED = """
seen = {}

def ask(key):
    def func():
        seen[key] = jpype.isJVMStarted()
    seen["starter " + key] = jpype.isJVMStarted()
    run(func)

getClassHints = jpype._jcustomizer.getClassHints
def hints(name):
    if name == "boolean":
        ask("early")
    return getClassHints(name)
jpype._jcustomizer.getClassHints = hints

JClass = _jpype.JClass
def lookup(name, *args):
    if name == "org.jpype.JPypeContext" and "late" not in seen:
        ask("late")
    return JClass(name, *args)
_jpype.JClass = lookup

def waited():
    seen["initializer"] = (jpype.isJVMStarted(),
                           hasattr(_jpype, "JPypeClassLoader"),
                           jpype.JClass("java.util.ArrayList")().size())

@jpype.onJVMStart
def initializer():
    run(waited)

jpype.startJVM()
assert seen == {"starter early": True, "early": False,
                "starter late": True, "late": False,
                "initializer": (True, True, 0)}, seen
"""

# The failure comes before the JVM is created, so that it can be started again.
_RETRY = """
try:
    jpype.startJVM("/no/such/libjvm.so")
except OSError:
    pass
else:
    raise AssertionError("started")
assert not jpype.isJVMStarted()
""" + _HALF_STARTED

# A thread which uses Java as soon as it is told that the JVM is started.
_POLLING = """
result = []

def worker():
    while not jpype.isJVMStarted():
        pass
    result.append(jpype.JClass("java.util.ArrayList")().size())

thread = threading.Thread(target=worker, daemon=True)
thread.start()
jpype.startJVM()
thread.join(60)
assert result == [0], result
"""

# A Java thread which calls into Python while the startup waits for it.
_JAVA_THREAD = """
seen = []
getClassHints = jpype._jcustomizer.getClassHints
def hints(name):
    if name == "boolean":
        proxy = jpype.JProxy("java.lang.Runnable",
                             dict(run=lambda: seen.append("ran")))
        thread = jpype.JClass("java.lang.Thread")(proxy)
        thread.setDaemon(True)
        thread.start()
        thread.join(10000)
    return getClassHints(name)
jpype._jcustomizer.getClassHints = hints
jpype.startJVM()
assert seen == ["ran"], seen
"""

# A customizer which starts a thread that uses Java, and waits for it.  The
# class is one which is loaded already: the customizer runs while its thread
# loads a class, so no other thread can load one until it returns.
_CUSTOMIZER_THREAD = """
seen = []

def work():
    obj = jpype.JClass("java.lang.Object")()
    seen.append(obj.equals(obj))

@jpype.JImplementationFor("java.lang.Double")
class _Double:
    def __jclass_init__(cls):
        if not seen:
            run(work)

jpype.startJVM()
assert seen == [True], seen
"""

# Other threads after a start which failed once the JVM was up.
_FAILED_START = """
def hints(name):
    raise KeyError(name)
jpype._jcustomizer.getClassHints = hints
try:
    jpype.startJVM()
except KeyError:
    pass
seen = [jpype.isJVMStarted()]
run(lambda: seen.append(jpype.isJVMStarted()))
assert seen == [True, True], seen
"""

# Marking the end of a startup does not bring a JVM back.
_SHUT_DOWN = """
jpype.startJVM()
jpype.shutdownJVM()
_jpype._markStartupDone()
assert not jpype.isJVMStarted()
"""


class StartupThreadCase(unittest.TestCase):
    """Other threads are told "started" only once the startup is done."""

    def runChild(self, script):
        env = dict(os.environ)
        if sysconfig.get_config_var("Py_GIL_DISABLED"):
            # Importing _jpype would otherwise turn the GIL back on.
            env["PYTHON_GIL"] = "0"
        child = subprocess.run([sys.executable, "-c", _RUN + script], env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               universal_newlines=True, timeout=300)
        self.assertEqual(child.returncode, 0, child.stdout)

    def testHalfStarted(self):
        self.runChild(_HALF_STARTED)

    def testPollingThread(self):
        # Before the fix this crashed only without the GIL (free-threaded
        # Python with PYTHON_GIL=0).  testHalfStarted fails with the GIL too.
        self.runChild(_POLLING)

    def testJavaThread(self):
        self.runChild(_JAVA_THREAD)

    def testCustomizerThread(self):
        self.runChild(_CUSTOMIZER_THREAD)

    def testFailedStart(self):
        self.runChild(_FAILED_START)

    def testRetry(self):
        self.runChild(_RETRY)

    def testShutDown(self):
        self.runChild(_SHUT_DOWN)
