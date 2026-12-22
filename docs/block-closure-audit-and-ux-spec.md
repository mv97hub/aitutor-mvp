# Teaching Block Closure Audit, UX Spec & Test Architecture

> **Codebase audited:** `mv97hub/aitutor-mvp` on `main` (`518de16`), cross-referenced with `origin/researchdevelopment` (`4f124d5`, PR `#301`).  
> **Status:** Owner-approved (`2026-12-22`). Phase 0 P0 hotfixes and Tier 1–3 automated closure gates implemented on branch `codex/block-closure-p0-hotfixes-and-tests`.

---

## 1. Executive Diagnosis & Live Reproduced Bugs

Block closure in `aitutor-mvp` has felt inconsistent and opaque to learners **not** because the LLM ignores instructions, but because **closure rules are fragmented across six separate code layers with five incompatible per-block exit topologies**—and two live bugs on `main` (`518de16`) actively broke closure on the production Stage Studio (`fast_open=True`) path.

### Live Production Bugs Reproduced on `main` (`518de16`)

1. **`mcq` + `fast_open` Continue-Button Trap (fixed in Phase 0):** On a last-block `mcq` pass or any `mcq` retry-cap reveal under `fast_open=True` (used by every Stage Studio route `/learn/.../stage/[kcId]`), [kc_loop.py](../apps/api/app/kc_loop.py#L3032-L3042) called `_enter_summary(...)` **without checking whether `"summary_check"` is in `substeps`**. When the child clicked `"No final questions — let's continue!"`, the next turn at [kc_loop.py](../apps/api/app/kc_loop.py#L2370-L2371) saw `"summary_check"` was invalid for `fast_open`, **silently reset `substep = "choice"`**, and graded the Continue-button click as a **wrong multiple-choice answer (`move_attempts = 1`)**. (`socratic` had the same unguarded `_enter_summary` call at [kc_loop.py](../apps/api/app/kc_loop.py#L3098).)
2. **6-Block Prompt-vs-Loop `fast_open` Desync (fixed in Phase 0):** [_block_context](../apps/api/app/kc.py#L3339-L3340) injected `opt_in_summary_check=True` for `fast_open` sessions, so `resolve_block_turn()` closed blocks immediately without `summary_check`. However, [prompt_for](../apps/api/app/kc.py#L4400) discarded `_cfg` and called [build_kc_prompt](../apps/api/app/kc_prompt.py#L4691), which rebuilt `cfg` **without** `fast_open`. Result: on 6 blocks (`curiosity`, `topic_goal`, `case_study`, `spot_the_flaw`, `retrieval_check`, `teach_back`), **the prompt instructed the LLM to stay and ask `"Do you have a question for me before we finish?"` while the loop immediately closed the block or finished the unit.**
3. **Confused Child Closing `explanation` (fixed in Phase 0):** On the last topic of an `explanation` block, [last_topic_closes_block](../apps/api/app/kc_loop.py#L807-L822) checked `summary_ready_signal(answer)` without excluding confusion/give-up lines (`"I don't know"`, `"I'm confused"`, `"I don't get it"`), causing a confused child to immediately close the walkthrough instead of getting a re-explanation.
4. **`fast_open` Final-Retry Reveal-as-Pass & Forecast Collapse (fixed in Phase 0):** When `opt_in_summary_check=True` (`fast_open`), `on_last_task` is `False`, so a keyword-overlapping wrong answer at `max_retries` (`addressed=True, satisfied=False, decision="stay"`) fell through to `outcome="passed"` instead of `outcome="revealed"`, and `_spoken_turn()` failed to mark direct-closing reveals (`block_results[-1]["outcome"] == "revealed"`) as `revealed=True` — collapsing `forecast_this_turn()`'s `If correct` / `If not` branches into a single unconditional close.

### Baseline Empirical 11-Block Closure Matrix (Before Phase 0 on `518de16`)

Executed directly via `resolve_block_turn()` and `build_kc_prompt()` on the **final task substep** of every block (`P` = clean pass, `M` = miss at retry cap `"I don't know"`, `ADV` = immediate `advance_block=True`, `DONE` = immediate `unit_complete=True`, `STAY:sum` = stays in `summary_check`, `(rev)` = revealed/assisted):

| # | Block Type | Standard · Mid-Unit | Standard · Last Block | `fast_open` · Mid-Unit | `fast_open` · Last Block | Prompt vs Loop Desync (`fast/last`) |
|---|---|---|---|---|---|---|
| 1 | `curiosity` | P=`ADV` · M=`STAY:sum(rev)` | P=`STAY:sum` · M=`STAY:sum(rev)` | P=`ADV` · M=`ADV` | P=`DONE` · M=`DONE` | **YES — DESYNC** |
| 2 | `explanation` | P=`ADV` · M=`ADV` *(closed on "IDK"!)* | P=`DONE` · M=`DONE` *(closed on "IDK"!)* | P=`ADV` · M=`ADV` | P=`DONE` · M=`DONE` | No |
| 3 | `topic_goal` | P=`ADV` · M=`STAY:sum(rev)` | P=`STAY:sum` · M=`STAY:sum(rev)` | P=`ADV` · M=`ADV` | P=`DONE` · M=`DONE` | **YES — DESYNC** |
| 4 | `mcq` | P=`ADV` · M=`STAY:sum(rev)` | P=`STAY:sum` · M=`STAY:sum(rev)` | P=`ADV` · M=`STAY:sum(rev)` *(TRAP!)* | P=`STAY:sum` · M=`STAY:sum(rev)` *(TRAP!)* | **TRAPS CONTINUE BUTTON** |
| 5 | `case_study` | P=`ADV` · M=`STAY:sum(rev)` | P=`STAY:sum` · M=`STAY:sum(rev)` | P=`ADV` · M=`ADV` | P=`DONE` · M=`DONE` | **YES — DESYNC** |
| 6 | `worked_example` | P=`ADV` · M=`STAY:sum(rev)` | P=`DONE` · M=`STAY:sum(rev)` | P=`ADV` · M=`ADV` | P=`DONE` · M=`DONE` | No |
| 7 | `spot_the_flaw` | P=`ADV` · M=`STAY:sum(rev)` | P=`STAY:sum` · M=`STAY:sum(rev)` | P=`ADV` · M=`ADV` | P=`DONE` · M=`DONE` | **YES — DESYNC** |
| 8 | `retrieval_check` | P=`ADV` · M=`STAY:sum(rev)` | P=`STAY:sum` · M=`STAY:sum(rev)` | P=`ADV` · M=`ADV` | P=`DONE` · M=`DONE` | **YES — DESYNC** |
| 9 | `passage_ela` | P=`ADV` · M=`ADV` | P=`DONE` · M=`DONE` | P=`ADV` · M=`ADV` | P=`DONE` · M=`DONE` | No |
| 10 | `socratic` | P=`ADV` · M=`STAY:sum(rev)` | P=`STAY:sum` · M=`STAY:sum(rev)` | P=`ADV` · M=`ADV` | P=`STAY:sum` *(bypass!)* · M=`DONE` | **BYPASSES `fast_open`** |
| 11 | `teach_back` | P=`ADV` · M=`STAY:sum(rev)` | P=`STAY:sum` · M=`STAY:sum(rev)` | P=`ADV` · M=`ADV` | P=`DONE` · M=`DONE` | **YES — DESYNC** |

---

## 2. Complete Inventory of the 11 Current Blocks

Every Knowledge Component (KC) compiles its block sequence from one of **5 Subject Archetype Recipes** in [block_catalog.py](../apps/api/app/block_catalog.py#L458-L464):

- **`procedural_conceptual`**: `curiosity` → `explanation` → `worked_example` → `spot_the_flaw` → `mcq`
- **`causal_systems`**: `curiosity` → `explanation` → `case_study` → `spot_the_flaw` → `teach_back`
- **`textual_interpretive`**: `curiosity` → `passage_ela` → `case_study` → `socratic` → `teach_back`
- **`factual_terminological`**: `curiosity` → `explanation` → `mcq` → `retrieval_check`
- **`normative_synthesis`**: `case_study` → `socratic` → `teach_back`

*(Note: `topic_goal` is the legacy fallback omitted from all 5 modern recipes, still supported for single-goal or older lessons.)*

### Master Block Reference: Purpose, Substeps, Scoring & Closure Specification

| Block | Rung & Role | Pedagogical Purpose | Ordered Substeps ([kc_prompt.py](../apps/api/app/kc_prompt.py#L370-L410)) | v2 Frozen Requirements ([block_score.py](../apps/api/app/block_score.py#L174-L284)) | What Currently Closes It | Key Quirks / UX Friction |
|---|---|---|---|---|---|---|
| **`curiosity`** | Rung 1 · Participation (`unassessed`) | Spark wonder around a phenomenon (`phenomenon_hook`), invite prediction (`prediction_question`), bridge into the unit (`bridge_to_unit`). | `hook_and_predict` → (`summary_check` unless `opt_in_summary_check`) | 1 participation row: `participation` (always `unassessed`) | **Clean pass (mid):** teaches `bridge_to_unit` in 2–4 sentences & advances immediately (PR #266). **Last block or miss at `max_wonder_turns` (default 2, 1 if `time_boxed`):** enters `summary_check` in std mode, closes immediately in `fast_open`. | Miss at cap stamps `revealed=True` on an unassessed block. *(Pending `# Curiosity follow-up plan` retires the bridge lecture and `summary_check` here.)* |
| **`explanation`** | Rung 1 · Participation (`unassessed`) | Walk through 1–8 sequential non-quiz concept topics (`explain_topic` iterating `topic_index 0..N-1`). Never quizzes. | Declares `["explain_topic", "summary_check"]`, never transitions to `summary_check`. | 1 participation row: `participation` (always `unassessed`) | Handled by [_resolve_explanation_turn](../apps/api/app/kc_loop.py#L2082-L2203). Earlier topics advance on proceed phrase, restatement, or 2 extra turns (`EXPLAIN_EXTRA_TURN_CAP=2`). Last topic closes on non-confusion proceed, first content question, or turn cap via [last_topic_closes_block](../apps/api/app/kc_loop.py#L807-L822). | `StageStimulusCard` has a disconnected local `deckIdx` that desyncs from backend `topic_index`. |
| **`topic_goal`** | Rung 3 · Legacy Assessed | Introduce one concept (`explain`, skipped if preceded by `explanation`) and verify learner can explain the core goal (`main`). | `explain` → `main` → (`summary_check` unless `opt_in_summary_check`) | 1 assessed row: `goal` | `explain` exits on proceed phrase or substantive answer. `main` passes via model flag or literal chain overlap, or exits on `"move on"` ([kc_loop.py](../apps/api/app/kc_loop.py#L2855-L2861)). | Only assessed block where `"move on"` closes the active assessment substep immediately. |
| **`mcq`** | Rung 2 · Assessed | Multiple-choice discrimination with wrong-answer elimination (`choice`), optionally checking reasoning (`awaiting_why`). | `choice` → (optional `awaiting_why` via `confirm_why_on_correct`: default `on_retry_only`) → (`summary_check`) | `choice` (+ optional `why`) | Correct pick closes immediately on clean mid-lesson pass (if `need_why` is false). On last block or retry-cap miss (`max_retries`), enters `summary_check` in std mode or closes directly in `fast_open`. | `_clean_mid_pass()` does not check `choice_assisted`, so last-option elimination still skips `summary_check` in std mode. |
| **`case_study`** | Rung 2–4 · Assessed | Compare Contrasting Cases A & B: predict (`predict`), extract invariant principle (`contrast_and_rule`), apply to transfer scenario (`transfer`). | `predict` (omitted if `side_by_side_single_turn`) → `contrast_and_rule` → (optional `transfer`) → (`summary_check`) | `predict` + `rule` (+ optional `transfer`) | Each substep advances on pass OR retry-cap reveal (`prediction_supplied`, `rule_supplied`). Final task substep closes on clean mid-lesson pass or `fast_open`; enters `summary_check` on last block or final-substep reveal (std mode). | `_clean_mid_pass()` does not check `prediction_supplied` or `rule_supplied`, unlike `recall_revealed` on `retrieval_check`. |
| **`worked_example`** | Rung 3 · Assessed | Scaffolded fade: finish a missing step (`faded_step`, optional ≥ 4-word self-explanation) then solve an isomorphic problem solo (`solo_solve`). | `faded_step` → `solo_solve` → (`summary_check` unless `opt_in_summary_check`) | `faded` + `solo` | **Unique reveal-and-stop:** `faded_step` at retry cap reveals the step and halts on `faded_step` (`revealed_substep=True`); *any* next user line moves to `solo_solve` unscored ([kc_loop.py](../apps/api/app/kc_loop.py#L2383-L2404)). Clean `solo_solve` pass skips `summary_check` even on the last block ([kc_loop.py](../apps/api/app/kc_loop.py#L3117-L3120)). | **Dead-air UX:** After `faded_step` reveal-and-stop, the tutor asks no question and the UI renders no Continue chip, leaving the learner staring at an empty composer. |
| **`spot_the_flaw`** | Rung 3 · Assessed | Present a flawed solution/claim; learner identifies the error and repairs it (`critique`). | `critique` → (`summary_check` unless `opt_in_summary_check`) | `identify` + `repair` (unless `critique_depth == "identify_only"`) | Both `identify` and `repair` live inside one substep (`critique`). Sticky `state["flaw_identified"]` lets learner identify on Turn 1 and repair on Turn 2. | UI shows a single step (`critique`), giving zero visual indication that two distinct requirements (`identify` + `repair`) must both be checked off. |
| **`retrieval_check`** | Rung 3 · Assessed | Low-stakes spaced recall (`recall`, paraphrase or exact) + optional elaborative *"why?"* (`elaborate_why`, default `True`). | `recall` → (optional `elaborate_why`) → (`summary_check`) | `recall` (+ optional `why`) | `recall` at retry cap sets `recall_revealed=True` and advances to `elaborate_why`. Because `_clean_mid_pass()` checks `recall_revealed`, a revealed recall forces `summary_check` in std mode even if `elaborate_why` passes cleanly. | Only block where an earlier substep reveal (`recall_revealed`) forces a mid-lesson `summary_check` in std mode. |
| **`passage_ela`** | Rung 2–4 · Assessed | Close reading of a verbatim passage across 3 strict steps: main idea, textual citation, and authorial craft/inference. | `central_idea` → `cite_evidence` → `craft_or_inference` (**never** `summary_check`) | `central_idea` + `cite_evidence` + `craft_or_inference` | Advances step-by-step on pass, span-pointing assist (`citation_assisted`), or retry-cap reveal. Closes immediately after `craft_or_inference` on both pass and reveal, mid-unit and last-block. | Cleanest state machine of all 11 blocks—proves blocks do not need `summary_check` to close cleanly. |
| **`socratic`** | Rung 4 · Assessed | Defend a thesis (`initial_thesis`) across `dialogue_depth_turns` (default `2`, range `1–4`) of counterexample probing (`counterexample_probe`). | `initial_thesis` → `counterexample_probe` → (`summary_check`) | `thesis` + `probe_1` .. `probe_N` | `initial_thesis` stores `state["thesis"]`. `counterexample_probe` loops internally incrementing `state["probe_turns"]` until `probes >= depth`. | **Hidden turn counter:** UI shows `"Counterexample probe"` with no `"Turn 1 of 2"` indicator. |
| **`teach_back`** | Rung 4 · Assessed | Feynman-style teaching to a naive peer (`initial_explanation` weaving `required_concepts`) plus `0–2` peer follow-up questions. | `initial_explanation` → `peer_follow_up` (or `_1`, `_2`) → (`summary_check`) | `explain` + `follow_up` (`_1`, `_2`) | Advances through follow-up substeps on pass or retry-cap reveal; closes on clean mid pass or `fast_open`, enters `summary_check` on last block/reveal in std mode. | Required concept checklist is invisible until the tutor notes something is missing. |

---

## 3. Architectural Root Causes (6 Tangled Layers)

1. **Duplicate Config Derivation (`fast_open` Split-Brain)** — resolved in Phase 0 via shared `apply_session_state_cfg()`.
2. **Unguarded `_enter_summary()` Calls** — resolved in Phase 0 by gating `_enter_summary()` on `"summary_check" in substeps`.
3. **Overloaded `summary_check` State (4 Conflicting Behaviors):** Passed summaries close on any non-question; revealed summaries become a "Redemption Loop" where `state["revealed_substep"]` flips to `False` ([kc_loop.py](../apps/api/app/kc_loop.py#L2978-L2985)) while [block_score.py](../apps/api/app/block_score.py#L1091-L1092) permanently locks `observation == "assisted"` (`fragile`).
4. **NLP Regex Guessing (~400 Lines of Phrase Lists):** Relying on free-text heuristics instead of typed child-intent action IDs creates brittle edge cases across phrasings.
5. **Broken `CheckFeedbackSheet` `"Ask a follow-up"` Timing:** [KcLesson.tsx](../apps/web/components/learn/KcLesson.tsx#L606-L628) and [CheckFeedbackSheet.tsx](../apps/web/components/learn/celebrate/CheckFeedbackSheet.tsx#L63-L74) render `"Ask a follow-up"` *after* `apply_decision()` has already incremented `session.step` to the next block, sending follow-ups into the new block.
6. **Zero Learner-Facing Visibility of Closure Criteria:** `session_out` does not expose frozen `requirements` (done vs open), `tries_remaining`, or `close_reason`.
7. **Disconnected `explanation` Card Navigation:** [StageStimulusCard.tsx](../apps/web/components/learn/blocks/StageStimulusCard.tsx#L34-L83) uses local `useState(0)` `deckIdx` that never syncs with backend `topic_index`.
8. **Silent Fast-Track & Redirect Jumps:** Dylan Fast-Track (`select_next_block`) skips downstream lower-demand blocks without a consistent inline closure receipt.

---

## 4. Proposed Architecture: Declarative `BlockCloseContract` & Clear Child UX

### Phase 0 — Immediate P0 Hotfixes on `main` (Implemented in This PR)

1. **Single Session Config Helper (`apply_session_state_cfg`):** Used uniformly by `_block_context()`, `build_kc_prompt()`, `open_session()`, and `_session_block_progress()` so `fast_open` (`opt_in_summary_check`, `interactive_stage_choices`) is 100% identical across prompt, forecast, loop, and UI.
2. **Guard `_enter_summary()` on `"summary_check" in substeps`:** Makes entering an illegal `"summary_check"` substep structurally impossible for `mcq`, `socratic`, and every other block under `fast_open`.
3. **Stop Confusion From Closing `explanation`:** In `last_topic_closes_block()`, return `False` on give-up/confusion cues (`"I don't know"`, `"I'm confused"`, `"I don't get it"`, `"not sure"`, `"i got it wrong"`) so the tutor re-explains instead of slamming the walkthrough shut, while keeping `explanation_topic_capped()` intact for bounded termination.

### Phase 1 — Collapse 5 Closure Regimes Into One Declarative `BlockCloseContract`

Collapse all 11 blocks into **2 clean closure families** derived from one table (`app/block_contracts.py`), harmonizing `main` with `origin/researchdevelopment`'s `done_rule` + explicit button-intent model:

- **Family A — Participation Blocks (`curiosity`, `explanation`):** Learner-paced exit via explicit chips (`Done / Next →`, `Tell me more`) + bounded turn cap. Never enters `summary_check`; never sets `revealed=True` or `fragile`. Aligns directly with `# Curiosity follow-up plan`.
- **Family B — Assessed Blocks (other 9 blocks):** Closes **if and only if** every frozen requirement in `block_score.freeze_requirements()` leaves `"open"` (`"independent"` or `"assisted"` at retry cap). Retires per-block `summary_check` (keeping at most one optional **unit-end** Q&A prompt) and reconciles or retires the misleading Redemption Loop so tutor praise never contradicts `block_score.py`.

### Phase 2 — Child-Facing Closure UX Upgrades

1. **Expose `closure_ui` in `session_out`:** `goal_hint`, live requirement micro-pills (`✓ Spot the flaw  ○ Fix it`), `tries_remaining`, and typed `explicit_actions` (`action_id` instead of text scraping).
2. **Fix `CheckFeedbackSheet` Follow-Up Timing:** Remove post-advance `"Ask a follow-up"` or scope it explicitly to `context_block_id = previous_block.id`.
3. **Eliminate Dead Air on `worked_example` Reveal-and-Stop:** Emit a primary **`Try the solo problem →`** chip whenever `revealed_substep` pauses before `solo_solve`.
4. **Sync `StageStimulusCard` (`explanation`) With Backend `topic_index`:** Keep card deck and tutor walkthrough in lockstep.
5. **Inline Closure & Fast-Track Receipts:** Show a 1-line inline divider receipt naming what closed and why (including any fast-tracked blocks).

---

## 5. Four-Tier Automated Block-Closure Test Architecture

- **Tier 1 (`apps/api/tests/test_block_closure_matrix.py` — implemented):** Full-stack parametrized closure matrix across **all 11 `ALL_BLOCK_TYPES`** with real authored fixtures through `open_session → prompt_for → apply_decision → session_out` under `standard` and `fast_open`, `mid` and `last`, clean pass, max-retry reveal/cap, blank reply hold, and `explanation` last-topic confusion.
- **Tier 2 (`apps/api/tests/test_closure_prompt_parity.py` — implemented):** Strict prompt-forecast-loop parity across all 11 blocks under both `standard` and `fast_open`, asserting `prompt_for()` never tells the LLM to ask `"Do you have a question for me before we finish?"` when `apply_decision()` closes the block or finishes the unit.
- **Tier 3 (`apps/api/tests/test_closure_invariants.py` — implemented):** State-machine invariants covering Valid-Action Monotonicity (clicking any offered Continue chip never rewinds substep or penalizes `move_attempts`), Substep Legality, Bounded Termination, and Participation Non-Pollution.
- **Tier 4 (`apps/web/e2e/block-closure.spec.ts` — queued with Phase 2 UX):** Playwright E2E checks covering visible checklists, `worked_example` reveal-and-stop button, `explanation` card/topic sync, and `CheckFeedbackSheet` safety.
