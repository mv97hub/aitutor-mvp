"""Small selectable goals lessons for the named, synthetic regression scenarios."""

from app.kc_course_io import SCHEMA

SCENARIO_FIXTURE_CODE = "harness-profile-scenarios"
FORMULA = "The inflation rate is the change in CPI divided by the old CPI, times 100."
RATE = "CPI rose from 120 to 132. What was the percentage inflation rate?"
RATE_ANSWER = "The index rose by 12 points. 12 divided by 120 is 0.1, or 10%."
HAMLET = (
    "To be, or not to be, that is the question:\n"
    "Whether 'tis nobler in the mind to suffer\n"
    "The slings and arrows of outrageous fortune,\n"
    "Or to take arms against a sea of troubles."
)


def _outcome(gid: str, text: str, kind: str, line: str) -> dict:
    return {
        "id": gid,
        "text": text,
        "kind": kind,
        "target_level": 2,
        "priority": "core",
        "success": {
            "line": line,
            "checks": [line],
        },
        "basic": f"The high-level picture of this outcome is clear: {text}",
        "deeper": f"The learner can say how the parts of this outcome cause the result: {text}",
        "expert": f"The learner can weigh two readings of this outcome: {text}",
        "skills": ["explaining"],
        "misconceptions": [],
    }


def _key(text: str) -> dict:
    return {
        "text": text,
        "basic": f"The high-level picture of {text}.",
        "deeper": f"How {text} connects to the rest of the lesson.",
        "expert": f"The limits of {text} and a second reading a careful reader can defend.",
    }


def _spec(question: str, outcomes: list[tuple[str, str, str, str]], keys: list[str]) -> dict:
    return {
        "version": 2,
        "big_question": question,
        "hooks": [],
        "outcomes": [_outcome(gid, text, kind, line) for gid, text, kind, line in outcomes],
        "key_items": [_key(text) for text in keys],
        "material": [],
    }


def _component(code: str, title: str, aim: str, spec: dict) -> dict:
    return {
        "code": f"harness-scenario-{code}",
        "title": title,
        "description": aim,
        "summary": aim,
        "core_truth": aim,
        "outline": aim,
        "rubric": [aim],
        "standards": ["hs1"],
        "prerequisite_codes": [],
        "encompasses_codes": [],
        "learning_spec": spec,
        "blocks": [],
    }


def scenario_fixture_document() -> dict:
    return {
        "schema": SCHEMA,
        "course": {
            "code": SCENARIO_FIXTURE_CODE,
            "title": "Harness fixture · learner scenarios",
            "subject": "Harness",
            "description": "Select a component to exercise a specific simulated learner scenario.",
            "grade_band": "9-11",
            "kind": "mastery",
            "estimated_minutes": 25,
            "lesson_format": "items",
            "brief": "Synthetic lessons for comparing a learner's observable actions. Select one component to keep a run small.",
            "outcomes": ["Explain a prediction or an inference using the evidence given."],
            "goal_outcomes": [{"id": "o1", "text": "Explain a prediction or an inference using the evidence given."}],
            "standards": [{"code": "hs1", "text": "Use the evidence given in each question."}],
        },
        "units": [{
            "title": "Learner scenarios",
            "summary": "Independent tests and a labelled difficulty stress case.",
            "components": [
                _component("curiosity", "Predict what happens to ice", "Give a prediction and a reason.", _spec(
                    "Which ice cube melts first, and why?",
                    [
                        ("g1", "Predict which ice cube melts first.", "concept", "The prediction names the cube in sunlight."),
                        ("g2", "Explain why warmer surroundings melt ice faster.", "cause", "The explanation names heat moving into the ice."),
                        ("g3", "Connect the prediction to the evidence in the scene.", "judgement", "The reason uses the sunlight and shade in the scene."),
                    ],
                    ["Ice in sunlight", "Ice in shade", "Heat moving into ice"],
                )),
                _component("flaw", "Find the wrong total", "Explain why three pairs make six.", _spec(
                    "Why is three pairs of socks six socks?",
                    [
                        ("g1", "Name the mistake in the sock total.", "fact", "The mistake adds pairs and the size of one pair."),
                        ("g2", "Explain why three pairs make six socks.", "procedure", "Each of the three pairs has two socks."),
                        ("g3", "Correct the total with the pair size.", "procedure", "Two plus two plus two makes six socks."),
                    ],
                    ["A pair has two socks", "Three pairs", "The corrected total"],
                )),
                _component("cpi", "Inflation formula, practice and a new topic",
                           "Use the starting index as the denominator in a percent change.", _spec(
                    "How do you turn a CPI change into an inflation rate?",
                    [
                        ("g1", "State the inflation formula that uses CPI.", "fact", FORMULA),
                        ("g2", "Explain why the old index is the denominator.", "cause", "The old index is the starting amount."),
                        ("g3", "Calculate the inflation rate from 120 to 132.", "procedure", RATE_ANSWER),
                    ],
                    ["CPI change", "Old CPI as the denominator", "Percent inflation rate"],
                )),
                _component("choice", "Inflation choice and reasoning", "Explain why 12 points here equals 10 percent.", _spec(
                    "Why is a 12-point CPI rise equal to 10 percent?",
                    [
                        ("g1", "Choose the inflation rate for the CPI rise.", "fact", "The correct choice is 10%."),
                        ("g2", "Explain why 12 points is not 12 percent.", "cause", "Percent uses the starting index, not the point change."),
                        ("g3", "Use the starting index to justify the rate.", "procedure", RATE_ANSWER),
                    ],
                    ["12-point rise", "Starting index of 120", "10 percent inflation"],
                )),
                _component("inference", "Interpret a character's feelings", "Distinguish behavior from proof of a feeling.", _spec(
                    "Does looking away prove a character does not care?",
                    [
                        ("g1", "Distinguish avoidant behavior from proof of feeling.", "judgement", "Avoidant behavior alone cannot prove how much a character cares."),
                        ("g2", "Use a counterexample to test the inference.", "concept", "A character can look away and still ask for help."),
                        ("g3", "State what the behavior can and cannot show.", "judgement", "The behavior shows distance, not a full proof of care."),
                    ],
                    ["Avoidant behavior", "A caring counterexample", "What the behavior can show"],
                )),
                _component("river", "Short informational passage · River roads", "Connect the main idea to the river passage.", _spec(
                    "Why do towns grow beside rivers?",
                    [
                        ("g1", "State the main idea of the river passage.", "concept", "Rivers help towns because they move water, food, and people."),
                        ("g2", "Cite a sentence that supports the main idea.", "fact", "Towns grow beside rivers because boats can move food and people."),
                        ("g3", "Infer what is harder for a town far from a river.", "judgement", "A town far from a river would have a harder time moving food and people."),
                    ],
                    ["Fresh water from rivers", "Boats moving food and people", "Towns growing beside rivers"],
                )),
                _component("hamlet", "Difficulty stress case · Hamlet", "Interpret the opening contrast in Hamlet's speech.", _spec(
                    "What makes Hamlet's choice difficult?",
                    [
                        ("g1", "State the central idea of Hamlet's opening speech.", "concept", "The speaker weighs enduring trouble against taking action."),
                        ("g2", "Find words for each alternative in the speech.", "fact", "The speech names suffering in the mind and taking arms."),
                        ("g3", "Explain why the choice is difficult for the speaker.", "judgement", "The speaker must weigh enduring hardship against taking action."),
                    ],
                    ["Enduring trouble", "Taking action", "The contrast in the speech"],
                )),
            ],
        }],
    }
