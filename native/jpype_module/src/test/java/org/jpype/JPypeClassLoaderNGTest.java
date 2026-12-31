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
package org.jpype;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Arrays;
import java.util.Comparator;
import java.util.Enumeration;
import java.util.List;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;
import java.util.stream.Collectors;
import static org.testng.Assert.*;
import org.testng.annotations.Test;

/**
 * Exercises JPypeClassLoader with fresh, isolated instances. None of these
 * tests touch the loader held by JPypeContext.
 */
public class JPypeClassLoaderNGTest
{

  @Test
  public void testAddPathMissingFileThrows()
  {
    JPypeClassLoader loader = new JPypeClassLoader(null);
    try
    {
      loader.addPath(Paths.get("/this/path/does/not/exist/xyz.jar"));
      fail("Expected FileNotFoundException");
    } catch (FileNotFoundException ex)
    {
      // expected
    }
  }

  @Test
  public void testAddPathExistingDirectoryUpdatesCode() throws IOException
  {
    JPypeClassLoader loader = new JPypeClassLoader(null);
    int before = loader.getCode();
    Path dir = Files.createTempDirectory("jpype-cl-test");
    try
    {
      loader.addPath(dir);
      assertNotEquals(loader.getCode(), before);
    } finally
    {
      Files.delete(dir);
    }
  }

  @Test
  public void testAddPathsWalksTreeWithGlob() throws IOException
  {
    Path root = Files.createTempDirectory("jpype-cl-test");
    try
    {
      Path sub = Files.createDirectories(root.resolve("a/b"));
      Files.write(root.resolve("a/one.txt"), "1".getBytes());
      Files.write(sub.resolve("two.txt"), "2".getBytes());
      Files.write(sub.resolve("three.dat"), "3".getBytes());

      JPypeClassLoader loader = new JPypeClassLoader(null);
      loader.addPaths(root, "glob:**.txt");

      List<String> urls = Arrays.stream(loader.getURLs())
              .map(URL::toString).collect(Collectors.toList());
      assertTrue(urls.stream().anyMatch(u -> u.endsWith("one.txt")));
      assertTrue(urls.stream().anyMatch(u -> u.endsWith("two.txt")));
      assertTrue(urls.stream().noneMatch(u -> u.endsWith("three.dat")));
    } finally
    {
      deleteRecursively(root);
    }
  }

  @Test(expectedExceptions = ClassNotFoundException.class)
  public void testFindClassMissingResourceThrows() throws ClassNotFoundException
  {
    // A bootstrap-only parent and an empty URL search path: the class file
    // cannot be found as a resource.
    new JPypeClassLoader(null).findClass("org.jpype.JPypeKeywords");
  }

  @Test
  public void testFindClassDefinesFromBytesWhenResourcePresent() throws Exception
  {
    URL classesDir = JPypeKeywords.class.getProtectionDomain().getCodeSource().getLocation();
    JPypeClassLoader loader = new JPypeClassLoader(null);
    loader.addURL(classesDir);

    Class<?> loaded = loader.findClass("org.jpype.JPypeKeywords");
    assertEquals(loaded.getName(), "org.jpype.JPypeKeywords");
    // Defined fresh from the raw bytes by this loader, so not the same Class
    // object as the one loaded by the application loader.
    assertNotSame(loaded, JPypeKeywords.class);
    assertSame(loaded.getClassLoader(), loader);
  }

  @Test
  public void testFindResourceOrgJpypePrefixFallback()
  {
    JPypeClassLoader loader = new JPypeClassLoader(null);
    URL url = loader.findResource("org/jpype/JPypeKeywords.class");
    // Falls back to META-INF/versions/0/org/jpype/..., which may or may not
    // resolve depending on this loader's (empty) search path.
    assertTrue(url == null || url.toString().contains("META-INF/versions/0"));
  }

  @Test
  public void testFindResourceUnknownReturnsNull()
  {
    JPypeClassLoader loader = new JPypeClassLoader(null);
    assertNull(loader.findResource("no/such/resource"));
  }

  @Test
  public void testAddResourceAndFindResources() throws Exception
  {
    JPypeClassLoader loader = new JPypeClassLoader(null);
    URL fake = new URL("file:///fake/path/");
    URL fake2 = new URL("file:///fake/path2/");
    loader.addResource("some/dir", fake);
    loader.addResource("some/dir", fake2);

    Enumeration<URL> found = loader.findResources("some/dir/");
    assertEquals(java.util.Collections.list(found), Arrays.asList(fake, fake2));

    // Trailing slash must resolve identically.
    assertEquals(loader.findResource("some/dir/"), fake);
    assertEquals(loader.findResource("some/dir"), fake);
  }

