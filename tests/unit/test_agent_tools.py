"""Tests for the agent's safety rules (no AI provider needed)."""
import pytest

from agent import tools


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "GENERATED", tmp_path)
    return tmp_path


def test_valid_filename_is_written(sandbox):
    result = tools.write_test_file("test_demo.py", "def test_a():\n    assert True\n")
    assert result.startswith("Saved")
    assert (sandbox / "test_demo.py").read_text().startswith("def test_a")


@pytest.mark.parametrize(
    "bad_name",
    ["../evil.py", "test_x.sh", "Test_X.py", "conftest.py", "tests/test_x.py", "test_.PY", ""],
    ids=["traversal", "wrong-ext", "uppercase", "conftest", "subfolder", "upper-ext", "empty"],
)
def test_bad_filename_is_rejected(sandbox, bad_name):
    result = tools.write_test_file(bad_name, "x")
    assert result.startswith("Error")
    assert list(sandbox.iterdir()) == []  # nothing was written


def test_running_a_missing_file_is_rejected(sandbox):
    assert tools.run_tests("test_missing.py").startswith("Error")


def test_tool_specs_match_handlers():
    assert {spec["name"] for spec in tools.TOOL_SPECS} == set(tools.HANDLERS)
