"""Compare a downstream suite's results on released JPype and on this build.

Only tests that pass on the release and fail on this build fail the job,
along with runs that crash or time out on this build but not on the release.
Failures both share are the downstream project's own and are only counted.
Other changes (tests that now pass, are newly skipped, or were expected to
fail) are listed but don't fail the job.

The job also fails when the comparison would mean nothing: this build runs
the same JPype version as the baseline (the wheel wasn't installed), or a
baseline run left no results.

Usage: compare.py <project> <baseline dir> <canary dir>
Writes a Markdown summary to $GITHUB_STEP_SUMMARY and exits 1 on any
regression or inconclusive comparison.
"""
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

TIMED_OUT = (124, 137)   # timeout; timeout's KILL (or any other SIGKILL)
LISTED = 20              # entries shown per list of informational changes


def outcomes(path):
    """Map test id to 'pass', 'fail', 'skip' or 'xfail' for one JUnit file."""
    result = {}
    for case in ET.parse(path).iter("testcase"):
        key = "%s::%s" % (case.get("classname"), case.get("name"))
        skipped = case.find("skipped")
        if case.find("failure") is not None or case.find("error") is not None:
            result[key] = "fail"
        elif skipped is not None:
            # pytest writes an expected failure as a skip of type pytest.xfail
            result[key] = "xfail" if skipped.get("type") == "pytest.xfail" else "skip"
        else:
            result[key] = "pass"
    return result


def load(root):
    root = Path(root)
    codes = {}
    codes_file = root / "codes.txt"
    if codes_file.exists():
        for line in codes_file.read_text().splitlines():
            name, code = line.rsplit(" ", 1)
            codes[name] = int(code)
    runs = {}
    for name in codes:
        xml = root / (name + ".xml")
        runs[name] = outcomes(xml) if xml.exists() else None
    version_file = root / "version.txt"
    version = version_file.read_text().strip() if version_file.exists() else None
    return version, codes, runs


def describe(code, has_results):
    if code in TIMED_OUT:
        return "timed out or killed (exit %s)" % code
    if has_results:
        return "crashed after the tests ran (exit %s)" % code
    return "crashed (exit %s)" % code


def main(project, base_dir, canary_dir):
    base_version, base_codes, base_runs = load(base_dir)
    canary_version, canary_codes, canary_runs = load(canary_dir)
    lines = ["## %s canary" % project, "",
             "Baseline: %s; this build: %s" % (base_version, canary_version), ""]

    inconclusive = []
    if not base_version or not canary_version:
        inconclusive.append("a run did not report its JPype version")
    elif base_version == canary_version:
        inconclusive.append("this build ran the baseline's JPype (%s); the wheel was not used"
                            % canary_version)
    for name, base in base_runs.items():
        if base is None:
            inconclusive.append("baseline run `%s` left no results (exit %s)"
                                % (name, base_codes.get(name)))
    for name in base_runs:
        if name not in canary_runs:
            inconclusive.append("run `%s` is missing on this build" % name)

    regressions = []
    changes = {"now pass": [], "newly skipped": [],
               "was skipped or expected to fail, now fails": [],
               "run only on this build": []}
    shared = 0
    for name, base in base_runs.items():
        if base is None or name not in canary_runs:
            continue
        canary = canary_runs[name]
        base_code = base_codes.get(name, 0)
        code = canary_codes.get(name, 0)
        passed = [key for key, outcome in sorted(base.items()) if outcome == "pass"]
        if canary is None:
            # No results at all: everything that passed on the baseline is lost.
            if passed:
                regressions.append("| %s | all %d tests passing on the baseline | %s |"
                                   % (name, len(passed), describe(code, False)))
            continue
        if code >= 128 and base_code < 128:
            # The tests ran and reported; the process died afterwards.
            regressions.append("| %s | the whole run | %s |" % (name, describe(code, True)))
        for key, before in sorted(base.items()):
            now = canary.get(key, "missing")
            if before == "pass" and now in ("fail", "missing"):
                regressions.append("| %s | `%s` | %s |" % (name, key, now))
            elif before == "fail" and now == "fail":
                shared += 1
            elif before in ("fail", "skip", "xfail") and now == "pass":
                changes["now pass"].append("%s `%s`" % (name, key))
            elif before == "pass" and now in ("skip", "xfail"):
                changes["newly skipped"].append("%s `%s`" % (name, key))
            elif before in ("skip", "xfail") and now == "fail":
                changes["was skipped or expected to fail, now fails"].append("%s `%s`" % (name, key))
    for name in canary_runs:
        if name not in base_runs:
            changes["run only on this build"].append("`%s`" % name)

    if inconclusive:
        lines += ["**Inconclusive:**", ""] + ["- " + reason for reason in inconclusive] + [""]
    if regressions:
        lines += ["**Passing on the release, failing on this build:**", "",
                  "| Run | Test | On this build |", "|---|---|---|"] + regressions
    elif not inconclusive:
        lines.append("No regressions: everything that passes on the release passes on this build.")
    lines += ["", "Failing on both (not reported): %d" % shared]
    for title, entries in changes.items():
        if entries:
            lines += ["", "Other changes, %s (%d, not failing the job):" % (title, len(entries)), ""]
            lines += ["- " + entry for entry in entries[:LISTED]]
            if len(entries) > LISTED:
                lines.append("- ... and %d more" % (len(entries) - LISTED))
    text = "\n".join(lines) + "\n"
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(text)
    return 1 if regressions or inconclusive else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3]))
