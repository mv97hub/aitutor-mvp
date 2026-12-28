# `researchdevelopment` Engineering & Product Review (PRs `#274`–`#340`)

> **Date:** 2026-12-28  
> **Scope audited:** `mv97hub/aitutor-mvp` comparing `origin/main` (`518de16`, Dec 15) against `origin/researchdevelopment` (`22fad45`, Dec 28) — **66 merged PRs (`#274`–`#340`, excluding `#302`)**, **150 commits**, **~34.9k added lines**, and **12 Alembic migrations (`060`–`071`)**.  
> **Purpose:** Consolidated engineering code review and owner pre-merge checklist before promoting `researchdevelopment` toward `main`.

---

## 1. Executive Summary

The progress on `researchdevelopment` over the past week is substantial and well-isolated from production `main`. Moving from the brittle 11-block finite state machine toward **Component Outcomes + a `Basic → Deeper → Expert` depth path**, adding **app-owned Natural Earth geographic maps**, wiring **Wonder Jar + Student Memory**, and hardening the **AI Test Children harness** are all genuinely strong engineering moves.

Before promoting `researchdevelopment` to `main`, there is **one critical code-level bug** introduced in PRs `#338` and `#340` (domain-specific Persian Wars and CPI inflation rules hardcoded inside the generic core tutor engine) plus **six concrete alignment & release checks** (including one breaking compatibility item for **Kinder Desktop Build 51**).

### What Is Working Really Well
- **App-Owned Checked Geographic Maps (`#333`, `#334`, `#336`):** Bundling public-domain Natural Earth vector geometry (`ne_110m_admin_0_countries.geojson` + `ne_50m_land.geojson`) with 7 built-in outlines, a creator-approved region cropper (`map_crop.py`), label collision avoidance, and frozen session maps is the right architecture. The LLM never generates SVG paths, HTML, or URLs.
- **Reliability & Harness Hardening (`#332`, `#337`, `#339`, `#340`):** Retrying/salvaging dropped Quick Checks (`#332`), making repeated `own_words` inserts idempotent on `uq_kc_evidence_once` (`#339`), adding 60-second model call abort timeouts (`model-timeout.ts`), isolating per-chat save failures from sibling chats, restoring live split-screen transcripts, and marking stopped loops `'stalled'` (`#337`, `#340`, `071`) address real operational failure modes cleanly.
- **Learner & Mobile UX Polish (`#328`, `#329`, `#330`, `#335`):** Live Debug reload after each turn (`#329`), clickable Topic Goals cards that switch working focus with zero LLM round-trip (`#328`), merged `Explain` + `Progress` controls + scrollable mobile bar (`#330`), and the `How levels work` popup (`#335`) make the depth model much easier to understand.
- **Preserved Platform Integrations (`#283`, `#296`, `#304`):** Qwen two-way voice (including spoken quick-check choices in `item-voice.ts`), Graph-2 judging via `graph2/items_adapter.py`, digit-stripping on `learner_memory`, and `<LearnerNotes />` in `ParentSettings.tsx` were all carried forward thoughtfully.

---

## 2. Priority Code-Review Fix Required Before `main`: Cross-Subject Overfitting in `#338` & `#340`

While fixing failures observed in the **Ancient Greece (Persian Wars)** and **AP Macroeconomics (Inflation/CPI)** AI Test Children runs, Cursor Agent hardcoded subject-specific history and economics rules directly into the **generic core tutor modules** used across every course and subject.

