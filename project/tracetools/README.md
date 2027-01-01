# tracetools

Helpers for reading the output of a JPype tracing build (`ENABLE_TRACING=ON`,
then `_jpype.trace(5)` or similar; the trace goes to stderr).

Event line format, one per line:

    <thread> <seconds> <depth> <kind> <indent><name> [id=<ptr>] [k=v ...] [msg=<text>]

kind is E enter, X exit, R error exit, J JNI, P Python object, L lock, N note.

`trace_summary.py` (standard library only; plain or .gz input; lines that are
not trace events are ignored):

    python3 trace_summary.py run.err            # per thread: events, enter/exit
                                                # balance, open call stack, last N
    python3 trace_summary.py -n 20 run.err.gz   # last 20 events per thread
    python3 trace_summary.py --runs a.err b.err # one line per file: threads, threads
                                                # with open calls, innermost open
                                                # function of each

Test (the sample is a trimmed trace of an 8-thread run):

    cd project/tracetools && python3 -m unittest test_trace_summary

A truncated or damaged .gz keeps what could be read, prints a line on stderr and
marks the report with `truncated=1`. A final line without a newline, and a trace
line with other output written in front of it, count as unparsed lines.
