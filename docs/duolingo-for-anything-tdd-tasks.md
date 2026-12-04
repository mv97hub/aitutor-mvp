# Duolingo for Anything — Development Tasks, Dependency Graph & End-to-End TDD Specifications (`DFA-01`–`DFA-12`)

- **Repository:** `mv97hub/aitutor-mvp`
- **Synced Baseline:** `origin/main` @ `adee1fb` (PR `#258`, Alembic head `051_kc_sessions_affect_enum`, `724+` backend tests, `248+` frontend tests)
- **Companion Architecture & Research Doc:** [`docs/duolingo-for-anything-blueprint.md`](./duolingo-for-anything-blueprint.md)
- **Automated GitHub Issue Bootstrapper:** [`scripts/create_duolingo_for_anything_issues.sh`](../scripts/create_duolingo_for_anything_issues.sh)

---

## 1. Mandatory End-to-End Test-Driven Development (E2E TDD) Protocol

Every development task below (`DFA-01` through `DFA-12`) is an **executable engineering slice**, not a loose design exploration. Whoever implements a task (in Cursor, Codex, or Antigravity) **must** follow this strict three-step **Red → Green → Verify** workflow on a dedicated branch (`feat/dfa-XX-<slug>`):

1. **Step 1 — Write Failing Connected Tests First (`RED`):**
   - Before writing implementation code, author **both**:
     - **Backend / Store Contract Tests (`pytest` in `apps/api/tests/`):** Exercise real FastAPI routes + SQLAlchemy models + deterministic state machines (`kc_loop.py`, `block_score.py`, `kc_placement.py`, `graph2/*`) against a real test database. Never mock out state-machine transitions, DB constraints, or spoiler sanitizers.
     - **Frontend / E2E Journey Tests (`Vitest` + React Testing Library in `apps/web/` and/or `Playwright`):** Exercise the observable user journey across real component boundaries and route transitions, asserting exact DOM states, disabled locks, progress ticks, and URL fences.
   - Run the new tests, confirm they **fail for the expected missing-feature reason** (not a syntax or import typo), and record the exact `RED` command and failure output in the PR body.
2. **Step 2 — Implement Minimal Vertical Slice (`GREEN`):**
   - Implement the backend DTO/service/migration slice and frontend UI components together until all new tests and the existing affected suites turn `GREEN`.
3. **Step 3 — Enforce Standing Cross-Cutting Invariant Gates (`REFACTOR & VERIFY`):**
   - Every PR must preserve all six standing system invariants (`DFA-GATE-*`) defined below before requesting review or merging.

### Standing Cross-Cutting Verification Gates (`DFA-GATE-*`)

| Gate ID | Invariant Name | Exact Automated Enforcement Rule |
| :--- | :--- | :--- |
| **`DFA-GATE-FENCE`** | **Kinder 1.6.3 `<webview>` URL Fence** | 100% of learner page navigations, `<Link>` / `<a>` hrefs, and `router.push` calls inside learner flows must remain strictly within `/learn/<studentId>/*` (and API calls under `/kc/tutor/*` or `/api/kc/tutor/*`). Zero learner links may navigate to `/kc-progress`, `/learn` (root chooser), `/parent`, or `/admin`. |
| **`DFA-GATE-SPOILER`** | **Zero Answer-Key / Rubric Leakage** | Unit tests must scan serialized `guidebook` (`GET /kc/tutor/courses/{id}`) and `active_block_card` (`GET /kc/tutor/sessions/{id}`) payloads across all 11 block types and assert **zero substring match** against hidden answer keys (`is_correct` flags before submission, `correct_explanation`, `verbatim_evidence_quotes`, `solo_expected_answer`, `flaw_description`, `corrected_version`, `expected_fact`, `expected_why_rationale`, `target_synthesis`). |
| **`DFA-GATE-PARITY`** | **Forecast / Resolve & Monotonic Verdict Parity** | `forecast_this_turn()` and `resolve_block_turn()` must remain 100% transition-identical across all 11 block types; `block_score.py`'s monotonic latch (`assisted` can never be overwritten back to `independent`) must pass unchanged. |
| **`DFA-GATE-QUARANTINE`** | **AST Quarantine & Synthetic Harness Isolation** | `test_blind_evaluator_quarantine.py` and `test_graph2_f3.py` AST import guards must pass; `is_harness_student_or_session(...)` must write **zero** rows to `learner_habit_state`, `learner_daily_quests`, `sleep_consolidation_chests`, Graph-2 tables, or `parent_session_digests`. |
| **`DFA-GATE-RIGOR`** | **Protected Rung-4 Mastery Gate** | Rungs 1–3 interactive scaffolds warm up working memory and **never** substitute for Rung-4 synthesis. Any component whose `mastery_spec.claims` exercise causal, interpretive, or explanatory skills cannot reach `mastery == "known"` (Gold Crown) via Rung 1–2 recognition taps alone or responses hitting the `>= 0.65` 3-gram overlap cap (`OVERLAP_CAP = 0.40`). |
| **`DFA-GATE-ETHICS`** | **Anti-XP-Farming & Zero Mistake Punishment** | Replaying an already-`known` Gold-Crown component while live Bjork retrieval strength `RS_k(t) >= 0.65` must award `0` Stars, `0` Sparks, and `0` Daily Quest progress. Wrong answers must **never** deduct currency/lives or cap daily session volume (no punitive Hearts or draining Energy walls). |

> **PostgreSQL Constraint Reminder:** `alembic_version.version_num` in production PostgreSQL is `VARCHAR(32)`. Every new Alembic `revision` string **must be `<= 32` characters**.

---

## 2. Master Dependency Graph & Sequencing Matrix

```mermaid
flowchart TD
    subgraph P0["Phase P0: Zero-Migration Surgical UX & Fence Fixes"]
        DFA01["DFA-01: Fix Locked Overwrite,\nPatch Cards & Webview Fence"]
        DFA02["DFA-02: Substep Progress Ticks,\nFast-Track Stars & Toast"]
        DFA03["DFA-03: Multi-Item Inline Warmups &\nIn-Fence Trophy/Exam Drawer"]
    end

    subgraph P1["Phase P1: Winding Course Path & Sticky Unit Guidebooks"]
        DFA04["DFA-04: Backend Course Path Compiler,\nSanitized Guidebook & Crowns"]
        DFA05["DFA-05: Unit-Scoped 'JUMP HERE?'\nPlacement API & Surmise"]
        DFA06["DFA-06: Frontend Winding Path Hub,\nSticky Header & Stage Route Split"]
    end

    subgraph P2["Phase P2: <100ms Stage Studio & 4-Rung Interactive Cards"]
        DFA07["DFA-07: <100ms Deterministic Block Open\n& Opt-In summary_check"]
        DFA08["DFA-08: Multi-Mode ChoiceWidget &\nRung 1-3 Structured Block Cards"]
        DFA09["DFA-09: SplitPassageReader (Tap-to-Cite),\nRung-4 Cards & 3-Beat Cascade"]
    end

    subgraph P3["Phase P3: Mastery-Aligned CURR Habit Engine (Migrations 052-053)"]
        DFA10["DFA-10: Migration 052 & Anti-Farming\nHabit Service + API"]
        DFA11["DFA-11: Learner Habit UI (Rhythm Pill,\n3 Quests, Sleep Chests, Workshop)"]
        DFA12["DFA-12: Migration 053, Parent Milestone\nCelebrations & Sibling Co-Op"]
    end

    DFA01 --> DFA03
    DFA01 --> DFA04
    DFA02 --> DFA04
    DFA04 --> DFA05
    DFA03 --> DFA06
    DFA04 --> DFA06
    DFA05 --> DFA06

    DFA02 --> DFA07
    DFA07 --> DFA08
    DFA06 --> DFA09
    DFA08 --> DFA09

    DFA02 --> DFA10
    DFA04 --> DFA10
    DFA06 --> DFA11
    DFA09 --> DFA11
    DFA10 --> DFA11
    DFA10 --> DFA12
    DFA11 --> DFA12
```

