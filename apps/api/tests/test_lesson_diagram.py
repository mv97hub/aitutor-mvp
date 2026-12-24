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


def _timeline() -> dict:
    return {
        "kind": "timeline",
        "events": [
            {"when": "June 1914", "label": "Archduke shot"},
            {"when": "July 1914", "label": "Austria ultimatum"},
            {"when": "August 1914", "label": "War begins"},
        ],
    }


def _bars() -> dict:
    return {
        "kind": "bars",
        "bars": [
            {"label": "Wheat", "value": 4},
            {"label": "Rice", "value": 7},
            {"label": "Corn", "value": 5},
        ],
    }


def _ppc() -> dict:
    return {
        "kind": "ppc",
        "x_label": "Consumer goods",
        "y_label": "Capital goods",
        "shape": "bowed",
        "points": [
            {"label": "A", "role": "on"},
            {"label": "B", "role": "inside"},
            {"label": "C", "role": "outside"},
        ],
        "shift": "out",
    }


def _market() -> dict:
    return {
        "kind": "market",
        "x_label": "Quantity",
        "y_label": "Price",
        "supply": "up",
        "demand": "down",
        "shift": "demand_right",
    }


def _adas() -> dict:
    return {
        "kind": "adas",
        "x_label": "Real output",
        "y_label": "Price level",
        "shift": "ad_right",
    }


def test_valid_boxes_and_compare_are_kept() -> None:
    boxes = check_lesson_diagram(_boxes())
    assert boxes == _boxes()
    compare = check_lesson_diagram(_compare())
    assert compare == _compare()


def test_valid_timeline_is_kept() -> None:
    assert check_lesson_diagram(_timeline()) == _timeline()


def test_valid_bars_are_kept() -> None:
    assert check_lesson_diagram(_bars()) == _bars()


def test_valid_ppc_is_kept() -> None:
    assert check_lesson_diagram(_ppc()) == _ppc()
    bare = _ppc()
    del bare["shift"]
    kept = check_lesson_diagram(bare)
    assert kept is not None
    assert kept["shift"] == "none"


def test_valid_market_is_kept() -> None:
    assert check_lesson_diagram(_market()) == _market()


def test_valid_adas_is_kept() -> None:
    assert check_lesson_diagram(_adas()) == _adas()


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
    assert check_lesson_diagram({"kind": "flow", "nodes": ["A", "B"]}) is None
    assert check_lesson_diagram({"kind": "graph", "series": [1, 2]}) is None
    assert check_lesson_diagram({"kind": "map", "region": "Europe"}) is None


def test_bad_timeline_is_dropped() -> None:
    short = _timeline()
    short["events"] = short["events"][:2]
    assert check_lesson_diagram(short) is None

    markup = _timeline()
    markup["events"][0]["label"] = "<b>War</b>"
    assert check_lesson_diagram(markup) is None

    extra = _timeline()
    extra["title"] = "July Crisis"
    assert check_lesson_diagram(extra) is None


def test_bad_bars_are_dropped() -> None:
    negative = _bars()
    negative["bars"][0]["value"] = -1
    assert check_lesson_diagram(negative) is None

    wide = _bars()
    wide["bars"][0]["value"] = 1
    wide["bars"][1]["value"] = 40
    assert check_lesson_diagram(wide) is None

    huge = _bars()
    huge["bars"][0]["value"] = 140
    assert check_lesson_diagram(huge) is None

    infinite = _bars()
    infinite["bars"][0]["value"] = float("inf")
    assert check_lesson_diagram(infinite) is None

    markup = _bars()
    markup["bars"][0]["label"] = "https://example.com"
    assert check_lesson_diagram(markup) is None


def test_bad_ppc_is_dropped() -> None:
    bad_shape = _ppc()
    bad_shape["shape"] = "wavy"
    assert check_lesson_diagram(bad_shape) is None

    bad_role = _ppc()
    bad_role["points"][0]["role"] = "beyond"
    assert check_lesson_diagram(bad_role) is None

    extra = _ppc()
    extra["series"] = [1, 2, 3]
    assert check_lesson_diagram(extra) is None

    markup = _ppc()
    markup["x_label"] = "<i>Goods</i>"
    assert check_lesson_diagram(markup) is None


def test_bad_market_is_dropped() -> None:
    wrong_slope = _market()
    wrong_slope["supply"] = "down"
    assert check_lesson_diagram(wrong_slope) is None

    bad_shift = _market()
    bad_shift["shift"] = "price_up"
    assert check_lesson_diagram(bad_shift) is None

    extra = _market()
    extra["points"] = [{"x": 1, "y": 2}]
    assert check_lesson_diagram(extra) is None


def test_bad_adas_is_dropped() -> None:
    bad_shift = _adas()
    bad_shift["shift"] = "phillips"
    assert check_lesson_diagram(bad_shift) is None

    markup = _adas()
    markup["y_label"] = "www.example.com"
    assert check_lesson_diagram(markup) is None

    extra = _adas()
    extra["curves"] = ["AD"]
    assert check_lesson_diagram(extra) is None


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
    assert kept_lesson_diagram(_ppc(), intent="check") is None
    leaked_ppc = _ppc()
    leaked_ppc["points"][0]["label"] = "Efficient"
    assert kept_lesson_diagram(leaked_ppc, answer="Efficient") is None
    assert kept_lesson_diagram(_timeline(), move="explanation") == _timeline()
    assert REPLY
