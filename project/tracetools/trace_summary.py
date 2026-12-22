#!/usr/bin/env python3
"""Summarize JPype trace files (stderr captures, plain or .gz).

Event line format (see the Tracing section of the developer guide):

    <thread> <seconds> <depth> <kind> <indent><name> [id=<ptr>] [k=v ...] [msg=<text>]

Lines that are not trace events (JVM or Python messages) are ignored.
"""
import argparse
import collections
import gzip
import re
import sys

EVENT = re.compile(r"^(\d+) (\d+\.\d+) (\d+) ([EXRJPLN]) +(\S+)(.*)$")
LOOKS = re.compile(r"^\d+ \d+\.\d+ \d+ ")
# a trace line with other output written in front of it
GLUED = re.compile(r"\d+ \d+\.\d{6} \d+ [EXRJPLN] ")
ESCAPES = {"n": "\n", "r": "\r", "\\": "\\"}


def unescape(text):
    """Undo the tracer's escaping of msg= text (backslash, newline, CR)."""
    return re.sub(r"\\(.)", lambda m: ESCAPES.get(m.group(1), m.group(0)), text)


class Thread:
    def __init__(self, tid):
        self.tid = tid
        self.count = 0
        self.balance = 0
        self.stack = []
        self.depths = []             # depth of each open frame in stack
        self.negative = 0            # exits with no matching enter
        self.first_negative = None   # line number
        self.last = None             # deque of recent events

    def add(self, lineno, ev, keep):
        self.count += 1
        if self.last is None:
            self.last = collections.deque(maxlen=keep)
        self.last.append(ev)
        if ev["kind"] == "E":
            self.stack.append(ev["name"])
            self.depths.append(ev["depth"])
            self.balance += 1
        elif ev["kind"] in "XR":
            self.balance -= 1
            # Match the enter at the same depth; frames above it lost their
            # exit (tracing was switched off meanwhile) and are dropped.
            # With no such enter the stack is left alone.
            for i in range(len(self.depths) - 1, -1, -1):
                if self.depths[i] == ev["depth"]:
                    del self.stack[i:]
                    del self.depths[i:]
                    break
            else:
                self.negative += 1
                if self.first_negative is None:
                    self.first_negative = lineno


def parse_event(line):
    m = EVENT.match(line)
    if not m:
        return None
    tid, secs, depth, kind, name, rest = m.groups()
    rest = rest.strip()
    msg = None
    if rest.startswith("msg="):
        msg = unescape(rest[4:])
    elif " msg=" in rest:
        msg = unescape(rest.split(" msg=", 1)[1])
    return {"thread": int(tid), "secs": float(secs), "depth": int(depth),
            "kind": kind, "name": name, "rest": rest, "msg": msg, "text": line}


def open_file(path):
    if path.endswith(".gz"):
        return gzip.open(path, "rt", errors="replace")
    return open(path, errors="replace")


def read_trace(path, keep=8):
    """Return (threads, unparsed trace-looking lines, ignored lines, truncated).

    A damaged or cut-off file (bad gzip data, premature end) keeps what was
    read so far and sets truncated.  A final line without a newline is
    incomplete (the tracer always ends a line with one) and counts as unparsed.
    """
    threads = {}
    unparsed = ignored = 0
    truncated = False
    lineno = 0
    try:
        with open_file(path) as f:
            for lineno, line in enumerate(f, 1):
                complete = line.endswith("\n")
                line = line.rstrip("\n")
                ev = parse_event(line) if complete else None
                if ev is None:
                    if LOOKS.match(line) or GLUED.search(line):
                        unparsed += 1
                    else:
                        ignored += 1
                    continue
                t = threads.get(ev["thread"])
                if t is None:
                    t = threads[ev["thread"]] = Thread(ev["thread"])
                t.add(lineno, ev, keep)
    except (EOFError, OSError, gzip.BadGzipFile) as e:
        truncated = True
        print("trace_summary: %s: read stopped after line %d: %s: %s"
              % (path, lineno, type(e).__name__, e), file=sys.stderr)
    return threads, unparsed, ignored, truncated


def report(path, keep):
    threads, unparsed, ignored, truncated = read_trace(path, keep)
    print("== %s: threads=%d unparsed_trace_lines=%d ignored_lines=%d%s"
          % (path, len(threads), unparsed, ignored, " truncated=1" if truncated else ""))
    for tid in sorted(threads):
        t = threads[tid]
        neg = "" if t.first_negative is None else " first_negative_at_line=%d" % t.first_negative
        print("thread %d: events=%d balance=%d%s" % (tid, t.count, t.balance, neg))
        print("  open stack (outer..inner): %s" % (" > ".join(t.stack) or "(none)"))
        for ev in t.last or ():
            print("  %.6f %s %s %s" % (ev["secs"], ev["kind"], ev["name"], ev["rest"]))


def run_line(path):
    threads, unparsed, _, truncated = read_trace(path, 1)
    stuck = [t for t in threads.values() if t.stack]
    inner = ", ".join("T%d:%s" % (t.tid, t.stack[-1]) for t in sorted(stuck, key=lambda x: x.tid))
    return "%s threads=%d open=%d unparsed=%d%s %s" % (
        path, len(threads), len(stuck), unparsed, " truncated=1" if truncated else "", inner)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("-n", type=int, default=8, help="last N events per thread (default 8)")
    ap.add_argument("--runs", action="store_true", help="one line per file")
    a = ap.parse_args(argv)
    for p in a.files:
        if a.runs:
            print(run_line(p))
        else:
            report(p, a.n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
