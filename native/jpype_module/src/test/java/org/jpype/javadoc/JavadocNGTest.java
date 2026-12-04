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
package org.jpype.javadoc;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import org.jpype.html.Html;
import org.jpype.javadoc.fixture.DocFixture;
import org.jpype.javadoc.fixture.DocOther;
import org.testng.SkipException;
import org.testng.annotations.AfterClass;
import org.testng.annotations.BeforeClass;
import org.testng.annotations.Test;
import org.w3c.dom.Document;
import static org.testng.Assert.*;

/**
 * Runs the JDK's own javadoc tool over the fixture classes in
 * org.jpype.javadoc.fixture and feeds the generated pages through the HTML
 * parser, extractor, transformer and renderer. The page layout is whatever
 * the running JDK produces.  It passes with JDK 11, 17 and 21; CI runs it on
 * JDK 11.
 */
public class JavadocNGTest
{

  private static final String FIXTURE = "src/test/java/org/jpype/javadoc/fixture";
  private Path out;

  @BeforeClass
  public void generate() throws Exception
  {
    Path javadoc = Paths.get(System.getProperty("java.home"), "bin",
            File.separatorChar == '\\' ? "javadoc.exe" : "javadoc");
    if (!Files.isExecutable(javadoc))
      throw new SkipException("javadoc tool not available in " + javadoc);
    out = Files.createTempDirectory("jpype-javadoc-test");
    List<String> cmd = new ArrayList<>();
    cmd.add(javadoc.toString());
    cmd.add("-quiet");
    cmd.add("-Xdoclint:none");
    cmd.add("-tag");
    cmd.add("apiNote:a:API Note:");
    cmd.add("-tag");
    cmd.add("implSpec:a:Implementation Requirements:");
    cmd.add("-tag");
    cmd.add("implNote:a:Implementation Note:");
    cmd.add("-author");
    cmd.add("-version");
    cmd.add("-d");
    cmd.add(out.toString());
    cmd.add(FIXTURE + "/DocFixture.java");
    cmd.add(FIXTURE + "/DocOther.java");
    Process p = new ProcessBuilder(cmd).redirectErrorStream(true)
            .redirectOutput(out.resolve("javadoc.log").toFile()).start();
    int rc = p.waitFor();
    assertEquals(rc, 0, new String(Files.readAllBytes(out.resolve("javadoc.log"))));
  }

  @AfterClass(alwaysRun = true)
  public void cleanup() throws IOException
  {
    if (out == null)
      return;
    Files.walk(out).sorted(Comparator.reverseOrder()).map(Path::toFile).forEach(File::delete);
  }

  private Document page(Class<?> cls) throws IOException
  {
    Path html = out.resolve(cls.getName().replace('.', '/') + ".html");
    try (InputStream is = Files.newInputStream(html))
    {
      return Html.newParser().parse(is);
    }
  }

  private Javadoc extract(Class<?> cls) throws IOException
  {
    return JavadocExtractor.extractDocument(cls, page(cls));
  }

  private static void assertContains(String text, String... parts)
  {
    assertNotNull(text);
    for (String part : parts)
      assertTrue(text.contains(part), "missing '" + part + "' in:\n" + text);
  }

  @Test
  public void testDescription() throws IOException
  {
    Javadoc doc = extract(DocFixture.class);
    assertNotNull(doc.descriptionNode);
    assertContains(doc.description,
            "A class whose javadoc exercises the extractor",
            "**bold**", "*italic*", "*emphasis*", ":code:`inline code`",
            ":class:`~org.jpype.javadoc.fixture.DocOther`",
            ":meth:`~org.jpype.javadoc.fixture.DocFixture.compute`",
            "an entity & a non-breaking",
            "- first bullet", "- second bullet with :code:`code`",
            "1.  first step", "2.  second step",
            ".. code-block: java", "int x = 1;", "x += 2;",
            "A quoted remark.", "Term", "Definition",
            "A heading\n", "---------",
            "Text after a line", "break.",
            "1.2",
            "`an external page <https://example.invalid/>`");
  }

  @Test
  public void testConstructors() throws IOException
  {
    Javadoc doc = extract(DocFixture.class);
    assertEquals(doc.ctorsNode.size(), 2);
    assertContains(doc.ctors,
            "Creates an empty fixture.", "Creates a named fixture.",
            "the name to use.", "IllegalArgumentException", "if the name is");
  }

