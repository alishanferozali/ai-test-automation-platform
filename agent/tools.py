"""Provider-neutral pieces of the test-writing agent.

Nothing here imports Gemini or Claude, so switching AI provider later only means
changing the small script that talks to the model. The safety rules live here:
- only files named test_*.py inside tests/generated/ can be written
- only those files can be run, with a timeout
"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp_server.safe_paths import ROOT  # noqa: E402

GENERATED = ROOT / "tests" / "generated"
FILENAME_RULE = re.compile(r"^test_[a-z0-9_]+\.py$")
MAX_STEPS = 8


def project_source() -> str:
    """Give the model the Page Objects and fixtures so it reuses them."""
    parts = []
    for path in sorted((ROOT / "pages").glob("*.py")) + [ROOT / "tests" / "conftest.py"]:
        if path.exists() and path.read_text().strip():
            parts.append(f"--- {path.relative_to(ROOT)} ---\n{path.read_text()}")
    return "\n\n".join(parts)


def build_system_prompt() -> str:
    return f"""You write Playwright (Python, pytest) UI tests for https://www.saucedemo.com.

Rules:
- Reuse the fixtures and Page Objects shown below. Do not invent methods that are not there.
- Use `expect(...)` assertions. Never use sleep or wait_for_timeout.
- Mark every test with @pytest.mark.ui.
- Save the test with write_test_file, run it with run_tests, and fix it if it fails.
- When it passes (or after 3 failed attempts), reply with a short summary and stop.
- Name the file test_gen_<topic>.py (for example test_gen_add_to_cart.py).
- Product slugs for add_to_cart / remove_from_cart: sauce-labs-backpack,
  sauce-labs-bike-light, sauce-labs-bolt-t-shirt, sauce-labs-fleece-jacket,
  sauce-labs-onesie.
- Product names shown on screen match those slugs, for example "Sauce Labs Backpack".
- Write one happy-path test and one negative test per story.

PROJECT SOURCE:
{project_source()}
"""


# Tool descriptions in a neutral format: each provider script converts these.
TOOL_SPECS = [
    {
        "name": "write_test_file",
        "description": "Create or overwrite a test file in tests/generated/. Filename like test_cart_total.py.",
        "params": {"filename": "string", "content": "string"},
    },
    {
        "name": "run_tests",
        "description": "Run pytest on one file in tests/generated/ and return the output.",
        "params": {"filename": "string"},
    },
]


def write_test_file(filename: str, content: str) -> str:
    if not FILENAME_RULE.match(filename):
        return "Error: filename must look like test_something.py (lowercase letters, digits, underscores)."
    GENERATED.mkdir(parents=True, exist_ok=True)
    (GENERATED / filename).write_text(content)
    return f"Saved tests/generated/{filename}"


def run_tests(filename: str) -> str:
    if not FILENAME_RULE.match(filename) or not (GENERATED / filename).exists():
        return "Error: that file does not exist in tests/generated/."
    cmd = [sys.executable, "-m", "pytest", str(GENERATED / filename), "-q", "--tb=short", "-p", "no:cacheprovider"]
    try:
        done = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return "Error: tests timed out after 180 seconds."
    return (done.stdout + done.stderr)[-3000:]


HANDLERS = {"write_test_file": write_test_file, "run_tests": run_tests}
