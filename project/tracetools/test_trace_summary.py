import contextlib
import gzip
import io
import os
import tempfile
import unittest

import trace_summary

SAMPLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_trace.txt")
INNER = ["PyJPMethod_call", "JPMethodDispatch::invoke",
         "JPMethodDispatch::findOverload", "JPMethod::matches"]


class TraceSummaryTest(unittest.TestCase):
    def setUp(self):
        self.threads, self.unparsed, self.ignored, self.truncated = trace_summary.read_trace(SAMPLE, 3)

    def test_counts(self):
        self.assertEqual(sorted(self.threads), [2, 3, 4])
        self.assertEqual(self.unparsed, 0)
        self.assertEqual(self.ignored, 1)  # the interleaved JVM message
        self.assertEqual([self.threads[t].count for t in (2, 3, 4)], [40, 30, 12])

    def test_balance(self):
        self.assertEqual([self.threads[t].balance for t in (2, 3, 4)], [4, 4, 0])
        self.assertTrue(all(t.first_negative is None for t in self.threads.values()))

    def test_innermost_open_call(self):
        self.assertEqual(self.threads[2].stack, INNER)
        self.assertEqual(self.threads[3].stack, INNER)
        self.assertEqual(self.threads[4].stack, [])

    def test_last_n(self):
        last = [e["name"] for e in self.threads[3].last]
        self.assertEqual(len(last), 3)
        self.assertEqual(last, ["JPMethod::matches"] * 3)
        self.assertEqual(self.threads[4].last[-1]["kind"], "X")

    def test_negative_balance(self):
        t = trace_summary.Thread(1)
        t.add(5, trace_summary.parse_event("1 0.1 0 X f"), 2)
        self.assertEqual((t.balance, t.first_negative), (-1, 5))

    def test_runs_line(self):
        line = trace_summary.run_line(SAMPLE)
        self.assertIn("threads=3 open=2", line)
        self.assertIn("T2:JPMethod::matches, T3:JPMethod::matches", line)


class ParserEdgeCases(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def write(self, name, data, gz=False):
        path = os.path.join(self.dir.name, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def read(self, path):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            result = trace_summary.read_trace(path, 4)
        return result, err.getvalue()

    def test_truncated_gzip(self):
        with open(SAMPLE, "rb") as f:
            raw = f.read() * 40
        packed = gzip.compress(raw)
        path = self.write("cut.gz", packed[:len(packed) * 2 // 3])
        (threads, unparsed, ignored, truncated), err = self.read(path)
        self.assertTrue(truncated)
        self.assertIn("read stopped", err)
        self.assertTrue(threads)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            trace_summary.report(path, 2)
        self.assertIn("truncated=1", out.getvalue())

    def test_complete_gzip_not_truncated(self):
        with open(SAMPLE, "rb") as f:
            path = self.write("ok.gz", gzip.compress(f.read()))
        (threads, unparsed, ignored, truncated), err = self.read(path)
        self.assertFalse(truncated)
        self.assertEqual(err, "")

    def test_last_line_cut(self):
        data = b"1 0.100000 0 E fn\n1 0.200000 1 E   inner\n1 0.300000 1 X   inn"
        (threads, unparsed, ignored, truncated), _ = self.read(self.write("cut.txt", data))
        self.assertEqual(unparsed, 1)           # not taken as an exit
        self.assertEqual(threads[1].stack, ["fn", "inner"])
        data = b"1 0.100000 0 E fn\n1 0.300000 0 X "
        (threads, unparsed, ignored, truncated), _ = self.read(self.write("cut2.txt", data))
        self.assertEqual((unparsed, threads[1].stack), (1, ["fn"]))

    def test_glued_prefix(self):
        data = (b"1 0.100000 0 E fn\n"
                b"JVM warning1 0.200000 1 E   inner\n"
                b"1 0.300000 0 X fn\n")
        (threads, unparsed, ignored, truncated), _ = self.read(self.write("g.txt", data))
        self.assertEqual((unparsed, ignored), (1, 0))
        self.assertEqual(threads[1].count, 2)
        self.assertEqual(threads[1].stack, [])

    def test_R_lines(self):
        data = (b"1 0.1 0 E fn\n1 0.2 1 E   inner\n"
                b"1 0.3 1 R   inner msg=bad\\nthing\n1 0.4 0 R fn msg=x\n")
        # the timestamps have 6 decimals in real traces; the grammar needs \d+.\d+
        (threads, unparsed, ignored, truncated), _ = self.read(self.write("r.txt", data))
        t = threads[1]
        self.assertEqual((t.balance, t.stack, t.negative), (0, [], 0))
        self.assertEqual(t.last[-1]["kind"], "R")

    def test_other_kinds(self):
        data = (b"1 0.1 0 E fn\n1 0.2 1 J   NewObject id=0x1\n"
                b"1 0.3 1 P   obj id=0x2 refs=3 type=str\n"
                b"1 0.4 1 L   lock id=0x3\n1 0.5 1 N   fn msg=hello\n"
                b"1 0.6 1 J   Call phase=open\n1 0.7 1 J   Call phase=close\n")
        (threads, unparsed, ignored, truncated), _ = self.read(self.write("k.txt", data))
        t = threads[1]
        self.assertEqual((unparsed, t.count, t.balance, t.stack), (0, 7, 1, ["fn"]))
        self.assertEqual([e["kind"] for e in t.last], ["L", "N", "J", "J"])
        self.assertEqual(t.last[-3]["msg"], "hello")

    def test_exit_matched_by_depth(self):
        # tracing was off for the exits of "b" and "c": the exit of "a" at
        # depth 0 must close "a", not "c"
        data = (b"1 0.1 0 E a\n1 0.2 1 E   b\n1 0.3 2 E     c\n"
                b"1 0.4 0 X a\n")
        (threads, *_), _ = self.read(self.write("d.txt", data))
        self.assertEqual(threads[1].stack, [])
        # an exit with no enter at that depth leaves the stack alone
        data = b"1 0.1 1 E   b\n1 0.2 0 X a\n1 0.3 1 X   b\n"
        (threads, *_), _ = self.read(self.write("e.txt", data))
        t = threads[1]
        self.assertEqual((t.stack, t.negative, t.first_negative), ([], 1, 2))
        data = b"1 0.1 1 E   b\n1 0.2 0 X a\n"
        (threads, *_), _ = self.read(self.write("f.txt", data))
        self.assertEqual(threads[1].stack, ["b"])

    def test_backslash_escape(self):
        # a literal backslash then n is written as \\n, a newline as \n
        data = b"1 0.1 0 N fn msg=a\\\\nb\\nc\\\\\n"
        (threads, *_), _ = self.read(self.write("b.txt", data))
        self.assertEqual(threads[1].last[0]["msg"], "a\\nb\nc\\")
        self.assertEqual(trace_summary.unescape("x\\\\ny"), "x\\ny")


if __name__ == "__main__":
    unittest.main()