  @Test
  public void testMethods() throws IOException
  {
    Javadoc doc = extract(DocFixture.class);
    assertEquals(doc.methods.keySet(),
            new java.util.HashSet<>(java.util.Arrays.asList("compute", "collect", "compareTo", "toString")));
    // Overloads are merged under one name.
    assertContains(doc.methods.get("compute"),
            "Computes something.", "Computes with no label.",
            ":meth:`~org.jpype.javadoc.fixture.DocOther.helper`",
            ":meth:`~org.jpype.javadoc.fixture.DocFixture.ANSWER`",
            "a label for the result.", "Returns:", "the computed value.",
            "IOException", "IllegalStateException", "1.3");
    assertContains(doc.methods.get("collect"),
            "Deprecated.", ":meth:`~org.jpype.javadoc.fixture.DocFixture.compute`",
            "Collects values.", "the values to collect.");
    assertContains(doc.methods.get("toString"),
            "Returns a string.", "Overrides:",
            "API Note:", "This is a note for callers.",
            "Implementation Requirements:", "This is required of implementors.",
            "Implementation Note:", "This is a note for implementors.");
    assertContains(doc.methods.get("compareTo"), "Specified by:");
  }

  @Test
  public void testFields() throws IOException
  {
    Javadoc doc = extract(DocFixture.class);
    assertEquals(doc.fieldNodes.size(), 2);
    assertContains(doc.fields.get("ANSWER"), "The answer to everything.",
            ":meth:`~org.jpype.javadoc.fixture.DocFixture.compute`");
    assertContains(doc.fields.get("name"), "A mutable value.");
  }

  @Test
  public void testClassWithoutConstructorDocs() throws IOException
  {
    Javadoc doc = extract(DocOther.class);
    assertContains(doc.description, "A second class, linked to from");
    assertContains(doc.methods.get("helper"), "A helper.", "nothing useful.");
    assertNull(doc.fieldNodes);
  }

  /**
   * With transform and render switched off only the raw DOM nodes are kept.
   */
  @Test
  public void testExtractWithoutTransformOrRender() throws IOException
  {
    boolean transform = JavadocExtractor.transform;
    boolean render = JavadocExtractor.render;
    try
    {
      JavadocExtractor.transform = false;
      JavadocExtractor.render = false;
      Javadoc doc = extract(DocFixture.class);
      assertNotNull(doc.descriptionNode);
      assertNull(doc.description);
      assertEquals(doc.ctors, "");
      assertTrue(doc.methods.isEmpty());
      assertEquals(doc.methodNodes.size(), 5);
    } finally
    {
      JavadocExtractor.transform = transform;
      JavadocExtractor.render = render;
    }
  }

  @Test
  public void testNoDocumentationAvailable()
  {
    // Nothing on the class path documents the test class itself.
    assertNull(JavadocExtractor.getDocumentationAsStream(JavadocNGTest.class));
    assertNull(JavadocExtractor.getDocumentation(JavadocNGTest.class));
  }

  @Test
  public void testGetDocumentationFailureIsReported() throws IOException
  {
    // A page without any javadoc structure: the extractor fails on it, and
    // getDocumentation only rethrows when failures is set.
    boolean failures = JavadocExtractor.failures;
    try
    {
      JavadocExtractor.failures = true;
      Document doc = Html.newParser().parse("<html><body>nothing</body></html>");
      try
      {
        JavadocExtractor.extractDocument(DocFixture.class, doc);
        fail("expected failure on a page without javadoc");
      } catch (RuntimeException ex)
      {
        // expected
      }
    } finally
    {
      JavadocExtractor.failures = failures;
    }
  }

  @Test
  public void testRendererWrapsFailures()
  {
    try
    {
      new JavadocRenderer().render(null);
      fail("expected JavadocException");
    } catch (JavadocException ex)
    {
      assertNull(ex.node);
      assertNotNull(ex.getCause());
    }
  }

  @Test
  public void testToReference() throws IOException
  {
    JavadocTransformer t = new JavadocTransformer();
    JavadocTransformer.Workspace ws = new JavadocTransformer.Workspace(DocFixture.class);
    assertEquals(t.toReference(ws, "#compute(int)"),
            ":meth:`~org.jpype.javadoc.fixture.DocFixture.compute`");
    assertEquals(t.toReference(ws, "DocOther.html#helper()"),
            ":meth:`~org.jpype.javadoc.fixture.DocOther.helper`");
    assertEquals(t.toReference(ws, "DocOther.html"),
            ":class:`~org.jpype.javadoc.fixture.DocOther`");
    assertEquals(t.toReference(ws, "../../../../java/lang/String.html"),
            ":class:`~java.lang.String`");
  }
}
