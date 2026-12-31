"""Bounded lesson conversation helpers."""

from app.lesson_transcript import bound_lesson_messages, prior_lesson_messages, transcript_prompt_lines


def test_prior_lines_drop_the_current_child_answer() -> None:
    messages = [
        {"role": "assistant", "content": "Hello. What do you already think?"},
        {"role": "user", "content": "I think the bell makes the dog hungry."},
    ]
    prior = prior_lesson_messages(messages, "I think the bell makes the dog hungry.")
    assert prior == [{"role": "assistant", "content": "Hello. What do you already think?"}]
    lines = transcript_prompt_lines(messages, "I think the bell makes the dog hungry.")
    assert lines[0].startswith("Lesson conversation so far")
    assert "Tutor: Hello. What do you already think?" in lines
    assert "Child: I think the bell makes the dog hungry." not in lines


def test_bound_keeps_the_latest_lines_and_notes_the_omission() -> None:
    rows = [{"role": "user" if index % 2 else "assistant", "content": f"line {index}"} for index in range(20)]
    bound = bound_lesson_messages(rows)
    assert bound[0]["content"].startswith("Earlier in this lesson")
    assert bound[-1]["content"] == "line 19"
    assert len(bound) == 17
