"""Gemini version of the test-writing agent.

Usage:  python agent/generate_tests_gemini.py stories/add_to_cart.md
Needs:  GEMINI_API_KEY in .env and `pip install -r requirements-gemini.txt`

The loop:  Gemini writes a test -> we run it -> Gemini reads the result -> fixes it.
Safety (shared with the Claude version, see agent/tools.py): files only inside
tests/generated/, names must match test_*.py, step limit, timeouts.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from google.genai import types  # noqa: E402

from agent.gemini_client import MODEL, generate, make_client  # noqa: E402
from agent.tools import HANDLERS, MAX_STEPS, TOOL_SPECS, build_system_prompt  # noqa: E402

TYPE_NAMES = {"string": "STRING", "number": "NUMBER"}


def gemini_tools() -> types.Tool:
    declarations = [
        types.FunctionDeclaration(
            name=spec["name"],
            description=spec["description"],
            parameters=types.Schema(
                type="OBJECT",
                properties={k: types.Schema(type=TYPE_NAMES[v]) for k, v in spec["params"].items()},
                required=list(spec["params"]),
            ),
        )
        for spec in TOOL_SPECS
    ]
    return types.Tool(function_declarations=declarations)


def main(story_path: str) -> None:
    story = Path(story_path).read_text()
    client = make_client()
    config = types.GenerateContentConfig(
        system_instruction=build_system_prompt(),
        tools=[gemini_tools()],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )
    prompt = f"User story:\n\n{story}\n\nWrite and verify a test for it."
    contents = [types.Content(role="user", parts=[types.Part.from_text(text=prompt)])]
    tokens_in = tokens_out = 0
    print(f"Using model: {MODEL}")

    for step in range(1, MAX_STEPS + 1):
        reply = generate(client, contents=contents, config=config)
        if reply.usage_metadata:
            tokens_in += reply.usage_metadata.prompt_token_count or 0
            tokens_out += reply.usage_metadata.candidates_token_count or 0
        if not reply.candidates or not reply.candidates[0].content:
            print("\nGemini returned an empty answer (it may have been blocked). Stopping.")
            break

        model_content = reply.candidates[0].content
        contents.append(model_content)  # keep Gemini's turn exactly as sent

        for part in model_content.parts or []:
            if part.text and part.text.strip():
                print(f"\n[Gemini] {part.text.strip()}")

        calls = reply.function_calls or []
        if not calls:
            break

        response_parts = []
        for call in calls:
            args = dict(call.args or {})
            print(f"\n[step {step}] tool: {call.name}({', '.join(args.keys())})")
            try:
                output = HANDLERS[call.name](**args)
            except Exception as exc:  # report problems back to the model instead of crashing
                output = f"Error: {exc}"
            print(output[-600:])
            response_parts.append(types.Part.from_function_response(name=call.name, response={"result": output}))
        contents.append(types.Content(role="user", parts=response_parts))
    else:
        print("\nStopped: reached the step limit.")
        
    print(f"\nSteps used: {step}")
    print(f"\nTokens used: {tokens_in} in, {tokens_out} out")
    print("Review tests/generated/ before you commit anything.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python agent/generate_tests_gemini.py stories/add_to_cart.md")
    main(sys.argv[1])