| Task ID | Phase | Title | Hard Dependencies | Layers | Alembic Migration | Mandatory Gates |
| :--- | :---: | :--- | :--- | :---: | :---: | :--- |
| **`DFA-01`** | `P0` | Fix `"Locked" -> "Up Next"` Bug, Surface Patch Cards & Enforce `<webview>` Fence | *None (start immediately)* | Web | None | `FENCE` |
| **`DFA-02`** | `P0` | Substep-Granular Stage Progress Bar, Fast-Track Star Parity & Toast | *None (parallel with `DFA-01`)* | API + Web | None | `PARITY` |
| **`DFA-03`** | `P0` | Multi-Item Inline Bjork Warmups & In-Fence Skills / Trophy / Exam Drawer | `DFA-01` | Web | None | `FENCE`, `QUARANTINE` |
| **`DFA-04`** | `P1` | Backend Course Path Compiler, Sanitized Unit Guidebook DTO & Crown Tiers | `DFA-01`, `DFA-02` | API | None | `SPOILER` |
| **`DFA-05`** | `P1` | Unit-Scoped `"JUMP HERE?"` Topological Placement API & Surmise Credit | `DFA-04` | API | None | `PARITY`, `QUARANTINE` |
| **`DFA-06`** | `P1` | Winding Course Path Hub, Sticky Unit Header, Guidebook Drawer & Stage Route Split | `DFA-03`, `DFA-04`, `DFA-05` | Web | None | `FENCE`, `SPOILER` |
| **`DFA-07`** | `P2` | `<100ms` Deterministic Static Block Openings & Opt-In `summary_check` | `DFA-02` *(parallel with `P1`)* | API + Web | None | `PARITY`, `SPOILER` |
| **`DFA-08`** | `P2` | Unlock Multi-Mode `ChoiceWidget` (`multi`/`order`/`flaw`) & Rung 1–3 Stage Cards | `DFA-07` | API + Web | None | `SPOILER`, `PARITY` |
| **`DFA-09`** | `P2` | `SplitPassageReader` (Tap-to-Cite), Rung-4 Own-Words Cards & 3-Beat Celebration Cascade | `DFA-06`, `DFA-08` | API + Web | None | `RIGOR`, `FENCE`, `SPOILER` |
| **`DFA-10`** | `P3` | Habit Engine Schema (`052`) & Anti-Farming `CURR` Service (Streaks, 3 Quests, Sleep Chests) | `DFA-02`, `DFA-04` | DB + API | `052_learner_habit_engine` (`24` chars) | `ETHICS`, `QUARANTINE` |
| **`DFA-11`** | `P3` | Learner Habit UI (`MasteryRhythmPill`, `DailyQuestsStrip`, `OvernightChestBanner`, Workshop) | `DFA-06`, `DFA-09`, `DFA-10` | Web | None | `FENCE`, `ETHICS` |
| **`DFA-12`** | `P3` | Parent Co-Pilot Milestone Celebrations & Optional Household Sibling Co-Op Quests (`053`) | `DFA-10`, `DFA-11` | DB + API + Web | `053_parent_habit_milestones` (`27` chars) | `QUARANTINE`, `ETHICS` |

---

## 3. Detailed Development Task Specifications (`DFA-01`–`DFA-12`)

---

### `DFA-01` (`P0`): Fix `"Locked" -> "Up Next"` Bug, Surface Patch Cards & Enforce `<webview>` URL Fence

- **Phase / Effort:** `P0` · ~0.5–1 day · **Zero DB Migrations**
- **Dependencies:** None (can start immediately on `origin/main`)
- **Unblocks:** `DFA-03`, `DFA-04`
- **Problem Statement:**
  1. `apps/web/components/learn/LearnQuestPanel.tsx:116-124` executes `const selectable = label === "Locked" ? "Up Next" : label;`, overwriting backend prerequisite locks so every locked future node renders as an enabled `"Up Next"` button.
  2. `LearnQuestPanel.tsx:98` filters out remedial `patch` nodes while `KcTutor.tsx:609-619` hides `progress.cards` in `learnMode`, leaving learners invisible to foundational prerequisite patches.
  3. `LearnQuestPanel.tsx:65-73` exposes a raw developer `Debug` toggle to learners, and `apps/web/app/learn/[studentId]/course/[courseId]/page.tsx:74-81` makes two wasted SSR calls (`/kc/tutor/variables` and `/kc/sessions/{id}`).
  4. `ChildHome.tsx:132-146` renders `"Switch learner"` (`/learn`) and `"Detailed progress"` (`/kc-progress`) links that violate Kinder Desktop 1.6.3's `/learn/<studentId>/*` `<webview>` fence.
- **Scope & Files to Touch:**
  - `apps/web/components/learn/LearnQuestPanel.tsx`
  - `apps/web/components/learn/ChildHome.tsx`
  - `apps/web/lib/learn.ts`
  - `apps/web/app/learn/[studentId]/course/[courseId]/page.tsx`
- **Technical Contract:**
  - Preserve `Locked` state in `LearnQuestPanel`: render a `disabled` button (`aria-disabled="true"`) with lock icon and prerequisite title tooltip (`Requires: {prereqTitles}`).
  - Distinguish **Silver Crown** (`status === "known"` with `revealed_blocks_count > 0` or `status === "fragile"`, labeled `"Completed · Guided"`) vs. **Gold Crown** (`status === "known"` and `revealed_blocks_count === 0`, labeled `"Mastered"`).
  - Render any `progress.cards` entry with `role === "patch"` at the top of `LearnQuestPanel` as a highlighted `"2-Min Foundation Boost"` card.
  - Remove child-facing `Debug` button when `learnMode` is active; remove unused learner SSR fetches in `course/[courseId]/page.tsx`.
  - Gate `"Switch learner"` behind a standalone-browser check or parent exit affordance; replace `/kc-progress` navigation hook with an in-route drawer trigger (`onOpenProgressDrawer`, wired fully in `DFA-03`) so zero learner links escape `/learn/[studentId]/*`.
