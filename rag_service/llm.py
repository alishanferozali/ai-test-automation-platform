# """One function that talks to the language model.

# The rest of the code only knows the shape  llm(system_prompt, user_prompt, json_mode) -> text.
# To switch from Gemini to Claude later, only this file changes (plus the model client).
# """
# from rag_service import config

# _client = None


# def gemini_llm(system_prompt: str, user_prompt: str, json_mode: bool = False) -> str:
#     global _client
#     from google.genai import types

#     from agent.gemini_client import generate, make_client

#     if _client is None:
#         _client = make_client()
#     settings = {"system_instruction": system_prompt, "temperature": config.TEMPERATURE}
#     if json_mode:
#         settings["response_mime_type"] = "application/json"
#     reply = generate(_client, contents=user_prompt, config=types.GenerateContentConfig(**settings))
#     return (reply.text or "").strip()
"""One function that talks to the language model.

The rest of the code only knows the shape  llm(system_prompt, user_prompt, json_mode) -> text.
To switch from Gemini to Claude later, only this file changes (plus the model client).
"""
import time

from rag_service import config

_client = None


def retry_transient(call, attempts: int = 5, wait: float = 10, sleep=time.sleep):
    """Run call(); if the NETWORK or the server hiccups, wait and try again.

    A hiccup is a dropped connection ("Server disconnected without sending a response")
    or a 5xx server error. Real mistakes (bad key, bad model name) are NOT retried.
    """
    import httpx
    from google.genai import errors

    for attempt in range(1, attempts + 1):
        try:
            return call()
        except (httpx.TransportError, errors.ServerError) as exc:
            if attempt == attempts:
                raise
            pause = wait * attempt
            print(f"Network/server hiccup ({type(exc).__name__}). Waiting {pause:.0f}s, retry {attempt}/{attempts - 1}...")
            sleep(pause)


def gemini_llm(system_prompt: str, user_prompt: str, json_mode: bool = False) -> str:
    global _client
    from google.genai import types

    from agent.gemini_client import generate, make_client

    if _client is None:
        _client = make_client()
    settings = {"system_instruction": system_prompt, "temperature": config.TEMPERATURE}
    if json_mode:
        settings["response_mime_type"] = "application/json"
    config_object = types.GenerateContentConfig(**settings)
    reply = retry_transient(lambda: generate(_client, contents=user_prompt, config=config_object))
    return (reply.text or "").strip()
