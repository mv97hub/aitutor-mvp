"""Lesson Debug loads GET /kc/sessions/{id}. Speech rows on that session must not reject it."""

import uuid
from datetime import datetime, timezone

from app.schemas import KcChatDetail


def _detail(*, kinds: list[str]) -> dict:
    session_id = uuid.uuid4()
    student_id = uuid.uuid4()
    now = datetime(2026, 12, 13, tzinfo=timezone.utc)
    return {
        "id": session_id,
        "status": "in_progress",
        "recipe": "factual",
        "step": 0,
        "step_label": "Orient",
        "attempts": 0,
        "created_at": now,
        "updated_at": now,
        "student": {
            "id": student_id,
            "slug": "learner",
            "display_name": "Learner",
            "age_band": "9-11",
        },
        "course": {"id": uuid.uuid4(), "code": "course", "title": "Course"},
        "component": {"id": uuid.uuid4(), "code": "fact", "title": "Fact"},
        "messages": [],
        "prompts": [
            {
                "id": uuid.uuid4(),
                "session_id": session_id,
                "seq": 1,
                "system_prompt": "You are the tutor.",
                "messages": [{"role": "user", "content": "Why?"}],
                "model": "gpt-4.1",
                "created_at": now,
            }
        ],
        "token_usage": {
            "total": {
                "input_tokens": 12,
                "output_tokens": 4,
                "cached_tokens": 0,
                "total_tokens": 16,
            },
            "turns": [
                {
                    "id": uuid.uuid4(),
                    "created_at": now,
                    "student_id": student_id,
                    "session_id": session_id,
                    "kind": kind,
                    "model": (
                        "qwen/qwen-audio-3.1-tts-flash"
                        if kind == "tts"
                        else "qwen/qwen-audio-3.1-asr-flash"
                        if kind == "asr"
                        else "gpt-4.1"
                    ),
                    "input_tokens": 12,
                    "output_tokens": 4,
                    "cached_tokens": 0,
                    "total_tokens": 16,
                }
                for kind in kinds
            ],
        },
    }


def test_lesson_chat_detail_keeps_prompts_when_speech_usage_is_stored() -> None:
    detail = KcChatDetail.model_validate(_detail(kinds=["speak", "tts", "asr"]))
    assert detail.prompts[0].system_prompt == "You are the tutor."
    assert [turn.kind for turn in detail.token_usage.turns] == ["speak", "tts", "asr"]
