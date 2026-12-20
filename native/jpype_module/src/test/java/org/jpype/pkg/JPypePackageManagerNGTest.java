/* ****************************************************************************
  Licensed under the Apache License, Version 2.0 (the "License");
  you may not use this file except in compliance with the License.
  You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

  Unless required by applicable law or agreed to in writing, software
  distributed under the License is distributed on an "AS IS" BASIS,
  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
  See the License for the specific language governing permissions and
  limitations under the License.

  See NOTICE file for details.
**************************************************************************** */
package org.jpype.pkg;

import java.lang.reflect.Method;
import java.net.URI;
import java.net.URISyntaxException;
import java.nio.file.FileSystemNotFoundException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;
import org.jpype.JPypeClassLoader;
import static org.testng.Assert.*;
import org.testng.annotations.Test;

public class JPypePackageManagerNGTest
{

  @Test(expectedExceptions = FileSystemNotFoundException.class)
  public void testGetPathThrowsForUnknownScheme() throws URISyntaxException
  {
    JPypePackageManager.getPath(new URI("definitely-not-a-real-scheme://something"));
  }

  @Test
  public void testGetFileSystemProviderUnknownSchemeReturnsNull() throws Exception
  {
    Method m = JPypePackageManager.class.getDeclaredMethod("getFileSystemProvider", String.class);
    m.setAccessible(true);
    assertNull(m.invoke(null, "definitely-not-a-real-scheme"));
    assertNotNull(m.invoke(null, "jar"));
  }

  @Test
  public void testIsPackage()
  {
    assertTrue(JPypePackageManager.isPackage("java"));
    assertTrue(JPypePackageManager.isPackage("java.lang"));
    assertTrue(JPypePackageManager.isPackage("java.util.concurrent.atomic"));
    assertFalse(JPypePackageManager.isPackage("java.lang.String"));
  }

  @Test
  public void testIsPackageNonexistentReturnsFalse()
  {
    assertFalse(JPypePackageManager.isPackage("this.does.not.exist.zzcoverage"));
  }

  /**
   * A name with more than three segments takes the search-key truncation
   * branch shared by isModulePackage and getModuleContents.
   */
  @Test
  public void testIsPackageDeepNestedNameReturnsFalse()
  {
    assertFalse(JPypePackageManager.isPackage("java.lang.invoke.MethodHandles.Lookup"));
  }

  @Test
  public void testGetContentMapDeepNestedNameHandled()
  {
    Map<String, URI> contents = JPypePackageManager.getContentMap(
            "java.lang.invoke.MethodHandles.Lookup");
    assertNotNull(contents);
    assertTrue(contents.isEmpty());
  }

  @Test
  public void testGetContentMapDeepPackage()
  {
    Map<String, URI> contents = JPypePackageManager.getContentMap("java.util.concurrent.atomic");
    assertTrue(contents.containsKey("AtomicInteger"));
    // Inner classes are reached through their outer class, never listed.
    for (String key : contents.keySet())
      assertFalse(key.contains("$"), key);
  }

  /**
   * zzcoveragetestpkg (see src/test/resources) exists only on the plain test
   * classpath, not in any JDK module, so it can only be found through the
   * context class loader (isJarPackage).
   */
  @Test
  public void testIsPackageFindsClasspathDirectory()
  {
    assertTrue(JPypePackageManager.isPackage("zzcoveragetestpkg"));
  }

  /**
   * Jar packages are found and listed through the context class loader, with
   * the jar opened as a file system on first access.
   */
  @Test
  public void testJarPackageThroughContextClassLoader() throws Exception
  {
    Path jar = Files.createTempFile("jpype-pkg-test", ".jar");
    try
    {
      try (JarOutputStream jos = new JarOutputStream(Files.newOutputStream(jar)))
      {
        jos.putNextEntry(new JarEntry("zzjarpkg/"));
        jos.closeEntry();
        jos.putNextEntry(new JarEntry("zzjarpkg/sub/"));
        jos.closeEntry();
        jos.putNextEntry(new JarEntry("zzjarpkg/Thing.class"));
        jos.closeEntry();
        jos.putNextEntry(new JarEntry("zzjarpkg/Thing$Inner.class"));
        jos.closeEntry();
        jos.putNextEntry(new JarEntry("zzjarpkg/notes.txt"));
        jos.closeEntry();
      }
      JPypeClassLoader cl = (JPypeClassLoader) org.jpype.JPypeContext.getInstance().getClassLoader();
      cl.addURL(jar.toUri().toURL());

      assertTrue(JPypePackageManager.isPackage("zzjarpkg"));
      assertTrue(JPypePackageManager.isPackage("zzjarpkg.sub"));
      Map<String, URI> contents = JPypePackageManager.getContentMap("zzjarpkg");
      assertTrue(contents.containsKey("sub"));
      assertTrue(contents.containsKey("Thing"));
      assertFalse(contents.containsKey("Thing$Inner"));
      assertFalse(contents.containsKey("notes"));
      assertEquals(contents.get("Thing").getScheme(), "jar");
    } finally
    {
      // The jar stays registered with the shared context loader for the rest
      // of the run, so it is deliberately not deleted while still open.
      jar.toFile().deleteOnExit();
    }
  }
}
