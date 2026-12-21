"""Day 8 (Gemini): your very first call to Gemini."""
from agent.gemini_client import MODEL, generate, make_client

client = make_client()
reply = generate(client, contents="Explain what a flaky test is in two sentences with simple explaination.")
print(reply.text)
print("model:", MODEL)
print("tokens:", reply.usage_metadata.prompt_token_count, "in,", reply.usage_metadata.candidates_token_count, "out")
