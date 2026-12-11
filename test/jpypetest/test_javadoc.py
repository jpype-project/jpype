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

    def testEntities(self):
        html = JClass("org.jpype.html.Html")
        for k, v in html.ENTITIES.items():
            u = html.decode("&" + str(k) + ";")
            self.assertIsInstance(u, JString)
            self.assertEqual(len(u), 1)
            self.assertEqual(ord(u[0][0]), v)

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
