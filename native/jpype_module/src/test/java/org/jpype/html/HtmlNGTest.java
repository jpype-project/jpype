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
package org.jpype.html;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Attr;
import org.w3c.dom.Document;
import org.w3c.dom.DocumentFragment;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import static org.testng.Assert.*;
import org.testng.annotations.Test;

/**
 * The HTML parser, tree builder and writer used to read javadoc pages.
 */
public class HtmlNGTest
{

  /**
   * Parses the markup inside a single root element and writes it back.
   */
  private static String roundTrip(String html) throws IOException
  {
    Document doc = Html.newParser().parse("<root>" + html + "</root>");
    return HtmlWriter.asString(doc.getDocumentElement());
  }

  private static String inRoot(String html)
  {
    return "<root>" + html + "</root>";
  }

//<editor-fold desc="parser">
  @Test
  public void testNestedElements() throws IOException
  {
    assertEquals(roundTrip("<x><y><z>deep</z></y></x>"), inRoot("<x><y><z>deep</z></y></x>"));
  }

  @Test
  public void testTagNamesLowercased() throws IOException
  {
    assertEquals(roundTrip("<P>Upper</P>"), inRoot("<p>Upper</p>"));
  }

  @Test
  public void testParseInputStream() throws IOException
  {
    // Longer than the parser's 1024 byte read buffer.
    StringBuilder sb = new StringBuilder("<root>");
    for (int i = 0; i < 200; ++i)
      sb.append("<b>").append(i).append("</b>");
    sb.append("</root>");
    byte[] bytes = sb.toString().getBytes(StandardCharsets.UTF_8);
    Document doc = Html.newParser().parse(new ByteArrayInputStream(bytes));
    assertEquals(doc.getElementsByTagName("b").getLength(), 200);
    assertEquals(HtmlWriter.asString(doc.getDocumentElement()), sb.toString());
  }

  @Test
  public void testOptionalCloseParagraph() throws IOException
  {
    assertEquals(roundTrip("<p>one<p>two"), inRoot("<p>one</p><p>two</p>"));
  }

  @Test
  public void testOptionalCloseListItems() throws IOException
  {
    assertEquals(roundTrip("<ul><li>a<li>b</ul>"), inRoot("<ul><li>a</li><li>b</li></ul>"));
  }

  @Test
  public void testOptionalCloseDefinitionList() throws IOException
  {
    assertEquals(roundTrip("<dl><dt>t<dd>d<dt>t2</dl>"),
            inRoot("<dl><dt>t</dt><dd>d</dd><dt>t2</dt></dl>"));
  }

  @Test
  public void testUnterminatedElementClosedByParent() throws IOException
  {
    assertEquals(roundTrip("<div>unterminated"), inRoot("<div>unterminated</div>"));
  }

  @Test
  public void testMissingCloseTagRecovered() throws IOException
  {
    assertEquals(roundTrip("<div><span>x</div>"), inRoot("<div><span>x</span></div>"));
  }

  @Test
  public void testVoidElements() throws IOException
  {
    assertEquals(roundTrip("a<br>b<hr>"), inRoot("a<br>b<hr>"));
  }

  @Test
  public void testSelfClosedElement() throws IOException
  {
    assertEquals(roundTrip("<div a=\"1\"/>"), inRoot("<div a=\"1\"/>"));
  }

  @Test
  public void testAttributes() throws IOException
  {
    Document doc = Html.newParser().parse("<div a=\"1\" d b=\"two words\" c=3>x</div>");
    Element e = doc.getDocumentElement();
    assertEquals(e.getAttribute("a"), "1");
    assertEquals(e.getAttribute("b"), "two words");
    assertEquals(e.getAttribute("c"), "3");
    assertEquals(e.getAttribute("d"), "d");
  }

  @Test
  public void testCommentAndCData() throws IOException
  {
    assertEquals(roundTrip("<div><!-- note --><![CDATA[raw <stuff>]]></div>"),
            inRoot("<div><!-- note --><![CDATA[raw <stuff>]]></div>"));
  }

  @Test
  public void testDoctypeDirective() throws IOException
  {
    Document doc = Html.newParser().parse(
            "<!DOCTYPE html><html><head><title>T</title></head><body>b</body></html>");
    Node first = doc.getFirstChild();
    assertEquals(first.getNodeType(), Node.PROCESSING_INSTRUCTION_NODE);
    assertEquals(HtmlWriter.asString(first), "<!DOCTYPE html>");
    assertEquals(HtmlWriter.asString(doc.getDocumentElement()),
            "<html><head><title>T</title></head><body>b</body></html>");
  }

  @Test
  public void testEntitiesKeptRaw() throws IOException
  {
    // Text is stored undecoded; decoding happens later in the javadoc pass.
    assertEquals(roundTrip("<b>a &amp; b</b>"), inRoot("<b>a &amp; b</b>"));
    assertEquals(roundTrip("<a href=\"x?a=1&amp;b=2\">l</a>"),
            inRoot("<a href=\"x?a=1&amp;b=2\">l</a>"));
  }
//</editor-fold>
//<editor-fold desc="tree handler">

  @Test
  public void testHandlerGetPath()
  {
    HtmlTreeHandler h = new HtmlTreeHandler();
    h.startDocument();
    h.startElement("div", "class=\"outer\"");
    h.startElement("span", null);
    assertEquals(h.getPath(), "/div[class=outer ]/span");
    h.endElement("span");
    h.endElement("div");
    h.endDocument();
    assertEquals(h.getPath(), "");
  }

  @Test(expectedExceptions = RuntimeException.class, expectedExceptionsMessageRegExp = "Empty stack")
  public void testHandlerEndOnEmptyStack()
  {
    new HtmlTreeHandler().endElement("div");
  }

