# Block Contract: `<block_type>` (`<Display Label>`)

> **Status:** Draft / Agreed  
> **Cognitive Rung:** Rung `1 | 2 | 3 | 4`  
> **Version 2 Scoring Role:** `participation (unassessed)` | `assessed`  
> **Archetypes Using This Block:** `<list from ARCHETYPE_RECIPES>`

---

## 1. Learner Feeling & Cognitive Job
- **Pedagogical purpose (1 sentence):** What should the learner *feel* and *do mentally* during this block?
- **What makes this block distinct from adjacent blocks:**

---

## 2. Visual & Input Surface Contract (Layer 3 — `stage_cards.py`, `StageStimulusCard.tsx`, `ChoiceWidget`, `KcLesson.tsx`)
- **Pinned stimulus card above chat (`active_block_card`):**
  - *Fields rendered:* `<explicit whitelist>`
  - *Fields strictly hidden (zero-spoiler canary enforced):* `<answers, rationales, bridges, misconceptions>`
- **Turn-0 opening (`<100ms` `fast_open` vs. LLM):**
  - *Opening shape:*
- **Active input widget per substep:**
  - *Substep 1 (`<name>`):* `Free text` | `Tap-to-Select` | `Tap-to-Cite + Type` | `Inline slot`
  - *Composer state:* `Always unlocked` | `Hidden while choosing` (desktop + `375px` mobile parity)
- **Visual state updates across turns:** (e.g., crossed-out eliminated choices, filled step slots, pinned thesis chip, live pills)

**Pass:**
- ...

**Fail:**
- ...

---

## 3. Stored Schema Contract (Layer 1 — `block_catalog.py`)
- **Required fields:**
- **Optional / nullable fields:**
- **Backward compatibility rule for existing saved courses:**

**Pass:**
- ...

**Fail:**
- ...

---

## 4. Turn-by-Turn State Machine & Prompt Contract (Layer 2 — `kc_loop.py` + `kc_prompt.py`)
- **Ordered substeps:** `["<substep_1>", "<substep_2>", ...]`
- **Happy-path target turns:**
- **Struggle, retry & hint policy:**
  - Wrong attempt 1:
  - "I don't know" / give-up:
  - Retry cap (`max_retries_before_reveal` or `max_wonder_turns`):
- **On reveal (when cap reached):**
  - Does the loop reveal and **stop** before opening the next substep/block? (`Yes` / `N/A`)
- **Side-questions & off-course policy:**
- **Close & handoff rule:**
  - Uses `summary_check`? (`Yes` / `No`)
  - Exact closing line shape (1 sentence, no question mark, never starts next block in same bubble).
  - `forecast_this_turn() == resolve_block_turn()` parity enforced.

**Pass:**
- ...

**Fail:**
- ...

---

## 5. Scoring, Rewards & Graph-2 Integrity Contract (Layer 4 — `block_score.py`, `graph2/signals.py`, `learn.ts`)
- **Version 2 requirements (`freeze_requirements`):**
- **Reveal & Crown rule:** Does hitting cap set `row["revealed"] = True` (downgrading Gold $\to$ Silver Crown), or stay `revealed = False` (participation blocks)?
- **Stars / Feedback Sheet / Mood rule:** (`starBurst`, `CheckFeedbackSheet`, `TutorMood`)
- **Eligible Graph-2 skills (`BLOCK_CAPABILITY_MATRIX`):** (`frozenset()` for unassessed participation blocks)

**Pass:**
- ...

**Fail:**
- ...

---

## 6. Shared Invariants That Stay Fixed
- **Blank / dots-only reply:** Always `"Say that again?"`, spends zero retries/turns, leaves flags `false`.
- **Other blocks' close-on-yes and worked-example reveal-and-stop:** Unchanged.
- **Mobile `375px` layout:** Zero horizontal overflow; composer never clipped or unreachable.

---

## 7. Executable Behavioral Walks (Layer 5 — `pytest` + Playwright E2E)
1. **Walk 1 — Happy path (Try-1 independent pass):**
2. **Walk 2 — Guided recovery (wrong/partial $\to$ hint $\to$ pass):**
3. **Walk 3 — Retry cap / Reveal / Two `"idk"` path:**
4. **Walk 4 — Blank reply + side-question / off-course interruption:**
5. **Walk 5 — Visual surface, zero-spoiler canary & `375px` mobile check:**
