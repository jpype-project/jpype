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

