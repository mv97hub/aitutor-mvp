#!/usr/bin/env python3
"""Live 10-second OpenRouter smoke test for Qwen Audio 3.1 TTS -> ASR roundtrip.

Verifies the exact wire contract used by apps/web/lib/speech-tts-handler.ts and
apps/web/lib/speech-asr-handler.ts:
1. POST https://openrouter.ai/api/v1/audio/speech with qwen/qwen-audio-3.1-tts-next
   returns non-empty audio/mpeg bytes.
2. POST https://openrouter.ai/api/v1/audio/transcriptions with qwen/qwen-audio-3.1-asr-flash
   and JSON input_audio + provider.data_collection="deny" transcribes the clip back cleanly.

Usage:
    OPENROUTER_API_KEY=sk-or-... python3 scripts/smoke_qwen_speech_openrouter.py
"""

from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request

OPENROUTER_BASE = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
TTS_MODEL = os.environ.get("SPEECH_TTS_MODEL", "qwen/qwen-audio-3.1-tts-flash")
ASR_MODEL = os.environ.get("SPEECH_ASR_MODEL", "qwen/qwen-audio-3.1-asr-flash")


def main() -> int:
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        print("SKIP: OPENROUTER_API_KEY is not set in environment.")
        return 0

    phrase = "Welcome back! Let us explore how plants turn sunlight into food."
    tts_payload = {
        "model": TTS_MODEL,
        "voice": "Eric_v3.1",
        "instructions": "Friendly, upbeat human learning coach for a curious kid.",
        "input": phrase,
        "response_format": "mp3",
        "speed": 1.0,
        "stream_format": "audio",
        "provider": {"data_collection": "deny", "allow_fallbacks": False},
    }

    t0 = time.monotonic()
    req = urllib.request.Request(
        f"{OPENROUTER_BASE}/audio/speech",
        data=json.dumps(tts_payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://kindercomputers.com",
            "X-Title": "Kinder Tutor Speech Smoke",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            audio_bytes = resp.read()
            ctype = resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        print(f"FAIL TTS HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')[:400]}")
        return 1

    tts_ms = int((time.monotonic() - t0) * 1000)
    print(f"TTS OK ({tts_ms}ms): {len(audio_bytes)} bytes, Content-Type={ctype}")
    if len(audio_bytes) < 512:
        print("FAIL: TTS audio payload unexpectedly tiny.")
        return 1

    t1 = time.monotonic()
    asr_payload = {
        "model": ASR_MODEL,
        "input_audio": {
            "data": base64.b64encode(audio_bytes).decode("ascii"),
            "format": "mp3",
        },
        "language": "en",
        "response_format": "json",
        "prompt": "Course: Living Ecosystems.",
        "provider": {"data_collection": "deny", "allow_fallbacks": False},
    }
    asr_req = urllib.request.Request(
        f"{OPENROUTER_BASE}/audio/transcriptions",
        data=json.dumps(asr_payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://kindercomputers.com",
            "X-Title": "Kinder Tutor Speech Smoke",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(asr_req, timeout=20) as resp:
            asr_raw = resp.read().decode("utf-8", errors='replace')
    except urllib.error.HTTPError as exc:
        print(f"FAIL ASR HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')[:400]}")
        return 1

    asr_ms = int((time.monotonic() - t1) * 1000)
    asr_json = json.loads(asr_raw)
    transcript = str(asr_json.get("text", "")).strip()
    print(f"ASR OK ({asr_ms}ms): {transcript!r}")
    if "plant" not in transcript.lower() and "sunlight" not in transcript.lower():
        print("FAIL: ASR transcript did not preserve expected keywords.")
        return 1

    print("SMOKE PASS: Qwen Audio 3.1 TTS + ASR roundtrip verified on OpenRouter.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
