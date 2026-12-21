"""Small helper: build a Gemini client and call it politely (retry on rate limits)."""
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors

load_dotenv()
# Model names change over time. If this one is rejected, pick a current one in
# Google AI Studio and put GEMINI_MODEL=... in your .env file.
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


def make_client() -> genai.Client:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise SystemExit("GEMINI_API_KEY is missing. Put it in your .env file (see .env.example).")
    return genai.Client(api_key=key)


def generate(client: genai.Client, **kwargs):
    """Call generate_content; wait and retry if the free tier says 'too many requests' (429)."""
    for attempt in range(1, 4):
        try:
            return client.models.generate_content(model=MODEL, **kwargs)
        except errors.APIError as exc:
            if getattr(exc, "code", None) == 429 and attempt < 3:
                print(f"Rate limit hit (free tier). Waiting 30 seconds, then retry {attempt}/2...")
                time.sleep(30)
                continue
            raise
