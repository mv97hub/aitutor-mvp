from app.lesson_diagram import check_lesson_diagram, kept_lesson_diagram

REPLY = "Water evaporates, then condenses, then falls as rain."


def _boxes() -> dict:
    return {"kind": "boxes", "layout": "cycle", "labels": ["Evaporation", "Condensation", "Rain"]}


def _compare() -> dict:
    return {
        "kind": "compare",
        "left_title": "Epic",
        "right_title": "Retelling",
        "rows": [
            {"left": "One long poem", "right": "Many later versions"},
            {"left": "Shared tradition", "right": "A new telling"},
        ],
    }


def test_valid_boxes_and_compare_are_kept() -> None:
    boxes = check_lesson_diagram(_boxes())
    assert boxes == _boxes()
    compare = check_lesson_diagram(_compare())
    assert compare == _compare()


def test_bad_figures_are_dropped() -> None:
    short = _boxes()
    short["labels"] = ["Only one"]
    assert check_lesson_diagram(short) is None

    markup = _boxes()
    markup["labels"][0] = "<img src=x>"
    assert check_lesson_diagram(markup) is None

    url = _compare()
    url["rows"][0]["left"] = "https://example.com"
    assert check_lesson_diagram(url) is None

    unknown = {"kind": "triangle", "labels": ["a", "b"]}
    assert check_lesson_diagram(unknown) is None
    assert check_lesson_diagram({"kind": "svg", "markup": "<svg></svg>"}) is None
    assert check_lesson_diagram("boxes") is None


def test_quiz_turns_drop_the_figure_and_keep_the_rule() -> None:
    assert kept_lesson_diagram(_boxes(), intent="check") is None
    assert kept_lesson_diagram(_boxes(), move="mcq") is None
    assert kept_lesson_diagram(_boxes(), open_check_id="chk_1") is None
    assert kept_lesson_diagram(_boxes(), attaching_check=True) is None
    kept = kept_lesson_diagram(_boxes(), intent="example", move="explanation")
    assert kept == _boxes()
    leaked = _compare()
    leaked["rows"][0]["right"] = "The conditioned stimulus"
    assert kept_lesson_diagram(leaked, answer="The conditioned stimulus") is None
    assert REPLY
