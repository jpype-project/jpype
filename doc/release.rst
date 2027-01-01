:orphan:

Release cycle docs
==================

This project uses bump2version
  See https://medium.com/@williamhayes/versioning-using-bumpversion-4d13c914e9b8

To start a new cycle use:
  ``bumpversion patch``

To increment the build number during development:
  ``bumpversion build``

To release:
  ``bumpversion release``

Full process:
(first copy the checklist to an issue)

- [ ] Before starting: the downstream canary must be green on master, or
      every regression it reports triaged (``doc/canary.md``).  Run it if the
      last weekly run is older than the last change you are releasing:
      ``gh workflow run canary.yml --repo jpype-project/jpype --ref master``
      Releases originate from master only: the release branch carries the
      version, changelog and distribution changes and nothing else.  A code
      fix found during the release goes to master, and passes this gate again
      before it is released.
- [ ] Start from the release branch
      ``git checkout release``
- [ ] Make a new branch for the release cycle
      ``git checkout -b releases/{version}``
- [ ] Update release process to current
    - [ ] Merge the current master with the release
          ``git pull origin master``
    - [ ] Check the release build to see if it is up to date:
          ``.github/workflows/release.yml`` (runners, cibuildwheel versions)
          and ``[tool.cibuildwheel]`` in ``pyproject.toml`` (skips, test
          settings).  Look on https://devguide.python.org/versions/ to see
          what versions can be dropped; cibuildwheel selects the Python
          versions it supports.
    - [ ] Update jpype/pyproject.toml `required-python` line to match the current builds.
    - [ ] Review the pending news fragments in doc/changes
          ``towncrier build --draft --version next``
