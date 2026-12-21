"""Path safety: tools may only touch files inside allowed project folders.

This file has no third-party imports on purpose, so the unit tests can run in
the normal CI without installing the AI packages.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def resolve_inside(relative: str, allowed_dirs=("tests", "pages"), root: Path = ROOT) -> Path:
    """Return the absolute path, or raise ValueError if it escapes allowed folders."""
    candidate = (root / relative).resolve()
    for folder in allowed_dirs:
        base = (root / folder).resolve()
        if candidate == base or base in candidate.parents:
            return candidate
    raise ValueError(f"Path '{relative}' is outside the allowed folders: {allowed_dirs}")
