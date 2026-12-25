"""One function that talks to the language model.

The rest of the code only knows the shape  llm(system_prompt, user_prompt, json_mode) -> text.
To switch from Gemini to Claude later, only this file changes (plus the model client).
"""
from rag_service import config

_client = None


def gemini_llm(system_prompt: str, user_prompt: str, json_mode: bool = False) -> str:
    global _client
    from google.genai import types

    from agent.gemini_client import generate, make_client

    if _client is None:
        _client = make_client()
    settings = {"system_instruction": system_prompt, "temperature": config.TEMPERATURE}
    if json_mode:
        settings["response_mime_type"] = "application/json"
    reply = generate(_client, contents=user_prompt, config=types.GenerateContentConfig(**settings))
    return (reply.text or "").strip()
