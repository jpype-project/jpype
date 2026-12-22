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
import sys
import jpype
import common


class ForNameTestCase(common.JPypeTestCase):

    def testForName(self):
        cls = jpype.JClass('java.lang.Class')
        test = cls.forName('jpype.overloads.Test1')
        # Should return a java.lang.Class, rather than the python wrapper for java.lang.Class
        self.assertTrue(type(test) == type(cls.class_))
        self.assertEqual(test.getName(), 'jpype.overloads.Test1')

    def testForNameFromThread(self):
        # A Python thread has no Java frame of the application above the call.
        import threading
        out = []

        def run():
            out.append(jpype.JClass('java.lang.Class').forName('jpype.overloads.Test1').getName())
        t = threading.Thread(target=run)
        t.start()
        t.join()
        self.assertEqual(out, ['jpype.overloads.Test1'])

    # ClassLoader.getSystemClassLoader() returns a boot-loader stub with
    # no dex visibility on Android - unlike desktop, where it happens to
    # be the same object as the app's own classloader (see doc/android.rst).
    @common.skipOnAndroid("ClassLoader.getSystemClassLoader() has no dex visibility on Android")
    def testForName2(self):
        cls = jpype.JClass('java.lang.Class')
        clsloader = jpype.JClass(
            'java.lang.ClassLoader').getSystemClassLoader()
        test = cls.forName('jpype.overloads.Test1', True, clsloader)
        # Should return a java.lang.Class, rather than the python wrapper for java.lang.Class
        self.assertTrue(type(test) == type(cls.class_))
        self.assertEqual(test.getName(), 'jpype.overloads.Test1')


def expectedFailureOnAndroid(func):
    if common.isAndroid():
        return common.unittest.expectedFailure(func)
    return func


class DriverManagerTestCase(common.JPypeTestCase):
    """ DriverManager checks that a driver is visible to its caller's class
    loader.  A driver from the application's own classes must be usable
    when DriverManager is called from Python. """

    URL = "jdbc:jpypeharness:test"

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        jpype.JClass('jpype.sql.HarnessDriver')  # registers the driver
        self.DriverManager = jpype.JClass('java.sql.DriverManager')

    def check(self):
        DriverManager = self.DriverManager
        driver = DriverManager.getDriver(self.URL)
        name = str(driver.getClass().getName())
        try:
            DriverManager.getConnection(self.URL)
        except jpype.JClass('java.sql.SQLException') as ex:
            return name, str(ex.getMessage())
        return name, None

    def testDriverManager(self):
        self.assertEqual(self.check(), ('jpype.sql.HarnessDriver',
                                        'HarnessDriver reached: ' + self.URL))

    # On Android a Python thread has no context class loader, which is what
    # DriverManager falls back to without a Java caller (#1690).
    @expectedFailureOnAndroid
    def testDriverManagerFromThread(self):
        # A Python thread has no Java frame of the application above the call.
        import threading
        out = []
        t = threading.Thread(target=lambda: out.append(self.check()))
        t.start()
        t.join()
        self.assertEqual(out, [('jpype.sql.HarnessDriver',
                                'HarnessDriver reached: ' + self.URL)])


class CallerSensitiveFallbackTestCase(common.JPypeTestCase):
    """ Without the CallerSensitive annotation (Android), only
    Class.forName(String) goes through Reflector0. """

    def testFallback(self):
        TypeManager = jpype.JClass('org.jpype.manager.TypeManager')
        Class = jpype.JClass('java.lang.Class')
        String = jpype.JClass('java.lang.String')
        ClassLoader = jpype.JClass('java.lang.ClassLoader')
        forName1 = Class.class_.getMethod('forName', String)
        forName3 = Class.class_.getMethod('forName', String, jpype.JBoolean, ClassLoader)
        getDriver = jpype.JClass('java.sql.DriverManager').class_.getMethod('getDriver', String)
        getName = Class.class_.getMethod('getName')
        toString = jpype.JClass('java.lang.Object').class_.getMethod('toString')
        cast = Class.class_.getMethod('cast', jpype.JClass('java.lang.Object'))
        getAnnotation = Class.class_.getMethod('getAnnotation', Class.class_)
        self.assertTrue(TypeManager.isCallerSensitiveFallback(forName1))
        for method in (forName3, getName, getDriver, toString, cast,
                       getAnnotation):
            self.assertFalse(TypeManager.isCallerSensitiveFallback(method), str(method))
