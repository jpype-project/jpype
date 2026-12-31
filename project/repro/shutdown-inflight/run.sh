#!/bin/bash
# Usage: run.sh <python> <script> <runs>        e.g.  run.sh /tmp/venv/bin/python conv3.py 12
# Counts each run as CLEAN, CRASH, HANG or OTHER, and prints a tally.  Exits 0
# when the runs were made (read the tally); exits 2 on a usage or lock error.
# Set LOCK=<file> to serialise each run with other users of the machine; the
# file must be creatable, or run.sh stops before running anything.
#   CLEAN  prints "shutdown returned" and exits 0
#   HANG   shutdown did not return: faulthandler's 20 s timeout fired
#          ("Timeout (0:00:20)") or timeout(1) ended the run (exit 124), and
#          "shutdown returned" was never printed
#   CRASH  exit code 139 (SIGSEGV), with or without "shutdown returned"
#   OTHER  anything else, including a hang after "shutdown returned", exit 3
#          (conv3.py: the workers were never all inside the conversion, so the
#          run did not test anything) and other signals such as SIGKILL (137);
#          the exit codes are listed in the tally
# The classifier is only trusted after the three controls come out right:
#   run.sh python3 control_clean.py 3   -> CLEAN 3
#   run.sh python3 control_hang.py  1   -> HANG 1     (takes 20 s)
#   run.sh python3 control_crash.py 3   -> CRASH 3
if [ $# -lt 2 ]; then echo "usage: run.sh <python> <script> [runs]" >&2; exit 2; fi
py=$1; script=$2; n=${3:-12}; here=$(cd "$(dirname "$0")" && pwd)
clean=0; crash=0; hang=0; other=0; other_rc=""; log=${LOGDIR:-${TMPDIR:-/tmp}}/shutdown-inflight.$$.log
if [ -n "$LOCK" ] && ! ( exec 9>>"$LOCK" ) 2>/dev/null; then
  echo "run.sh: cannot open lock file '$LOCK'; nothing was run" >&2; exit 2
fi
: > "$log"
run1() { timeout 60 "$py" -I "$here/$script" > "$log.cur" 2>&1; echo $? > "$log.rc"; }
for i in $(seq 1 "$n"); do
  rm -f "$log.cur" "$log.rc"
  if [ -n "$LOCK" ]; then ( flock 9 && run1 ) 9>>"$LOCK"; else run1; fi
  if [ ! -s "$log.rc" ]; then echo "run.sh: run $i did not execute (lock failure?); stopping" >&2; exit 2; fi
  rc=$(cat "$log.rc"); out=$(cat "$log.cur")
  returned=0; echo "$out" | grep -q "shutdown returned" && returned=1
  timedout=0; if echo "$out" | grep -q "Timeout (0:00:20)" || [ "$rc" -eq 124 ]; then timedout=1; fi
  if   [ "$returned" -eq 0 ] && [ "$timedout" -eq 1 ];  then hang=$((hang+1));   kind=HANG
  elif [ "$rc" -eq 0 ] && [ "$returned" -eq 1 ];         then clean=$((clean+1)); kind=CLEAN
  elif [ "$rc" -eq 139 ];                                then crash=$((crash+1)); kind=CRASH
  else other=$((other+1)); other_rc="$other_rc $rc"; kind=OTHER; fi
  echo "run $i rc=$rc $kind" >> "$log"; echo "$out" | grep -v "^WARNING" | tail -3 >> "$log"
done
rm -f "$log.cur" "$log.rc"
msg="runs=$n CLEAN=$clean CRASH=$crash HANG=$hang OTHER=$other"
[ -n "$other_rc" ] && msg="$msg (OTHER exit codes:$other_rc)"
echo "$msg   (log: $log)"
