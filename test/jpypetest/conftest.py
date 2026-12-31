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
    # Run the whole suite under other startup settings, to find behaviour
    # that depends on them; CI does so via option_sets in
    # .github/workflows/build.yml.
    parser.addoption('--interrupt', action="store", default=None,
                     choices=("true", "false"),
                     help="Pass interrupt=True/False to startJVM "
                          "(default: let JPype decide)")
    parser.addoption('--jvm-arg', action="append", default=[],
                     dest="jvm_args", metavar="ARG",
                     help="Extra JVM argument for startJVM, e.g. -Xrs; "
                          "may be repeated")


def _usesSubTest(code):
    """Whether a code object, or one nested in it, refers to ``subTest``."""
    if "subTest" in code.co_names:
        return True
    return any(_usesSubTest(c) for c in code.co_consts
               if isinstance(c, type(code)))


def jacocoAgent(destfile="build/coverage/jacoco.exec"):
    """ The -javaagent option that puts a JVM under the JaCoCo coverage agent. """
    from pathlib import Path
    root = Path(__file__).parent.resolve()
    jar = (root / "../../lib/org.jacoco.agent-0.8.5-runtime.jar").resolve()
    assert jar.exists()
    destfile = Path(destfile).resolve()
    # JPypeClassLoader defines some classes (Reflector0) from bytes with no
    # code source location, which JaCoCo skips unless told otherwise.
    return (f"-javaagent:{jar}=destfile={destfile},includes=org.jpype.*,"
            "inclnolocationclasses=true")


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
    else:
        # Without --jacoco no child may run under the agent, whatever the
        # shell the suite was started from exported.
        os.environ.pop("JPYPE_TEST_JACOCO", None)
        os.environ.pop("JPYPE_TEST_CLASSPATH", None)


def pytest_collection_modifyitems(config, items):
    if config.getoption("--fast"):
        common.fast = True
    # unittest's subTest keeps its state on the TestCase, which
    # pytest-run-parallel shares between the threads of one test, so a
    # concurrent subTest fails at exit with "'NoneType' object has no
    # attribute 'test_case'".  Run such tests in one thread.  Marking here
    # also covers tests that arrive later from master without a mark.
    for item in items if common.threadUnsafeMark else ():
        func = getattr(getattr(item, "obj", None), "__func__",
                       getattr(item, "obj", None))
        code = getattr(func, "__code__", None)
        if code is not None and _usesSubTest(code):
            item.add_marker(pytest.mark.thread_unsafe(reason="uses subTest"))

convertStrings = None
_jvm_started_by_conftest = False


def _start_jvm(config):
    """Start the JVM used by the whole test session (once per process)."""
    global convertStrings, _jvm_started_by_conftest
    import _jpype
    from pathlib import Path
    import logging

    logging.basicConfig(level=logging.DEBUG)
    logger = logging.getLogger(__name__)

    if jpype.isJVMStarted():
        # Another plugin (or a user's conftest) already started it.  Reuse
        # that JVM instead of failing an assertion; the test fixture also
        # checks this flag.
        logger.info("JVM already started; reusing it for the test session")
        _jvm_started_by_conftest = True
        return

    classpath = config.getoption("--classpath")
    convertStrings = config.getoption("--convertStrings")
    jacoco = config.getoption("--jacoco")
    checkjni = config.getoption("--checkjni")
    interrupt = config.getoption("--interrupt")
    jvm_args = config.getoption("jvm_args")

    root = Path(__file__).parent.resolve()
    classes = root / '../classes'
    assert classes.exists()
    jpype.addClassPath(classes)
    jvm_path = jpype.getDefaultJVMPath()
    logger.info("Running testsuite using JVM %s", jvm_path)
    classpath_arg = "-Djava.class.path=%s"
    args = ["-ea", "-Xmx256M", "-Xms16M",
            #"-Xrs"  # disable signal handler for sigsegv, sigabrt
            ]
    if checkjni:
        args.append("-Xcheck:jni")
    if classpath:
        # This needs to be relative to run location
        jpype.addClassPath(Path(classpath).resolve())
        config.issue_config_time_warning(
            UserWarning("using jar instead of thunks"), stacklevel=2)
    if convertStrings:
        config.issue_config_time_warning(
            UserWarning("using deprecated convertStrings"), stacklevel=2)
    if jacoco:
        args.append(jacocoAgent())
        config.issue_config_time_warning(
            UserWarning("using JaCoCo"), stacklevel=2)

    jpype.addClassPath(root / "../../lib/*")  # jars downloaded by ivy to root lib directory.
    jpype.addClassPath(root / "../jar/*")  # jars in test directory.
    classpath_arg %= jpype.getClassPath()
    args.append(classpath_arg)
    args.extend(jvm_args)
    kwargs = {"convertStrings": convertStrings}
    if interrupt is not None:
        kwargs["interrupt"] = interrupt == "true"
    if jvm_args or interrupt is not None:
        logger.info("Extra startup settings: jvm args %s, interrupt=%s",
                    jvm_args, interrupt)
    _jpype.enableStacktraces(True)
    jpype.startJVM(jvm_path, *args, **kwargs)
    if jacoco:
        # Write the coverage data again after JPype's shutdown, which runs
        # concurrently with the agent's own exit hook.
        jpype.JClass("org.jpype.JPypeContext").getInstance()._addPost(
            jpype.JClass("jpype.coverage.JacocoDump")())
    _jvm_started_by_conftest = True


def pytest_sessionstart(session):
    """Start the JVM before any test module is collected.

    Plugins that inspect the tests while collecting (e.g. pytest-run-parallel
    resolves ``java.lang.X`` attribute chains from the test modules' globals)
    would otherwise hit JPype's "Unable to import 'java.lang' without JVM"
    RuntimeError, because the JVM was only started lazily by the first test.

    With pytest-xdist the controller process neither collects nor runs tests,
    so only the processes with ``dist == "no"`` (plain runs and xdist workers)
    start a JVM.  Workers are recognised by their ``workerinput`` attribute;
    in an xdist worker ``dist`` is forced to ``"no"``, but the controller keeps
    the user supplied value.
    """
    if getattr(session.config.option, "help", False):
        return
    if getattr(session.config.option, "collectonly", False):
        return
    is_worker = hasattr(session.config, "workerinput")
    if not is_worker and getattr(session.config.option, "dist", "no") != "no":
        return
    _start_jvm(session.config)


@pytest.fixture(scope="session")
def jvm_session(request):
    """Makes sure the JVM with the testing jars and options is running.

    Normally it was already started in pytest_sessionstart; this is the fallback
    for when this conftest was loaded too late for that hook to be called.
    """
    if not _jvm_started_by_conftest:
        _start_jvm(request.config)
