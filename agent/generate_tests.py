"""Days 12-13: an agent that turns a user story into a Playwright test.

Usage:  python agent/generate_tests.py stories/add_to_cart.md

The loop:  Claude writes a test -> we run it -> Claude reads the result -> fixes it.
Safety:    Claude can only write files named test_*.py inside tests/generated/,
           and can only run pytest on those files. There is a step limit.
"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import anthropic  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from mcp_server.safe_paths import ROOT  # noqa: E402

load_dotenv()
MODEL = "claude-sonnet-5-5"
MAX_STEPS = 8
GENERATED = ROOT / "tests" / "generated"
FILENAME_RULE = re.compile(r"^test_[a-z0-9_]+\.py$")


def project_source() -> str:
    """Give Claude the Page Objects and fixtures so it reuses them."""
    parts = []
    for path in sorted((ROOT / "pages").glob("*.py")) + [ROOT / "tests" / "conftest.py"]:
        if path.exists() and path.read_text().strip():
            parts.append(f"--- {path.relative_to(ROOT)} ---\n{path.read_text()}")
    return "\n\n".join(parts)


SYSTEM = f"""You write Playwright (Python, pytest) UI tests for https://www.saucedemo.com.

Rules:
- Reuse the fixtures and Page Objects shown below. Do not invent methods that are not there.
- Use `expect(...)` assertions. Never use sleep or wait_for_timeout.
- Mark every test with @pytest.mark.ui.
- Save the test with write_test_file, run it with run_tests, and fix it if it fails.
- When it passes (or after 3 failed attempts), reply with a short summary and stop.

PROJECT SOURCE:
{project_source()}
"""

TOOLS = [
    {
        "name": "write_test_file",
        "description": "Create or overwrite a test file in tests/generated/. Filename like test_cart_total.py.",
        "input_schema": {
            "type": "object",
            "properties": {"filename": {"type": "string"}, "content": {"type": "string"}},
            "required": ["filename", "content"],
        },
    },
    {
        "name": "run_tests",
        "description": "Run pytest on one file in tests/generated/ and return the output.",
        "input_schema": {
            "type": "object",
            "properties": {"filename": {"type": "string"}},
            "required": ["filename"],
        },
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


def main(story_path: str) -> None:
    story = Path(story_path).read_text()
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": f"User story:\n\n{story}\n\nWrite and verify a test for it."}]
    tokens_in = tokens_out = 0

    for step in range(1, MAX_STEPS + 1):
        reply = client.messages.create(
            model=MODEL, max_tokens=3000, system=SYSTEM, tools=TOOLS, messages=messages
        )
        tokens_in += reply.usage.input_tokens
        tokens_out += reply.usage.output_tokens
        messages.append({"role": "assistant", "content": reply.content})

        for block in reply.content:
            if block.type == "text" and block.text.strip():
                print(f"\n[Claude] {block.text.strip()}")

        if reply.stop_reason != "tool_use":
            break

        results = []
        for block in reply.content:
            if block.type != "tool_use":
                continue
            print(f"\n[step {step}] tool: {block.name}({', '.join(block.input.keys())})")
            try:
                output = HANDLERS[block.name](**block.input)
                is_error = False
            except Exception as exc:  # report problems back to Claude instead of crashing
                output, is_error = f"Error: {exc}", True
            print(output[-600:])
            results.append(
                {"type": "tool_result", "tool_use_id": block.id, "content": output, "is_error": is_error}
            )
        messages.append({"role": "user", "content": results})
    else:
        print("\nStopped: reached the step limit.")

    print(f"\nTokens used: {tokens_in} in, {tokens_out} out")
    print("Review tests/generated/ before you commit anything.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python agent/generate_tests.py stories/add_to_cart.md")
    main(sys.argv[1])
