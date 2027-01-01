# Copyright (c) Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

import pytest

from ansible_collections.ansible.posix.plugins.modules import patch
from ansible_collections.ansible.posix.tests.unit.compat.mock import MagicMock


@pytest.mark.parametrize("state", ["present", "absent"])
@pytest.mark.parametrize("check_mode", [False, True])
def test_patch_paths_with_apostrophes(monkeypatch, tmp_path, state, check_mode):
    basedir = tmp_path / "Alex's files"
    basedir.mkdir()
    dest = basedir / "original's copy.txt"
    src = basedir / "update's patch.diff"
    dest.touch()
    src.touch()

    module = MagicMock()
    module.params = dict(
        src=str(src),
        dest=str(dest),
        basedir=str(basedir),
        strip=0,
        remote_src=True,
        backup=True,
        binary=False,
        ignore_whitespace=False,
        state=state,
    )
    module.check_mode = check_mode
    module.get_bin_path.return_value = "/usr/bin/patch"
    module.run_command.side_effect = [(1, "", ""), (0, "", "")]

    monkeypatch.setattr(patch, "AnsibleModule", lambda **kwargs: module)
    monkeypatch.setattr(patch.platform, "system", lambda: "Linux")

    patch.main()

    check_args = [
        "/usr/bin/patch", "--quiet", "--forward",
        "--strip=0", "--directory=%s" % basedir, "--input=%s" % src,
        "--dry-run", str(dest),
    ]
    if state == "present":
        check_args.append("--reverse")
    apply_args = [
        "/usr/bin/patch", "--quiet", "--forward", "--batch", "--reject-file=-",
        "--strip=0", "--directory=%s" % basedir, "--input=%s" % src,
    ]
    if check_mode:
        apply_args.append("--dry-run")
    apply_args.extend([str(dest), "--backup", "--version-control=numbered"])
    if state == "absent":
        apply_args.append("--reverse")
    assert [args.args[0] for args in module.run_command.call_args_list] == [check_args, apply_args]
    module.exit_json.assert_called_once_with(changed=True)
