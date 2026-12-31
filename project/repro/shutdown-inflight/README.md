# shutdown-inflight

Reproducer for the crash and the hang when `shutdownJVM()` runs while daemon
Java threads are inside Python callbacks that convert arguments (JPype issue
#1761).  Not a CI test: it is probabilistic and needs a quiet machine.

## What it does

`conv3.py` starts six daemon Java threads that run a Python `Runnable`.  The
`Runnable` calls a Java method with an argument that needs a `@JConversion`.
The conversion sleeps (it releases and retakes the GIL), so every thread is
inside Python beneath JPype C++ frames.  The main thread waits until all six
are inside the conversion at the same moment, then calls
`jpype.shutdownJVM()`.

## Running it

    ./run.sh <venv-python> conv3.py 12

`<venv-python>` is the python of a disposable venv with the JPype build under
test.  Run at most 12 per pass.  Set `LOCK=/tmp/x.lock` to serialise each run with
other jobs (the path must be creatable); load changes the rates.

## Counting rule

| Kind | Meaning |
|---|---|
| CLEAN | prints `shutdown returned` and exits 0 |
| HANG | `shutdown returned` was never printed and faulthandler's 20 s timeout fired (or `timeout` ended the run, exit 124) |
| CRASH | exit code 139 (SIGSEGV), before or after `shutdown returned` |
| OTHER | anything else: a hang after `shutdown returned`, exit 3 (`conv3.py` never saw all six workers inside the conversion, so the run tested nothing), other signals such as SIGKILL (137); the exit codes are printed in the tally, read the log |

A run that printed `shutdown returned` is never a HANG: the shutdown hang is
the one this reproducer measures.  If `LOCK` is set but cannot be opened,
`run.sh` exits 2 before running anything.

## Negative controls (run these first)

    ./run.sh python3 control_clean.py 3   -> CLEAN=3
    ./run.sh python3 control_crash.py 3   -> CRASH=3
    ./run.sh python3 control_hang.py  1   -> HANG=1      (20 s)

Checked 2026-12-20 (3 runs each, one JVM at a time): all three read as shown.

## Rates seen (issue #1761, Linux/WSL2, Python 3.12, OpenJDK 25)

| Build | Runs | Clean | Crash | Hang |
|---|---|---|---|---|
| master `aca5e0df` | 25 | 0 | 18 | 7 |
| master plus the thread-park fix (#1762) | 12 | 3 | 2 | 7 |

Small samples on a shared machine, counted with an earlier classifier that
could count a run that printed `shutdown returned` as a hang.  Re-measure before relying on them.

## Known

- The crash is after `shutdown returned`, during interpreter finalization.
- `JP_PY_CATCH` (defined in `native/python/include/pyjp.h`) is a `catch (...)`
  that passes the exception to `PyJPModule_rethrow`, which turns C++
  exceptions into Python ones; it does not park the thread or rethrow a forced
  unwind.  An experiment that made every such site catch the forced unwind and
  park the thread did not lower the crash rate (6 of 25).
- gdb changes the timing and the crash disappears.  HotSpot raises deliberate
  SIGSEGVs for safepoint polls, which gdb stops on.
- The hang is in `_jpype.shutdown`, with and without #1762.

## holdsright_probe.py

Linux only (it passes `pthread_t` as `c_ulong` and loads symbols with `CDLL(None)`).

`python holdsright_probe.py` prints a JSON line of counts.  P3 is the number of raw threads without a
Python thread state that read a non-NULL current thread state while another thread held the GIL: about
99.9% of 20000 on CPython 3.8 and 3.10, and 0 on 3.12, 3.14 free-threaded and 3.15.  CPython 3.13 was not
measured.  P3 shows the bug that makes `JPContext::holdsRight()` compare the current state with the
thread's own state before 3.12.

P2 (the comparison) runs on a Python thread, so it does not show that the comparison fixes the case of a
thread with no Python state.  That case is correct by reasoning: `PyGILState_GetThisThreadState()` is NULL
for such a thread, and the test that the current state is non-NULL rules out NULL == NULL.
