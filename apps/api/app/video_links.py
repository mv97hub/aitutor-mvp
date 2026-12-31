"""Optional http(s) video links stored on one course component."""

from __future__ import annotations

from urllib.parse import urlparse

MAX_VIDEO_LINKS = 12
MAX_VIDEO_URL_LENGTH = 2000
_ALLOWED_SCHEMES = ("http", "https")


def clean_video_links(raw: object) -> list[str]:
    """Keep unique http(s) URLs. Empty input is valid. Unsafe schemes are rejected."""
    if raw is None:
        return []
    if isinstance(raw, str):
        raw = [part.strip() for part in raw.replace(",", "\n").splitlines()]
    if not isinstance(raw, list):
        raise ValueError("Video links are a list.")
    cleaned: list[str] = []
    for item in raw:
        if isinstance(item, dict):
            text = str(item.get("url") or "").strip()
        else:
            text = str(item or "").strip()
        if not text:
            continue
        url = _clean_one(text)
        if url not in cleaned:
            cleaned.append(url)
    if len(cleaned) > MAX_VIDEO_LINKS:
        raise ValueError(f"A component can keep at most {MAX_VIDEO_LINKS} video links.")
    return cleaned


def stored_video_links(raw: object) -> list[str]:
    """Links already on a component. Bad stored values become an empty list."""
    try:
        return clean_video_links(raw if isinstance(raw, list) else [])
    except ValueError:
        return []


def _clean_one(text: str) -> str:
    if len(text) > MAX_VIDEO_URL_LENGTH:
        raise ValueError("A video link is too long.")
    parsed = urlparse(text)
    scheme = (parsed.scheme or "").lower()
    if scheme not in _ALLOWED_SCHEMES:
        raise ValueError("A video link must start with http:// or https://.")
    if not parsed.netloc or parsed.username or parsed.password:
        raise ValueError("A video link needs a host name.")
    if any(char.isspace() for char in text):
        raise ValueError("A video link cannot contain spaces.")
    return text
