"""A small MCP server that lets Claude look at and run your tests.

Tools (the 'hands' Claude gets):
  list_test_files   - which test files exist
  read_file         - read a file inside tests/ or pages/
  run_tests         - run pytest on a folder or file inside tests/
  get_failed_tests  - which tests failed in the latest run

Run the inspector to try it:  mcp dev mcp_server/server.py
"""
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# Make 'mcp_server' importable when the file is started directly.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from mcp_server.safe_paths import ROOT, resolve_inside  # noqa: E402

mcp = FastMCP("test-results")
RESULTS_FILE = ROOT / "results" / "latest.xml"


@mcp.tool()
def list_test_files() -> list[str]:
    """List every test file in the project (paths relative to the project root)."""
    return sorted(str(p.relative_to(ROOT)) for p in (ROOT / "tests").rglob("test_*.py"))


@mcp.tool()
def read_file(path: str) -> str:
    """Read a text file inside tests/ or pages/. Example: 'pages/login_page.py'."""
    target = resolve_inside(path)
    if not target.is_file():
        return f"No such file: {path}"
    return target.read_text()[:20000]


@mcp.tool()
def run_tests(target: str = "tests/api") -> str:
    """Run pytest on a file or folder inside tests/ and return the end of the output.

    Example targets: 'tests/api', 'tests/ui/test_login.py'.
    """
    path = resolve_inside(target, allowed_dirs=("tests",))
    RESULTS_FILE.parent.mkdir(exist_ok=True)
    cmd = [
        sys.executable, "-m", "pytest", str(path),
        "-q", "--tb=short", f"--junitxml={RESULTS_FILE}", "-p", "no:cacheprovider",
    ]
    try:
        done = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return "Tests timed out after 180 seconds."
    return (done.stdout + done.stderr)[-3000:]


@mcp.tool()
def get_failed_tests() -> list[str]:
    """Return the tests that failed in the latest run_tests call, with short messages."""
    if not RESULTS_FILE.exists():
        return ["No results yet. Call run_tests first."]
    failed = []
    for case in ET.parse(RESULTS_FILE).getroot().iter("testcase"):
        problem = case.find("failure")
        if problem is None:
            problem = case.find("error")
        if problem is not None:
            message = (problem.get("message") or "")[:200]
            failed.append(f"{case.get('classname')}::{case.get('name')} - {message}")
    return failed or ["All tests passed."]

@mcp.tool()
def count_tests() -> dict:
    """Count test files and test functions in the project."""
    files = list_test_files()
    functions = sum(
        1
        for f in files
        for line in (ROOT / f).read_text().splitlines()
        if line.startswith("def test_")
    )
    return {"files": len(files), "test_functions": functions}
    
if __name__ == "__main__":
    mcp.run()  # talks to the client over stdin/stdout
