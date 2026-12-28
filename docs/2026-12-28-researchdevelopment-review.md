# Technical Review Notes: `researchdevelopment` (`22fad45`)

> **Date:** 2026-12-28  
> **Scope:** Two concrete technical items caught in `mv97hub/aitutor-mvp:researchdevelopment` (`22fad45`, PRs `#338` and `#340` plus `ItemLesson.tsx`) to resolve before promoting to `main`.

---

## 1. Cross-Subject Overfitting in PRs `#338` & `#340`

While fixing issues observed in the Ancient Greece (Persian Wars) and AP Macroeconomics (Inflation/CPI) test runs, Cursor Agent hardcoded subject-specific history and economics rules directly into the **generic core tutor modules** used across every course and subject.

### A. `item_cues.py` Hijacks Unrelated Subjects (`"sequence"`, `"evidence"`, `"calculate"`)
In [`apps/api/app/item_cues.py` (L103–L137)](https://github.com/mv97hub/aitutor-mvp/blob/22fad45/apps/api/app/item_cues.py#L103-L137), `missing_piece_hint()` and `stuck_nudge_question()` match broad generic English words and emit hardcoded Persian Wars or CPI questions:

```python
if "sequence" in task or "marathon" in task:
    if shown <= 0:
        return "In what order did Marathon, Thermopylae, Salamis, and Plataea happen?"
    return "What year was Marathon, and which invasion does Marathon belong to?"
if "evidence" in task:
    return "Which battle would you use, and what did more than one polis do together there?"
if task.startswith("calculate") or ("inflation rate" in task and "calculate" in task):
    return "If the index goes from 120 to 126, how do you find the inflation rate?"
```

**Real cross-subject failures triggered by these checks:**
- **Biology** (*"Sequence the stages of mitosis"*) → asks: *"In what order did Marathon, Thermopylae, Salamis, and Plataea happen?"*
- **English / ELA** (*"Use textual evidence to support your claim"*) → asks: *"Which battle would you use, and what did more than one polis do together there?"*
- **Math / Physics** (*"Calculate the area of a triangle"*) → asks: *"If the index goes from 120 to 126, how do you find the inflation rate?"*

### B. `item_score.py` Hardcodes Greek Battles & Globally Bans `"prices go down"`
In [`apps/api/app/item_score.py` (L280–L448)](https://github.com/mv97hub/aitutor-mvp/blob/22fad45/apps/api/app/item_score.py#L280-L448):
- **`_WRONG_CLAIMS` (L281–L288):** Rejects any learner answer in **any** subject containing `"prices go down"`, `"prices going down"`, or `"price go down"`. In a Deflation, Supply Increase, or Competition lesson, a student answering correctly (*"When supply rises, prices go down"*) will be marked wrong.
- **`_is_evidence_goal()` & `evidence_layer()` (L328–L418):** Matches any goal containing `"evidence"` and scores it against `_BATTLE_NAMES = ("marathon", "thermopylae", "salamis", "plataea")` and `_many_poleis` (`"poleis"`, `"athens"`, `"sparta"`, `"corinth"`, `"fleet"`).
- **`_is_rate_goal()` & `_calculated_rate()` (L337–L428):** Matches any goal starting with `"calculate"` and checks specifically for `"%"`, `"120"`, `"100"`, `"earlier"`, or `"base"`.

### C. `item_prompt.py` Leaks `"Marathon"` Into Every Lesson’s System Prompt
In [`apps/api/app/item_prompt.py` (L93)](https://github.com/mv97hub/aitutor-mvp/blob/22fad45/apps/api/app/item_prompt.py#L93), the generic `What's next?` instruction includes `"such as the dates or which invasion Marathon belongs to"` for every subject.

### Recommended Clean Fix
Keep the general behavioral fixes from `#338` and `#340` (keeping unfinished lessons open until Deeper own-words is shown, moving `Quiz me` past Basic, handling bare `"yes"` and `"What's next?"`, and `'stalled'` harness tracking), and remove all hardcoded domain logic:
1. Remove all Ancient Greece (`marathon`, `thermopylae`, `salamis`, `plataea`, `polis`, `athens`, `sparta`, `corinth`, `fleet`) and CPI/inflation (`prices go down`, `120 to 126`, `price index`, `purchasing power`) strings from `item_cues.py`, `item_score.py`, and `item_prompt.py`.
2. Check wrong claims strictly from each goal’s authored `goal["misconceptions"]` (already started at [`item_score.py#L303-L308`](https://github.com/mv97hub/aitutor-mvp/blob/22fad45/apps/api/app/item_score.py#L303-L308)) and derive missing-piece cues strictly from each goal’s own `deeper`, `success.line`, and `success.checks`.
3. Add a cross-subject holdout unit test covering Biology (*"Sequence the phases of mitosis"*), ELA (*"Use textual evidence"*), Math (*"Calculate the area of a circle"*), and Economics (*Deflation: "prices go down"*) asserting zero history/CPI leakage and accurate scoring.

---

## 2. Kinder Desktop Build 51 Embedded Tutor Allowlist Compatibility

- In [`apps/web/components/learn/items/ItemLesson.tsx` (L325)](https://github.com/mv97hub/aitutor-mvp/blob/22fad45/apps/web/components/learn/items/ItemLesson.tsx#L325), finishing a Goals lesson calls `POST /api/kc/tutor/finish` (and `researchdevelopment` also adds `/api/kc/tutor/course-summary`).
- In `lunr-studio/kinder-computers` (Build 51, `PR #661`), the Embedded AI Tutor `webRequest` learner fence strictly allowlists only:
  - `/api/kc/tutor/speak`
  - `/api/kc/tutor/answer`
  - `/api/kc/exam/prepare`
  - `/api/kc/exam/submit`
  - `/kinder-computers-logo.png`

**Impact & required coordination:** If `researchdevelopment` deploys to production before Kinder Desktop’s allowlist is updated, clicking **Finish topic** inside Kinder Desktop’s Embedded Tutor will be blocked by the learner fence. We should coordinate adding `/api/kc/tutor/finish` (and `/api/kc/tutor/course-summary` if invoked from learner pages) to Kinder Desktop’s allowlist before deploying Goals to production.
