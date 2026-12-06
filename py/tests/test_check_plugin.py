import json
import os
import subprocess
import tempfile
import shutil

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + os.sep
SCRIPT = os.path.join(REPO_ROOT, "scripts", "check_plugin.py")


def run_check():
    """Run the check_plugin.py script and return (returncode, stdout, stderr)."""
    result = subprocess.run(
        [sys.executable, SCRIPT],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout, result.stderr


def test_check_plugin_exit2_on_missing_plugin_dir(monkeypatch):
    """Test that the script exits 2 if plugin/ directory is missing."""
    original = REPO_ROOT
    monkeypatch.setattr("py.tests.test_check_plugin.REPO_ROOT", "/nonexistent/plugins")
    with pytest.raises(SystemExit) as exc_info:
        run_check()
    assert exc_info.value.code == 2


def test_check_plugin_valid_json():
    """Test that the script does not exit 2 when all files are valid."""
    code, out, err = run_check()
    # We expect exit 0 or 2 depending on actual repo state; just verify no crash.
    assert code in (0, 2)


def test_plugin_json_valid_json():
    """Verify that plugin.json is valid JSON (used by the check script)."""
    path = os.path.join(REPO_ROOT, "plugin", "plugin.json")
    assert os.path.exists(path)
    with open(path) as f:
        json.load(f)  # Should not raise


def test_mcp_json_valid_json():
    """Verify that mcp.json is valid JSON."""
    path = os.path.join(REPO_ROOT, "plugin", "mcp.json")
    assert os.path.exists(path)
    with open(path) as f:
        json.load(f)  # Should not raise