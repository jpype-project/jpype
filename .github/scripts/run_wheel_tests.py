"""Test an installed JPype wheel against the test suite of its sdist.

The release workflow builds every wheel from the sdist with cibuildwheel,
which then installs the wheel and runs this script from a temporary
directory, with the unpacked sdist as the only argument (test-command in
[tool.cibuildwheel], pyproject.toml)::

    python {project}/.github/scripts/run_wheel_tests.py {project} [--smoke-only]

Needs java, javac and ant on PATH.  On the first call it builds the Java
test harness (test/classes) and fetches the test jars with ivy (lib/) in
the unpacked sdist; later calls in the same job reuse them.
"""
import importlib
import importlib.util
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import sysconfig
import time
import urllib.request

IVY = "https://repo1.maven.org/maven2/org/apache/ivy/ivy/2.5.3/ivy-2.5.3.jar"
SMOKE = """
import jpype
import jpype.imports
jpype.startJVM()
from java.lang import Integer, NumberFormatException, String
try:
    Integer.parseInt("not a number")
except NumberFormatException:
    pass
else:
    raise SystemExit("expected NumberFormatException")
assert str(String("ok").toUpperCase()) == "OK"
print("JVM start and exception round trip OK")
"""

project = pathlib.Path(sys.argv[1]).resolve()

# The x86_64 half of a universal2 wheel runs under Rosetta on the arm64 Mac
# runner and can't load an arm64 libjvm; the workflow installs an x86_64 JDK
# as well.
if sys.platform == "darwin" and platform.machine() == "x86_64":
    jdk = os.environ.get("JAVA_HOME_11_X64")
    if jdk:
        os.environ["JAVA_HOME"] = jdk
        os.environ["PATH"] = os.path.join(jdk, "bin") + os.pathsep + os.environ["PATH"]
print("JAVA_HOME:", os.environ.get("JAVA_HOME"), "machine:", platform.machine(), flush=True)


def run(*args, cwd=None):
    print("+", " ".join(map(str, args)), flush=True)
    return subprocess.call([str(a) for a in args], cwd=cwd)


def tool(name):
    path = shutil.which(name)
    if path is None:
        sys.exit(f"{name} not found on PATH")
    return path


# The wheel, not the sdist, must be under test, and it must ship the jar
# from the sdist.
spec = importlib.util.find_spec("jpype")
origin = pathlib.Path(spec.origin).resolve() if spec and spec.origin else None
if origin is None or project in origin.parents:
    sys.exit(f"jpype is not imported from the installed wheel: {spec}")
site = origin.parent.parent
if not (site / "org.jpype.jar").is_file():
    sys.exit(f"org.jpype.jar is missing from the wheel (looked in {site})")
print("testing", origin.parent, flush=True)

if run(sys.executable, "-c", SMOKE):
    sys.exit("smoke test failed")
if "--smoke-only" in sys.argv[2:]:
    # ppc64le and s390x run under QEMU, too slow for the full suite.
    sys.exit(0)

if not (project / "test" / "classes").is_dir():
    if run(tool("ant"), "-f", project / "test" / "build.xml"):
        sys.exit("building the test harness failed")

lib = project / "lib"


def have_jars():
    return any(p.name != "ivy.jar" for p in lib.glob("*.jar"))


# The jars from the CI cache, restored on the host by release.yml.  In a
# Linux build container the host's file system is mounted at /host.
cached = os.environ.get("JPYPE_TEST_JARS")
if cached and not have_jars():
    for d in (pathlib.Path(cached), pathlib.Path("/host" + cached)):
        jars = [p for p in d.glob("*.jar") if not p.name.startswith("ivy-")]
        if jars:
            lib.mkdir(exist_ok=True)
            for p in jars:
                shutil.copy(p, lib)
            print(f"test jars from the CI cache: {len(jars)} in {d}", flush=True)
            break


# Maven Central is the one network dependency of the tests; retry a hiccup.
if not have_jars():
    lib.mkdir(exist_ok=True)
    for attempt in range(3):
        if attempt:
            print("fetching the test jars failed, retrying in 30 s", flush=True)
            time.sleep(30)
        try:
            if not (lib / "ivy.jar").is_file():
                print("+ download", IVY, flush=True)
                urllib.request.urlretrieve(IVY, lib / "ivy.jar")
        except OSError as e:
            print("download failed:", e, flush=True)
            continue
        run(tool("java"), "-jar", lib / "ivy.jar", "-ivy", "ivy.xml", "-retrieve",
            "lib/[artifact]-[revision](-[classifier]).[ext]", cwd=project)
        if have_jars():
            break
    else:
        sys.exit("fetching the test jars with ivy failed")

# Optional test dependencies (numpy, pandas, polars, ...) have no wheels
# for some targets (i686, new or free-threaded Pythons).  Never build them
# from source here; their tests skip when the module is missing.
reqs = [line.strip() for line in
        (project / "test-requirements.txt").read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")]
for req in reqs:
    if run(sys.executable, "-m", "pip", "install", "--only-binary", ":all:", req):
        print(f"::warning::Could not install {req}; its tests will skip", flush=True)

importlib.invalidate_caches()
# -p no:faulthandler: as in [tool.pytest] in pyproject.toml, which the pytest
# 8 of cp38/cp39 doesn't read (the plugin's handler breaks JVM shutdown).
args = [sys.executable, "-m", "pytest", project / "test" / "jpypetest",
        "--checkjni", "-p", "no:cacheprovider", "-p", "no:faulthandler"]
tests = project / "test" / "jpypetest"
musl = "musl" in (sysconfig.get_config_var("HOST_GNU_TYPE") or "")
no_sqlite = None
if sys.platform == "darwin" and platform.machine() == "arm64":
    # The sqlite-jdbc pinned in ivy.xml (3.27.2.1) has no native library for
    # macOS arm64; the x86_64 half under Rosetta runs these tests.
    no_sqlite = "has no macOS arm64 library"
elif musl and platform.machine() == "x86_64":
    # Its Linux x86_64 library is built for glibc and segfaults on musl
    # (test_sql_sqlite.py testFloat); pytest-xdist then hangs.
    no_sqlite = "segfaults on musl x86_64"
if no_sqlite:
    for f in sorted(tests.glob("test_*.py")):
        if "jdbc:sqlite" in f.read_text(encoding="utf-8"):
            print(f"::warning::Skipping {f.name}: sqlite-jdbc from ivy.xml "
                  f"{no_sqlite}", flush=True)
            args += ["--ignore", f]
deselect = []
if sysconfig.get_config_var("Py_GIL_DISABLED"):
    # Known to fail on free-threaded Python; fixed with the free-threading
    # work in 1.9 (#1515).
    print("::warning::Deselecting the GC memory trigger test on free-threaded "
          "Python (known failure)", flush=True)
    deselect.append("testGrowthRunsJavaCollection")
if musl:
    # musl starts threads with a 128 KiB stack, which a JDBC connect from a
    # ThreadPoolExecutor thread can overflow (java.lang.StackOverflowError);
    # on Alpine, raise it with threading.stack_size().
    print("::warning::Deselecting the thread pool JDBC test on musl "
          "(small default thread stack)", flush=True)
    deselect.append("test_concurrent_futures_separate_connections")
if deselect:
    # pytest takes only the last -k, so join them.
    args += ["-k", " and ".join(f"not {name}" for name in deselect)]
if importlib.util.find_spec("xdist") is not None:
    args += ["-n", "2", "--dist", "loadfile"]
sys.exit(run(*args))
