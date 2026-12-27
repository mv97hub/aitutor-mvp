from app.item_loop import _INTENTS, _show_me_suggestions, new_item_state, session_maps


def test_show_intent_is_accepted() -> None:
    assert "show" in _INTENTS


def test_show_me_offers_a_stored_map_and_free_edit() -> None:
    spec = {
        "big_question": "How could nationalism challenge empires?",
        "outcomes": [{"id": "g1", "text": "Use a pre-1914 map and its political labels."}],
        "key_items": [{"text": "Pre-1914 maps and political labels"}],
        "map_ids": ["m1"],
    }
    state = new_item_state(spec)
    state["maps"] = [
        {
            "id": "m1",
            "title": "Pre-1914 Europe",
            "outline": "europe-1914",
            "places": [
                {"id": "german-empire", "label": "German Empire", "x": 48, "y": 38},
                {"id": "austria-hungary", "label": "Austria-Hungary", "x": 56, "y": 50},
            ],
            "routes": [],
            "caption": "Pre-1914 political labels.",
        }
    ]
    rows = _show_me_suggestions(spec, state, None, [])
    labels = [row["label"] for row in rows]
    content = [row for row in rows if not row.get("free_edit")]
    assert any("Pre-1914 Europe" in label for label in labels)
    assert rows[-1]["label"] == "I'll ask to see something else"
    assert rows[-1]["free_edit"] is True
    assert 1 <= len(content) <= 4
    assert len(rows) == len(content) + 1


def test_show_me_offers_a_timeline_and_a_market_graph() -> None:
    timeline_spec = {
        "big_question": "How did the July Crisis widen?",
        "outcomes": [{"id": "g1", "text": "Place the July Crisis events in order."}],
        "key_items": [{"text": "July Crisis timeline"}],
    }
    timeline = _show_me_suggestions(timeline_spec, new_item_state(timeline_spec), None, [])
    timeline_content = [row for row in timeline if not row.get("free_edit")]
    assert any("timeline" in row["label"].lower() for row in timeline)
    assert not any(row["label"] == "Show the steps" for row in timeline_content)
    assert len(timeline_content) == 1
    assert timeline[-1]["free_edit"] is True
    market_spec = {
        "big_question": "How does the money market set the interest rate?",
        "outcomes": [{"id": "g1", "text": "Draw a money-market diagram."}],
        "key_items": [{"text": "Money-market axes and equilibrium"}],
    }
    market = _show_me_suggestions(market_spec, new_item_state(market_spec), None, [])
    market_content = [row for row in market if not row.get("free_edit")]
    assert any("demand and supply" in row["label"].lower() for row in market)
    assert len(market_content) == 1
    assert market[-1]["free_edit"] is True


def test_a_new_session_freezes_named_maps_instead_of_an_empty_list() -> None:
    spec = {
        "big_question": "How could nationalism challenge empires?",
        "outcomes": [{"id": "g1", "text": "Use a pre-1914 map."}],
        "key_items": [],
        "map_ids": ["m1"],
    }
    state = new_item_state(spec)
    assert "maps" not in state

    class Goal:
        maps = [
            {
                "id": "m1",
                "title": "Pre-1914 Europe",
                "outline": "europe-1914",
                "places": [
                    {"id": "german-empire", "label": "German Empire", "x": 48, "y": 38},
                    {"id": "austria-hungary", "label": "Austria-Hungary", "x": 56, "y": 50},
                ],
                "routes": [],
                "caption": "Pre-1914 political labels.",
            }
        ]

    class Session:
        item_state = state

    frozen = session_maps(Session(), Goal(), spec, persist=False, state=state)
    assert [item["id"] for item in frozen] == ["m1"]
    assert frozen[0]["title"] == "Pre-1914 Europe"


def test_show_me_does_not_offer_a_map_without_a_stored_map() -> None:
    spec = {
        "big_question": "How did trade connect Greek communities?",
        "outcomes": [{"id": "g1", "text": "Trace a sea route on a map."}],
        "key_items": [],
    }
    rows = _show_me_suggestions(spec, new_item_state(spec), None, [])
    assert not any("map" in row["label"].lower() for row in rows if not row.get("free_edit"))
    assert rows[-1]["free_edit"] is True


def test_show_me_keeps_zero_or_one_valid_suggestion() -> None:
    empty_spec = {
        "big_question": "What is a noun?",
        "outcomes": [{"id": "g1", "text": "Name a noun in a sentence."}],
        "key_items": [],
    }
    empty = _show_me_suggestions(empty_spec, new_item_state(empty_spec), None, [])
    assert [row for row in empty if not row.get("free_edit")] == []
    assert empty[-1]["label"] == "I'll ask to see something else"
    assert empty[-1]["free_edit"] is True

    order_spec = {
        "big_question": "What is the order of the parts?",
        "outcomes": [{"id": "g1", "text": "Name the order of the parts."}],
        "key_items": [],
    }
    order = _show_me_suggestions(order_spec, new_item_state(order_spec), None, [])
    assert [row["label"] for row in order if not row.get("free_edit")] == []
    assert order[-1]["free_edit"] is True


def test_show_me_caps_content_suggestions_at_four() -> None:
    spec = {
        "big_question": "Compare demand and supply, production possibilities, and aggregate demand in sequence, then show the steps and percent share.",
        "outcomes": [{"id": "g1", "text": "Contrast the two sides of this idea in order."}],
        "key_items": [{"text": "timeline money market ppc ad-as steps percent"}],
    }
    rows = _show_me_suggestions(spec, new_item_state(spec), None, [])
    content = [row for row in rows if not row.get("free_edit")]
    assert len(content) == 4
    assert rows[-1]["free_edit"] is True
    assert len(rows) == 5
