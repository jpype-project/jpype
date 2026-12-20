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
import jpype
from jpype.types import *
from jpype import java
import common


class HtmlTestCase(common.JPypeTestCase):

    def setUp(self):
        common.JPypeTestCase.setUp(self)

    def testSingleQuotedAttributes(self):
        html = JClass("org.jpype.html.Html")
        doc = html.newParser().parse(
            """<a id="a" href='link' title='say "hello"' lang="en">text</a>""")
        anchor = doc.getElementsByTagName("a").item(0)
        self.assertEqual(str(anchor.getAttribute("id")), "a")
        self.assertEqual(str(anchor.getAttribute("href")), "link")
        self.assertEqual(str(anchor.getAttribute("title")), 'say "hello"')
        self.assertEqual(str(anchor.getAttribute("lang")), "en")

    def testEntities(self):
        html = JClass("org.jpype.html.Html")
        for k, v in html.ENTITIES.items():
            u = html.decode("&" + str(k) + ";")
            self.assertIsInstance(u, JString)
            self.assertEqual(len(u), 1)
            self.assertEqual(ord(u[0][0]), v)

    def testEntitiesAdjacent(self):
        html = JClass("org.jpype.html.Html")
        for text, expected in [("&lt;&gt;", "<>"),
                               ("{@code a &amp;&amp; b}", "{@code a && b}"),
                               ("Map&lt;String, List&lt;String&gt;&gt;",
                                "Map<String, List<String>>"),
                               ("x &lt;&lt; 2", "x << 2"),
                               ("&#65;&#66;&#x43;", "ABC")]:
            self.assertEqual(str(html.decode(text)), expected)

    def testEntitiesMalformed(self):
        # Documentation text must never lose its docstring to a decode error;
        # anything that is not a well formed entity is left as written.
        html = JClass("org.jpype.html.Html")
        for text in ["AT&T", "a & b", "trailing &", "&unknown;", "&;",
                     "&#;", "&#xZZ;", "R&D; &", "&amp"]:
            self.assertEqual(str(html.decode(text)), text)

    def testEntitiesNumeric(self):
        html = JClass("org.jpype.html.Html")
        # Above the BMP: one code point (a surrogate pair in Java)
        self.assertEqual(str(html.decode("&#128512;")), "\U0001F600")
        self.assertEqual(str(html.decode("&#x1F600;")), "\U0001F600")
        # NUL, lone surrogates and out-of-range become U+FFFD
        for ref in ["&#0;", "&#xD800;", "&#1114112;", "&#99999999999999;"]:
            self.assertEqual(str(html.decode("x" + ref + "y")), "x\ufffdy")
        # Missing semicolon on a numeric reference is tolerated
        self.assertEqual(str(html.decode("&#65 b")), "A b")

    def testRendererLongFirstWord(self):
        # A first word longer than the line width must not lose its first
        # character to a line break.
        R = JClass("org.jpype.javadoc.JavadocRenderer")
        m = R.class_.getDeclaredMethod(
            "formatWidth", java.lang.StringBuilder, java.lang.String,
            java.lang.Integer.TYPE, java.lang.Integer.TYPE, java.lang.Boolean.TYPE)
        m.setAccessible(True)
        word = "A" * 130
        sb = java.lang.StringBuilder()
        m.invoke(None, sb, word + " tail", java.lang.Integer(120),
                 java.lang.Integer(0), java.lang.Boolean(False))
        out = str(sb.toString())
        self.assertTrue(out.startswith(word), out[:20])
        self.assertIn("tail", out)

    def testParseErrorMessage(self):
        # A parse error reports what was wrong, not a fixed placeholder.
        parser = JClass("org.jpype.html.Html").newParser()
        with self.assertRaisesRegex(java.lang.RuntimeException, "Expected -"):
            parser.parse("<!-x>")

    def testClass(self):
        JC = jpype.JClass("jpype.doc.Test")
        jd = JC.__doc__
        self.assertIsInstance(jd, str)
        self.assertRegex(jd, "random stuff")
        # A cross-reference to a JDK platform class (java.lang.Object). This
        # is the case that silently produced mangled output on JDK 17+
        # (https://... treated as a local reference) - assert it resolved
        # to something readable rather than a scraped-URL path.
        self.assertIn("Object", jd)
        self.assertNotIn("docs.oracle.com.en.java", jd)

    def testMethod(self):
        JC = jpype.JClass("jpype.doc.Test")
        jd = JC.methodOne.__doc__
        self.assertIsInstance(jd, str)
        self.assertRegex(jd, "something special")
        self.assertIn("Parameters:", jd)
        self.assertIn("Returns:", jd)
        self.assertNotIn("docs.oracle.com.en.java", jd)


