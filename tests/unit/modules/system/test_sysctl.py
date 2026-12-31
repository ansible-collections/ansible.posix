from __future__ import absolute_import, division, print_function

__metaclass__ = type

import os
import tempfile

from ansible_collections.ansible.posix.tests.unit.compat import unittest
from ansible_collections.ansible.posix.tests.unit.compat.mock import (
    MagicMock,
    patch,
)
from ansible_collections.ansible.posix.plugins.modules.sysctl import (
    SysctlModule,
)


class SysctlStderrFailedTestCase(unittest.TestCase):

    def setUp(self):
        self.sysctl = SysctlModule.__new__(SysctlModule)

    def test_procps_invalid_argument(self):
        self.assertTrue(
            self.sysctl._stderr_failed(
                'sysctl: setting key "kernel.shmmax": Invalid argument\n'
            )
        )

    def test_procps_read_only_filesystem(self):
        self.assertTrue(
            self.sysctl._stderr_failed(
                'sysctl: setting key "net.ipv4.ip_forward": '
                'Read-only file system\n'
            )
        )

    def test_busybox_unknown_key(self):
        self.assertTrue(
            self.sysctl._stderr_failed(
                "sysctl: error: 'test.invalid' is an unknown key\n"
            )
        )

    def test_busybox_unknown_key_multiline(self):
        err = (
            "net.ipv4.ip_forward = 1\n"
            "sysctl: error: 'test.invalid' is an unknown key\n"
        )
        self.assertTrue(self.sysctl._stderr_failed(err))

    def test_busybox_error_setting_key(self):
        self.assertTrue(
            self.sysctl._stderr_failed(
                "sysctl: error setting key 'net.ipv4.ip_forward': "
                "Read-only file system\n"
            )
        )
        self.assertTrue(
            self.sysctl._stderr_failed(
                "sysctl: error setting key 'vm.swappiness': Invalid argument\n"
            )
        )

    def test_empty_or_non_error_stderr(self):
        self.assertFalse(self.sysctl._stderr_failed(""))
        self.assertFalse(
            self.sysctl._stderr_failed("net.ipv4.ip_forward = 1\n")
        )
        self.assertFalse(
            self.sysctl._stderr_failed(
                'sysctl: setting key "foo.bar": Permission denied\n'
            )
        )


class SysctlReloadBusyBoxTestCase(unittest.TestCase):

    def _make_module(self, sysctl_file, ignoreerrors=False):
        module = MagicMock(name='AnsibleModule')
        module.check_mode = False
        module.params = {
            'name': 'test.invalid',
            'value': '1',
            'state': 'present',
            'reload': True,
            'sysctl_set': False,
            'ignoreerrors': ignoreerrors,
            'sysctl_file': sysctl_file,
        }
        module.get_bin_path.return_value = '/sbin/sysctl'
        module.atomic_move.side_effect = os.rename
        module.fail_json.side_effect = RuntimeError('fail_json called')
        return module

    def test_reload_fails_on_busybox_rc_zero_unknown_key(self):
        tmp = tempfile.NamedTemporaryFile(
            prefix='ansible-sysctl-', delete=False
        )
        tmp.close()
        self.addCleanup(os.unlink, tmp.name)

        module = self._make_module(tmp.name, ignoreerrors=False)
        module.run_command.side_effect = [
            (1, '', ''),
            (0, '', "sysctl: error: 'test.invalid' is an unknown key\n"),
        ]

        with patch('platform.system', return_value='Linux'):
            with self.assertRaises(RuntimeError):
                SysctlModule(module)

        module.fail_json.assert_called_once()
        msg = module.fail_json.call_args[1]['msg']
        self.assertIn("Failed to reload sysctl:", msg)
        self.assertIn("sysctl: error: 'test.invalid' is an unknown key", msg)

    def test_reload_succeeds_when_ignoreerrors_suppresses_unknown_key(self):
        tmp = tempfile.NamedTemporaryFile(
            prefix='ansible-sysctl-', delete=False
        )
        tmp.close()
        self.addCleanup(os.unlink, tmp.name)

        module = self._make_module(tmp.name, ignoreerrors=True)
        module.run_command.side_effect = [
            (1, '', ''),
            (0, '', ''),
        ]

        with patch('platform.system', return_value='Linux'):
            result = SysctlModule(module)

        self.assertTrue(result.changed)
        reload_cmd = module.run_command.call_args_list[1][0][0]
        self.assertEqual(reload_cmd, ['/sbin/sysctl', '-e', '-p', tmp.name])
        module.fail_json.assert_not_called()
