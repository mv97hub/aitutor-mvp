"""Goals lesson stars still use the shared star rollup."""

from app.learn_stars import STAR_FIRST_TRY, STAR_PER_BLOCK, STAR_PER_TOPIC, STAR_ZERO_REVEAL, stars_from_units
from app.parents import session_star_unit


def test_a_known_goals_finish_earns_topic_and_first_try_stars() -> None:
    unit = session_star_unit(
        "completed",
        [
            {"id": "g1", "verdict": "known", "outcome": "passed", "passed_on_first_try": True, "attempts": 1},
            {"id": "g2", "verdict": "known", "outcome": "passed", "passed_on_first_try": True, "attempts": 1},
        ],
        0,
        2,
    )
    roll = stars_from_units([unit])
    expected = 2 * STAR_PER_BLOCK + 2 * STAR_FIRST_TRY + STAR_PER_TOPIC + STAR_ZERO_REVEAL
    assert roll["stars"] == expected
