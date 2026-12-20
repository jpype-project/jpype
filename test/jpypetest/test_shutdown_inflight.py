# *****************************************************************************
#   Licensed under the Apache License, Version 2.0 (the "License");
#   you may not use this file except in compliance with the License.
#   You may obtain a copy of the License at
#
#       http://www.apache.org/licenses/LICENSE-2.0
#
#   Unless required by applicable law or agreed to in writing, software
#   distributed under the License is distributed on an "AS IS" BASIS,
#   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#   See the License for the specific language governing permissions and
#   limitations under the License.
#
#   See NOTICE file for details.
#
# *****************************************************************************
"""Shutting down while Java threads are running Python callbacks.

The callbacks are still running when shutdownJVM() returns.  When the
interpreter then finalizes, Python ends every thread that tries to take the GIL
again.  On Linux that is a forced unwind of the C++ stack, which must not run
the destructors of a call that has Java frames beneath it.  The process used to
crash with a segmentation fault at exit.
"""
import subprocess
import sys
import textwrap
import unittest

SCRIPT = textwrap.dedent("""
    import threading, time, jpype
    from jpype import JImplements, JOverride
    jpype.startJVM()
    Thread = jpype.JClass("java.lang.Thread")
    Executors = jpype.JClass("java.util.concurrent.Executors")
    started = threading.Event()

    @JImplements("java.lang.Runnable")
    class Inner:
        @JOverride
        def run(self):
            pass

    @JImplements("java.lang.Runnable")
    class Slow:
        @JOverride
        def run(self):
            started.set()
            for _ in range(40):
                time.sleep(0.02)
                try:
                    # A call back into Java, while shutdown is racing.
                    Executors.callable(Inner()).call()
                except BaseException:
                    pass

    for _ in range(6):
        thread = Thread(Slow())
        thread.setDaemon(True)
        thread.start()
    started.wait(10)
    time.sleep(0.05)
    jpype.shutdownJVM()
    print("shutdown returned", flush=True)
""")


class ShutdownWithCallbacksInFlightTest(unittest.TestCase):

    def testExitStatusIsClean(self):
        # The crash happens while the interpreter finalizes, after the script
        # has printed its last line, so only the exit status shows it.
        for attempt in range(3):
            result = subprocess.run([sys.executable, "-c", SCRIPT],
                                    capture_output=True, text=True, timeout=60)
            self.assertIn("shutdown returned", result.stdout, result.stderr)
            self.assertEqual(result.returncode, 0,
                             "attempt %d: %s" % (attempt, result.stderr[-500:]))


if __name__ == "__main__":
    unittest.main()