- **Mandatory `RED` Tests to Write First:**
  1. `apps/web/components/learn/LearnQuestPanel.test.tsx` *(Vitest + RTL)*: Given a 3-node course where Node 1 is `In Progress`, Node 2 is `Up Next`, and Node 3 is `Locked` (`prerequisite_codes: ["n2"]`), assert Node 3 renders `disabled` with `"Locked"` badge (fails on `main` where it renders enabled `"Up Next"`), `Debug` button is not in the document, `role === "patch"` card appears at top, and `Gold` vs `Silver` crown badges differentiate `revealed_blocks_count === 0` vs `> 0`.
  2. `apps/web/components/learn/ChildHome.fence.test.tsx` *(Vitest)*: Render `ChildHome` and `LearnCourseBar`; scan every rendered `<a>` tag `href` and assert every internal path matches `^/learn/[^/]+(/.*)?$` (`DFA-GATE-FENCE`).
- **Success Criteria (Definition of Done):**
  - Both new test files fail on `origin/main` (`RED`) and pass after implementation (`GREEN`).
  - Zero learner-visible `Debug` toggles, zero clickable `Locked` nodes, and `0` out-of-fence hrefs under `/learn/[studentId]`.

---

### `DFA-02` (`P0`): Substep-Granular Stage Progress Bar, Fast-Track Star Parity & Celebration Toast

- **Phase / Effort:** `P0` · ~1 day · **Zero DB Migrations**
- **Dependencies:** None (parallel with `DFA-01`)
- **Unblocks:** `DFA-04`, `DFA-07`, `DFA-10`
- **Problem Statement:**
  1. `_session_block_progress()` (`apps/api/app/kc.py:3320-3355`) calculates `completion_pct = round(100 * completed / total)` strictly at the whole-block level, and `KcTutor.tsx:701-720` omits `<BlockProgressBanner />` in `learnMode` (`LearnMobileTutor.tsx:79-96` shows no bar at all). On multi-substep blocks (`worked_example`, `case_study`, `passage_ela`, `socratic`, `teach_back`), the learner's bar stays frozen at **`0%`** across 3–8 turns.
  2. `stars_from_units()` (`apps/api/app/learn_stars.py:44`) counts only `outcome in ("passed", "engaged")`, awarding **`0` block stars** when `dylan_fast_track` marks skipped lower-demand blocks `outcome == "fast_tracked"`, silently penalizing strong learners.
- **Scope & Files to Touch:**
  - `apps/api/app/kc.py` (`_session_block_progress`, `session_out`)
  - `apps/api/app/learn_stars.py`
  - `apps/web/components/KcTutor.tsx`
  - `apps/web/components/learn/LearnMobileTutor.tsx`
  - `apps/web/components/learn/KcLesson.tsx`
- **Technical Contract:**
  - Extend `_session_block_progress` to emit:
    - `requirements_done: int` (count of `KcRequirement` rows across blocks in `{independent, assisted, participated}` plus requirements belonging to `fast_tracked` blocks),
    - `requirements_total: int` (total frozen requirements across component blocks),
    - `stage_completion_pct: int` (endowed `8%` on stage open once Block 0 renders, scaling monotonically across `requirements_done / max(requirements_total, 1)` to `100%` on component close — never moving backward on retry),
    - `fast_tracked_count: int` and `fast_tracked_block_titles: list[str]`.
  - Update `learn_stars.py:44` so `outcome == "fast_tracked"` earns the same `STAR_BLOCK` (`10` ★) credit as `"passed"` (since it was earned by sweeping a higher-demand block independently on Try 1).
  - Render a segmented substep progress bar + crisp `active_substep_label` pill in both desktop `KcTutor` (`learnMode`) and `LearnMobileTutor`, and trigger a non-blocking **`⚡ Fast-Tracked! Skipped {n} redundant check(s) · +{10*n} ★`** celebration toast in `KcLesson.tsx` whenever `fast_tracked_count` increases.
- **Mandatory `RED` Tests to Write First:**
  1. `apps/api/tests/test_stage_substep_progress.py` (`pytest`): Open a component containing `worked_example` (`faded_step` + `solo_solve`) + `mcq`. Complete `faded_step` on Turn 1; assert `stage_completion_pct > 8` and `requirements_done == 1` while `block_index == 0` (fails on `main` where `completion_pct == 0`). Trigger `dylan_fast_track` skipping trailing `mcq`; assert `stars_from_units` awards full block stars equal to completing `mcq` directly.
  2. `apps/web/components/learn/StageProgressHeader.test.tsx` *(Vitest)*: Verify segmented bar width updates on `requirements_done` changes in both desktop and mobile headers and renders the `⚡ Fast-Tracked!` toast when `fast_tracked_count` increments.
- **Success Criteria (Definition of Done):**
  - Progress bar advances visibly on every completed substep in desktop and mobile `/learn`; `fast_tracked` blocks award full block stars and show an explicit skip celebration; `DFA-GATE-PARITY` green.

---

### `DFA-03` (`P0`): Multi-Item Inline Bjork Memory Warmups & In-Fence Skills / Trophy / Blind-Exam Drawer

- **Phase / Effort:** `P0` · ~1 day · **Zero DB Migrations**
- **Dependencies:** `DFA-01`
- **Unblocks:** `DFA-06`
- **Problem Statement:**
  1. `CourseCard` (`ChildHome.tsx:300-305`) displays `"2-min memory boost ready"`, yet clicking `Continue` skips the warmup; meanwhile `MemoryWarmupCard.tsx:27` hardcodes `warmups[0]` and hides inside a collapsed drawer on `<= 860px` screens.
  2. `KcLesson.tsx:344-346` renders `"Course complete! View my trophy card →"` linking to `/learn/[studentId]` where no trophy card exists, and `BlindExamClient` (`/learn/[studentId]/course/[courseId]/exam`) has zero entry links anywhere inside `/learn/[studentId]/*`.
- **Scope & Files to Touch:**
  - `apps/web/components/learn/MemoryWarmupCard.tsx`
  - `apps/web/components/learn/ChildHome.tsx`
  - `apps/web/components/learn/KcLesson.tsx`
  - `apps/web/components/learn/CourseTrophyDrawer.tsx` *(new)*
