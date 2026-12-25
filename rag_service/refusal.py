"""The exact refusal sentence, and a check for it. Pure Python on purpose."""

REFUSAL_TEXT = "I don't know based on the provided documents."


def is_refusal(text: str) -> bool:
    cleaned = (text or "").lower().replace("\u2019", "'")
    return "i don't know" in cleaned or "i do not know" in cleaned
