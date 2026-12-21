"""Tests for the safety rule: tools must not escape tests/ and pages/."""
import pytest

from mcp_server.safe_paths import ROOT, resolve_inside


def test_path_inside_tests_is_allowed():
    assert resolve_inside("tests/ui/test_login.py") == (ROOT / "tests/ui/test_login.py").resolve()


def test_path_inside_pages_is_allowed():
    assert resolve_inside("pages/login_page.py").name == "login_page.py"


@pytest.mark.parametrize(
    "bad_path",
    ["../.env", "tests/../.env", "/etc/passwd", ".env", "Dockerfile", "tests/../../secret.txt"],
    ids=["parent-dir", "sneaky-dotdot", "absolute", "dotenv", "root-file", "double-escape"],
)
def test_path_outside_is_rejected(bad_path):
    with pytest.raises(ValueError):
        resolve_inside(bad_path)


def test_pages_not_allowed_when_only_tests_allowed():
    with pytest.raises(ValueError):
        resolve_inside("pages/login_page.py", allowed_dirs=("tests",))
