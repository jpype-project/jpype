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

import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import org.jpype.JPypeClassLoader;
import org.jpype.JPypeContext;
import org.jpype.JPypeKeywords;
import static org.testng.Assert.*;
import org.testng.annotations.Test;

public class JPypePackageNGTest
{

  @Test
  public void testGetPackage()
  {
    JPypePackage pkg = new JPypePackage("java.lang");
    for (Map.Entry<String, URI> e : pkg.contents.entrySet())
    {
      Path p = JPypePackageManager.getPath(e.getValue());
      JPypePackage.isPublic(p);
    }
  }

  @Test
  public void testBase()
  {
    JPypePackage pkg = new JPypePackage("java");
    assertTrue(pkg.contents.keySet().contains("lang"));
    assertTrue(pkg.contents.keySet().contains("util"));
  }

  @Test
  public void testOrg()
  {
    JPypePackage pkg = new JPypePackage("org");
    assertTrue(pkg.contents.keySet().contains("jpype"));
  }

  @Test
  public void testGetObject()
  {
    JPypePackage instance = new JPypePackage("java.lang");
    assertEquals(instance.getObject("Object"), Object.class);
  }

  @Test
  public void testGetObjectReturnsSubpackageName()
  {
    JPypePackage instance = new JPypePackage("java");
    assertEquals(instance.getObject("lang"), "java.lang");
  }

  @Test
  public void testGetObjectNotFoundReturnsNull()
  {
    JPypePackage instance = new JPypePackage("java.lang");
    assertNull(instance.getObject("ThisClassDoesNotExistXYZ"));
  }

  @Test
  public void testGetObjectNonPublicClassReturnsNull()
  {
    // java.lang.ApplicationShutdownHooks is package-private.
    JPypePackage instance = new JPypePackage("java.lang");
    assertNull(instance.getObject("ApplicationShutdownHooks"));
  }

  /**
   * A keyword-mangled name (kw_) is looked up unmangled first, then as
   * written.
   */
  @Test
  public void testGetObjectKeywordMangledName()
  {
    JPypeKeywords.setKeywords(new String[]
    {
      "zzkw"
    });
    JPypePackage instance = new JPypePackage("java.lang");
    assertNull(instance.getObject("zzkw_"));
  }

  @Test
  public void testGetContents()
  {
    JPypePackage instance = new JPypePackage("java.lang");
    String[] contents = instance.getContents();
    Arrays.sort(contents);
    assertEquals(Arrays.copyOfRange(contents, 0, 2), new String[]
    {
      "AbstractMethodError", "Appendable"
    });
    List<String> list = Arrays.asList(contents);
    assertTrue(list.contains("String"));
    assertTrue(list.contains("invoke"));
    // Non-public classes are filtered out.
    assertFalse(list.contains("ApplicationShutdownHooks"));
  }

  @Test
  public void testGetContentsSkipsNullEntries()
  {
    JPypePackage instance = new JPypePackage("java.lang");
    instance.contents.put("__coverageTestNullEntry__", null);
    for (String s : instance.getContents())
      assertNotEquals(s, "__coverageTestNullEntry__");
  }

  @Test
  public void testIsPublicRealClassFiles() throws Exception
  {
    Path classes = Paths.get(JPypePackage.class.getProtectionDomain().getCodeSource().getLocation().toURI());
    assertTrue(JPypePackage.isPublic(classes.resolve("org/jpype/pkg/JPypePackage.class")));
    // A private nested class is compiled without ACC_PUBLIC.
    assertFalse(JPypePackage.isPublic(classes.resolve("org/jpype/pkg/JPypePackageManager$ModuleDirectory.class")));
  }

  @Test
  public void testIsPublicMissingFileReturnsFalse()
  {
    assertFalse(JPypePackage.isPublic(Paths.get("/no/such/file/Bogus.class")));
  }

  @Test
  public void testIsPublicBadMagicReturnsFalse() throws IOException
  {
    assertFalse(JPypePackage.isPublic(classFile(new byte[10])));
  }

  @Test
  public void testIsPublicTruncatedReturnsFalse() throws IOException
  {
    // Valid magic but the stream ends inside the header.
    assertFalse(JPypePackage.isPublic(classFile(new byte[]
    {
      (byte) 0xCA, (byte) 0xFE, (byte) 0xBA, (byte) 0xBE, 0, 0
    })));
  }

  /**
   * A constant pool with one entry whose tag (2) is not a valid tag takes the
   * default branch of the constant-pool scan.
   */
  @Test
  public void testIsPublicUnsupportedConstantPoolTagReturnsFalse() throws IOException
  {
    assertFalse(JPypePackage.isPublic(classFile(new byte[]
    {
      (byte) 0xCA, (byte) 0xFE, (byte) 0xBA, (byte) 0xBE,
      0, 0, 0, 0x34,
      0, 2,
      2, 0, 0
    })));
  }

  /**
   * Hand-built constant pool covering every tag width the scanner knows,
   * followed by the access flags.
   */
  @Test
  public void testIsPublicWalksAllConstantPoolTags() throws IOException
  {
    byte[] pool = new byte[]
    {
      1, 0, 2, 'h', 'i', // Utf8 "hi"
      7, 0, 1, // Class
      15, 1, 0, 1, // MethodHandle (1 extra byte)
      3, 0, 0, 0, 0, // Integer (2 extra bytes)
      5, 0, 0, 0, 0, 0, 0, 0, 0 // Long (6 extra bytes, two slots)
    };
    // cpcount = number of entries + 1, where the Long takes two slots
    int cpcount = 6 + 1;
    for (int flags : new int[]
    {
      0x0021, 0x0020
    })
    {
      // Flags are followed by at least this_class; one byte of it is enough.
      byte[] data = new byte[10 + pool.length + 3];
      byte[] head =
      {
        (byte) 0xCA, (byte) 0xFE, (byte) 0xBA, (byte) 0xBE, 0, 0, 0, 0x34, 0, (byte) cpcount
      };
      System.arraycopy(head, 0, data, 0, 10);
      System.arraycopy(pool, 0, data, 10, pool.length);
      data[data.length - 3] = (byte) (flags >> 8);
      data[data.length - 2] = (byte) flags;
      assertEquals(JPypePackage.isPublic(classFile(data)), (flags & 1) == 1);
    }
  }

  @Test
  public void testCheckCacheRefreshesWhenClassLoaderCodeChanges() throws Exception
  {
    JPypeClassLoader cl = (JPypeClassLoader) JPypeContext.getInstance().getClassLoader();
    JPypePackage instance = new JPypePackage("java.lang");
    assertEquals(instance.code, cl.getCode());

    Path dir = Files.createTempDirectory("jpype-pkg-test");
    dir.toFile().deleteOnExit();
    cl.addPath(dir);
    assertNotEquals(instance.code, cl.getCode());

    instance.contents.clear();
    instance.getContents(); // runs checkCache
    assertEquals(instance.code, cl.getCode());
    assertFalse(instance.contents.isEmpty());

    // Unchanged code leaves the cached contents alone.
    instance.contents.put("__marker__", null);
    instance.checkCache();
    assertTrue(instance.contents.containsKey("__marker__"));
  }

  private static Path classFile(byte[] data) throws IOException
  {
    Path tmp = Files.createTempFile("bogus", ".class");
    tmp.toFile().deleteOnExit();
    Files.write(tmp, data);
    return tmp;
  }
}
