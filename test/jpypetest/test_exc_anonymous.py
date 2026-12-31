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
import pathlib
import unittest
import jpype
from jpype import java, JProxy
from jpype.types import *
import subrun


@subrun.TestCase(individual=True)
class AnonymousExceptionTestCase(unittest.TestCase):
    """ A broken wrapper here ends the process, so run in a child. """

    def setUp(self):
        root = pathlib.Path(__file__).parent.resolve()
        jpype.addClassPath(root / "../classes")
        jpype.startJVM()

    def checkException(self, ex, name="java.lang.RuntimeException$Anonymous"):
        self.assertIsInstance(ex, jpype.JException)
        self.assertEqual(ex.args, ("boom",))
        self.assertEqual(ex.message(), "boom")
        self.assertEqual(type(ex).__name__, name)
        self.assertIn("('boom')", repr(ex))
        self.assertIn("boom", str(ex))

        def rethrow():
            raise ex
        fixture = JClass("jpype.exc.AnonymousException")
        action = JProxy("java.lang.Runnable", dict={"run": rethrow})
        self.assertTrue(fixture.throwsSame(action, ex))

    def testThrown(self):
        try:
            JClass("jpype.exc.AnonymousException").throwIt()
        except java.lang.RuntimeException as ex:
            self.checkException(ex)
        else:
            self.fail("nothing was thrown")

    def testReturned(self):
        self.checkException(JClass("jpype.exc.AnonymousException").returnIt())

    def checkThrown(self, method, name):
        try:
            getattr(JClass("jpype.exc.AnonymousException"), method)()
        except jpype.JException as ex:
            self.assertTrue(ex.getClass().isAnonymousClass())
            self.checkException(ex, name)
            return ex
        else:
            self.fail("nothing was thrown")

    def testError(self):
        self.checkThrown("throwError", "java.lang.Error$Anonymous")

    def testOfLocalException(self):
        self.checkThrown("throwOfLocal",
                         "jpype.exc.AnonymousException$1Failure$Anonymous")

    def checkInterface(self, ex):
        # It is an exception and still works as its interface.
        Runnable = JClass("java.lang.Runnable")
        self.assertIsInstance(ex, java.lang.RuntimeException)
        self.assertIsInstance(ex, Runnable)
        ex.run()
        fixture = JClass("jpype.exc.AnonymousException")
        self.assertFalse(fixture.throwsSame(ex, ex))
        self.assertIsNotNone(JObject(ex, Runnable))

    def testThrownWithInterface(self):
        self.checkInterface(self.checkThrown(
            "throwInterface", "jpype.exc.AnonymousException$1Interface"))

    def testReturnedWithInterface(self):
        ex = JClass("jpype.exc.AnonymousException").returnInterface()
        self.assertTrue(ex.getClass().isAnonymousClass())
        self.checkException(ex, "jpype.exc.AnonymousException$1Interface")
        self.checkInterface(ex)

    def testOfLocalClass(self):
        fixture = JClass("jpype.exc.AnonymousException")
        names = [type(obj).__name__
                 for obj in (fixture.ofLocal(), fixture.ofOtherLocal())]
        self.assertEqual(names, ["jpype.exc.AnonymousException$1Local$Anonymous",
                                 "jpype.exc.AnonymousException$1Other$Anonymous"])
