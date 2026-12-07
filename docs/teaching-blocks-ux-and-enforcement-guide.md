# Teaching Blocks UX Audit & Mechanical Enforcement Playbook

*A codebase-verified guide for defining the ideal learner experience for all 11 teaching blocks in `mv97hub/aitutor-mvp` — and encoding each UX decision as an automatically enforced rule rather than an informal prompt preference.*

---

## 1. How the 11 Blocks Fit Together Today

Every learning stage in `aitutor-mvp` is assembled from a fixed catalog of **11 block types** (`apps/api/app/block_catalog.py`), sequenced by five pedagogical **Archetype Recipes** (`ARCHETYPE_RECIPES`, lines `458–464`) that walk a learner upward from **Rung 1 (Explore & Notice)** to **Rung 4 (Deep Thinking · Own Words)**:

| Component Archetype | Block Sequence (Ordered) | Primary Subjects |
| :--- | :--- | :--- |
| **`procedural_conceptual`** | `curiosity` $\to$ `explanation` $\to$ `worked_example` $\to$ `spot_the_flaw` $\to$ `mcq` | Math, coding, physics, formulas |
| **`causal_systems`** | `curiosity` $\to$ `explanation` $\to$ `case_study` $\to$ `spot_the_flaw` $\to$ `teach_back` | Biology, economics, climate, systems |
| **`textual_interpretive`** | `curiosity` $\to$ `passage_ela` $\to$ `case_study` $\to$ `socratic` $\to$ `teach_back` | Literature, ELA, history primary sources |
| **`factual_terminological`** | `curiosity` $\to$ `explanation` $\to$ `mcq` $\to$ `retrieval_check` | Geography, anatomy, core vocabulary |
| **`normative_synthesis`** | `case_study` $\to$ `socratic` $\to$ `teach_back` | Ethics, civics, policy dilemmas |

*(Note: `topic_goal` is the 11th block type — a legacy fallback used in older 2-block courses such as AP Geography, Roman History, and Romeo & Juliet, and omitted from all 5 modern recipes.)*

---

## 2. Complete Audit of All 11 Teaching Blocks (Live Code vs. UX Reality)

Grouped by **Cognitive Rung** — the exact order recommended for your review session with Myuran.

### Group A — Rung 1: Opening & Exposition (`Participation · Unassessed`)