  @Test
  public void testScanJarSynthesizesMissingDirectoryEntries() throws Exception
  {
    Path jar = Files.createTempFile("jpype-cl-test", ".jar");
    try
    {
      try (JarOutputStream jos = new JarOutputStream(Files.newOutputStream(jar)))
      {
        // Deliberately no directory entries, only leaf entries.
        jos.putNextEntry(new JarEntry("META-INF/ignored.txt"));
        jos.closeEntry();
        jos.putNextEntry(new JarEntry("org/jpype/fake/Fake.txt"));
        jos.write("x".getBytes());
        jos.closeEntry();
        jos.putNextEntry(new JarEntry("org/jpype/fake/Other.txt"));
        jos.closeEntry();
      }

      JPypeClassLoader loader = new JPypeClassLoader(null);
      loader.addURL(jar.toUri().toURL());

      assertNotNull(loader.findResource("org"));
      assertNotNull(loader.findResource("org/jpype"));
      assertNotNull(loader.findResource("org/jpype/fake"));
      // Each directory is registered once even when several entries share it.
      assertEquals(java.util.Collections.list(loader.findResources("org/jpype/fake")).size(), 1);
    } finally
    {
      Files.deleteIfExists(jar);
    }
  }

  @Test
  public void testScanJarWithDirectoryEntriesAddsNothing() throws Exception
  {
    Path jar = Files.createTempFile("jpype-cl-test", ".jar");
    try
    {
      try (JarOutputStream jos = new JarOutputStream(Files.newOutputStream(jar)))
      {
        jos.putNextEntry(new JarEntry("zzdirjar/"));
        jos.closeEntry();
        jos.putNextEntry(new JarEntry("zzdirjar/inner/Fake.txt"));
        jos.closeEntry();
      }

      JPypeClassLoader loader = new JPypeClassLoader(null);
      loader.addURL(jar.toUri().toURL());
      // The jar already carries directory entries, so scanJar stops early
      // and never synthesizes zzdirjar/inner.
      assertTrue(loader.map.isEmpty());
    } finally
    {
      Files.deleteIfExists(jar);
    }
  }

  @Test
  public void testScanJarIgnoresCorruptJar() throws Exception
  {
    Path jar = Files.createTempFile("jpype-cl-test", ".jar");
    try
    {
      Files.write(jar, "not a jar".getBytes());
      JPypeClassLoader loader = new JPypeClassLoader(null);
      loader.addURL(jar.toUri().toURL());
      assertTrue(loader.map.isEmpty());
    } finally
    {
      Files.deleteIfExists(jar);
    }
  }

  /**
   * A jar registering java.sql.Driver providers has each one initialized when
   * the jar is added. Comments, blank lines and a provider that cannot be
   * loaded must all be tolerated.
   */
  @Test
  public void testEagerServicesInitializesDrivers() throws Exception
  {
    Path jar = Files.createTempFile("jpype-cl-test", ".jar");
    try
    {
      try (JarOutputStream jos = new JarOutputStream(Files.newOutputStream(jar)))
      {
        jos.putNextEntry(new JarEntry("META-INF/services/java.sql.Driver"));
        String services = "# a comment line\n"
                + "\n"
                + "org.jpype.JPypeClassLoaderNGTest$Probe  # trailing comment\n"
                + "no.such.DriverClass\n";
        jos.write(services.getBytes(StandardCharsets.UTF_8));
        jos.closeEntry();
      }

      assertFalse(ProbeFlag.initialized);
      JPypeClassLoader loader = new JPypeClassLoader(JPypeClassLoaderNGTest.class.getClassLoader());
      loader.addURL(jar.toUri().toURL());
      assertTrue(ProbeFlag.initialized);
    } finally
    {
      Files.deleteIfExists(jar);
    }
  }

  /**
   * jpype.class.path is consumed by the constructor: each element becomes a
   * search URL, and the property is moved over to java.class.path.
   */
  @Test
  public void testInitialConsumesJpypeClassPath() throws Exception
  {
    String savedClassPath = System.getProperty("java.class.path");
    Path dir = Files.createTempDirectory("jpype-cl-test");
    try
    {
      String cp = dir.toString() + File.pathSeparator + File.pathSeparator + dir.resolve("other.jar");
      System.setProperty("jpype.class.path", cp);
      JPypeClassLoader loader = new JPypeClassLoader(null);

      assertNull(System.getProperty("jpype.class.path"));
      assertEquals(System.getProperty("java.class.path"), cp);
      // The empty element between the two separators is skipped.
      assertEquals(loader.getURLs().length, 2);
    } finally
    {
      System.clearProperty("jpype.class.path");
      System.setProperty("java.class.path", savedClassPath);
      Files.deleteIfExists(dir);
    }
  }

  /**
   * Registered through the services file in testEagerServicesInitializesDrivers.
   * Loaded by the parent loader, so the flag it sets is visible to the test.
   * Nothing else may touch this class, or its initializer would already have
   * run.
   */
  public static class Probe
  {

    static
    {
      ProbeFlag.initialized = true;
    }
  }

  static class ProbeFlag
  {

    static volatile boolean initialized;
  }

  private static void deleteRecursively(Path root) throws IOException
  {
    if (!Files.exists(root))
      return;
    Files.walk(root)
            .sorted(Comparator.reverseOrder())
            .forEach(p ->
            {
              try
              {
                Files.delete(p);
              } catch (IOException ex)
              {
              }
            });
  }
}
