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

import pytest

import common
import jpype


def pytest_addoption(parser):
    parser.addoption('--classpath', action="store", default=None,
                     help="Use a jar rather than the thunks")
    parser.addoption('--convertStrings', action="store_true",
                     default=False, help="Give convert strings to startJVMs")
    parser.addoption('--jacoco', action="store_true",
                     default=False, help="Add Java coverage tool")
    parser.addoption('--checkjni', action="store_true",
                     default=False, help="Enable JNI checking")
    parser.addoption('--fast', action="store_true",
                     default=False, help="Skip subrun tests")


def pytest_configure(config):
    if not config.getoption("--jacoco"):
        return
    import os
    from pathlib import Path
    # Every JVM, this process's and those that tests start in a subprocess
    # (signals, shutdown, startup options), loads the agent through the
    # environment.  It is set before any test runs, so the subprocesses are
    # covered whatever order the tests run in.
    root = Path(__file__).parent.resolve()
    jar = (root / "../../lib/org.jacoco.agent-0.8.5-runtime.jar").resolve()
    assert jar.exists()
    destfile = Path("build/coverage/jacoco.exec").absolute()
    agent = f"-javaagent:{jar}=destfile={destfile},includes=org.jpype.*"
    os.environ["JAVA_TOOL_OPTIONS"] = (
        os.environ.get("JAVA_TOOL_OPTIONS", "") + " " + agent).strip()


def pytest_collection_modifyitems(config, items):
    if config.getoption("--fast"):
        common.fast = True

convertStrings = None

@pytest.fixture(scope="session")
def jvm_session(request):
    """Starts a JVM with testing jars on classpath and additional options."""
    global convertStrings
    import _jpype
    from pathlib import Path
    import logging
    import warnings
    #import faulthandler

    # This installs signal handlers before the JVM is started.
    # Note, that these handler most likely will be overridden by the JVMs own handlers.
    #faulthandler.enable()


    logging.basicConfig(level=logging.DEBUG)
    logger = logging.getLogger(__name__)

    assert not jpype.isJVMStarted()

    classpath = request.config.getoption("--classpath")
    convertStrings = request.config.getoption("--convertStrings")
    jacoco = request.config.getoption("--jacoco")
    checkjni = request.config.getoption("--checkjni")

    root = Path(__file__).parent.resolve()
    classes = root / '../classes'
    assert classes.exists()
    jpype.addClassPath(classes)
    jvm_path = jpype.getDefaultJVMPath()
    logger.info("Running testsuite using JVM %s",jvm_path)
    classpath_arg = "-Djava.class.path=%s"
    args = ["-ea", "-Xmx256M", "-Xms16M",
            #"-Xrs"  # disable signal handler for sigsegv, sigabrt
            ]
    if checkjni:
        args.append("-Xcheck:jni")
    if classpath:
        # This needs to be relative to run location
        jpype.addClassPath(Path(classpath).resolve())
        warnings.warn("using jar instead of thunks")
    if convertStrings:
        warnings.warn("using deprecated convertStrings")
    if jacoco:
        # The agent itself comes from JAVA_TOOL_OPTIONS (pytest_configure).
        warnings.warn("using JaCoCo")

    jpype.addClassPath(root / "../../lib/*")  # jars downloaded by ivy to root lib directory.
    jpype.addClassPath(root / "../jar/*")  # jars in test directory.
    classpath_arg %= jpype.getClassPath()
    args.append(classpath_arg)
    _jpype.enableStacktraces(True)
    jpype.startJVM(jvm_path, *args,
                   convertStrings=convertStrings)
    if jacoco:
        # JaCoCo writes its data from a shutdown hook that races JPype's own
        # shutdown, so write it again once JPype's shutdown has finished.
        jpype.JClass("jpype.common.OnShutdown").addCoverageHook(
            jpype.JClass("org.jpype.JPypeContext").getInstance())
