# Play the labelled grading set by hand

This is not a test. It is a hand run of the tutor's own-words grading on the classical-conditioning lesson in `apps/api/tests/fixtures/items_classical_conditioning.json`, filled with key items and Basic, Deeper, and Expert lines.

The labelled answers are in `apps/api/tests/fixtures/grading_golden.json`. Each row has the child's words, the outcome, the depth the answer is aiming at, and the right verdict: `accept` or `reject`.

## How to play one answer

1. Start the local site and API. Open a ready goals course that uses that lesson, with finish depth Deeper.
2. Open the lesson as a learner. Wait for the tutor's opening.
3. Type the child's answer from the labelled row. Send it.
4. Open Debug. Read whether the tutor made an own-words claim for that outcome, the quote, the depth, and what code did with the claim: accepted, rejected, and the reason.
5. Write down, for that row: the tutor claimed own words (yes or no), the depth the tutor named, and whether code counted it.

A quiz pick is not an own-words answer. Deeper and Expert need the child's own words. A quiz alone does not raise an outcome to Expert.

## What to count

The tutor's verdict differs from the label when it claims own words on a `reject` row, or fails to claim them on an `accept` row that is a real own-words answer. The plan treats more than about 1 in 8 as a reason to consider a separate scorer. This page does not make that decision.
