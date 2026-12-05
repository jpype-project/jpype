# Downstream canary

The downstream canary runs the test suites of projects that depend on JPype
against a JPype build, and against the JPype release each project pins.  It
finds regressions that JPype's own suite misses, before they ship.  It was
proposed in jpype-project/jpype#1680.

This file tells maintainers, and AI assistants working for them, how to run
it, how to read it, and what to do with a finding.  It is not part of the
Sphinx documentation.

## What it reports

`.github/workflows/canary.yml` runs, for each project:

1. A JPype wheel built from the ref being tested.
2. The project's own test suite, in the project's own CI image, twice: on the
   JPype release the project pins (the baseline), and with the wheel from
   step 1 installed over it.
3. `.github/canary/compare.py`, which fails the job for:
   - tests that **pass on the baseline and fail on this build**;
   - runs that crash or time out on this build but not on the baseline (each
     test run has a time limit: 10 minutes for the main suite, 2 to 5 for the
     others);
   - an **inconclusive** comparison: this build ran the baseline's JPype
     version (the wheel was not installed), or a baseline run left no
     results.  Setup steps (installing the project, the wheel, its data)
     stop the job when they fail.

   Tests that fail on both are the project's own problem and are only
   counted.  Other changes are listed without failing the job: tests that now
   pass, tests newly skipped, and tests that were skipped or expected to fail
   and now fail (for example a strict expected failure that JPype now
   satisfies).

The run summary lists all of this; the `<project>-results` artifact has the
JUnit files and exit codes of both runs.  Nothing is filed anywhere
automatically.

## When it runs

| Trigger | What it tests |
|---|---|
| Weekly schedule | master |
| `gh workflow run canary.yml --repo jpype-project/jpype --ref <branch>` | Any branch, on demand |

**The canary is a gate before a release is started,** not part of the
release: release branches are pushed many times while bugs are shaken out, so
it does not run on them.  Before creating `releases/<version>`, the canary
must be green on master, or each regression it reports must be fixed or
knowingly accepted.  Releases originate from master only, and a release
branch carries only version, changelog and distribution changes, so the gate
covers all code that is released.  See the first item of the checklist in
`doc/release.rst`.

## Running it before a release

1. Use the last weekly run on master if nothing being released has changed
   since; otherwise start one:

   ```
   gh workflow run canary.yml --repo jpype-project/jpype --ref master
   gh run list --repo jpype-project/jpype --workflow canary.yml --branch master --limit 1
   gh run watch <run id> --repo jpype-project/jpype
   ```

2. Read the summary of each project job (`gh run view <run id> --log-failed`
   shows the comparison step's output).  An inconclusive result means the
   canary did not test anything; fix the cause and run it again.  Download the results if you need
   the failure details:

   ```
   gh run download <run id> --repo jpype-project/jpype -n orekit-results
   ```

3. Triage every reported regression as below.  Do not start a release with
   an untriaged canary regression.

## Triaging a finding

1. **Reproduce it without the downstream project.**  Reduce the failing
   test to a few lines that use only JPype and the JDK.  If you can't, find
   out why before going further: a flaky test, network access, or data
   files are not JPype regressions.
2. **Search JPype's issues and pull requests** for the cause.  If it is
   already known, add the downstream evidence (project, test name, minimal
   repro) to that issue.  Otherwise file a JPype issue with the minimal repro.
   It is a JPype bug; fix it in JPype and add the minimal repro to JPype's
   own test suite, so the canary is not the only thing that catches it.
3. **If the cause is in the downstream project,** or the result is a
   behaviour change its maintainers should know about (for example a test
   marked as an expected failure that now passes), do **not** file it on
   their tracker.  Stage it as a comment on the project's record (see the
   table below).  The "other changes" list is where such notes usually come
   from.  The project's maintainer follows the record and asks for
   anything they want upstreamed to them.
4. **Limits agreed with downstream maintainers** for anything upstreamed to
   them: one problem per issue, each with a minimal reproducer; an issue
   first, and a pull request only if they ask for one, with one fix per pull
   request; no more than 5 of our issues open on their tracker at a time.
   Never open issues or pull requests on a downstream project without the
   maintainer asking for it.

## Projects

| Project | Source | Suite | Contact | Record |
|---|---|---|---|---|
| orekit_jpype | https://gitlab.orekit.org/orekit/orekit_jpype | `test/` without and with orekit-data, then each `tests-jvm/` file in its own process (`.github/canary/run_orekit.sh`); Python 3.12 only | petrushy (agreed in #1680) | Thrameos/jpype#68, kept by Thrameos |

A record is where findings for that project are staged; the contact follows
it and asks there for anything they want upstreamed.

## Adding a project

1. **Check it's worth running.**  Its suite should exercise JPype in ways
   JPype's own suite does not.  Build JPype with instrumentation in a
   disposable venv (`--config-settings=cmake.define.ENABLE_COVERAGE=ON`), run
   the project's suite against it, and look for lines it reaches that JPype's
   own suite misses.  Its maintainers should agree to it.
2. **Add a run script** `.github/canary/run_<project>.sh` that reproduces the
   project's own CI test commands, records JUnit XML and the exit code of
   each run in `$GITHUB_WORKSPACE/results/<label>/`, and installs the JPype
   wheel over the pinned release when one is given.
3. **Add a job** to `canary.yml` using the project's own CI image, and call
   `compare.py <project> results/baseline results/canary`.
4. **Add a row** to the table above, and open a record for its findings.
