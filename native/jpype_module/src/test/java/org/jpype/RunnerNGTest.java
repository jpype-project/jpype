// --- file: org/jpype/RunnerNGTest.java ---
/*
 *  Licensed under the Apache License, Version 2.0 (the "License"); you may not
 *  use this file except in compliance with the License. You may obtain a copy of
 *  the License at
 *
 *  http://www.apache.org/licenses/LICENSE-2.0
 *
 *  Unless required by applicable law or agreed to in writing, software
 *  distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
 *  WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
 *  License for the specific language governing permissions and limitations under
 *  the License.
 *
 *  See NOTICE file for details.
 */
package org.jpype;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.testng.SkipException;
import org.testng.annotations.Test;
import python.exceptions.PySystemExit;
import python.exceptions.PyValueError;
import python.lang.PyDict;
import python.lang.PyObject;
import python.lang.PyTestHarness;
import static org.testng.Assert.assertEquals;
import static org.testng.Assert.fail;

/**
 * Exercises {@code org.jpype.Runner}: running a module,
 * a script file, and an inline command the way the real {@code python}
 * command line would, plus the {@code sys.argv} save/restore guarantee.
 */
public class RunnerNGTest extends PyTestHarness
{

  @Test
  public void testRunModuleRunsAndLeavesInterpreterUsable()
  {
    Runner runner = new Runner(MainInterpreter.getInstance());
    // "this" is the stdlib Zen-of-Python easter egg module - cheap, has an
    // observable side effect (prints to stdout), no external dependency.
    runner.runModule("this");
    // Interpreter must still be usable afterward.
    assertEquals(context.eval("1+1").toString(), "2");
  }

  @Test
  public void testRunCommandSetsArgv0ToDashC()
  {
    Runner runner = new Runner(MainInterpreter.getInstance());
    PyDict ns = runner.runCommand("import sys; _argv0 = sys.argv[0]");
    assertEquals(ns.get("_argv0").toString(), "-c");
  }

  @Test
  public void testRunCommandArgsAppendedToArgv()
  {
    Runner runner = new Runner(MainInterpreter.getInstance());
    PyDict ns = runner.runCommand("import sys; _argv = list(sys.argv)", "foo", "bar");
    assertEquals(ns.get("_argv").toString(), "['-c', 'foo', 'bar']");
  }

  @Test
  public void testArgvRestoredAfterRunCommand()
  {
    Runner runner = new Runner(MainInterpreter.getInstance());
    PyObject before = context.eval("__import__('sys').argv");
    String beforeStr = before.toString();
    runner.runCommand("1+1");
    PyObject after = context.eval("__import__('sys').argv");
    assertEquals(after.toString(), beforeStr);
  }

  @Test
  public void testArgvRestoredEvenWhenCommandRaises()
  {
    Runner runner = new Runner(MainInterpreter.getInstance());
    PyObject before = context.eval("__import__('sys').argv");
    String beforeStr = before.toString();
    try
    {
      runner.runCommand("raise ValueError('boom')");
      fail("expected an exception");
    } catch (PyValueError expected)
    {
      assertEquals(expected.get().getAttributes().get("args").toString(), "('boom',)");
    }
    PyObject after = context.eval("__import__('sys').argv");
    assertEquals(after.toString(), beforeStr);
  }

  @Test
  public void testRunFileRunsScriptWithArgv()
  throws IOException
  {
    Path script = Files.createTempFile("jpype-runner-test", ".py");
    try
    {
      Files.write(script,
              ("import sys\n"
              + "_argv = list(sys.argv)\n"
              + "_result = 6 * 7\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
      Runner runner = new Runner(MainInterpreter.getInstance());
      PyDict ns = runner.runFile(script, "arg1");
      assertEquals(ns.get("_result").toString(), "42");
      assertEquals(ns.get("_argv").toString(), "['" + script.toString() + "', 'arg1']");
    } finally
    {
      Files.deleteIfExists(script);
    }
  }

  @Test
  public void testSystemExitFromCommandSurfacesAsPySystemExit()
  {
    Runner runner = new Runner(MainInterpreter.getInstance());
    try
    {
      runner.runCommand("import sys; sys.exit(3)");
      fail("expected PySystemExit");
    } catch (PySystemExit expected)
    {
      assertEquals(exitCode(expected), "3");
    }
    // Interpreter must still be usable afterward.
    assertEquals(context.eval("1+1").toString(), "2");
  }

  @Test
  public void testPipInstallIsRunModulePipWithArgs()
  {
    // Confirms the dispatch shape: pipInstall("list", ...) behaves like
    // `python -m pip list ...`. The version check is disabled so the run
    // never reaches for the network. Real pip's __main__ always calls
    // sys.exit(), even on success - so a clean run surfaces as
    // PySystemExit(0), not a normal return, the same SystemExit
    // translation exercised in testSystemExitFromCommandSurfacesAsPySystemExit.
    if (context.eval("__import__('importlib.util').util.find_spec('pip') is None")
            .toString().equals("True"))
      throw new SkipException("pip is not installed in this interpreter");
    Runner runner = new Runner(MainInterpreter.getInstance());
    try
    {
      runner.pipInstall("list", "--disable-pip-version-check");
      fail("expected PySystemExit(0), matching real `pip list`'s own sys.exit(0)");
    } catch (PySystemExit expected)
    {
      assertEquals(exitCode(expected), "0");
    }
    assertEquals(context.eval("1+1").toString(), "2");
  }

  private static String exitCode(PySystemExit ex)
  {
    return ex.get().getAttributes().get("code").toString();
  }
}
