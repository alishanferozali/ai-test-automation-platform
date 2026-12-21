"""Day 9: tool use. Claude asks YOU to run a function, then uses the result."""
import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"

tools = [{
    "name": "add",
    "description": "Add two numbers and return the sum.",
    "input_schema": {
        "type": "object",
        "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
        "required": ["a", "b"],
    },
}]


def add(a, b):
    return a + b


messages = [{"role": "user", "content": "What is 1234 plus 8765? Use the tool."}]

for step in range(5):  # step limit: never loop forever
    reply = client.messages.create(model=MODEL, max_tokens=500, tools=tools, messages=messages)
    messages.append({"role": "assistant", "content": reply.content})
    print(f"step {step}: stop_reason = {reply.stop_reason}")

    if reply.stop_reason != "tool_use":
        print("Claude says:", "".join(b.text for b in reply.content if b.type == "text"))
        break

    results = []
    for block in reply.content:
        if block.type == "tool_use":
            print("  Claude wants to call", block.name, "with", block.input)
            output = add(**block.input)
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(output)})
    messages.append({"role": "user", "content": results})
