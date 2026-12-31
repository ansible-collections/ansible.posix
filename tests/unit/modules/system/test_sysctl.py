# -*- coding: utf-8 -*-
#
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

from ansible_collections.ansible.posix.plugins.modules.sysctl import SysctlModule
from ansible_collections.ansible.posix.tests.unit.compat import unittest
from ansible_collections.ansible.posix.tests.unit.compat.mock import MagicMock, patch


class SysctlModuleTestCase(unittest.TestCase):

    def _make_sysctl(self, ignoreerrors=False, sysctl_file='/etc/sysctl.conf'):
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
        with patch.object(SysctlModule, 'process', return_value=None):
            sysctl = SysctlModule(module)
        sysctl.platform = 'linux'
        return sysctl, module

    def test_stderr_failed_procps_errors(self):
        sysctl, _module = self._make_sysctl()
        self.assertTrue(
            sysctl._stderr_failed('sysctl: setting key "vm.swappiness": Invalid argument\n')
        )
        self.assertTrue(
            sysctl._stderr_failed('sysctl: setting key "net.ipv4.ip_forward": Read-only file system\n')
        )

    def test_stderr_failed_busybox_unknown_key(self):
        sysctl, _module = self._make_sysctl()
        self.assertTrue(
            sysctl._stderr_failed("sysctl: error: 'test.invalid' is an unknown key\n")
        )
        self.assertTrue(
            sysctl._stderr_failed(
                "some warning\nsysctl: error: 'test.invalid' is an unknown key\n"
            )
        )

    def test_stderr_failed_busybox_setting_key_errors(self):
        sysctl, _module = self._make_sysctl()
        for reason in (
            'Invalid argument',
            'Read-only file system',
            'Permission denied',
            'Operation not permitted',
        ):
            err = "sysctl: error setting key 'net.ipv4.ip_forward': %s\n" % reason
            self.assertTrue(sysctl._stderr_failed(err))

    def test_stderr_failed_ignores_empty_or_non_error_output(self):
        sysctl, _module = self._make_sysctl()
        self.assertFalse(sysctl._stderr_failed(''))
        self.assertFalse(sysctl._stderr_failed('vm.swappiness = 60\n'))
        self.assertFalse(sysctl._stderr_failed('sysctl: some unrelated notice\n'))

    def test_reload_sysctl_fails_on_busybox_unknown_key_with_rc_zero(self):
        sysctl, module = self._make_sysctl(ignoreerrors=False)
        module.run_command.return_value = (
            0,
            '',
            "sysctl: error: 'test.invalid' is an unknown key\n",
        )

        sysctl.reload_sysctl()

        module.run_command.assert_called_once_with(
            ['/sbin/sysctl', '-p', '/etc/sysctl.conf'],
            environ_update=sysctl.LANG_ENV,
        )
        module.fail_json.assert_called_once_with(
            msg="Failed to reload sysctl: sysctl: error: 'test.invalid' is an unknown key\n"
        )

    def test_reload_sysctl_succeeds_with_ignoreerrors_and_empty_stderr(self):
        sysctl, module = self._make_sysctl(ignoreerrors=True)
        module.run_command.return_value = (0, '', '')

        sysctl.reload_sysctl()

        module.run_command.assert_called_once_with(
            ['/sbin/sysctl', '-e', '-p', '/etc/sysctl.conf'],
            environ_update=sysctl.LANG_ENV,
        )
        module.fail_json.assert_not_called()

    def test_reload_sysctl_fails_on_busybox_operation_not_permitted_with_rc_zero(self):
        sysctl, module = self._make_sysctl(ignoreerrors=False)
        module.run_command.return_value = (
            0,
            '',
            "sysctl: error setting key 'net.ipv4.ip_forward': Operation not permitted\n",
        )

        sysctl.reload_sysctl()

        module.run_command.assert_called_once_with(
            ['/sbin/sysctl', '-p', '/etc/sysctl.conf'],
            environ_update=sysctl.LANG_ENV,
        )
        module.fail_json.assert_called_once_with(
            msg="Failed to reload sysctl: sysctl: error setting key 'net.ipv4.ip_forward': Operation not permitted\n"
        )

    def test_set_token_value_fails_on_busybox_stderr_with_rc_zero(self):
        sysctl, module = self._make_sysctl(ignoreerrors=False)
        module.run_command.return_value = (
            0,
            '',
            "sysctl: error setting key 'net.ipv4.ip_forward': Read-only file system\n",
        )

        sysctl.set_token_value('net.ipv4.ip_forward', '1')

        module.run_command.assert_called_once_with(
            '/sbin/sysctl  -w net.ipv4.ip_forward="1"',
            environ_update=sysctl.LANG_ENV,
        )
        module.fail_json.assert_called_once_with(
            msg="setting net.ipv4.ip_forward failed: sysctl: error setting key 'net.ipv4.ip_forward': Read-only file system\n"
        )