- **Technical Contract:**
  - Upgrade `MemoryWarmupCard` to iterate cleanly across all due `warmups[0..k-1]` (`Warmup {i+1} of {k}`), showing live `RS_k` recovery feedback (`Memory recharged to 100%!`) and a direct `"Boost Memory (2 min)"` CTA button right on `CourseCard` in `ChildHome`.
  - Build `CourseTrophyDrawer.tsx` mounted inside `/learn/[studentId]` (triggerable from `ChildHome` header `"My Skills & Trophies"`, completed course cards, and `?trophy=<courseId>` from `KcLesson`'s `"View my trophy card →"` CTA).
  - Inside `CourseTrophyDrawer`, render the learner's Graph-2 `SkillRadar` (respecting the `< 3` observations hollow-axis rule), course crown/accomplishment summary, and direct in-fence CTAs to **Optional Baseline Check (`?phase=pre`)** and **Final Mastery Challenge (`?phase=post`)** (`/learn/[studentId]/course/[courseId]/exam`), displaying Hake gain `g` badge once completed.
- **Mandatory `RED` Tests to Write First:**
  1. `apps/web/components/learn/MemoryWarmupCard.test.tsx` *(Vitest)*: Pass `warmups` array of length 2; complete item 1 and assert item 2 renders immediately (`Warmup 2 of 2`) before closing (fails on `main` which only handles `warmups[0]`).
  2. `apps/web/components/learn/CourseTrophyDrawer.test.tsx` *(Vitest / Playwright)*: Click `"View my trophy card →"` at course completion; assert `CourseTrophyDrawer` opens at `/learn/[studentId]?trophy=<courseId>`, renders `SkillRadar`, and links to `/learn/[studentId]/course/[courseId]/exam?phase=post` (`DFA-GATE-FENCE`).
- **Success Criteria (Definition of Done):**
  - Multi-item Bjork warmups are completable directly from `ChildHome` and mobile; Trophy Drawer & Pre/Post Blind Exams are 100% reachable inside `/learn/[studentId]/*` with zero dead links.

---

### `DFA-04` (`P1`): Backend Course Path Compiler, Sanitized Unit Guidebook DTO & Crown Tiers

- **Phase / Effort:** `P1` · ~1.5 days · **Zero DB Migrations**
- **Dependencies:** `DFA-01`, `DFA-02`
- **Unblocks:** `DFA-05`, `DFA-06`, `DFA-10`
- **Problem Statement:** `progress()` (`apps/api/app/kc.py:2978-3031`) strips `KcGoal.blueprint["units"]` into a flat list and exposes no learner-safe upfront Unit Guidebook or visual node typology for a Duolingo-style Winding Path.
- **Scope & Files to Touch:**
  - `apps/api/app/course_path.py` *(new)*
  - `apps/api/app/kc.py` (`progress()`)
  - `apps/api/tests/test_course_path_and_guidebook.py` *(new)*
- **Technical Contract:**
  - Add `compile_course_path(...)` in `apps/api/app/course_path.py` and attach `path_units: list[UnitGroupDTO]` to `GET /kc/tutor/courses/{course_id}` (`progress()`), preserving the existing flat `units` array for backwards compatibility:
    - Each `UnitGroupDTO` contains: `unit_index`, `unit_id`, `title`, `description`, `theme_palette` (deterministic index rotation across 6 accessible palettes), `can_do_statements: list[str]` (derived from `mastery_spec.claims[].statement`), `guidebook: UnitGuidebookDTO`, `jump_here_eligible: bool` (true when the unit's first stone is `Locked` and learner has not failed a placement probe on this unit), and `stones: list[PathStoneDTO]`.
    - `UnitGuidebookDTO` compiles deterministically at **zero LLM cost** from existing DB fields **only**: component `core_truth` summaries, `explanation.topics[].{title, explanation, examples_or_analogies}`, non-faded `worked_example` steps (`idx != faded_step_index`), and common pitfalls (`misconceptions[].wrong_move` reframed as `"Watch out for"` — never exposing `broken_kc` internal codes or answer keys).
    - `PathStoneDTO` types stones into: `"pre_exam"` (optional baseline checkpoint at Unit 0 top), `"concept"` (regular component), `"synthesis"` (`archetype == "normative_synthesis"` or unit-final capstone), `"warmup"` (injected dynamically beside/ahead of frontier when `RS_k(t) < 0.65`), `"patch"` (when `broken_kc_redirect` is active), and `"post_exam"` (course-end Trophy exam gate), with `crown_tier: "none" | "silver_guided" | "gold_independent"`, `freshness_pct: int` (`round(100 * RS_k)`), and `ring_segments: {done: int, total: int}`.
- **Mandatory `RED` Tests to Write First:**
  1. `apps/api/tests/test_course_path_and_guidebook.py` (`pytest`):
     - Build a 2-unit, 5-component DAG fixture spanning all 11 block types; assert `path_units` groups nodes into 2 units ordered topologically within each unit, sets `jump_here_eligible == True` on locked Unit 2, and assigns `"silver_guided"` when `revealed > 0` vs `"gold_independent"` when `known` with `0` reveals.
     - **`DFA-GATE-SPOILER` Exhaustive Leak Test:** Populate unique canary secret tokens in every answer-key field across all 11 block types (`is_correct` choice rationale, `correct_explanation`, `solo_expected_answer`, `faded_step` text, `flaw_description`, `corrected_version`, `verbatim_evidence_quotes`, `expected_fact`, `expected_why_rationale`, `target_synthesis`, `transfer_expected`) and assert **none** of the canary tokens appear anywhere in serialized JSON of `GET /kc/tutor/courses/{id}`.
- **Success Criteria (Definition of Done):**
  - `path_units` + `guidebook` serialize in `<15ms` with zero LLM calls, 100% topological determinism, backwards-compatible `units` field, and `0` canary leaks across all 11 block schemas.

---

### `DFA-05` (`P1`): Unit-Scoped `"JUMP HERE?"` Topological Placement API & Surmise Credit

- **Phase / Effort:** `P1` · ~1 day · **Zero DB Migrations**
- **Dependencies:** `DFA-04`
- **Unblocks:** `DFA-06`
- **Problem Statement:** `kc_placement.py` currently supports only whole-course cold-start placement (`!course.started`). On a linear Winding Path, an intermediate learner already partway through a course needs Duolingo's **`"JUMP HERE?"`** gateway on locked future units so linearity never traps fast learners.
- **Scope & Files to Touch:**
  - `apps/api/app/kc_placement.py`
  - `apps/api/app/routes/kc.py`
  - `apps/api/tests/test_unit_jump_placement.py` *(new)*
- **Technical Contract:**
  - Add `POST /kc/tutor/courses/{course_id}/placement/unit/{unit_index}/start` and `.../answer`:
    - Computes the **unmastered ancestor subgraph** required to unlock `path_units[unit_index].stones[0]` via `build_course_dag()`.
    - Administers at most $\min(3, \lceil\log_2(|A|+1)\rceil)$ jargon-free scenario probes (reusing `kc_placement.py`'s probe generator + zero-shame `"Not sure yet — teach me this!"` escape hatch).
    - Passing all probes marks the unmastered prerequisite ancestors `status = "known"`, `stability = 0.75` (`SS_k = 0.75`), `result.source = "unit_jump_surmise"`, unlocking `unit_index` immediately on the path. Missing a probe credits any proven lower ancestors and highlights the exact frontier stone to learn next without penalty.
- **Mandatory `RED` Tests to Write First:**
  1. `apps/api/tests/test_unit_jump_placement.py` (`pytest`): Given a 6-node chain across 3 units (`U0: n1->n2`, `U1: n3->n4`, `U2: n5->n6`) where learner mastered `n1`, call `placement/unit/2/start`; assert probes sample only `{n2, n3, n4}` in `<= 3` questions, passing marks `{n2, n3, n4}` `known` (`SS_k = 0.75`) and flips `n5` from `Locked` to `Up Next`, and synthetic harness students remain isolated (`DFA-GATE-QUARANTINE`).
- **Success Criteria (Definition of Done):**
  - Locked future units can be unlocked in `<= 3` probes with transitive surmise credit and zero regression to cold-start `f5` placement tests.

---

### `DFA-06` (`P1`): Frontend Winding Course Path Hub, Sticky Unit Header, Guidebook Drawer & Stage Route Split

- **Phase / Effort:** `P1` · ~2–2.5 days · **Zero DB Migrations**
- **Dependencies:** `DFA-03`, `DFA-04`, `DFA-05`
- **Unblocks:** `DFA-09`, `DFA-11`
- **Problem Statement:** Clicking a course on `ChildHome` currently skips any spatial journey screen and drops straight into chat, leaving learners blind to course structure, unit themes, upfront concepts, and overall progress.
- **Scope & Files to Touch:**
  - `apps/web/app/learn/[studentId]/course/[courseId]/page.tsx` *(renders `CoursePathHub` unless `?session=` legacy param is present)*
  - `apps/web/app/learn/[studentId]/course/[courseId]/stage/[kcId]/page.tsx` *(new dedicated Stage Studio route)*
  - `apps/web/components/learn/path/CoursePathHub.tsx` *(new)*
  - `apps/web/components/learn/path/PathStoneNode.tsx` *(new)*
  - `apps/web/components/learn/path/UnitGuidebookDrawer.tsx` *(new)*
  - `apps/web/components/learn/ChildHome.tsx` & `KcLesson.tsx`
- **Technical Contract:**
  - **Route Split:** `/learn/[studentId]/course/[courseId]` renders `CoursePathHub` (auto-scrolled smoothly to the active pulsing frontier stone). Clicking the active stone (or `START STAGE`) navigates to `/learn/[studentId]/course/[courseId]/stage/[kcId]`. Completing a stage returns to `CoursePathHub` with a stone-ring completion animation and auto-scrolls to the next unlocked stone! (Preserve `?session=<id>` on `/course/[courseId]` so existing deep links/bookmarks keep working.)
  - **Sticky Unit Header + Guidebook:** Color-shifting sticky top banner (`IntersectionObserver` across unit sections) displaying `Unit {u}: {title}`, `"What you'll be able to do"` preview, and a **`📖 Guidebook`** button opening `UnitGuidebookDrawer` (also accessible inside `/stage/[kcId]`'s top bar for mid-lesson reference).
  - **S-Curve Stepping Stones (`PathStoneNode`):** Tactile circular nodes along a responsive SVG/CSS winding path showing segmented ring progress (`ring_segments`), **Silver vs. Gold Crown**, `TutorAvatar` companion standing beside the active stone, pulsing **2-Min Dumbbell Warmup** badge when `freshness_pct < 65`, Lock popover on locked stones, **`"JUMP HERE?"`** gateway pill on locked units (launching `CoursePlacementModal` in unit-jump mode), and Pre/Post Trophy stones wired to `/exam`.
- **Mandatory `RED` Tests to Write First:**
  1. `apps/web/components/learn/path/CoursePathHub.test.tsx` *(Vitest + RTL)*: Render a 3-unit `path_units` payload; assert all Unit headers, Guidebook buttons, Silver/Gold crowns, Locked popovers, and `"JUMP HERE?"` gateway pills render accurately, and clicking `Guidebook` opens `UnitGuidebookDrawer` with `core_truth` and `can_do_statements`.
  2. `apps/web/e2e/winding-path-journey.spec.ts` *(Playwright E2E)*: Full browser journey from `/learn/[studentId]` → click course → land on `CoursePathHub` → open & close `UnitGuidebookDrawer` → click pulsing frontier stone → complete stage at `/stage/[kcId]` → return to `CoursePathHub` with updated stone state, asserting `100%` of URLs obey `DFA-GATE-FENCE`.
- **Success Criteria (Definition of Done):**
  - Learners always see the full Winding Path, current landmark, Unit Guidebook, and Crown status before and after every 3–5 minute stage; mobile (`375px`) and desktop (`1280px`) layouts render cleanly without horizontal overflow.

---

### `DFA-07` (`P2`): `<100ms` Deterministic Static Block Openings & Opt-In `summary_check`

- **Phase / Effort:** `P2` · ~1.5 days · **Zero DB Migrations**
- **Dependencies:** `DFA-02` *(can be developed in parallel with `P1`!)*
- **Unblocks:** `DFA-08`
- **Problem Statement:**
  1. `apply_decision()` (`apps/api/app/kc.py:4886, 4951-4953`) writes the closing assistant message on `step = index` *after* advancing `session.step = index + 1`, leaving the newly opened block with zero assistant messages (`needs_speech == True`). `KcLesson.tsx:134-179` then blocks on a live `/api/kc/tutor/speak` LLM call (`"Tutor is thinking…"` for 3–8 seconds) at *every* block transition — even though 10 of the 11 block schemas (`curiosity`, `explanation`, `topic_goal`, `mcq:static`, `retrieval_check`, `worked_example`, `case_study`, `spot_the_flaw`, `passage_ela`, `socratic`, `teach_back`) already store deterministic authored prompts in Postgres!
  2. `_with_summary_check` (`kc_prompt.py:333-401`) forces an extra LLM turn (`"No final questions — let's continue!"`) *after* passing almost every block.
- **Scope & Files to Touch:**
  - `apps/api/app/stage_cards.py` *(new)*
  - `apps/api/app/kc.py` (`open_session`, `apply_decision`, `session_out`)
  - `apps/api/app/kc_prompt.py`
  - `apps/api/app/kc_loop.py`
  - `apps/web/components/learn/KcLesson.tsx`
- **Technical Contract:**
  - Create `apps/api/app/stage_cards.py` exporting `build_active_block_card(block, substep, state, cfg)` and `deterministic_block_opening_speech(block, substep, cfg)`:
    - Whitelists only learner-safe stimulus fields for the current substep (`rung: 1|2|3|4`, `hard_exercise_badge: bool` on Rung 4) — strictly excluding all answer keys (`DFA-GATE-SPOILER`).
    - On `open_session` and `apply_decision` transition into any static block (`not (block.type == "mcq" and block.data.mode == "dynamic")`), seed the concise deterministic opening prompt synchronously via `record_speech(...)` so `session.needs_speech` is **`False`** immediately (`<100ms` transition, zero `/speak` LLM round-trip!). Keep async `/speak` prefetch strictly for `mcq:dynamic`.
  - For `scoring_version >= 2`, make mid-component `summary_check` **opt-in**: passing a block's final assessed substep closes the block immediately (`summary_check` entered only if the learner clicks an opt-in `"💬 Ask a follow-up question"` action on the feedback sheet or when a block closed via `revealed`), keeping `forecast_this_turn()` and `resolve_block_turn()` 100% aligned (`DFA-GATE-PARITY`).
- **Mandatory `RED` Tests to Write First:**
  1. `apps/api/tests/test_fast_block_transitions.py` (`pytest`):
     - Run `open_session` and step across a 4-block static recipe (`curiosity -> explanation -> case_study -> teach_back`); assert `session_out["needs_speech"] is False` and `active_block_card` is populated at every block boundary with **zero** calls to the `/speak` LLM generator (fails on `main` where `needs_speech is True` on every block open).
     - Assert `forecast_this_turn()` == `resolve_block_turn()` across all 11 block types with opt-in `summary_check`, and run `DFA-GATE-SPOILER` canary scan on `active_block_card`.
- **Success Criteria (Definition of Done):**
  - Block-to-block transitions on static blocks complete in `<100ms` with `0` `"Tutor is thinking…"` dead-air spinners, cutting ~4–8 LLM calls and ~3–5 redundant `"ready to move on?"` turns per component while passing all existing harness/loop tests.

---

### `DFA-08` (`P2`): Unlock Multi-Mode `ChoiceWidget` (`multi`, `order`, `flaw`, `explain`) & Rung 1–3 Structured Stage Cards

- **Phase / Effort:** `P2` · ~2–2.5 days · **Zero DB Migrations**
- **Dependencies:** `DFA-07`
- **Unblocks:** `DFA-09`
- **Problem Statement:** `ChoiceWidget` (`apps/web/components/learn/LessonBlocks.tsx:31-160`) already implements `single`, `multi`, `order` (reorderable steps), and `flaw` + `explain` modes in React, yet `quizFor()` (`apps/web/lib/learn-mobile.ts:49-56`) hardcodes `type: "single", explain: false`, and `on_screen_choice()` (`kc_prompt.py:568-616`) only emits choices on `mcq:choice` and `case_study:predict`. Meanwhile, structured block schemas render as flat `<p>` chat walls.
- **Scope & Files to Touch:**
  - `apps/api/app/kc_prompt.py` (`on_screen_choice`) & `apps/api/app/stage_cards.py`
  - `apps/web/lib/learn-mobile.ts` (`quizFor`)
  - `apps/web/components/learn/LessonBlocks.tsx` & `KcLesson.tsx`
  - `apps/web/components/learn/blocks/` *(new components)*:
    - `PhenomenonHookCard.tsx` (`curiosity` — Rung 1 prediction + wonder branch chips)
    - `InteractiveConceptDeck.tsx` (`explanation` — Rung 1 swipeable/stepped mini-topic cards instead of a giant text wall)
    - `CaseContrastSplitCard.tsx` (`case_study` — Rung 2 side-by-side Case A vs. Case B comparison card)
    - `FadedStepsWorkbench.tsx` (`worked_example` — Rung 3 numbered worked steps with highlighted faded slot + `order` tile scaffold on retry)
    - `RookieWorkInspectorCard.tsx` (`spot_the_flaw` — Rung 3 numbered `rookie_work` lines wired to `ChoiceWidget` `type: "flaw"` tap-the-broken-line on `identify`, followed by repair)
    - `FlashRecallCard.tsx` (`retrieval_check` — Rung 3 crisp cue card)
- **Technical Contract:**
  - Fix `quizFor()` in `learn-mobile.ts` to pass through `choice.type` (`"single" | "multi" | "order" | "flaw"`) and `choice.explain`.
  - Extend `on_screen_choice()` + deterministic matchers in `kc_loop.py` to emit:
    - `curiosity`: `wonder_branches` / prediction hypothesis chips (with optional custom input),
    - `spot_the_flaw:identify`: clickable line cards from `rookie_work` (`type: "flaw"`), still requiring the learner to explain/repair on `spot_the_flaw:repair`,
    - `worked_example:faded_step`: step-ordering / structured tile scaffold when `attempts >= 1`.
  - Mount the active Rung 1–3 structured stimulus card cleanly at the top of the Stage Studio viewport so the learner inspects structured artifacts rather than scrolling back through chat bubbles.
- **Mandatory `RED` Tests to Write First:**
  1. `apps/api/tests/test_multimode_stage_choices.py` (`pytest`): Verify `spot_the_flaw:identify` emits `choice.type == "flaw"` over `rookie_work` segments, `curiosity` emits `wonder_branches` chips, and `DFA-GATE-SPOILER` + `DFA-GATE-PARITY` pass.
  2. `apps/web/components/learn/blocks/StageCardsRung1To3.test.tsx` *(Vitest + RTL)*: Assert `quizFor()` preserves `multi`/`order`/`flaw`/`explain`, `InteractiveConceptDeck` steps cleanly across `explanation.topics`, `CaseContrastSplitCard` renders Case A & B side-by-side, `RookieWorkInspectorCard` lets the learner tap a flawed line, and `FadedStepsWorkbench` highlights `faded_step_index`.
- **Success Criteria (Definition of Done):**
  - Rungs 1–3 open with immediate tactile/visual interactivity (tap cards, step decks, A/B split cards, line-inspector) across desktop and mobile without weakening downstream repair/transfer checks.

---

### `DFA-09` (`P2`): `SplitPassageReader` (Tap-to-Cite), Rung-4 `"Deep Thinking · Own Words"` Synthesis Cards & 3-Beat Celebration Cascade

- **Phase / Effort:** `P2` · ~2.5 days · **Zero DB Migrations**
- **Dependencies:** `DFA-06`, `DFA-08`
- **Unblocks:** `DFA-11`
- **Problem Statement:**
  1. In `passage_ela:cite_evidence`, learners currently have to scroll up, manually copy-paste or retype a verbatim sentence from a 450-word passage into `<textarea>`, causing high mechanical friction on tablets/phones.
  2. Rung-4 open synthesis blocks (`teach_back`, `socratic`, `case_study:transfer`, `passage_ela:craft_or_inference`) look identical to casual chat instead of framing Duolingo's pride-boosting **`"Hard exercise"`** moment with clear concept targets.
  3. Turn feedback and stage/course completion lack Duolingo's `<100ms` bottom-sheet snap and 3-beat celebration cascade (and `graph2_judge_status == "pending"` finishes silently in the background without updating the learner's visible radar).
- **Scope & Files to Touch:**
  - `apps/web/components/learn/blocks/SplitPassageReader.tsx` *(new)*
  - `apps/web/components/learn/blocks/PeerPersonaCard.tsx` & `SocraticSynthesisCard.tsx` *(new)*
  - `apps/web/components/learn/celebrate/CheckFeedbackSheet.tsx` *(new)*
  - `apps/web/components/learn/celebrate/StageCelebrationModal.tsx` & `CourseTrophyModal.tsx` *(new)*
  - `apps/api/app/mastery.py` / `block_score.py` *(enforce `DFA-GATE-RIGOR` Gold-Crown check)*
- **Technical Contract:**
  - **`SplitPassageReader.tsx` (`passage_ela`):** Pins scrollable, paragraph-numbered `passage_text` alongside the active task. During `cite_evidence`, sentences become interactive highlightable spans (**Tap-to-Cite**: tapping a sentence populates the exact verbatim quote for deterministic validation in `kc_loop.py` — zero copy-paste drudgery!), transitioning into Rung-4 `craft_or_inference`.
  - **Rung-4 Synthesis Cards (`PeerPersonaCard`, `SocraticSynthesisCard`):** Display an explicit **`🧠 Deep Thinking · Own Words`** header badge (Duolingo's validated `"Hard exercise"` framing), the novice peer persona or central dilemma card, non-spoiler `required_concepts` checklist pills, and optional 2–3 word sentence-starter stems.
  - **Enforce `DFA-GATE-RIGOR`:** Verify in `block_score.py` / `course_path.py` that earning `crown_tier == "gold_independent"` on any component with causal/interpretive/explanatory claims requires `independent` pass on its Rung 3–4 assessed requirement(s) without reveal/giveaway.
  - **`<100ms` `CheckFeedbackSheet` & 3-Beat `StageCelebrationModal`:**
    - Slide-up feedback banner on every graded substep (`First-Try Pass!`, `Hard Recovery!`, `Socratic Nudge`, `⚡ Fast-Tracked!`) with 1-tap `Continue →` and opt-in `💬 Ask a follow-up`.
    - On component close: 3-beat celebration (`Stage Complete! +★` → `What You Proved` verbatim quote card from `SkillEndCard` → live `SkillRadar` tick-up polling `GET /kc/tutor/sessions/{id}` until `graph2_judge_status` settles, capped at 6s non-blocking timeout → return to Winding Path).
- **Mandatory `RED` Tests to Write First:**
  1. `apps/web/components/learn/blocks/SplitPassageReader.test.tsx` *(Vitest)*: Render a 3-paragraph `passage_ela` block in `substep = "cite_evidence"`; click sentence 2 of paragraph 2 and assert the exact verbatim sentence submits to `onAnswer` and passes `kc_loop.py`'s quote matcher.
  2. `apps/api/tests/test_rung4_rigor_gate.py` (`pytest`): Prove a `causal_systems` component where `teach_back` was `revealed` or `assisted` receives `silver_guided` (never `gold_independent`), while an independent pass across all assessed requirements earns `gold_independent` (`DFA-GATE-RIGOR`).
  3. `apps/web/e2e/stage-celebration-cascade.spec.ts` *(Playwright E2E)*: Complete final substep of a stage; assert `<100ms` `CheckFeedbackSheet` → `StageCelebrationModal` → `CoursePathHub` crown update.
- **Success Criteria (Definition of Done):**
  - Tap-to-cite eliminates copy-paste friction on `passage_ela`; Rung-4 blocks carry explicit `"Deep Thinking · Own Words"` framing and Gold-Crown rigor gates; stage & course completions deliver crisp, competence-anchored celebrations.

---

### `DFA-10` (`P3`): Habit Engine Schema (`052`) & Anti-Farming `CURR` Service (Streaks, Freeze Shields, 3 Quests & Sleep Chests)

- **Phase / Effort:** `P3` · ~2 days · **Alembic Migration `052_learner_habit_engine` (`24` chars)**
- **Dependencies:** `DFA-02`, `DFA-04`
- **Unblocks:** `DFA-11`, `DFA-12`
- **Problem Statement:** `mv97hub/aitutor-mvp` currently has zero longitudinal DAU/WAU habit state (`CURR` Markov state, Streaks, Freeze Shields, Daily Quests, or Sleep-Consolidation Retrieval Chests) in PostgreSQL.
- **Scope & Files to Touch:**
  - `apps/api/alembic/versions/052_learner_habit_engine.py` *(new, `down_revision = "051_kc_sessions_affect_enum"`, length `24 <= 32`)*
  - `apps/api/app/models.py` (`LearnerHabitState`, `LearnerDailyQuest`, `SleepConsolidationChest`)
  - `apps/api/app/habit_engine.py` *(new)*
  - `apps/api/app/routes/habits.py` *(new, mounted under `/kc/tutor/learners/{student_id}/habits`)*
  - Hooks in `apps/api/app/kc.py`, `kc_placement.py`, and `graph2/judge.py`
- **Technical Contract:**
  - **Tables (`052_learner_habit_engine`):**
    - `learner_habit_state`: `student_id` (PK/FK), `timezone` (IANA string, default `"UTC"`), `markov_state` (`new | current | at_risk_wau | reactivated | resurrected | dormant`), `rhythm_streak_days`, `longest_streak_days`, `last_qualified_date`, `freeze_shields` (`0..2`, default `2`, DB `CheckConstraint`), `repair_eligible_until` (`DateTime | None`), `sparks_balance` (`>= 0`, DB `CheckConstraint`), `unlocked_cosmetics` (`JSON`), `monthly_badges` (`JSON`), `updated_at`.
    - `learner_daily_quests`: `id` (PK), `student_id` (FK), `local_date` (`UNIQUE(student_id, local_date)`), `quests_json` (3 tiered quests: **Bronze** = 1 due Bjork warmup or 2 sealed substeps; **Silver** = 1 forward stage completion; **Gold** = 1 Graph-2 unlock biomarker `own_words_pass | hard_recovery_pass | on_topic_inquiry_before_known | multi_perspective_synthesis`), `daily_done_celebrated`, `quest_points_earned`.
    - `sleep_consolidation_chests`: `id` (PK), `student_id` (FK), `goal_id` (FK), `kc_id` (FK), `status` (`maturing | ready | claimed | expired`), `unlocks_at` (next local `06:00`), `expires_at` (`unlocks_at + 18h`), `claimed_at`.
  - **Hard Behavioral & Ethical Rules (`DFA-GATE-ETHICS` & `DFA-GATE-QUARANTINE`):**
    - Immediately no-op if `is_harness_student_or_session(db, student=student)` is true.
    - **Anti-XP-Farming Lock:** Replaying a component whose `KcState.status == "known"`, `crown_tier == "gold_independent"`, and live `RS_k(t) >= 0.65` awards **`0` Sparks, `0` Stars, and `0` Quest progress**.
    - **Minimum Epistemic Floor for Streak:** A day qualifies only upon `>= 1` passed warmup (`RS_k < 0.65`), `>= 2` newly sealed `KcRequirement`s, or `>= 1` forward stage completion (never a hollow 5-second page open).
    - **Forgiveness Mechanics:** Missing 1 day auto-consumes `1` `freeze_shield` (preserving `rhythm_streak_days`). Missing a day at `0` shields sets `repair_eligible_until = now + 48h` (clearing 2 warmups/requirements via `POST .../habits/repair` restores the streak). **Zero punitive Hearts or session-draining Energy meters exist anywhere.**
    - **Endpoints:** `GET /kc/tutor/learners/{student_id}/habits` (includes `days_1_to_7_clean_mode: total_active_days < 7`), `POST .../habits/repair`, `POST .../habits/chests/{chest_id}/claim`, `POST .../habits/workshop/unlock`.
- **Mandatory `RED` Tests to Write First:**
  1. `apps/api/tests/test_habit_engine_tdd.py` (`pytest`):
     - Assert Alembic `052` revision ID length `<= 32` and clean `upgrade` / `downgrade`.
     - Prove **Anti-Farming Lock**: replay a `gold_independent` node at `RS_k = 0.92` → assert `sparks_delta == 0` and `quest_points_earned == 0`; advance clock 10 days so `RS_k < 0.65` and pass warmup → assert Bronze Quest completes and Sparks increment.
     - Prove **Shield & 48h Repair Flow**: simulate missed day at `shields = 2` → `shields == 1`, streak intact; simulate missed day at `shields = 0` → `repair_eligible == True`, complete 2 warmups within 48h → streak restored.
     - Prove **Sleep Chest Lifecycle**: complete stage at `17:00` local → chest `maturing` until `06:00` next morning → `ready` at `07:30` → `claim` boosts `SS_k` and grants `2x` Sparks.
     - Prove **Harness Isolation**: synthetic harness run writes `0` rows across all three `052` tables.
- **Success Criteria (Definition of Done):**
  - Migration `052` + all habit endpoints and anti-farming/forgiveness invariants pass `100%` of unit and integration tests with zero regressions.

---

### `DFA-11` (`P3`): Learner Habit UI Surfaces (`MasteryRhythmPill`, `DailyQuestsStrip`, `OvernightChestBanner`, `ScholarWorkshopModal`)

- **Phase / Effort:** `P3` · ~2 days · **Zero DB Migrations**
- **Dependencies:** `DFA-06`, `DFA-09`, `DFA-10`
- **Unblocks:** `DFA-12`
- **Problem Statement:** Once `DFA-10`'s backend habit state is live, learners need calm, motivating, non-cluttered UI surfaces on `ChildHome`, `CoursePathHub`, and `StageCelebrationModal` that respect Shuttleworth's Days 1–7 onboarding simplicity rule and Kinder's `/learn/<studentId>/*` fence.
- **Scope & Files to Touch:**
  - `apps/web/components/learn/habits/MasteryRhythmPill.tsx` *(new)*
  - `apps/web/components/learn/habits/DailyQuestsStrip.tsx` *(new)*
  - `apps/web/components/learn/habits/OvernightChestBanner.tsx` *(new)*
  - `apps/web/components/learn/habits/ScholarWorkshopModal.tsx` & `MonthlyBadgeCard.tsx` *(new)*
  - `apps/web/components/learn/ChildHome.tsx`, `CoursePathHub.tsx`, `StageCelebrationModal.tsx`
- **Technical Contract:**
  - **Days 1–7 Clean Mode (`days_1_to_7_clean_mode == true`):** Show *only* the primary daily goal (`Bronze Quest`) and simple Rhythm Day counter (`Day 1..7`) — hiding `MonthlyBadgeCard`, `ScholarWorkshopModal`, and secondary counters until Day 7 is reached (preventing early cognitive overload).
  - **`DailyQuestsStrip.tsx`:** Displays Bronze / Silver / Gold progress bars and transitions into a clear **"Today's Brain Workout Complete!"** done-line card so learners leave feeling accomplished rather than endlessly scrolled (while never blocking optional extra learning!).
  - **`MasteryRhythmPill.tsx`:** Shows Rhythm Streak + `0..2` Shield icons + zero-shame `"Repair Rhythm"` modal flow when `repair_eligible` is true.
  - **`OvernightChestBanner.tsx`:** Renders a morning `"Overnight Memory Chest Ready (90 sec · 2x Sparks)"` card when `ready_sleep_chests.length > 0`.
  - **`ScholarWorkshopModal.tsx` (Day 7+):** Lets learners spend Sparks on Shield refills (`max 2`) and calm avatar frames / path trail themes (zero paywalls, zero loot-box randomness).
- **Mandatory `RED` Tests to Write First:**
  1. `apps/web/components/learn/habits/HabitSurfaces.test.tsx` *(Vitest + RTL)*:
     - Assert `days_1_to_7_clean_mode: true` hides `MonthlyBadgeCard` and `ScholarWorkshopModal` while showing Bronze Quest.
     - Assert `days_1_to_7_clean_mode: false` renders all 3 Daily Quests, Workshop trigger, and Monthly Badge progress.
     - Assert `repair_eligible: true` renders the 2-warmup Repair flow without shame/loss messaging.
  2. `apps/web/e2e/daily-quests-and-chest.spec.ts` *(Playwright E2E)*: Claim a ready Overnight Memory Chest and complete a stage; verify `DailyQuestsStrip` bars animate inside `StageCelebrationModal` and all routes stay within `/learn/<studentId>/*` (`DFA-GATE-FENCE`).
- **Success Criteria (Definition of Done):**
  - Clean Days 1–7 onboarding, clear 3-Quest daily done-line, working Overnight Chest claim flow, and zero paywall/Hearts anxiety.

---

### `DFA-12` (`P3`): Parent Co-Pilot Milestone Celebrations & Optional Household Sibling Co-Op Quests (`053`)

- **Phase / Effort:** `P3` · ~1.5 days · **Alembic Migration `053_parent_habit_milestones` (`27` chars)**
- **Dependencies:** `DFA-10`, `DFA-11`
- **Unblocks:** Full `P0`–`P3` "Duolingo for Anything" release
- **Problem Statement:** Academic evidence (`Deci, Koestner & Ryan, 1999`; `Hanus & Fox, 2015`; `Sailer & Homner, 2020`) shows mandatory public XP leaderboards harm child motivation, whereas **cooperative goals** and **real-world caregiver recognition** strongly reinforce intrinsic pride and weekly retention (`WAU`).
- **Scope & Files to Touch:**
  - `apps/api/alembic/versions/053_parent_habit_milestones.py` *(new, `down_revision = "052_learner_habit_engine"`, length `27 <= 32`)*
  - `apps/api/app/models.py` (`ParentSessionDigest.milestone_badge`, `Parent.household_coop_quest`)
  - `apps/api/app/parent_copilot.py` & `apps/api/app/routes/parent.py`
  - `apps/web/app/parent/...` (Parent Co-Pilot digest card) & `apps/web/components/learn/habits/HouseholdCoopCard.tsx` *(new)*
- **Technical Contract:**
  - **Migration `053_parent_habit_milestones`:** Adds nullable `milestone_badge: JSON` to `parent_session_digests` and nullable `household_coop_quest: JSON` to `parents`.
  - **Parent Dinner-Table Milestone Cards:** Automatically attach a plain-English celebration prompt on `/parent` when a child hits a **7-Day / 30-Day Mastery Rhythm**, **Unit Gold Trophy**, **Gold Biomarker Unlock** (with verbatim quote), or **Positive Blind Exam Hake Gain (`g > 0`)** — giving parents a concrete 30-second high-five talking point at dinner.
  - **Optional Household Sibling Co-Op Quest:** Parents with `>= 2` linked children can opt in to a shared weekly cooperative target (e.g., *"Complete 8 stages or memory boosts together this week"*). Displays a shared team bar (never ranking siblings against each other; zero penalty if missed).
  - **Teacher Share Privacy Invariant:** Verify `/teacher/share/{token}` (`TeacherShareToken`) never exposes raw chat transcripts, sibling data, or private household co-op state.
- **Mandatory `RED` Tests to Write First:**
  1. `apps/api/tests/test_parent_habit_milestones.py` (`pytest`):
     - Assert migration `053` revision ID length `<= 32` and clean `upgrade` / `downgrade`.
     - Trigger a Day-7 Rhythm milestone and a Unit Gold Trophy; assert `ParentSessionDigest.milestone_badge` populates an actionable dinner-table prompt, `/teacher/share/{token}` excludes raw transcripts and household co-op fields, and harness runs write `0` rows (`DFA-GATE-QUARANTINE`).
  2. `apps/web/components/learn/habits/HouseholdCoopCard.test.tsx` *(Vitest)*: Verify shared cooperative progress bar renders combined team progress with zero individual leaderboard ranking (`DFA-GATE-ETHICS`).
- **Success Criteria (Definition of Done):**
  - Full `P0`–`P3` closed loop verified end-to-end: Winding Path → `<100ms` 4-Rung Stage Studio → Anti-Farming Habit Engine → Cooperative & Parent Dinner-Table Celebrations, with all six `DFA-GATE-*` suites passing green.
