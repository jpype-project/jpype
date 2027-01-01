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
import os
import jpype
from unittest import mock
import common


def _conftest():
    try:
        import conftest
    except ImportError:
        raise common.unittest.SkipTest("needs the pytest conftest")
    return conftest


class _Config(object):
    """ The part of pytest's config that pytest_configure reads. """

    def __init__(self, jacoco, classpath=None):
        self.options = {"--jacoco": jacoco, "--classpath": classpath}

    def getoption(self, name):
        return self.options[name]


@common.threadUnsafe
class ChildCoverageOptionTestCase(common.unittest.TestCase):
    """ Children only run under the coverage agent when --jacoco asks. """

    def testInheritedAgentIsDroppedWithoutJacoco(self):
        # A JPYPE_TEST_JACOCO exported by the shell that started the suite
        # must not put the children's JVMs under the agent.
        conftest = _conftest()
        inherited = {"JPYPE_TEST_JACOCO": "-javaagent:/nowhere.jar",
                     "JPYPE_TEST_CLASSPATH": "/nowhere"}
        with mock.patch.dict(os.environ, inherited):
            conftest.pytest_configure(_Config(False))
            self.assertIsNone(os.environ.get("JPYPE_TEST_JACOCO"))
            self.assertIsNone(os.environ.get("JPYPE_TEST_CLASSPATH"))
            self.assertEqual(common.childStartJVM(),
                             "import jpype\njpype.startJVM()\n")


@common.threadUnsafe
@common.unittest.skipIf(common.isAndroid(), "needs a subprocess and startJVM")
class ChildCoverageTestCase(common.JPypeTestCase):
    """ A child's JVM, started by childStartJVM() under --jacoco, is measured. """

    def covered(self, report, cls, method):
        import xml.etree.ElementTree as ET
        for c in ET.parse(report).getroot().iter("class"):
            if c.get("name") != cls:
                continue
            for m in c.iter("method"):
                if m.get("name") == method:
                    for k in m.findall("counter"):
                        if k.get("type") == "INSTRUCTION":
                            return int(k.get("covered")), int(k.get("missed"))
        self.fail("%s.%s is not in the report" % (cls, method))

    def testChildJvmIsMeasured(self):
        import subprocess
        import sys
        import tempfile
        from pathlib import Path
        conftest = _conftest()
        lib = (Path(common.__file__).resolve().parent / "../../lib").resolve()
        cli = lib / "org.jacoco.cli-0.8.5-nodeps.jar"
        agent = lib / "org.jacoco.agent-0.8.5-runtime.jar"
        # The jars come from ivy; without them (a source distribution, say)
        # there is nothing to measure with.
        for jacoco in (cli, agent):
            if not jacoco.exists():
                self.skipTest("the JaCoCo jar is missing: " + str(jacoco))
        java = Path(str(jpype.java.lang.System.getProperty("java.home"))) / "bin" / "java"
        jar = str(jpype.JClass("org.jpype.JPypeContext").class_
                  .getProtectionDomain().getCodeSource().getLocation().getPath())
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "child.exec"
            xml = Path(tmp) / "child.xml"
            with mock.patch.dict(os.environ,
                                 {"JPYPE_TEST_JACOCO": conftest.jacocoAgent(exe)}):
                code = (common.childStartJVM() +
                        "queue = jpype.JClass('org.jpype.ref.JPypeReferenceQueue').getInstance()\n"
                        "print('size', queue.getQueueSize() >= 0)\n")
                p = subprocess.run([sys.executable, "-c", code],
                                   capture_output=True, text=True, timeout=120)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertIn("size True", p.stdout)
            self.assertTrue(exe.exists(), "the child wrote no coverage data")
            r = subprocess.run([str(java), "-jar", str(cli), "report", str(exe),
                                "--classfiles", jar, "--xml", str(xml)],
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            queue = "org/jpype/ref/JPypeReferenceQueue"
            covered, missed = self.covered(xml, queue, "getQueueSize")
            self.assertGreater(covered, 0)
            # stop() runs while JPype shuts down, after the agent's own exit
            # hook has run, so only the dump the post hook adds records it.
            covered, missed = self.covered(xml, queue, "stop")
            self.assertGreater(covered, 0)