#### 1. `curiosity` — Curiosity / Wonder Hook
- **Pedagogical Job:** Ignite genuine interest or *aporia* before formal instruction (Whitehead's *Romance* before *Precision*), letting the learner ask what they actually wonder about.
- **Stored Schema (`block_catalog.py:339-346`):** `phenomenon_hook`, `prediction_question`, `bridge_to_unit`, optional `wonder_branches` (up to 3).
- **Current Substeps (`kc_prompt.py:391-392`):** `hook_and_predict` $\to$ *(optional `summary_check` when `fast_open=False`)*.
- **Current UI Surface (`StageStimulusCard.tsx` & `kc_prompt.py:574-576`):**
  - `StageStimulusCard.tsx` returns **`null`** (no dedicated visual card yet).
  - Under `fast_open=True`, `stage_cards.py:201-205` speaks `prediction_question`, and if `wonder_branches` exist, `ChoiceWidget` mounts a **radio menu that locks out free-text typing** (`KcLesson.tsx:491`, `LearnMobileTutor.tsx:152`)!
- **Scoring & Graph 2 (`block_score.py:192`, `graph2/signals.py:41`):** Version 2 role = `participation` (`outcome: "unassessed"`). **Live bugs:** saying `"idk"` twice currently sets `row["revealed"] = True` (stripping Gold Crowns!), `learn.ts` pops up `"Hard Recovery! +10 Stars"`, and `signals.py:41` exposes it to Graph-2 `inquiry`/`causes` grading.
- **UX Design Decisions for Your Exercise:**
  1. Adopt Myuran's `# Curiosity follow-up plan` (open invite, any topic including off-syllabus, up to `max_wonder_turns`, graceful exit on two `"nothing"` turns, never scored) **plus** ensure `phenomenon_hook` paints a vivid 1–2 sentence discrepant anomaly so novices aren't hit with a cold blank ask.
  2. Decide what the pinned Rung-1 **Wonder Card** should show (just the vivid phenomenon artwork/quote + `"Ask anything you wonder about this"` — zero `ChoiceWidget`, composer always open!).

#### 2. `explanation` — Explanatory Walkthrough
- **Pedagogical Job:** Deliver clear, structured conceptual teaching across 1–8 short sub-topics with examples/analogies, letting the child ask clarifying questions at their own pace without quiz pressure.
- **Stored Schema (`block_catalog.py:379-398`):** optional `block_title`, `topics` (`1–8` items, each `{id, title, explanation, key_points?, examples_or_analogies?}`), optional `summary_takeaway`.
- **Current Substeps (`kc_prompt.py:403-404`):** `explain_topic` *(iterates `topic_index` `0..N-1`)* $\to$ `summary_check`.
- **Current UI Surface (`StageStimulusCard.tsx:47-85`):** Renders an **Interactive Concept Deck** (`Card 1 of N`, title, explanation, `✨ analogy`, `← Prev card / Next card →`), plus chat controls (`Tell me more`, `Got it - move on`).
- **Scoring & Graph 2 (`block_score.py:189`, `signals.py:42`):** Version 2 role = `participation` (`outcome: "unassessed"`). Graph 2 currently lists `causes` (`signals.py:42`), even though `explanation` is unassessed.
- **Current UX Gaps to Define:**
  1. **Deck/Chat Desync:** `StageStimulusCard.tsx:21` holds `deckIdx` in local React state (`useState(0)`) instead of syncing with the backend's `topic_index` — so flipping cards in the deck doesn't tell the tutor which topic the child is looking at, and the chat repeats text already shown on the card!
  2. **Duplication:** Today the exact same explanation text appears both inside the Concept Deck card *and* inside the tutor chat bubble (`stage_cards.py:206-214`).
  3. **Action Chips vs. Reading Rhythm:** Define whether the ideal UX is **swipeable/tappable visual cards with an optional "Ask a question / Give me an analogy" drawer**, where clicking `"Got it → Next"` advances `topic_index` cleanly without cluttering the chat log.

---

### Group B — Rung 2: Fast Checks & Memory Consolidation (`Assessed Recognition & Retrieval`)

#### 3. `mcq` — Multiple Choice Question (`static` & `dynamic`)
- **Pedagogical Job:** Rapid diagnostic check for conceptual misconceptions using crafted distractors (`misconception_code` + `distractor_rationale`), optionally asking `"why?"` after a guess or retry.
- **Stored Schema (`block_catalog.py:287-306`):**
  - `static`: `question_stem`, `2–5 choices` (`{id, text, is_correct, distractor_rationale?, misconception_code?}`), `correct_explanation?`.
  - `dynamic`: `target_skill`, `distractor_guidance`, `difficulty?`, `num_choices?`, `stem_constraints?`.
- **Current Substeps (`kc_prompt.py:375-379`):** `choice` $\to$ *(optional `awaiting_why` if `confirm_why_on_correct == "always"` or triggered after retry)* $\to$ `summary_check`.
- **Current UI Surface (`kc_prompt.py:592-615`, `LessonBlocks.tsx`):** `StageStimulusCard.tsx` returns `null`; uses `ChoiceWidget` (`type: "single"`, `explain: false`). PR `#267` recently kept the selected choice highlighted on its card instead of echoing a chat bubble.
- **Scoring & Graph 2 (`block_score.py:196`, `signals.py:46`):** Assessed requirements: `choice` (+ optional `why`). Graph 2: `evidence`.
- **Current UX Gaps to Define:**
  1. **Eliminated Choices Vanish Silently:** `kc_prompt.py:604-611` completely *removes* previously guessed wrong choices on retry instead of showing them **struck-through / muted with a 1-line "why not" explanation**, which is far better for learning and spatial memory.
  2. **Dynamic MCQ Cold-Open Latency:** `mcq:dynamic` returns `None` from `deterministic_block_opening_speech()` (`stage_cards.py:196`), forcing a multi-second LLM wait on Turn 0.
  3. **Tap vs. Type Transition:** When `awaiting_why` triggers after a wrong-then-right retry, make the transition from tapping options to typing a 1-sentence reason visually unmistakable (e.g., locked green choice pill pinned above an explicit `"Quickly tell me WHY you picked B"` prompt).

#### 4. `retrieval_check` — Retrieval & Elaborative Interrogation
- **Pedagogical Job:** Strengthen long-term memory through *active recall without cues* (`recall`), immediately followed by *elaborative interrogation* (`elaborate_why` — "Why is that true / why does it work that way?").
- **Stored Schema (`block_catalog.py:371-378`):** `recall_prompt`, `expected_fact`, `elaborative_why_prompt`, `expected_why_rationale`.
- **Current Substeps (`kc_prompt.py:399-402`):** `recall` $\to$ *(optional `elaborate_why`, default `True`)* $\to$ `summary_check`.
- **Current UI Surface (`StageStimulusCard.tsx`):** Returns **`null`** — pure chat bubbles today!
- **Scoring & Graph 2 (`block_score.py:179`, `signals.py:38`):** Assessed requirements: `recall` + `elaborate_why`. Graph 2: `evidence`, `calibration`.
- **Current UX Gaps to Define:**
  1. **No "Closed-Book" Memory Feel:** Because `retrieval_check` renders like ordinary chat, learners can scroll up to copy from the `explanation` block right above it! Ideal UX: a crisp **Memory Flash Card** visual ("From memory — no peeking!") with a clear 2-step progress indicator (`Step 1: Recall` $\to$ `Step 2: Why?`) and an optional **"I'm blank — give me a small clue"** button (which calibrates `calibration` cleanly!).

---

### Group C — Rung 3: Guided Practice, Diagnostics & Text Analysis (`Assessed Application`)

#### 5. `worked_example` — Worked Example + Faded Step + Solo Solve
- **Pedagogical Job:** Sweller's worked-example fading effect: show the expert's step-by-step solution with **one step faded out** (`faded_step`), then transition to an isomorphic independent problem (`solo_solve`).
- **Stored Schema (`block_catalog.py:347-355`):** `problem_statement`, `2–6 steps` (`{step_text, rationale?}`), `faded_step_index?`, `solo_problem`, `solo_expected_answer`.
- **Current Substeps (`kc_prompt.py:393-394`):** `faded_step` *(with reveal-and-stop on retry cap)* $\to$ `solo_solve` $\to$ `summary_check`.
- **Current UI Surface (`StageStimulusCard.tsx:115-140`):** Renders a **Worked Example Workbench** showing the numbered steps with `[Your turn — fill in Step K below!]` highlighted in the faded slot, switching to `Solo Challenge` on `solo_solve`.
- **Scoring & Graph 2 (`block_score.py:184`, `signals.py:44, 51-54`):** Assessed: `faded_step` (`errors`) + `solo_solve` (`transfer`).
- **Current UX Gaps to Define:**
  1. **Inline Fill-in-the-Blank vs. Bottom Chat:** Today the faded step says *"fill in Step 3 below!"*, forcing the child's eyes to jump down to a generic chat box instead of typing directly inside the missing step slot (or seeing their solved step snap cleanly into the numbered ladder once accepted!).
  2. **Unused `rationale` Field:** Authors generate step-by-step `rationale` strings (`block_catalog.py:283`), yet `stage_cards.py:118` never exposes them as optional `"Why this step?"` tooltips on the completed steps!
  3. **Faded-Step Reveal Handoff:** Myuran locked down a crucial rule: when `faded_step` hits its retry cap, the tutor reveals the step and **stops** (does not dump `solo_solve` in the same bubble). Define the crisp UI button (`"Got it — try the Solo Challenge →"`) so the child never has to guess what to type to move from reveal to `solo_solve`!

#### 6. `spot_the_flaw` — Spot the Flaw / Buggy Rule
- **Pedagogical Job:** Error-diagnostic reasoning: examine a "rookie's" flawed attempt, pinpoint the exact faulty step/assumption (`identify`), explain the misconception, and repair it (`repair`).
- **Stored Schema (`block_catalog.py:356-363`):** `rookie_work`, `flaw_description`, `underlying_misconception`, `corrected_version`.
- **Current Substeps (`kc_prompt.py:395-396`):** Single loop substep `critique` (even though `block_score.py:206-208` grades **two** requirements: `identify` + `repair` when `critique_depth == "identify_and_correct"`!) $\to$ `summary_check`.
- **Current UI Surface (`StageStimulusCard.tsx` & `kc_prompt.py:633-640`):** `StageStimulusCard.tsx` returns `null`. When `rookie_work` has $\ge 2$ newlines, `ChoiceWidget` renders `type: "flaw"` (`explain: true` — tap a line + type explanation). If `rookie_work` is a single paragraph (no newlines), it silently collapses to plain chat!
- **Scoring & Graph 2 (`block_score.py:205`, `signals.py:43`):** Assessed: `identify` + `repair`. Graph 2: `errors` *(and recommended `C6b`: claim-gated `inquiry`)*.
- **Current UX Gaps to Define:**
  1. **Single Substep vs. Two Requirements Mismatch:** `kc_loop.py` lumps `identify` + `repair` into one `critique` substep, so if a child spots the flaw correctly but forgets to write the corrected version, the loop has to bounce them back as a generic retry instead of celebrating `"✓ Flaw spotted!"` and stepping smoothly to `"Now show how to fix it"`.
  2. **Visual "Red Pen / Inspector" Card:** Split `rookie_work` by sentences *or* lines (just like `SplitPassageReader`!), present it visually as a peer's notebook snippet so the child can **tap the buggy line/sentence**, see it highlighted in coral, and write the fix!

#### 7. `case_study` — Case Study / Contrasting Cases
- **Pedagogical Job:** Bransford & Schwartz's *Contrasting Cases*: compare two structurally parallel cases (`case_a` vs. `case_b`) that differ on one decisive causal variable, predict the outcome (`predict`), extract the invariant principle (`contrast_and_rule`), and apply it to a novel third scenario (`transfer`).
- **Stored Schema (`block_catalog.py:321-330`):** `case_a`, `case_b`, `prediction_prompt`, `invariant_principle`, optional `transfer_prompt` + `transfer_expected`.
- **Current Substeps (`kc_prompt.py:380-388`):** `predict` *(or skipped if `side_by_side_single_turn`)* $\to$ `contrast_and_rule` $\to$ *(optional `transfer`)* $\to$ `summary_check`.
- **Current UI Surface (`StageStimulusCard.tsx:87-113` & `kc_prompt.py:572`):** Renders a **2-column Case A / Case B split card** (`dfa-case-split-grid`), PLUS on `predict` mounts `ChoiceWidget` (`Case A` / `Case B`).
- **Scoring & Graph 2 (`block_score.py:201`, `signals.py:39`):** Assessed: `predict`, `rule`, `transfer`. Graph 2: `evidence`, `perspectives`, `causes`, `transfer`.
- **Current UX Gaps to Define:**
  1. **Awkward `ChoiceWidget` on `predict`:** `kc_prompt.py:642` hardcodes generic buttons (`Case A` / `Case B`) even when `prediction_prompt` asks an open question (*"What will happen to inflation in each country?"*) where "Case A" isn't even a sensible answer!
  2. **Visual Phase Progression:** Keep Case A & Case B pinned side-by-side during `predict` and `contrast_and_rule`, then visually collapse them into a **"Principle Discovered" banner** when the new `Case C (Transfer)` card slides in!

#### 8. `passage_ela` — ELA Reading Passage
- **Pedagogical Job:** Deep close reading across 3 authentic literacy moves: synthesize the whole text (`central_idea`), cite verbatim textual evidence (`cite_evidence`), and interpret craft/inference/argument (`craft_or_inference`).
- **Stored Schema (`block_catalog.py:399-430`):** `passage_title`, `passage_genre`, `passage_text` (scaled by grade band), `central_idea_question`, `expected_central_idea`, `distractor_detail`, `evidence_prompt`, `evidence_context?`, `verbatim_evidence_quotes` (2–3), `analysis_focus`, `analysis_question`, `expected_analysis`.
- **Current Substeps (`kc_prompt.py:405-406`):** `central_idea` $\to$ `cite_evidence` $\to$ `craft_or_inference` *(note: NO `summary_check`!)*.
- **Current UI Surface (`StageStimulusCard.tsx:28-45`, `SplitPassageReader.tsx`):** Our strongest bespoke UX today! Pinned scrollable passage with numbered sentences `[S1]`, `[S2]`, ..., and **Tap-to-Cite** during `cite_evidence` (tapping a sentence highlights it in warm gold and submits/inserts `[S2]`).
- **Scoring & Graph 2 (`block_score.py:221`, `signals.py:37`):** Assessed: `central_idea`, `cite_evidence`, `craft_or_inference`. Graph 2: `evidence`.
- **Current UX Gaps to Define:**
  1. **Tap-to-Cite Auto-Submit vs. Compose:** Check `StageStimulusCard.tsx:41` (`onCiteSentence={onQuickSubmit}`) — verify whether tapping a sentence should **insert the quote into the composer** (so the child can explain *why* that quote proves their claim, especially when `evidence_context` checks attribution!) vs. immediately firing a turn on tap!
  2. **Mobile Split-Screen Height:** On `375px` screens, define an explicit collapsible `"📖 Show/Hide Passage"` toggle so the child doesn't have to scroll past 400 words between every turn.

---

### Group D — Rung 4: Deep Thinking & Own-Words Synthesis (`Assessed Mastery Ceiling`)

#### 9. `socratic` — Socratic Discussion
- **Pedagogical Job:** Dialectical reasoning under pressure: stake an initial thesis on a genuine dilemma (`initial_thesis`), then defend, refine, or qualify that thesis against 1–3 concrete `counterexamples` (`counterexample_probe`) toward a nuanced `target_synthesis`.
- **Stored Schema (`block_catalog.py:331-338`):** `central_dilemma`, `initial_probe`, `counterexamples` (`1–3`), `target_synthesis`.
- **Current Substeps (`kc_prompt.py:389-390`):** `initial_thesis` $\to$ `counterexample_probe` *(loops for `dialogue_depth_turns`, default 2)* $\to$ `summary_check`.
- **Current UI Surface (`StageStimulusCard.tsx:142-195`):** Renders the Rung-4 Deep Thinking card with `central_dilemma` and non-spoiler optional sentence starters (`"I would argue that..."`, `"It depends on..."`).
- **Scoring & Graph 2 (`block_score.py:203, 243`, `signals.py:40`):** Assessed: `initial_thesis` + `counterexample_1..N`. Graph 2: `perspectives`, `inquiry`.
- **Current UX Gaps to Define:**
  1. **Visible "Your Position" Anchor:** During `counterexample_1` and `counterexample_2`, learners often forget what thesis they originally staked! Pinning a tiny `"Your Stance"` quote chip on the card (showing how their thesis evolved from Turn 1 $\to$ Turn 3) makes dialectical refinement visible and deeply rewarding.
  2. **Distinguishing Genuine Nuance from Capitulation:** Define a Pass/Fail rule so the tutor doesn't reward blind agreement (*"oh yeah you're right"*) as synthesis, and never bullies a child off a well-reasoned position.

#### 10. `teach_back` — Teach-Back / Feynman Explanation
- **Pedagogical Job:** The gold-standard mastery test (protégé effect / Feynman technique): explain the core mechanism from scratch in plain words to a curious peer persona (`initial_explanation`), then answer `1–2` targeted peer follow-up questions (`peer_follow_up`).
- **Stored Schema (`block_catalog.py:364-370`):** `peer_persona_prompt`, `required_concepts` (`1–4`), `peer_follow_up_question`.
- **Current Substeps (`kc_prompt.py:397-398`):** `initial_explanation` $\to$ `peer_follow_up` *(or `_1`, `_2`)* $\to$ `summary_check`.
- **Current UI Surface (`StageStimulusCard.tsx:142-195`):** Renders the Rung-4 card with `peer_persona_prompt`, **live green concept-coverage pills** (`0/3 key ideas woven in` flipping green as the child types!), and non-spoiler sentence starters.
- **Scoring & Graph 2 (`block_score.py:210`, `signals.py:45`):** Assessed: `initial_explanation` + `peer_follow_up*`. Graph 2: `explaining`, `transfer` (plus `own_words_pass` biomarker!).
- **Current UX Gaps to Define:**
  1. **Concept-Pill Keyword Gaming vs. Genuine Understanding:** Today `evaluateDraftConceptCoverage()` turns a pill green on substring match — make sure the UX frames pills as *"helpful checklist hints"*, NOT a guarantee of passing (the tutor still checks causal accuracy and own-words synthesis, never parroting!).
  2. **Peer Persona Framing:** Visually distinguish the "curious peer" voice (e.g., a friendly peer speech card with peer badge) from the normal tutor voice so the child *feels* like the teacher!

---

### Group E — Legacy / Transitional Block

#### 11. `topic_goal` — Topic / Goal *(Legacy)*
- **Pedagogical Job:** Original MVP general-purpose block: explain one `topic` (`explain`), then check whether the learner meets `goal` (`main`).
- **Stored Schema (`block_catalog.py:312-319`):** `topic`, `goal`, `acceptance_criteria?`, `teaching_notes?`.
- **Current Substeps (`kc_prompt.py:373-374`):** `explain` $\to$ `main` $\to$ `summary_check`.
- **Current UI Surface (`StageStimulusCard.tsx`):** Returns `null` (pure chat). Excluded from Graph 2 (`frozenset()`) and omitted from all 5 `ARCHETYPE_RECIPES`.
- **Decision for Your Exercise:** Explicitly decide with Myuran whether `topic_goal` is now **officially frozen/legacy** (maintained only so older 2-block courses keep playing) so you don't waste UX investment polishing a retired block!

---

## 3. How to Define Each Block's UX Clearly (The 8-Part Block Design Canvas)

To make your session with Myuran fast, concrete, and unambiguous, run **every block** through the same 8-question worksheet (about 8–10 minutes per block):

```markdown
## Block UX Spec: `<block_type>`

1. **Learner Feeling & Cognitive Job (1 sentence):**
   What should the child *feel* and *do mentally* during this block?
   (e.g., "Feel like a detective spotting a classmate's mistake, not a test-taker.")

2. **Turn 0 Entry State (What appears on screen in <100ms):**
   - Pinned visual card above chat: [Exact fields shown / explicitly hidden]
   - First tutor line: [Deterministic fast_open OR LLM-generated? Exact opening shape?]
   - Input mode: [Free text / Tap-to-Select / Tap-to-Cite + Type / Hybrid?]

3. **Happy-Path Turn Cadence (Substep by Substep):**
   - Substep 1 (`<name>`): Learner does X -> UI updates Y -> Tutor replies Z.
   - Substep 2 (`<name>`): ...
   - Target turns on happy path: [e.g., 2–3 turns]

4. **Struggle, Hint, Off-Course & Reveal Policy:**
   - Wrong answer 1: [Hint style? Eliminate choice visually? Keep card pinned?]
   - "I don't know" / Give-up: [Re-ask once or hint? Max retries before reveal?]
   - On Reveal: [State answer + STOP cleanly? Show explicit Next button? Never dump next substep in same reply?]
   - Side-questions / tangents: [Answer in 1–2 lines & hold substep, or open sanctuary like `curiosity`?]

5. **Close & Handoff Rule:**
   - Does this block use `summary_check` ("Do you have a question before we finish?") or close directly?
   - Exact close line shape (1 sentence, no question, never opens next block in same bubble).
   - What UI transition / feedback fires (Toast? Card checkmark? Silent move-on for participation blocks?).

6. **Scoring, Crowns, Rewards & Graph-2 Contract:**
   - Role: `participation` (`unassessed`, 0 Stars/Sparks, never sets `revealed=True`) OR `assessed` (exact requirements).
   - Eligible Graph-2 skills (or `frozenset()` if unassessed).

7. **Explicit Anti-Patterns (FAIL Conditions):**
   - List 4–6 concrete things that MUST NEVER happen (e.g., "Never lock out the text box on `curiosity`", "Never reveal `invariant_principle` on Turn 0", "Never praise `'idk'` as `'Hard Recovery!'`").

8. **5 Concrete Behavioral Walks (Executable Acceptance Tests):**
   - Walk 1: Happy path (independent Try-1 pass).
   - Walk 2: Guided recovery (wrong -> hint -> correct).
   - Walk 3: Cap / Reveal path (max retries or 2x give-up).
   - Walk 4: Blank reply + off-topic / side-question interruption.
   - Walk 5: Mobile `375px` & untouched-machinery regression check.
```

---

## 4. How to Mechanically Enforce UX Criteria (The 5-Layer Enforcement Architecture)

The #1 mistake in AI tutoring products is trying to enforce UX inside a giant system prompt. Prompts are **probabilistic suggestions**; great UX requires **deterministic guardrails** wherever possible, reserving the LLM strictly for phrasing, pedagogy, and open-ended judgment.

```mermaid
flowchart TB
  L1["Layer 1: Stored Schema Contract (block_catalog.py) — Guarantees required stimuli exist before a block can ever play"]
  L2["Layer 2: Deterministic State Machine (kc_loop.py + forecast == resolve) — Owns substep transitions, retry caps, reveal-and-stop, blank holds, close flags"]
  L3["Layer 3: Visual & Input Surface Contract (stage_cards.py + StageStimulusCard + ChoiceWidget) — Enforces pinned cards, zero spoilers, composer lock/unlock"]
  L4["Layer 4: Scoring & Telemetry Contract (block_score.py + graph2/signals.py + learn.ts) — Enforces participation vs assessed, Crowns, Stars, Graph-2 matrix"]
  L5["Layer 5: Automated Executable Spec (pytest Walks + Playwright E2E + Eval Harness Rubrics) — Blocks any PR that breaks a Pass/Fail rule"]
  L1 --> L2 --> L3 --> L4 --> L5
```

### Which UX Criteria Belong in Which Enforcement Layer?

| UX Criterion You Want to Enforce | **DO NOT rely only on...** | **Enforce Mechanically In...** | Concrete Example from Your Codebase |
| :--- | :--- | :--- | :--- |
| **"Every reading passage has verbatim citable evidence & genre"** | Hoping the course creator writes good text | **Layer 1 (`block_catalog.py` JSON schema + validator)** | `passage_ela` requires `2–3` `verbatim_evidence_quotes` copied verbatim from `passage_text`. |
| **"Never dump the next problem in the same message as a reveal"** | Asking the LLM nicely to pause | **Layer 2 (`kc_loop.py` + `forecast == resolve` test)** | `worked_example` sets `revealed_substep` and keeps `advance_block=False` + `substep="faded_step"` until the next turn. |
| **"Never show answer spoilers or hidden prompts on screen"** | Remembering not to render them in React | **Layer 3 (`stage_cards.py` whitelist + `DFA-GATE-SPOILER` canary test)** | A single automated canary test puts `"CANARY_SECRET_XYZ"` in every answer/rationale/bridge field across all 11 blocks and asserts it **never** appears in `build_active_block_card()` or `deterministic_block_opening_speech()`! |
| **"Never lock the child out of free-typing on `curiosity`"** | Manual QA clicking around | **Layer 3 + Layer 5 (Playwright E2E + `kc_prompt` unit test)** | Assert `block_uses_choice_widget("curiosity") == False` AND Playwright asserts `textarea` is visible and submittable on `375px` mobile + desktop. |
| **"Unassessed blocks must never strip Gold Crowns or award fake recovery Stars"** | Assuming `outcome="unassessed"` handles it | **Layer 4 (`block_score.py` + `learn.ts` + `graph2/signals.py` unit tests)** | Assert two `"idk"` replies on `curiosity` produce `revealed=False`, `revealed_blocks_count=0`, `starBurst=null`, and `Graph 2 observations=[]`. |
| **"Tutor reply has no question mark on close, <= 4 sentences, warm non-patronizing tone"** | Human spot-checks once a month | **Layer 5a (Regex/Structural checks on `Close`) + Layer 5b (Eval Harness LLM-judge rubric)** | Structural check: `assert "?" not in close_reply` and `sentence_count == 1`. Stochastic quality (warmth, clarity, no jargon): scored in `apps/api/app/harness.py` against the 14 synthetic learner personas! |

---

## 5. Recommended 90-Minute Workshop Agenda with Myuran

1. **Minutes 0–10 — Align on the 5-Layer Contract & Retire `topic_goal`:** Agree on using the 8-part Block UX Canvas (extending Myuran's `Rule / Pass / Fail / Walks` format with **Visual Surface + Scoring/Graph-2** columns) and confirm `topic_goal` stays frozen as legacy.
2. **Minutes 10–30 — Lock the Two Unassessed Blocks (`curiosity` + `explanation`):**
   - Finalize Myuran's `# Curiosity follow-up plan` (reconciling `C1`–`C8`, removing `ChoiceWidget`, adding discrepant-anomaly hook wording).
   - Fix `explanation`'s Concept Deck ↔ backend `topic_index` sync and eliminate text duplication between the card and chat bubble.
3. **Minutes 30–55 — Upgrade the Four High-Impact Interactive Blocks (`spot_the_flaw`, `worked_example`, `mcq`, `retrieval_check`):**
   - Give `spot_the_flaw` a real tap-the-buggy-sentence card and split `identify` $\to$ `repair` feedback cleanly.
   - Give `retrieval_check` a closed-book Memory Flash Card surface.
   - Make `mcq` strike through eliminated options instead of vanishing them; make `worked_example` surface optional `rationale` tooltips + clean reveal-to-solo handoff.
4. **Minutes 55–75 — Polish the Deep Blocks (`case_study`, `passage_ela`, `socratic`, `teach_back`):**
   - Fix `case_study` generic `Case A / Case B` `ChoiceWidget` mismatch; confirm `passage_ela` tap-to-cite inserts vs. auto-submits; add a pinned `"Your Stance"` anchor to `socratic` and distinct peer framing to `teach_back`.
5. **Minutes 75–90 — Convert Every Block Spec into a Versioned `docs/blocks/<type>.md` + Automated Walk Suite:**
   - Mirror Myuran's `docs/curiosity-block.md` pattern into 10 short per-block contracts under `docs/blocks/`, backed by one parametrized `pytest` **Block Contract Walk Suite** (`tests/test_block_contracts.py`) and one Playwright **Block Surface Suite** so every future PR is mechanically verified against your shared UX bar!