### A. `item_cues.py` Hijacks Unrelated Subjects (`"sequence"`, `"evidence"`, `"calculate"`)
In [`apps/api/app/item_cues.py` (L103–L137)](https://github.com/mv97hub/aitutor-mvp/blob/22fad45/apps/api/app/item_cues.py#L103-L137), `missing_piece_hint()` and `stuck_nudge_question()` trigger on common generic words and return hardcoded Greek-battle or CPI questions:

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

**Impact outside those two test courses:**
- **Biology** (*"Sequence the stages of mitosis"*) → asks about **Marathon, Thermopylae, Salamis, and Plataea**.
- **English / ELA** (*"Use textual evidence to support your claim"*) → asks **which battle** and **what more than one polis did**.
- **Math / Physics** (*"Calculate the area of a triangle"*) → asks **how to find the inflation rate from an index of 120 to 126**.

### B. `item_score.py` Hardcodes Greek Battles & Globally Bans `"prices go down"`
In [`apps/api/app/item_score.py` (L280–L448)](https://github.com/mv97hub/aitutor-mvp/blob/22fad45/apps/api/app/item_score.py#L280-L448):
- **`_WRONG_CLAIMS` (L281–L288):** Rejects any learner reply in **any** course containing `"prices go down"`, `"prices going down"`, or `"price go down"`. In a **Deflation**, **Supply Increase**, or **Competition** lesson, a student answering correctly (*"When supply rises, prices go down"*) will be marked wrong.
- **`_is_evidence_goal()` & `evidence_layer()` (L328–L418):** Matches any goal containing `"evidence"` and scores it against `_BATTLE_NAMES = ("marathon", "thermopylae", "salamis", "plataea")` and `_many_poleis` (`"poleis"`, `"athens"`, `"sparta"`, `"corinth"`, `"fleet"`).
- **`_is_rate_goal()` & `_calculated_rate()` (L337–L428):** Matches any goal starting with `"calculate"` and checks specifically for `"%"`, `"120"`, `"100"`, `"earlier"`, or `"base"`.

### C. `item_prompt.py` Leaks `"Marathon"` Into Every Lesson’s System Prompt
In [`apps/api/app/item_prompt.py` (L93)](https://github.com/mv97hub/aitutor-mvp/blob/22fad45/apps/api/app/item_prompt.py#L93), the generic `What's next?` rule includes `"such as the dates or which invasion Marathon belongs to"` for every subject.

### Recommended Clean Fix
Keep the **general behavioral improvements** from `#338` and `#340` (keep unfinished lessons open until Deeper own-words is demonstrated; advance `Quiz me` past Basic; handle bare `"yes"` and `"What's next?"`; keep `'stalled'` harness tracking), and refactor the domain-specific branches to be **100% data-driven**:
1. Strip all hardcoded Ancient Greece and CPI strings from `item_cues.py`, `item_score.py`, and `item_prompt.py`.
2. Score wrong claims strictly from each goal’s authored `goal["misconceptions"]` (already partially wired at [`item_score.py#L303-L308`](https://github.com/mv97hub/aitutor-mvp/blob/22fad45/apps/api/app/item_score.py#L303-L308)) and evaluate missing pieces from each goal’s own `deeper`, `success.line`, and `success.checks`.
3. Add a **cross-subject holdout unit test** covering Biology (*"Sequence the phases of mitosis"*), ELA (*"Use textual evidence"*), Math (*"Calculate the area of a circle"*), and Economics (*Deflation: "prices go down"*) asserting zero history/CPI leakage and accurate scoring.

---

## 3. Six Alignment & Release Gates Before Promoting `researchdevelopment` → `main`

### 1. Retiring the 11-Block Engine (`#321`, Migration `066`)
- `PR #321` (`+1,592 / -4,709` across 90 files) removes block courses and rewrites `kc_goals.lesson_format` from `'blocks'` to `'items'`.
- **Action needed:** Review the **AI Test Children Blocks-vs-Goals benchmark** (`harness_compare.py`, `#297`) together (mastery accuracy, answer leaks, turns-to-mastery, latency, and cost) alongside a live walkthrough of 2–3 Goals lessons so we make an explicit joint call on retiring blocks (which also updates the VC deck narrative and lets us close Draft `PR #302` cleanly).

### 2. Breaking Compatibility Alert — Kinder Desktop Build 51 Embedded Tutor
- [`apps/web/components/learn/items/ItemLesson.tsx` (L325)](https://github.com/mv97hub/aitutor-mvp/blob/22fad45/apps/web/components/learn/items/ItemLesson.tsx#L325) calls `POST /api/kc/tutor/finish` (and `researchdevelopment` adds `/api/kc/tutor/course-summary`).
- **Blocker:** In `lunr-studio/kinder-computers` (Build 51, `PR #661`), the Embedded AI Tutor `webRequest` learner fence strictly allowlists only `/api/kc/tutor/speak`, `/api/kc/tutor/answer`, `/api/kc/exam/prepare`, `/api/kc/exam/submit`, and `/kinder-computers-logo.png`.
- **Action needed:** Coordinate a Kinder Desktop allowlist update for `/api/kc/tutor/finish` (and `/api/kc/tutor/course-summary` if invoked by learner routes) **before** deploying Goals to production.

### 3. Defaulting Everything to `GPT-6 Luna` (`#282`, `#284`, `#331`, Migrations `062` & `068`)
- `gpt-6-luna` is now the default across KC chats, Create Course, legacy kid chat (`/`), blind exams, Graph-2 judging, and starter test children — and is intentionally omitted from USD cost calculation ([`apps/web/lib/harness.ts#L24`](https://github.com/mv97hub/aitutor-mvp/blob/22fad45/apps/web/lib/harness.ts#L24): `gpt-6-luna is absent on purpose`).
- **Action needed:** Confirm live production pricing (unit-economics impact at \$100/yr), rate limits/SLA, and child-data vendor/retention disclosure before making it the production default on `main`.

### 4. Child Privacy & Parent Visibility for Student Memory & Wonder Jar (`#278`, `#283`, `#304`, Migration `061`)
- `<LearnerNotes />` is cleanly exposed in `ParentSettings.tsx`, digits are stripped from `learner_memory`, and test children are excluded.
- **Gap to close:** Nothing in `apps/web/components/parent/` currently lets parents view or delete `learner_curiosity_nodes` (**Wonder Jar** entries), and `child-data-policy.md` needs updating to disclose persistent `learner_memory` and `learner_curiosity_nodes` retention/deletion before serving real families.

### 5. Product Policy Calls (`18+` Adults & Free Topic Jump-Ahead)
- **`#322` (`067_adult_18_plus_audience.py`):** Adds `Adult (18+)` across Studio, Parent Builder, Parent Library, and DB constraints (age cap raised to `120`, peer-level mentor register). Confirm whether `18+` should be visible by default in the main family UI or feature-flagged.
- **`#317`:** Unlocks jumping ahead to **any** topic on the course path regardless of prerequisites. Confirm whether free jump-ahead should be global default or configurable (e.g., open for `18+`/parents, prerequisite-gated for younger kids).

### 6. Production DB Safety, Render RAM & CI Hygiene (`#309`, `066`, `#336`)
- **Startup auto-migration (`#309`, `migrate.py`):** Great workaround for Render Free, but gate it behind an env var (e.g., `AUTO_MIGRATE_ON_STARTUP=true` on Free preview only) so paid multi-worker production never races running Alembic on boot.
- **One-way Migration `066`:** `UPDATE kc_goals SET lesson_format = 'items' WHERE lesson_format = 'blocks'` cannot distinguish original block courses on downgrade. Take a full production Postgres snapshot before ever running `060`–`071`.
- **Natural Earth GeoJSON RAM (`#336`):** Confirm peak memory on Render when `map_crop.py` caches the `2.48 MB` GeoJSON datasets in memory, and note that existing courses need `python scripts/retrofit_course_maps.py` after `069`/`070`.
- **CI checks:** All 66 PRs merged without GitHub CI status checks reporting — run the full API + web test suites and typecheck on a consolidated promotion PR before merging to `main`.

---

## 4. Reference Summary: PRs `#329`–`#340` (Dec 26–28) & All 12 Migrations (`060`–`071`)

### Latest 12 PRs (`#329`–`#340`)

| PR | Date | Summary | Status |
|---|---|---|---|
| [#329](https://github.com/mv97hub/aitutor-mvp/pull/329) | Dec 26 | Reload Tutor Debug (`Variables`/`Prompts`) live after each turn | Ready |
| [#330](https://github.com/mv97hub/aitutor-mvp/pull/330) | Dec 26 | Move `Finish topic`, rename `Next steps` → `Progress`, merge `Explain`, scrollable mobile header | Ready |
| [#331](https://github.com/mv97hub/aitutor-mvp/pull/331) | Dec 26 | Default legacy kid chat (`/`) and AI Test Children starters (`068`) to `GPT-6 Luna` | Hold for Luna pricing/privacy check |
| [#332](https://github.com/mv97hub/aitutor-mvp/pull/332) | Dec 26 | Retry/salvage dropped goals-lesson Quick Checks & log drop reason in Debug | Ready |
| [#333](https://github.com/mv97hub/aitutor-mvp/pull/333) | Dec 26 | App-owned schematic course maps (`069`, 7 Natural Earth outlines) + `Show me` pill | Ready (note retrofit script) |
| [#334](https://github.com/mv97hub/aitutor-mvp/pull/334) | Dec 27 | Show only 0–4 valid `Show me` suggestions (remove padded `"Show the steps"`) | Ready |
| [#335](https://github.com/mv97hub/aitutor-mvp/pull/335) | Dec 27 | `How levels work` modal from Topic Goals `?` explaining `Basic / Deeper / Expert` | Ready |
| [#336](https://github.com/mv97hub/aitutor-mvp/pull/336) | Dec 27 | Natural Earth region cropper (`070`) with creator preview/accept for regions outside catalog | Ready (verify Render RAM) |
| [#337](https://github.com/mv97hub/aitutor-mvp/pull/337) | Dec 27 | Restore Runs live transcript panel, 60s model timeouts, boot-time run resumption | Ready |
| [#338](https://github.com/mv97hub/aitutor-mvp/pull/338) | Dec 27 | Credit clear answers, move `Quiz me` past Basic, `What's next?` & bare-`"yes"` cues | **Revise:** remove hardcoded Greece/CPI rules |
| [#339](https://github.com/mv97hub/aitutor-mvp/pull/339) | Dec 27 | Idempotent `own_words` evidence insert (fixes 409) & isolate per-chat save failures | Ready |
| [#340](https://github.com/mv97hub/aitutor-mvp/pull/340) | Dec 28 | Keep unfinished lessons open, add `'stalled'` harness status (`071`) | **Revise:** remove hardcoded Salamis/Marathon/inflation rules |

### Earlier Wave on `researchdevelopment` (`#274`–`#328`, Dec 20–26)
- **Core Learning Goals + Depth Path (`Basic → Deeper → Expert`):** `#274–#277`, `#279–#281`, `#286–#294`, `#301`, `#311`, `#322–#323`, `#328`
- **Scrapping 11-Block Courses:** `#282`, `#321` (`066`)
- **Wonder Jar, Student Memory & Graph-2 Adapter:** `#278`, `#283`, `#304`, `#325` (`061`)
- **Inline Checked Pedagogical Diagrams (boxes, compare, timeline, bars, PPC, market, AD-AS):** `#307`, `#312` (`065`)
- **Mobile Course Creator, Jump-Ahead Path & Lesson UX:** `#285`, `#298–#299`, `#303`, `#305–#306`, `#308`, `#310`, `#313–#320`, `#324`, `#326–#327`
- **Parent Builder, Qwen Voice, AI Test Children Cost Comparison & Auto-Migrate:** `#284`, `#295–#297`, `#300`, `#309`

### Full Alembic Migration Chain (`060`–`071`)
- `060_kc_learning_items` — Learning-goals fields + `kc_evidence` table
- `061_learner_memory` — `course_summary`, `learner_memory`, and `learner_curiosity_nodes` (Wonder Jar)
- `062_studio_luna_default` — Moves `studio_settings.model` default (`gpt-4o-mini` → `gpt-6-luna`)
- `063_component_outcomes` — Component outcomes storage
- `064_depth_lines` — `Basic / Deeper / Expert` depth lines storage
- `065_kc_message_diagram` — `kc_messages.diagram` JSON column
- `066_goals_only_courses` — Sets `kc_goals.lesson_format` default `'items'` & rewrites all `'blocks'` rows (**one-way**)
- `067_adult_18_plus_audience` — Expands audience constraints to include `'18+'`
- `068_harness_luna_default` — Moves starter test children `#1–#14` (`gpt-4.1` → `gpt-6-luna`)
- `069_course_maps` — Adds `kc_goals.maps` JSON column
- `070_course_map_outlines` — Adds `kc_goals.map_outlines` and `kc_goals.pending_map_outline`
- `071_harness_stalled_status` — Adds `'stalled'` to `ck_harness_runs_status`
