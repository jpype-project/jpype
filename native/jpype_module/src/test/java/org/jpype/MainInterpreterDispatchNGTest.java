// --- file: org/jpype/MainInterpreterDispatchNGTest.java ---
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
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.testng.annotations.Test;
import python.exceptions.PySystemExit;
import python.lang.PyObject;
import python.lang.PyTestHarness;
import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertNotNull;
import static org.testng.Assert.assertSame;
import static org.testng.Assert.assertTrue;
import static org.testng.Assert.fail;

/**
 * Exercises {@code MainInterpreter.dispatch}:
 * the {@code -c}/{@code -m}/bare-file/{@code -i} argv dispatch built on top
 * of {@link Runner}.
 */
public class MainInterpreterDispatchNGTest extends PyTestHarness
{

  /**
   * Dispatch discards the namespace the code ran in, so the dispatched
   * code records its result on the {@code sys} module, which the test
   * reads back and removes.
   */
  private static String takeSysResult(String name)
  {
    try
    {
      return context.eval("getattr(__import__('sys'), '" + name + "', None)").toString();
    } finally
    {
      context.exec("import sys\nif hasattr(sys, '" + name + "'): delattr(sys, '" + name + "')\n");
    }
  }

  @Test
  public void testDashCRunsCommand()
  {
    MainInterpreter interpreter = MainInterpreter.getInstance();
    interpreter.dispatch(new String[]
    {
      "-c", "import sys; sys._jp_dispatch_result = (6 * 7, list(sys.argv))", "a1"
    });
    assertEquals(takeSysResult("_jp_dispatch_result"), "(42, ['-c', 'a1'])");
  }

  @Test
  public void testDashMRunsModule() throws IOException
  {
    Path dir = Files.createTempDirectory("jpype-dispatch-mod");
    Path module = dir.resolve("jp_dispatch_mod.py");
    Files.write(module, ("import sys\n"
            + "sys._jp_dispatch_result = (__name__, 6 * 7, sys.argv[1:])\n")
            .getBytes(StandardCharsets.UTF_8));
    String quoted = "r'" + dir.toString() + "'";
    context.exec("import sys\nsys.path.insert(0, " + quoted + ")\n");
    try
    {
      MainInterpreter interpreter = MainInterpreter.getInstance();
      interpreter.dispatch(new String[]
      {
        "-m", "jp_dispatch_mod", "a1"
      });
      assertEquals(takeSysResult("_jp_dispatch_result"), "('__main__', 42, ['a1'])");
    } finally
    {
      context.exec("import sys\n"
              + "while " + quoted + " in sys.path: sys.path.remove(" + quoted + ")\n"
              + "sys.modules.pop('jp_dispatch_mod', None)\n"
              + "sys.path_importer_cache.pop(" + quoted + ", None)\n");
      deleteTree(dir);
    }
  }

  @Test
  public void testBareFileRunsScript()
  throws IOException
  {
    Path script = Files.createTempFile("jpype-dispatch-test", ".py");
    try
    {
      Files.write(script, ("import sys\n"
              + "_dispatch_result = 6 * 7\n"
              + "sys._jp_dispatch_result = (__name__, _dispatch_result)\n")
              .getBytes(StandardCharsets.UTF_8));
      MainInterpreter interpreter = MainInterpreter.getInstance();
      interpreter.dispatch(new String[]
      {
        script.toString()
      });
      assertEquals(takeSysResult("_jp_dispatch_result"), "('__main__', 42)");
    } finally
    {
      Files.deleteIfExists(script);
    }
  }

  private static void deleteTree(Path root) throws IOException
  {
    if (!Files.exists(root))
      return;
    try (java.util.stream.Stream<Path> walk = Files.walk(root))
    {
      for (Path p : (Iterable<Path>) walk.sorted(java.util.Comparator.reverseOrder())::iterator)
        Files.deleteIfExists(p);
    }
  }

  @Test
  public void testDashCMissingArgumentThrows()
  {
    MainInterpreter interpreter = MainInterpreter.getInstance();
    try
    {
      interpreter.dispatch(new String[]
      {
        "-c"
      });
      fail("expected IllegalArgumentException");
    } catch (IllegalArgumentException expected)
    {
    }
  }

  @Test
  public void testDashMMissingArgumentThrows()
  {
    MainInterpreter interpreter = MainInterpreter.getInstance();
    try
    {
      interpreter.dispatch(new String[]
      {
        "-m"
      });
      fail("expected IllegalArgumentException");
    } catch (IllegalArgumentException expected)
    {
    }
  }

  @Test
  public void testDashCSystemExitPropagates()
  {
    MainInterpreter interpreter = MainInterpreter.getInstance();
    try
    {
      interpreter.dispatch(new String[]
      {
        "-c", "import sys; sys.exit(2)"
      });
      fail("expected PySystemExit");
    } catch (PySystemExit expected)
    {
      assertEquals(expected.get().getAttributes().get("code").toString(), "2");
    }
    assertEquals(context.eval("1+1").toString(), "2");
  }

  /**
   * Exercises the actual {@code main(String[])} CLI entry point, not just
   * {@code dispatch}. Safe to call here because {@code start()} is
   * idempotent: {@code PyTestHarness.setUpClass} has already started the
   * singleton interpreter, so {@code main}'s call to {@code start(args)}
   * hits the {@code backend != null} early-return and only its
   * {@code dispatch(args)} call actually does anything - equivalent to
   * running {@code python -c ...} from the real CLI without spinning up a
   * second interpreter or process.
   */
  @Test
  public void testMainEntryPointDispatchesDashC()
  {
    MainInterpreter.main(new String[]
    {
      "-c", "import sys; _main_entry_result = 6 * 7; sys._jp_main_entry_result = _main_entry_result"
    });
    // main() doesn't return the executed namespace (unlike
    // Runner.runCommand), so the command records its result on sys.
    assertEquals(takeSysResult("_jp_main_entry_result"), "42");
    assertEquals(context.eval("1+1").toString(), "2");
  }

  @Test
  public void testGetInstallerReturnsSpiInstallerAfterStart()
  {
    // PyTestHarness.setUpClass() has already started the real embedded
    // interpreter for this suite, and the native bridge always calls
    // MainInterpreter.setInstaller(...) (from _jbridge.py's initialize())
    // as part of that startup - so by the time any @Test method runs, a
    // real Installer must be registered.
    MainInterpreter interpreter = MainInterpreter.getInstance();
    Installer installer = interpreter.getInstaller();
    assertNotNull(installer, "installer should be set once the interpreter has started");
    // Repeated calls just return the same registered singleton.
    assertSame(interpreter.getInstaller(), installer);
  }

  @Test
  public void testGetModulePathsReturnsLiveList()
  {
    MainInterpreter interpreter = MainInterpreter.getInstance();
    List<String> paths = interpreter.getModulePaths();
    assertNotNull(paths);
    // No defensive copy is made - callers observe (and can mutate) the
    // interpreter's actual module-path list.
    assertSame(interpreter.getModulePaths(), paths);

    int before = paths.size();
    paths.add("some/extra/module/path");
    try
    {
      assertTrue(interpreter.getModulePaths().contains("some/extra/module/path"));
      assertEquals(interpreter.getModulePaths().size(), before + 1);
    } finally
    {
      paths.remove("some/extra/module/path");
    }
  }
}