class HtmlParserTestCase(common.JPypeTestCase):

    def parse(self, text):
        return JClass("org.jpype.html.Html").newParser().parse(text)

    def testModernJavadocSections(self):
        # Recent doclets wrap both kinds of signature and their notes in
        # a horizontal-scroll div. The original, unwrapped layout still works.
        extractor = JClass("org.jpype.javadoc.JavadocExtractor")
        for wrapper in ('<div class="horizontal-scroll">%s</div>', '%s'):
            with self.subTest(wrapper=wrapper):
                description = wrapper % (
                    '<div class="type-signature"><span class="modifiers">public class </span>'
                    '<span class="element-name type-name-label">Sample&lt;T&gt;</span></div>')
                member = wrapper % (
                    '<div class="member-signature"><span class="modifiers">public</span>&nbsp;'
                    '<span class="element-name">Sample</span><wbr><span class="parameters">'
                    '(<a href="#type-param-T">T</a>&nbsp;value)</span></div>'
                    '<div class="block">Create a sample.</div>'
                    '<dl class="notes"><dt>Parameters:</dt><dd><code>value</code> - the value</dd>'
                    '<dt>Throws:</dt><dd><code>IllegalArgumentException</code> - if empty</dd></dl>')
                doc = self.parse(
                    '<html><body><section class="class-description"><hr>' + description + '</section>'
                    '<section class="constructor-details"><ul><li><section class="detail">'
                    '<h3>Sample</h3>' + member + '</section></li></ul></section></body></html>')
                result = extractor.extractDocument(java.lang.Object.class_, doc)
                self.assertIn("public class Sample<T>", str(result.description))
                ctor = str(result.ctors).replace("\u00a0", " ")
                self.assertIn("public Sample(T value)\n\n    Create a sample.", ctor)
                self.assertIn("Parameters:\n        value (T): the value", ctor)
                self.assertIn("Raises:\n        IllegalArgumentException: if empty", ctor)

    def testMultiByteAcrossBuffer(self):
        # Text is passed on in 1024-byte parts; a character cut between two
        # of them must still decode.
        for pad in range(1010, 1030):
            text = "a" * pad + "é€\U0001F600end"
            html = "<p>" + text + "</p>"
            stream = java.io.ByteArrayInputStream(html.encode("utf-8"))
            for doc in (self.parse(html), self.parse(stream)):
                self.assertEqual(str(doc.getDocumentElement().getTextContent()),
                                 text, "pad %d" % pad)

    def testStrayCloseTag(self):
        # A close tag for an element that is not open is ignored.
        doc = self.parse("<html><body><div>a</span>b</div></body></html>")
        div = doc.getElementsByTagName("div").item(0)
        self.assertEqual(str(div.getTextContent()), "ab")

    def testStrayCloseTagInOptional(self):
        # Elements whose close tag is optional are not closed by it either.
        doc = self.parse("<html><body><p>a</span>b</p></body></html>")
        self.assertEqual(str(doc.getElementsByTagName("p").item(0).getTextContent()), "ab")
        doc = self.parse("<table><tr><td>a</span>b</td><td>c</td></tr></table>")
        tds = doc.getElementsByTagName("td")
        self.assertEqual(tds.getLength(), 2)
        self.assertEqual(str(tds.item(0).getTextContent()), "ab")
        self.assertEqual(str(tds.item(1).getParentNode().getNodeName()), "tr")

    def testUnclosedTag(self):
        # </div> closes the <b> left open inside it, and what follows goes
        # after the div.
        doc = self.parse("<html><body><div><b>x</div><p>y</p></body></html>")
        p = doc.getElementsByTagName("p").item(0)
        self.assertEqual(str(p.getParentNode().getNodeName()), "body")

    def testUnclosedTagsBelowOutermost(self):
        # Closing the outermost element while others are still open is
        # ignored, rather than ending the document.
        doc = self.parse("<div><b>x</div><p>y</p>")
        self.assertIn("y", str(doc.getDocumentElement().getTextContent()))

    def testLongAttribute(self):
        # An attribute value longer than the parser's 1024-byte buffer is
        # kept whole, including a '/' or a multi-byte character where the
        # buffer fills, and the attributes around it are still read.
        for pad in range(1000, 1040, 3):
            for tail in ("/a/b/c", "\u00e9\u20ac\U0001F600"):
                value = "x" * pad + tail + "y" * 1500
                html = '<a checked href="%s" title="z">t</a>' % value
                stream = java.io.ByteArrayInputStream(html.encode("utf-8"))
                for how, doc in (("string", self.parse(html)), ("stream", self.parse(stream))):
                    where = "pad %d, tail %r, %s" % (pad, tail, how)
                    a = doc.getElementsByTagName("a").item(0)
                    attrs = a.getAttributes()
                    names = sorted(str(attrs.item(i).getName())
                                   for i in range(attrs.getLength()))
                    self.assertEqual(names, ["checked", "href", "title"], where)
                    self.assertEqual(str(a.getAttribute("href")), value, where)
                    self.assertEqual(str(a.getAttribute("title")), "z", where)
