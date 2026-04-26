from __future__ import annotations

import re
from pathlib import Path

STOPWORDS = {
    "a",
    "an",
    "and",
    "at",
    "create",
    "for",
    "generate",
    "image",
    "in",
    "make",
    "of",
    "on",
    "or",
    "photo",
    "picture",
    "the",
    "to",
    "with",
}

INVALID_WINDOWS_CHARS = r'<>:"/\|?*'


def filename_base_from_prompt(prompt: str, fallback_index: int) -> str:
    tokens = re.findall(r"[A-Za-z0-9]+", prompt.lower())
    words = [token for token in tokens if token not in STOPWORDS]
    if not words:
        words = tokens
    if not words:
        return f"untitled-{fallback_index}"
    return "-".join(words[:3]) or f"untitled-{fallback_index}"


def unique_prompt_bases(prompts: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    bases: list[str] = []
    for index, prompt in enumerate(prompts, start=1):
        base = filename_base_from_prompt(prompt, index)
        seen[base] = seen.get(base, 0) + 1
        if seen[base] == 1:
            bases.append(base)
        else:
            bases.append(f"{base}-{seen[base]}")
    return bases


def sanitize_batch_name(name: str, fallback: str) -> str:
    cleaned = "".join("_" if char in INVALID_WINDOWS_CHARS else char for char in name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned or fallback


def unique_directory_path(root: Path, preferred_name: str) -> Path:
    candidate = root / preferred_name
    if not candidate.exists():
        return candidate
    suffix = 2
    while True:
        candidate = root / f"{preferred_name} {suffix}"
        if not candidate.exists():
            return candidate
        suffix += 1
