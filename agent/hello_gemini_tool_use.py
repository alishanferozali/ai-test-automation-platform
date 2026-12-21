"""Day 9 (Gemini): tool use with two tools. Gemini asks YOU to run a function."""
from google.genai import types

from agent.gemini_client import generate, make_client

client = make_client()


def number_schema():
    return types.Schema(
        type="OBJECT",
        properties={"a": types.Schema(type="NUMBER"), "b": types.Schema(type="NUMBER")},
        required=["a", "b"],
    )


tools = types.Tool(function_declarations=[
    types.FunctionDeclaration(
        name="add",
        description="Add two numbers and return the sum.",
        parameters=number_schema(),
    ),
    types.FunctionDeclaration(
        name="multiply",
        description="Multiply two numbers and return the product.",
        parameters=number_schema(),
    ),
])

config = types.GenerateContentConfig(
    tools=[tools],
    # We run the loop ourselves so you can SEE how it works.
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
)


def add(a, b):
    return a + b


def multiply(a, b):
    return a * b


# name Gemini uses -> the real Python function
FUNCTIONS = {"add": add, "multiply": multiply}

prompt = "What is (3 + 4) times 5? Use the tools."
contents = [types.Content(role="user", parts=[types.Part.from_text(text=prompt)])]

for step in range(5):  # step limit: never loop forever
    reply = generate(client, contents=contents, config=config)
    model_content = reply.candidates[0].content
    contents.append(model_content)  # keep Gemini's turn exactly as it sent it
    calls = reply.function_calls or []
    print(f"step {step}: function calls requested = {len(calls)}")

    if not calls:
        print("Gemini says:", reply.text)
        break

    response_parts = []
    for call in calls:
        args = dict(call.args)
        print("  Gemini wants to call", call.name, "with", args)
        if call.name in FUNCTIONS:
            output = FUNCTIONS[call.name](**args)
        else:
            output = f"Error: unknown tool {call.name}"
        print("  result:", output)
        response_parts.append(types.Part.from_function_response(name=call.name, response={"result": output}))
    contents.append(types.Content(role="user", parts=response_parts))