  @Test(expectedExceptions = RuntimeException.class, expectedExceptionsMessageRegExp = "bad text.*")
  public void testHandlerTextWithAngleBracket()
  {
    HtmlTreeHandler h = new HtmlTreeHandler();
    h.startElement("div", null);
    h.text("a < b");
  }

  @Test(expectedExceptions = RuntimeException.class)
  public void testHandlerBadComment()
  {
    HtmlTreeHandler h = new HtmlTreeHandler();
    h.startElement("div", null);
    h.comment(">");
  }

  @Test
  public void testHandlerTextOutsideRootIgnored() throws IOException
  {
    HtmlTreeHandler h = new HtmlTreeHandler();
    h.text("");
    h.text("ignored");
    h.startElement("div", null);
    h.text("kept");
    h.endElement("div");
    Document doc = (Document) h.getResult();
    assertEquals(doc.getChildNodes().getLength(), 1);
    assertEquals(HtmlWriter.asString(doc.getDocumentElement()), "<div>kept</div>");
  }

  /**
   * A close tag that does not match the open element is ignored a few
   * times, then treated as an error.
   */
  @Test
  public void testHandlerMismatchedCloseTags()
  {
    HtmlTreeHandler h = new HtmlTreeHandler();
    h.startElement("div", null);
    h.startElement("span", null);
    for (int i = 0; i < 3; ++i)
      h.endElement("div");
    assertEquals(h.getPath(), "/div/span");
    try
    {
      h.endElement("div");
      fail("expected mismatch error");
    } catch (RuntimeException ex)
    {
      assertTrue(ex.getMessage().startsWith("mismatch element"), ex.getMessage());
    }
  }

  @Test
  public void testHandlerOptionalEndClosedByOuterTag() throws IOException
  {
    HtmlTreeHandler h = new HtmlTreeHandler();
    h.startElement("ul", null);
    h.startElement("li", null);
    h.text("a");
    h.endElement("ul");
    Document doc = (Document) h.getResult();
    assertEquals(HtmlWriter.asString(doc.getDocumentElement()), "<ul><li>a</li></ul>");
  }
//</editor-fold>
//<editor-fold desc="writer">

  @Test
  public void testWriterNodeTypes() throws Exception
  {
    Document doc = DocumentBuilderFactory.newInstance().newDocumentBuilder().newDocument();
    DocumentFragment frag = doc.createDocumentFragment();
    Element e = doc.createElement("p");
    e.setAttribute("id", "x");
    e.appendChild(doc.createTextNode("text"));
    frag.appendChild(e);
    frag.appendChild(doc.createComment("c"));
    frag.appendChild(doc.createCDATASection("d"));
    frag.appendChild(doc.createProcessingInstruction("DOCTYPE", "html"));
    frag.appendChild(doc.createElement("empty"));
    frag.appendChild(doc.createElement("br"));
    assertEquals(HtmlWriter.asString(frag),
            "<p id=\"x\">text</p><!--c--><![CDATA[d]]><!DOCTYPE html><empty/><br>");
  }

  @Test
  public void testWriterNull() throws IOException
  {
    assertEquals(HtmlWriter.asString(null), "NULL");
  }

  @Test(expectedExceptions = RuntimeException.class, expectedExceptionsMessageRegExp = "unhandled.*")
  public void testWriterUnhandledNode() throws Exception
  {
    Document doc = DocumentBuilderFactory.newInstance().newDocumentBuilder().newDocument();
    HtmlWriter.asString(doc);
  }

  @Test
  public void testWriterToStream() throws Exception
  {
    Document doc = DocumentBuilderFactory.newInstance().newDocumentBuilder().newDocument();
    ByteArrayOutputStream baos = new ByteArrayOutputStream();
    try (HtmlWriter w = new HtmlWriter(baos))
    {
      w.write(doc.createTextNode("hello"));
    }
    assertEquals(baos.toString("UTF-8"), "hello");
  }
//</editor-fold>
//<editor-fold desc="attributes and entities">

  @Test
  public void testParseAttributes() throws Exception
  {
    Document doc = DocumentBuilderFactory.newInstance().newDocumentBuilder().newDocument();
    List<Attr> attrs = Html.parseAttributes(doc, "a=\"1\"   b='2' c=3 title=\"y z\"");
    assertEquals(attrs.size(), 4);
    assertEquals(attrs.get(0).getName(), "a");
    assertEquals(attrs.get(0).getValue(), "1");
    assertEquals(attrs.get(1).getValue(), "2");
    assertEquals(attrs.get(2).getValue(), "3");
    assertEquals(attrs.get(3).getValue(), "y z");
  }

  @Test
  public void testDecode()
  {
    assertEquals(Html.decode("no entities"), "no entities");
    assertEquals(Html.decode("a &amp; b &lt; c"), "a & b < c");
    assertEquals(Html.decode("&#65;"), "A");
    assertEquals(Html.decode("&#169;"), "©");
    assertEquals(Html.decode("&#8364;"), "€");
    assertEquals(Html.decode("&nbsp;x"), " x");
    // A numeric entity without the trailing semicolon.
    assertEquals(Html.decode("&#66x"), "Bx");
    // A trailing ampersand is left alone.
    assertEquals(Html.decode("end&"), "end&");
  }

  @Test(expectedExceptions = RuntimeException.class, expectedExceptionsMessageRegExp = "Bad entity bogus")
  public void testDecodeUnknownEntity()
  {
    Html.decode("a &bogus; b");
  }

  @Test
  public void testEntityTableLoaded()
  {
    assertEquals(Html.ENTITIES.get("amp"), Integer.valueOf('&'));
    assertTrue(Html.ENTITIES.size() > 200);
  }
//</editor-fold>
}
