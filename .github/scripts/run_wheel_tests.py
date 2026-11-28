"""Test an installed JPype wheel: smoke test, then the full test suite.

cibuildwheel runs this after installing each wheel (CIBW_TEST_COMMAND),
from a temporary directory, with the source tree as the only argument.
The test harness (test/classes, test/jars) and the ivy jars (lib/) must
already be in the source tree; the release workflow builds them once.
"""
import importlib.util
import pathlib
import subprocess
import sys

project = pathlib.Path(sys.argv[1]).resolve()
here = pathlib.Path(__file__).resolve().parent


def run(*args):
    print("+", " ".join(map(str, args)), flush=True)
    return subprocess.call([str(a) for a in args])


# The wheel, not the source tree, must be under test.
spec = importlib.util.find_spec("jpype")
if spec is None or project in pathlib.Path(spec.origin).resolve().parents:
    sys.exit(f"jpype is not imported from the installed wheel: {spec}")

if run(sys.executable, here / "wheel_smoke_test.py"):
    sys.exit("smoke test failed")

# Optional test dependencies (numpy, pandas, polars, ...) have no wheels
# for some targets (i686, new or free-threaded Pythons).  Never build them
# from source here; their tests skip when the module is missing.
reqs = [line.strip() for line in
        (project / "test-requirements.txt").read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")]
for req in reqs:
    if run(sys.executable, "-m", "pip", "install", "--only-binary", ":all:", req):
        print(f"::warning::Could not install {req}; its tests will skip", flush=True)

for needed in ("test/classes", "lib"):
    if not (project / needed).is_dir():
        sys.exit(f"missing {needed} in {project}")

importlib.invalidate_caches()
args = [sys.executable, "-m", "pytest", project / "test" / "jpypetest",
        "--checkjni", "-p", "no:cacheprovider"]
if importlib.util.find_spec("xdist") is not None:
    args += ["-n", "2", "--dist", "loadfile"]
sys.exit(run(*args))
