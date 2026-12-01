// --- file: python/io/PyIOWrapperServiceNGTest.java ---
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
package python.io;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.lang.module.ModuleDescriptor;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HashSet;
import java.util.ServiceLoader;
import java.util.Set;
import org.jpype.WrapperService;
import org.testng.annotations.Test;
import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertNotNull;
import static org.testng.Assert.assertTrue;

/**
 * Exercises {@code PyIOWrapperService}'s own metadata directly: the happy
 * path (SPI provider actually registering {@code BytesIO}/{@code StringIO})
 * is already covered end-to-end by the other {@code python.io} NGTest
 * classes.
 */
public class PyIOWrapperServiceNGTest
{

  @Test
  public void testGetModuleNames()
  {
    PyIOWrapperService service = new PyIOWrapperService();
    assertEquals(service.getModuleNames(), new String[]
    {
      "io", "_io"
    });
  }

  @Test
  public void testGetVersion()
  {
    PyIOWrapperService service = new PyIOWrapperService();
    assertEquals(service.getVersion(), "1");
  }

  @Test
  public void testGetResources()
  {
    PyIOWrapperService service = new PyIOWrapperService();
    Iterable<String> resources = service.getResources();
    boolean any = false;
    for (String name : resources)
    {
      any = true;
      assertTrue(name.endsWith(".pyspi"), "Unexpected entry: " + name);
    }
    assertTrue(any, "Expected at least one .pyspi resource");
  }

  private static final Set<String> ALL_PROVIDERS = new HashSet<>(Arrays.asList(
          "python.io.PyIOWrapperService",
          "python.collections.PyCollectionsWrapperService",
          "python.datetime.PyDatetimeWrapperService",
          "python.pathlib.PyPathlibWrapperService",
          "python.decimal.PyDecimalWrapperService"));

  /**
   * The META-INF/services file is what registers providers when the jar is
   * used on a plain classpath; it must list everything module-info
   * provides.
   */
  @Test
  public void testServiceFileListsAllProviders() throws IOException
  {
    Set<String> listed = new HashSet<>();
    try (InputStream in = WrapperService.class.getClassLoader()
            .getResourceAsStream("META-INF/services/org.jpype.WrapperService"))
    {
      assertNotNull(in);
      BufferedReader reader = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8));
      String line;
      while ((line = reader.readLine()) != null)
      {
        line = line.trim();
        if (!line.isEmpty() && !line.startsWith("#"))
          listed.add(line);
      }
    }
    assertEquals(listed, ALL_PROVIDERS);

    Module module = WrapperService.class.getModule();
    if (module.isNamed())
    {
      for (ModuleDescriptor.Provides provides : module.getDescriptor().provides())
      {
        if (provides.service().equals(WrapperService.class.getName()))
          assertEquals(new HashSet<>(provides.providers()), ALL_PROVIDERS);
      }
    }
  }

  @Test
  public void testServiceLoaderFindsAllProviders()
  {
    Set<String> found = new HashSet<>();
    for (WrapperService service : ServiceLoader.load(WrapperService.class))
      found.add(service.getClass().getName());
    assertTrue(found.containsAll(ALL_PROVIDERS), "Missing providers: " + found);
  }
}
