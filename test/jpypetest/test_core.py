# *****************************************************************************
#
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
from unittest import mock
import subprocess
import sys
import textwrap
import unittest
import jpype
import common
from jpype.types import *


class JCharTestCase(common.JPypeTestCase):

    @common.threadUnsafe
    def testShutdownHook(self):
        Thread = JClass("java.lang.Thread")
        Runnable = JClass("java.lang.Runnable")
        Runtime = JClass("java.lang.Runtime")
        @jpype.JImplements(Runnable)
        class Run:
            @jpype.JOverride
            def run(self):
                pass
        th = Thread(Run())
        Runtime.getRuntime().addShutdownHook(th)
        self.assertTrue(Runtime.getRuntime().removeShutdownHook(th))

    def testShutdownHookRefused(self):
        # As Runtime.addShutdownHook: a hook is registered once, and never
        # a thread that has started.
        Thread = JClass("java.lang.Thread")
        Runtime = JClass("java.lang.Runtime")
        IllegalArgumentException = JClass("java.lang.IllegalArgumentException")
        th = Thread()
        Runtime.getRuntime().addShutdownHook(th)
        try:
            with self.assertRaises(IllegalArgumentException):
                Runtime.getRuntime().addShutdownHook(th)
        finally:
            self.assertTrue(Runtime.getRuntime().removeShutdownHook(th))
        self.assertFalse(Runtime.getRuntime().removeShutdownHook(th))
        started = Thread()
        started.start()
        started.join()
        self.addCleanup(Runtime.getRuntime().removeShutdownHook, started)
        with self.assertRaises(IllegalArgumentException):
            Runtime.getRuntime().addShutdownHook(started)
        with self.assertRaises(JClass("java.lang.NullPointerException")):
            Runtime.getRuntime().addShutdownHook(None)

    def testShutdownHookComparedByIdentity(self):
        # As Runtime: equals() of a hook is not called, and hooks that say
        # they are equal are still different hooks.
        runtime = JClass("java.lang.Runtime").getRuntime()
        EqualThread = JClass("jpype.common.EqualThread")
        first = EqualThread()
        second = EqualThread()
        EqualThread.calls = 0
        runtime.addShutdownHook(first)
        try:
            runtime.addShutdownHook(second)
            self.assertTrue(runtime.removeShutdownHook(second))
            self.assertFalse(runtime.removeShutdownHook(second))
        finally:
            self.assertTrue(runtime.removeShutdownHook(first))
        self.assertEqual(EqualThread.calls, 0)

    def testShutdownHookFailingToStart(self):
        # A hook that cannot start does not keep the others from running.
        script = textwrap.dedent("""
            import jpype
            from jpype import JClass
            jpype.startJVM()
            Thread = JClass("java.lang.Thread")
            Runtime = JClass("java.lang.Runtime")
            @jpype.JImplements("java.lang.Runnable")
            class Say:
                def __init__(self, word):
                    self.word = word
                @jpype.JOverride
                def run(self):
                    print(self.word, flush=True)
            @jpype.JImplements("java.lang.Runnable")
            class AddLate:
                @jpype.JOverride
                def run(self):
                    try:
                        Runtime.getRuntime().addShutdownHook(Thread(Say("late")))
                    except JClass("java.lang.IllegalStateException"):
                        print("late refused", flush=True)
            first = Thread(Say("first"))
            broken = Thread(Say("broken"))
            last = Thread(AddLate())
            for th in (first, broken, last):
                Runtime.getRuntime().addShutdownHook(th)
            broken.start()
            broken.join()
            jpype.shutdownJVM()
            print("done", flush=True)
            """)
        out = subprocess.run([sys.executable, "-c", script], capture_output=True,
                             text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr)
        lines = out.stdout.splitlines()
        self.assertIn("first", lines)
        # The last hook runs, and a hook added while shutting down is
        # refused, as Runtime does.
        self.assertIn("late refused", lines)
        self.assertNotIn("late", lines)
        self.assertIn("done", lines)

    def testShutdownHookRemovalRefusedDuringShutdown(self):
        # Once the hooks are taken to run, removing one would not stop it
        # running, so it is refused as adding is. The hook removed must be
        # one registered with JPype: the JVM refuses any other itself.
        script = textwrap.dedent("""
            import jpype
            from jpype import JClass
            jpype.startJVM()
            Thread = JClass("java.lang.Thread")
            Runtime = JClass("java.lang.Runtime")
            @jpype.JImplements("java.lang.Runnable")
            class Say:
                @jpype.JOverride
                def run(self):
                    print("victim ran", flush=True)
            victim = Thread(Say())
            @jpype.JImplements("java.lang.Runnable")
            class Remove:
                @jpype.JOverride
                def run(self):
                    try:
                        print("removed", Runtime.getRuntime().removeShutdownHook(victim), flush=True)
                    except JClass("java.lang.IllegalStateException"):
                        print("remove refused", flush=True)
            Runtime.getRuntime().addShutdownHook(Thread(Remove()))
            Runtime.getRuntime().addShutdownHook(victim)
            jpype.shutdownJVM()
            print("done", flush=True)
            """)
        out = subprocess.run([sys.executable, "-c", script], capture_output=True,
                             text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr)
        lines = out.stdout.splitlines()
        self.assertIn("remove refused", lines)
        self.assertNotIn("removed True", lines)
        self.assertIn("victim ran", lines)
        self.assertIn("done", lines)

    def testShutdownHookRemoveNull(self):
        # The null reaches the JDK through JPype's removal and raises NullPointerException.
        Runtime = JClass("java.lang.Runtime")
        with self.assertRaises(JClass("java.lang.NullPointerException")):
            Runtime.getRuntime().removeShutdownHook(None)

    def testShutdownHookStartedByProgram(self):
        # A hook the program started itself cannot be started again by
        # shutdown. The failure is reported on stderr, and the other hooks
        # and the rest of the shutdown still run.
        script = textwrap.dedent("""
            import time
            import jpype
            from jpype import JClass
            jpype.startJVM()
            Thread = JClass("java.lang.Thread")
            Runtime = JClass("java.lang.Runtime")
            @jpype.JImplements("java.lang.Runnable")
            class Say:
                def __init__(self, word):
                    self.word = word
                @jpype.JOverride
                def run(self):
                    time.sleep(0.2)
                    print(self.word, flush=True)
            running = Thread(Say("running"))
            other = Thread(Say("other"))
            Runtime.getRuntime().addShutdownHook(running)
            Runtime.getRuntime().addShutdownHook(other)
            running.start()
            jpype.shutdownJVM()
            print("done", flush=True)
            """)
        out = subprocess.run([sys.executable, "-c", script], capture_output=True,
                             text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("JPype shutdown hook failed to start", out.stderr)
        self.assertIn("IllegalThreadStateException", out.stderr)
        lines = out.stdout.splitlines()
        self.assertIn("other", lines)
        self.assertIn("done", lines)

    def testShutdownWrongThread(self):
        Thread = JClass("java.lang.Thread")
        Runnable = JClass("java.lang.Runnable")
        @jpype.JImplements(Runnable)
        class Run:
            def __init__(self):
                self.rc = False

            @jpype.JOverride
            def run(self):
                try:
                    jpype.shutdownJVM()
                except:
                    self.rc = True
        run = Run()
        th = Thread(run)
        th.start()
        th.join()
        self.assertTrue(run.rc)
