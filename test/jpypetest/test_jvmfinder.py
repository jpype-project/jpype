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
# part of JPype1; author Martin K. Scherer; 2014
# from unittest import mock
import os
import pathlib
import struct
import sys
import tempfile
import unittest
from unittest import mock

from jpype._jvmfinder import (_checkJVMArch, LinuxJVMFinder, JVMNotSupportedException,
                              DarwinJVMFinder, WindowsJVMFinder)
import common


class JVMFinderTest(unittest.TestCase):
    """
    test some methods to obtain a jvm.
    """

    def test_find_libjvm(self):
        """
        test JVMFinder.find_libjvm does not return broken jvm implementation.
        """
        walk_fake = [('jre', ('lib',), ()),
                     ('jre/lib', ('amd64',), ()),
                     ('jre/lib/amd64',
                      # cacoa and jamvm are not supported.
                      ('cacao', 'jamvm', 'server'), ()),
                     ('jre/lib/amd64/cacao',
                      ('',), ('libjvm.so',)),
                     ('jre/lib/amd64/jamvm',
                      ('',), ('libjvm.so',)),
                     ('jre/lib/amd64/server',
                      ('',), ('libjvm.so',)),
                     ]
        with mock.patch('os.walk') as mockwalk:
            # contains broken and working jvms
            mockwalk.return_value = walk_fake

            finder = LinuxJVMFinder()
            p = finder.find_libjvm('arbitrary java home')
            # cacoa and javmvm should not be found
            self.assertEqual(
                p, os.path.join('jre/lib/amd64/server', 'libjvm.so'), 'wrong jvm returned')

    def test_find_libjvm_unsupported_jvm(self):
        """Checks for the case only unsupported JVM impls are being found."""
        walk_fake = [('jre', ('lib',), ()),
                     ('jre/lib', ('amd64',), ()),
                     ('jre/lib/amd64',
                      # cacoa and jamvm are not supported.
                      ('cacao', 'jamvm', ), ()),
                     ('jre/lib/amd64/cacao',
                      ('',), ('libjvm.so',)),
                     ('jre/lib/amd64/jamvm',
                      ('',), ('libjvm.so',)),
                     ]
        with mock.patch('os.walk') as mockwalk:
            # contains broken and working jvms
            mockwalk.return_value = walk_fake

            finder = LinuxJVMFinder()
            with self.assertRaises(JVMNotSupportedException):
                finder.find_libjvm('arbitrary java home')

    def test_check_jvm_arch_on_arm64(self):
        PE_HEADER_POINTER_OFFSET = 0x3C
        PE_HEADER_OFFSET = 0x80
        PE_SIGNATURE_SIZE = 4
        IMAGE_FILE_MACHINE_ARM64 = 43620
        PYTHON_64_BIT_MAXSIZE = 2**63

        with tempfile.NamedTemporaryFile(delete=False) as test_file:
            test_file.write(b"MZ")
            test_file.seek(PE_HEADER_POINTER_OFFSET)
            test_file.write(struct.pack("<L", PE_HEADER_OFFSET))
            test_file.seek(PE_HEADER_OFFSET + PE_SIGNATURE_SIZE)
            test_file.write(struct.pack("<H", IMAGE_FILE_MACHINE_ARM64))
            path = test_file.name

        try:
            _checkJVMArch(path, maxsize=PYTHON_64_BIT_MAXSIZE)
        finally:
            os.remove(path)

    @mock.patch('os.walk')
    @mock.patch('os.path.exists')
    @mock.patch('os.path.realpath')
    def test_get_from_bin(self, mock_real_path, mock_path_exists, mock_os_walk):
        """
        test _get_from_bin method (used in linux and darwin)
        '/usr/bin/java' => some jre/jdk path
        """
        java_path = '/usr/lib/jvm/java-6-openjdk-amd64/bin/java'

        mock_os_walk.return_value = [
            ('/usr/lib/jvm/java-6-openjdk-amd64/jre/lib/amd64/server', ('',), ('libjvm.so',))]
        mock_path_exists.return_value = True
        mock_real_path.return_value = '/usr/lib/jvm/java-6-openjdk-amd64/bin/java'

        finder = LinuxJVMFinder()
        p = finder._get_from_bin()

        self.assertEqual(
            p, os.path.join('/usr/lib/jvm/java-6-openjdk-amd64/jre/lib/amd64/server', 'libjvm.so'))

    # Exercises DarwinJVMFinder's macOS-specific lookup path, which pulls
    # in the `packaging` module - not bundled for this Android build (not
    # itself relevant to Android anyway, since this is testing macOS
    # discovery logic, not anything that runs on-device).
    @common.skipOnAndroid("packaging module not bundled; tests macOS-only logic")
    @mock.patch('platform.mac_ver')
    def testDarwinBinary(self, mock_mac_ver):
        # this version has java_home binary
        mock_mac_ver.return_value = ('10.6.8', '', '')

        expected = '/System/Library/Java/JavaVirtualMachines/1.6.0.jdk/Contents/Home\n'

        finder = DarwinJVMFinder()

        # fake check_output
        with mock.patch('subprocess.check_output') as mock_checkoutput:
            mock_checkoutput.return_value = expected
            p = finder._javahome_binary()
            self.assertEqual(p, expected.strip())

        # this version has no java_home binary
        mock_mac_ver.return_value = ('10.5', '', '')
        p = finder._javahome_binary()
        self.assertEqual(p, None)

    def testLinuxGetFromBin(self):
        finder = LinuxJVMFinder()

        def f(s):
            return s
        with mock.patch('os.path') as pathmock, \
                mock.patch('jpype._jvmfinder.JVMFinder.find_libjvm') as mockfind:
            pathmock.exists.return_value = True
            pathmock.realpath = f
            pathmock.abspath = f
            pathmock.dirname = os.path.dirname
            pathmock.join = os.path.join
            finder._get_from_bin()
            self.assertEqual(
                pathmock.dirname.mock_calls[0][1], (finder._java,))

    def test_windows_jdk_registry(self):
        registry = mock.MagicMock()
        keys = {r"SOFTWARE\JavaSoft\JDK": {"CurrentVersion": "17"},
                "17": {"RuntimeLib": "jdk.dll"}}

        def open_key(parent, name):
            if name not in keys:
                raise FileNotFoundError(name)
            key = mock.MagicMock()
            key.__enter__.return_value = key
            key.values = keys[name]
            return key

        def query(key, name):
            if name not in key.values:
                raise FileNotFoundError(name)
            return key.values[name], 1

        registry.OpenKey.side_effect = open_key
        registry.QueryValueEx.side_effect = query
        with mock.patch.dict(sys.modules, {"winreg": registry}):
            find = WindowsJVMFinder._get_from_registry
            self.assertEqual(find(), "jdk.dll")
            with tempfile.TemporaryDirectory() as home:
                dll = pathlib.Path(home, "bin", "server", "jvm.dll")
                dll.parent.mkdir(parents=True)
                keys["17"] = {"JavaHome": home}
                self.assertIsNone(find())
                dll.touch()
                self.assertEqual(find(), str(dll))
                keys[r"SOFTWARE\JavaSoft\JRE"] = {"CurrentVersion": "8"}
                keys["8"] = {"RuntimeLib": "jre.dll"}
                self.assertEqual(find(), "jre.dll")

    @unittest.skipIf(sys.platform != "win", "only on windows")
    def testWindowsRegistry(self):
        finder = WindowsJVMFinder()
        jvm_home = pathlib.Path(finder.get_jvm_path())
        assert jvm_home.exists()
        assert jvm_home.is_dir()

if __name__ == '__main__':
    unittest.main()
