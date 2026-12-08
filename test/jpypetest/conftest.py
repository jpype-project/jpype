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


def jacocoAgent():
    """ The -javaagent option that puts a JVM under the JaCoCo coverage agent. """
    from pathlib import Path
    root = Path(__file__).parent.resolve()
    jar = (root / "../../lib/org.jacoco.agent-0.8.5-runtime.jar").resolve()
    assert jar.exists()
    destfile = Path("build/coverage/jacoco.exec").resolve()
    # inclnolocationclasses: JPypeClassLoader defines Reflector0 from
    # bytes, so it has no code source location and would not be measured.
    return (f"-javaagent:{jar}=destfile={destfile},"
            "includes=org.jpype.*,inclnolocationclasses=true")


def pytest_configure(config):
    if config.getoption("--jacoco"):
        # For tests that start a JVM in a child process, see
        # common.childStartJVM().
        os.environ["JPYPE_TEST_JACOCO"] = jacocoAgent()
        classpath = config.getoption("--classpath")
        if classpath:
            # The child must load the classes the report is made from.
            from pathlib import Path
            os.environ["JPYPE_TEST_CLASSPATH"] = str(Path(classpath).resolve())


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
        args.append(jacocoAgent())
        warnings.warn("using JaCoCo")

    jpype.addClassPath(root / "../../lib/*")  # jars downloaded by ivy to root lib directory.
    jpype.addClassPath(root / "../jar/*")  # jars in test directory.
    classpath_arg %= jpype.getClassPath()
    args.append(classpath_arg)
    _jpype.enableStacktraces(True)
    jpype.startJVM(jvm_path, *args,
                   convertStrings=convertStrings)
    if jacoco:
        # Write the coverage data again after JPype's shutdown, which runs
        # concurrently with the agent's own exit hook.
        jpype.JClass("org.jpype.JPypeContext").getInstance()._addPost(
            jpype.JClass("jpype.coverage.JacocoDump")())
