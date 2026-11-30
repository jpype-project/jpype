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
import subprocess
import sys
import sysconfig
import unittest


@unittest.skipUnless(sysconfig.get_config_var("Py_GIL_DISABLED"),
                     "needs a free-threaded Python")
class FreeThreadedGILTestCase(unittest.TestCase):
    """JPype is not safe without the GIL yet, so _jpype must not declare
    Py_MOD_GIL_NOT_USED: importing it re-enables the GIL.  Remove this test
    when the free-threading work (#1515) declares it again."""

    def testImportEnablesGIL(self):
        # A fresh interpreter, as the test process has imported _jpype
        # already; PYTHON_GIL would override what the module declares.
        env = {k: v for k, v in os.environ.items() if k != "PYTHON_GIL"}
        code = ("import sys\n"
                "assert not sys._is_gil_enabled(), 'GIL already enabled'\n"
                "import jpype\n"
                "print(sys._is_gil_enabled())\n")
        out = subprocess.run([sys.executable, "-W", "ignore::RuntimeWarning", "-c", code],
                             env=env, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.strip(), "True", out.stderr)
