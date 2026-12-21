"""Day 8: your very first call to Claude."""
import anthropic
from dotenv import load_dotenv

load_dotenv()  # reads ANTHROPIC_API_KEY from the .env file
client = anthropic.Anthropic()

reply = client.messages.create(
    model="claude-sonnet-5-5",
    max_tokens=300,
    messages=[{"role": "user", "content": "Explain what a flaky test is in two sentences."}],
)
print(reply.content[0].text)
print("tokens used:", reply.usage.input_tokens, "in,", reply.usage.output_tokens, "out")
