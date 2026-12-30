# -*- coding: utf-8 -*-

# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest

from ansible_collections.ansible.posix.plugins.modules.sysctl import SysctlModule
from ansible_collections.ansible.posix.tests.unit.compat.mock import MagicMock


@pytest.mark.parametrize('params, expected', [
    (dict(state='present', value='5'), 'fs.file-max=999\nvm.swappiness=5\n'),
    (dict(state='absent', value=None), 'fs.file-max=999\n'),
])
def test_last_value_of_other_duplicate_settings_is_kept(tmp_path, params, expected):
    sysctl_file = tmp_path / 'sysctl.conf'
    sysctl_file.write_text(u'fs.file-max=100\nvm.swappiness=1\nfs.file-max=999\n')
    module = MagicMock(check_mode=False)
    module.params = dict(name='vm.swappiness', sysctl_file=str(sysctl_file), reload=False, sysctl_set=False,
                         ignoreerrors=False, **params)
    module.run_command.return_value = (0, '1', '')
    written = []
    module.atomic_move.side_effect = lambda src, dest: written.append(open(src).read())

    SysctlModule(module)

    assert written == [expected]