- [ ] Create a release candidate
    - [ ] Assemble the changelog and bump the version to release, in one commit.
        bumpversion reports the version it will bump to; towncrier writes
        the changelog section for it and removes the fragments; bumpversion
        then commits that together with the version bump::

            V=$(bumpversion --dry-run --list release | sed -n 's/^new_version=//p')
            towncrier build --yes --version "$V"
            bumpversion --allow-dirty release

        A pull request carrying this commit (e.g. merging the release back
        into master) edits doc/CHANGELOG.rst, so it needs the
        ``skip-changelog`` label to pass CI.  Other bumps do not touch the
        changelog.
    - [ ] Send the release to be evaluated
        ``git push``
    - [ ] Verify CI on GitHub Actions  ([CI](https://github.com/jpype-project/jpype/actions/workflows/build.yml))
- [ ] Build, test and publish the release (see `Release workflow`_ below)
    - [ ] On GitHub, Actions -> Release -> Run workflow: choose the branch
          ``releases/<version>`` and tick "publish".  Or
          ``gh workflow run release.yml --ref releases/<version> -f publish=true``.
    - [ ] When all wheels are built and tested, the "Publish to PyPI" job
          waits for approval in the ``pypi`` environment:
          Review deployments -> Approve.
    - [ ] Review the draft GitHub release ``v<version>`` the workflow created
          with all files attached, and publish it.  Publishing creates the
          tag.
- [ ] Advance the release pointer 
      ``git checkout release``
      ``git merge releases/<version>``
- [ ] Start master on a new cycle
  - Use a PR to pull release back to master
  - ``git checkout master``
  - ``git checkout -b cycle``
  - ``git merge release``
  - ``bumpversion patch``
  - Use PR to insert the cycle in master; merge it with a merge commit, not squashed, so that master contains the tagged release commit

**Last, update this document with any changes in process that were required.**


Release workflow
----------------

``.github/workflows/release.yml`` builds, tests and publishes the release.

- **sdist:** one job builds ``org.jpype.jar`` and the sdist, which ships
  the jar.  Building from the sdist needs no JDK or Ant.
- **Wheels:** cibuildwheel builds every wheel from that sdist and tests it
  with the full test suite of the sdist
  (``.github/scripts/run_wheel_tests.py``).  Settings shared by all builds
  are in ``[tool.cibuildwheel]`` in ``pyproject.toml``.  The workflow matrix
  only sets the architectures per runner and the cibuildwheel version: 4.x
  for current Pythons, 3.4.1 for CPython 3.8 and 3.13t, which cibuildwheel 4
  dropped.
- **Checks:** ``twine check --strict``, one version across all files, both
  architectures in each universal2 wheel; before uploading, the version must
  match the ``releases/<version>`` branch.
- **Publishing:** only for a manual run on a ``releases/*`` branch with
  "publish" ticked, after approval in the ``pypi`` environment.  The upload
  uses PyPI Trusted Publishing (no API token) and attaches attestations.
  Then the workflow drafts the GitHub release with the same files.

Pull requests into a ``releases/*`` branch build and test everything,
without publishing.  Pull requests against master don't run the workflow;
to test a change to the workflow, the test runner or ``[tool.cibuildwheel]``,
run it manually on the PR branch without "publish"
(``gh workflow run release.yml --ref <branch>``).

**One-time setup,** needed before the first publish: on pypi.org,
JPype1 -> Publishing has a GitHub publisher for owner ``jpype-project``,
repository ``jpype``, workflow ``release.yml``, environment ``pypi``; the
repository has an environment ``pypi`` with required reviewers, limited to
``releases/*`` branches.

**Re-uploading wheels** of a version already on PyPI (for example a broken
platform): run the workflow with "publish", a ``build_tag`` (``1``, then
``2``, ...) and ``only`` set to the cibuildwheel identifiers to rebuild,
e.g. ``*-macosx_*``.  Files already on PyPI, at least the sdist, are kept;
the new wheels are added to PyPI and to the existing GitHub release.

**Extra platforms:** ``extra_platforms`` (``musl``, ``exotic`` or ``all``)
also builds musllinux x86_64/aarch64 wheels (full test suite) and
manylinux ppc64le/s390x wheels (under QEMU, smoke test only).  They are
test builds: their artifacts are named ``extra-*`` and are never uploaded.
Each Python gets a job of its own; pull requests build the oldest and
newest Python only.


musllinux wheels
----------------

**Status:** not published.  No jpype1 release on PyPI has ever included a
musllinux wheel (checked against all releases up to 1.7.1), so users of
Alpine and other musl based distributions build from the source
distribution.  Building them in ``release.yml`` (``extra_platforms: musl``
or ``all``) is a test build; the workflow never uploads them, so leaving
them out is not a regression.

**How they are built.**  cibuildwheel uses the
``quay.io/pypa/musllinux_1_2_*`` images (Alpine based; ``musllinux_1_1``
reached end of life on 2024-11-01).  The ``*-musllinux_*`` override in
``[tool.cibuildwheel]`` installs ``openjdk11-jdk`` (falling back to
``openjdk17-jdk``) and ``apache-ant`` with ``apk``, and sets
``LD_LIBRARY_PATH`` to the JDK's ``lib/server`` directory, which musl needs
to find ``libjvm.so`` (see the Alpine notes in ``doc/install.rst``).

**C++ runtime.**  The auditwheel musllinux policy only treats ``libc`` and
``libz`` as system libraries, so by default ``auditwheel repair`` copies
``libstdc++`` and ``libgcc_s`` into the wheel under hashed names.  The JVM's
``libjvm.so`` loads the system copies, which would put two C++ runtimes
(and two unwinders) in one process.  JPype has seen a SIGSEGV during
exception unwinding before, so the musllinux override's
``repair-wheel-command`` passes ``--exclude libstdc++.so.6 --exclude
libgcc_s.so.1`` instead.  The
wheel then links against the system runtime, just as the manylinux wheels
do.  Consequences:

- The wheel is not strictly self-contained, as the musllinux policy expects.
  The library is present on any Alpine system with a JDK installed, since the
  JDK package depends on it.
- The wheel is compiled with the image's native GCC (GCC 14 for Alpine 3.22),
  so it most likely needs the ``libstdc++`` of Alpine 3.21 or newer.  On older
  systems the import fails with a symbol-version error rather than crashing.
  Check the required ``GLIBCXX_*`` versions with ``readelf -V _jpype.so``
  before publishing.

**Gate before publishing musllinux wheels:**

- [ ] The musllinux jobs of the release workflow pass on x86_64 and
      aarch64.  They run the full test suite with the built wheel; the
      skips listed in ``run_wheel_tests.py`` for musl are resolved or
      accepted.
- [ ] The minimum Alpine version is checked as above and stated in the
      changelog and in ``doc/install.rst``.
- [ ] The maintainers agree to support the platform long term (see the note
      that the Azure pipeline had above its musllinux jobs: "Consider adding
      these after we have the reverse bridge.  I don't want to promise
      something I can't deliver long term.").
