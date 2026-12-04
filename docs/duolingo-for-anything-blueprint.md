# Duolingo for Anything: Product & Engineering Blueprint for AI Tutor (`mv97hub/aitutor-mvp`)

**Baseline Audited:** `mv97hub/aitutor-mvp` (`origin/main` at `a406e3f`, Alembic head `051_kc_sessions_affect_enum`) + Kinder Desktop 1.6.3 Embedded Learner Fence (`persist:kinder-tutor` `/learn/<studentId>/*`)  
**Role & Mandate:** Unify Duolingo’s world-class journey legibility, micro-lesson activation energy, and `CURR` habit loops with AI Tutor’s neuro-symbolic mastery engine—without regressing into XP farming, punitive mistake anxiety, or multiple-choice-only conceptual dilution.

**Companion E2E TDD Development Tasks (`DFA-01`–`DFA-12`):** [`docs/duolingo-for-anything-tdd-tasks.md`](./duolingo-for-anything-tdd-tasks.md)


---

## 1. Executive Synthesis: Why Duolingo Works, Where It Hits a Ceiling, and How AI Tutor Generalizes It ("Duolingo for Anything")

### 1.1 The Core Thesis: Macro/Meso Clarity Meets Neuro-Symbolic Depth

In educational software design, two historically separate traditions have each solved half of the human learning problem and failed at the other half:

1. **Consumer Habit & Micro-Drill Systems (Duolingo):** Mastered **executive-function scaffolding**—answering *"Where am I? What is ahead? What will the next 3 minutes feel like? Am I winning?"* with zero pre-session decision fatigue, low typing activation energy, and compounding daily return habits (`CURR`). Yet when applied beyond atomic equivalence tasks (basic vocabulary, arithmetic, sight-reading, 2-move chess tactics), closed drills hit a **structural conceptual ceiling**: learners match surface cues without building causal schemas, explaining *why* in their own words, or repairing underlying prerequisite misconceptions.
2. **Socratic & Mastery Tutoring Engines (`mv97hub/aitutor-mvp`):** Mastered **epistemic rigor**—representing knowledge as a prerequisite/encompasses Directed Acyclic Graph (DAG), verifying observable `mastery_spec` claims across 11 pedagogical modalities (`worked_example`, `spot_the_flaw`, `case_study`, `socratic`, `teach_back`, `passage_ela`), tracking Bjork storage/retrieval decay ($SS_k, RS_k(t)$), and measuring longitudinal thinking skills (Graph 2) and Hake normalized learning gain ($g$). Yet on the learner-facing web surface today, this extraordinary engine is trapped behind **cold chat bubbles, blank `<textarea>` boxes, hidden progress structures, and multi-second LLM wait states**—creating high cognitive activation cost before curiosity can ignite.

> [!IMPORTANT]
> **The "Duolingo for Anything" Architectural Principle:** Never dumb down AI Tutor’s neuro-symbolic assessment into 4-option multiple-choice trivia, and never bolt raw XP leaderboards onto Socratic dialogue. Instead, wrap AI Tutor’s deep epistemic core inside **Duolingo’s 4-tier spatial journey shell** (Macro/Meso legibility), **4-rung intra-stage activation ladder** (warming up working memory on Rungs 1–3 *before* Rung 4 own-words synthesis), and **mastery-contingent habit loops** (where rewards attach strictly to forward DAG mastery, Bjork memory rescues, and cognitive biomarkers).

---

### 1.2 Why Duolingo Works: Three Empirically Validated Mechanisms

1. **Deterministic Journey Legibility (Killing the Branching Tree for the Winding Path):**
   - In May–November 2022, Duolingo retired its iconic branching Skill Tree in favor of a single S-curve **Winding Learning Path** (Munson, Yu, Rajgarhia & Noh, *Duolingo Blog*, May 6, 2022; Pajak, Feb 2, 2023). Telemetry revealed two fatal flaws in open skill trees: **choice paralysis** (learners staring at dozens of open circles and decaying skills unsure what to click) and **massed practice** (learners binge-grinding a single node from Crown 0 to 5, creating an illusion of competence with poor long-term retention, whereas only power users knew the manual *"waterfall/hover"* interleaving workaround).
   - Moving interleaving out of the UI and into the **path compiler** lets the interface present a clean 4-tier hierarchy: **Sections** with standardized 0–160 proficiency scores and *"Can-Do"* scope statements (Blanco, 2023; *Duolingo Score*, Oct 23, 2024) $\rightarrow$ **Sticky Color-Shifting Unit Headers** with upfront **Unit Guidebooks** $\rightarrow$ **Typed Stepping Stones** (*Star* concept rings, *Dumbbell* spaced retrieval, *Book/Radio* contextual stories, *Chest* rewards, *Trophy* unit reviews, and **`"JUMP HERE?"`** placement pills) $\rightarrow$ **Animated World Character Landmarks** anchoring spatial memory (Vahidsafa & Lenzo, Nov 10, 2022).
2. **The 3-Minute Micro-Loop & Intra-Lesson Activation-Energy Ladder:**
   - Opening a lesson on a blank text box triggers **cold-start executive freeze**. Duolingo structures every ~3-minute lesson (12–17 micro-interactions) up a strict cognitive-load ramp: **Rung 1** (*Multimodal Recognition*: tap-pairs, card picks) $\rightarrow$ **Rung 2** (*Receptive Word Bank*: bounded tile assembly) $\rightarrow$ **Rung 3** (*Scaffolded Cloze / Construction*) $\rightarrow$ **Rung 4** (*Free Production*, explicitly pre-badged as **`"Hard exercise"`**, which Duolingo A/B tests proved lowers error frustration and boosts completion pride).
   - Underneath, **Half-Life Regression** ($p = 2^{-\Delta / h}$, $\hat{h}_{\boldsymbol{\theta}}(\mathbf{x}) = 2^{\boldsymbol{\theta} \cdot \mathbf{x}}$; Settles & Meeder, ACL 2016) schedules spaced retrieval (+12% daily retention lift), while **Birdbrain** (40M+ parameter sequence model; Bicknell & Brust, Oct 2020; Settles, LaFlair & Hagiwara, 2020) dynamically adjusts exercise *format* as a difficulty knob to keep learners inside the **~80% Goldilocks Zone** (Vygotsky’s ZPD; Wilson et al., 2019, *Nature Communications*, *"The Eighty Five Percent Rule for Optimal Learning"*). Every check fires `<100ms` marimba/haptic bottom-sheet feedback (Ambrose Yu), and missed items cycle to the tail of the queue (**Mistake Redemption Loop**) so 100% of finished lessons end on competence (Kahneman’s Peak-End Rule).
3. **Markov `CURR` Compounding & Forgiving Habit Loops:**
   - Modeling users across mutually exclusive Markov states (*New, Current, Reactivated, Resurrected, At-Risk WAU/MAU, Dormant*), Duolingo’s growth team proved **CURR (Current User Retention Rate)** carries **~5x the compounding DAU leverage** of acquisition or resurrection; lifting CURR by +21% over four years cut core daily churn by >40% and drove 4.5x DAU growth past 50M+ DAU (Mazal & Gustafson, *Lenny’s Newsletter*, Feb 2023).
   - Across 600+ A/B tests, Streak PM Jackson Shuttleworth (*Lenny’s Podcast*, 2024) demonstrated that **Days 0–7 is the steepest fragility cliff**: simplifying onboarding to 1 modest daily goal (`"Commit to my goal"`), hiding secondary trackers (*Perfect Weeks*, *Streak Society*) until after Day 7, and expanding **Streak Freezes from 1 to 2** (+200,000 DAUs) prevented shame-churn. Pairing Streaks with **3 Tiered Daily Quests** (creating a psychological *"Daily Done Line"*), **Cooperative Friends Quests** (+22% daily completion on Friend Streaks; socially connected learners 5.6x more likely to finish a course), and **Sleeping, Recovering Bandit** notifications 23.5 hours post-session with a hard Day-7 silence stop-loss (Yancey & Settles, ACM KDD 2020) sustains multi-month habits without notification spam.

---

### 1.3 Where Duolingo Hits a Structural Ceiling—and What Backfires

Empirical literature and Duolingo’s own non-language expansions (*Math* Oct 2022, *Music* Oct 2023, *Max* 2023–2024, *Chess* June 2025, and the May–July 2025 *Energy* rollout) expose four failure modes that AI Tutor must explicitly engineer around:

1. **The Receptive-Drill & Reteaching Ceiling:** Controlled and systematic evaluations (**Loewen et al., 2019**, *Modern Language Journal*; **Shortt et al., 2021/2023**, *Computer Assisted Language Learning*, 35-study review) show strong vocabulary/recognition gains but weak productive transfer and mechanical drill fatigue. In *Duolingo Math* and *Chess* (~1500 Elo tactical ceiling), when a learner’s mental model is broken, serving 10 isomorphic drills cannot diagnose *which* causal link failed (**Diagnostic Blindness**). Even *Duolingo Max* bolts GPT-4 *Explain My Answer* and *Video Call with Lily* alongside the drill engine rather than connecting dialogue to a deterministic claim-and-prerequisite DAG.
2. **Goodhart’s Law & XP Farming:** **Hadi Mogavi et al. (ACM L@S 2022, *"When Gamification Spoils Your Learning"*)** documented widespread gamification misuse: unconstrained XP + zero-sum Leagues incentivize learners to speed-grind trivial Level-1 lessons to avoid leaderboard demotion rather than attempting difficult new units. **Hanus & Fox (2015, *Computers & Education*)** proved in a 16-week longitudinal RCT that mandatory relative leaderboards + badges *reduced* intrinsic motivation, satisfaction, and final exam scores compared to a non-gamified curriculum, whereas **Sailer & Homner (2020, *Educational Psychology Review* meta-analysis)** showed **cooperative/team quests and mastery narratives** yield positive cognitive ($g=0.49$) and motivational ($g=0.36$) gains.
3. **Mistake Anxiety (`Hearts`) & Meter Anxiety (`Energy`, 2025):** Deducting 1 of 5 Hearts per error punished productive struggle—Duolingo’s own data showed beginners were **2x more likely to run out of Hearts mid-lesson**, inducing risk aversion. Yet when Duolingo replaced Hearts in May–July 2025 with a **25-unit Energy battery** (spending 1 unit per exercise *even on correct answers*, refilling +1 to +5 on 5-in-a-row streaks), free learners hit mid-session walls after ~2–3 lessons, merely trading *mistake anxiety* for *meter/paywall anxiety*.
4. **Overjustification in Children & Teens:** **Deci, Koestner & Ryan (1999, *Psychological Bulletin*, meta-analysis of 128 studies)** established that expected task-contingent extrinsic tokens significantly erode free-choice intrinsic motivation—**and the undermining effect is significantly stronger in children and adolescents than in adults**. Crucially, **informational competence feedback** (tangible proof of growing skill and autonomous mastery) *increases* intrinsic motivation.

---

### 1.4 Architectural Comparison: Duolingo vs. AI Tutor Today vs. "Duolingo for Anything" Blueprint

| Dimension | Duolingo (2022–2025) | `aitutor-mvp` Web Today (`a406e3f`) | "Duolingo for Anything" Target Architecture |
| :--- | :--- | :--- | :--- |
| **Course Representation** | 4-tier S-curve Winding Path (*Sections $\rightarrow$ Sticky Unit + Guidebook $\rightarrow$ Typed Stones $\rightarrow$ Landmarks*) | Teleports straight from `ChildHome` into chat; flat `Topic 1..N` sidebar hidden on $\le 860\text{px}$ | **Winding DAG Path Hub** (`/learn/[studentId]/course/[courseId]`) with Sticky Unit Banners, zero-LLM **Unit Guidebooks**, & Typed Stones |
| **Placement & Skip-Ahead** | Initial placement + `"JUMP HERE?"` gateway pill on first stone of every locked unit | `CoursePlacementModal` on cold start only; jumps straight to chat without showing credited nodes | Cold-start DAG binary search ($\le 4$ probes) **plus** `"JUMP HERE?"` unit gateway stones animating credited DAG ancestors on the Path |
| **Intra-Lesson Flow** | ~3-min micro-loop; Rungs 1 $\rightarrow$ 4 activation ramp; honest/endowed top bar; `<100ms` check sheet | 85%+ plain `<textarea>` chat; progress bar frozen at `0%` across multi-substep blocks; 4–10s LLM lag between blocks | **Stage Studio**: Substep `KcRequirement` progress ticks, `<100ms` deterministic block openings, & 11 interactive Rung 1–4 Stage Cards |
| **Conceptual Depth Ceiling** | Closed equivalence checks; HLR/Birdbrain know *that* an item failed, not *which misconception* | **World-class backend**: 5 archetypes, observable `claims`, F4 router, Graph-2 8 skills & 4 biomarkers, Hake-$g$ exams | **Rungs 1–3 warm up working memory for Rung 4 `"Deep Thinking · Own Words"`**; zero-reveal Gold Crowns require independent Rung 3–4 mastery |
| **Mistakes & Pacing** | Punitive 5 Hearts $\rightarrow$ 2025 25-unit Energy cap (caps daily free learning) | Unlimited Socratic hints/reveals (`nudge` $\rightarrow$ `analogy` $\rightarrow$ `scaffold` $\rightarrow$ `reveal`), `dylan_fast_track` silent | **Zero Hearts, Zero Energy Caps**; celebrate **Bounce-Back (`hard_recovery_pass`)** & visible **⚡ Fast-Track** skips when acing hard blocks |
| **Retention & Social Loop** | Streaks (2 Freezes), 3 Daily Quests, Early Bird/Night Owl, 30-user XP Leagues + Friends Quests | Static star sum (`★`), 4 wide Explorer tiers, zero streaks, zero daily quests, dead trophy link | **Mastery Rhythm Streaks** (Days 1–7 clean + 2 Shields + Warmup Repair), **3 Cognitive Quests**, **Sleep-Consolidation Chests**, & **Parent Co-Pilot Celebrations** |

---

## 2. Forensic Audit of AI Tutor Web Today (`origin/main` `a406e3f`)

Every citation below has been verified directly against `/scratch/aitutor-mvp` at commit `a406e3f` and cross-checked against Kinder Desktop 1.6.3’s embedded `<webview>` architecture.

### 2.1 Root Cause Cluster A: Journey Blindness (*"You don't know what the journey is, what the stages are, where you are, or how you're doing"*)

1. **Straight-to-Chat Teleportation (Zero Course Overview Route):**
   - On `/learn/[studentId]`, clicking `Continue` in `ChildHome.tsx:60-75` immediately `POST`s `/kc/tutor/start` and pushes `/learn/${student.id}/course/${courseId}`. Starting a new course (`ChildHome.tsx:77-117`) runs `TutorPicker` $\rightarrow$ optional `CoursePlacementModal` $\rightarrow$ `launchCourseWithTutor`, teleporting straight to the same route.
   - Worse, `apps/web/app/learn/[studentId]/course/[courseId]/page.tsx:68-73` intercepts any visit lacking `?session=` or `?kc=`, immediately `POST`s `/kc/tutor/start`, and `redirect()`s into an active chat session (`KcTutor` $\rightarrow$ `KcLesson`). **A learner can never view a course map before or between lessons.**
2. **Authored Thematic Units Stripped on the Learner API:**
   - Course authors and the curriculum pipeline already organize components into thematic `KcBlueprintUnit` groups stored in `goal.blueprint.units` and exposed via `structure()` (`apps/api/app/kc.py:1211-1249`). However, `progress()` (`apps/api/app/kc.py:2978-3031`) flattens `units` into a single ungrouped component array, so `LearnQuestPanel.tsx:114-139` renders an undifferentiated `Topic 1, Topic 2, … Topic N` list with zero Unit headers or upfront Guidebooks.
3. **The `"Locked" -> "Up Next"` Overwrite Bug & Exiled Frontier Signals:**
   - In `apps/web/components/learn/LearnQuestPanel.tsx:116-124`, the quest trail executes:
     ```tsx
     const label = displayChildStatus(unit.child_status, unit.status, unit.mastery);
     const selectable = label === "Locked" ? "Up Next" : label;
     ```
     and renders an enabled `<button type="button" onClick={() => onOpenTopic(unit.id)}>` on every row. Even though `progress()` (`kc.py:2873, 2900`) and `child_status_label()` (`learn_stars.py:28-38`) compute `"Locked"` whenever prerequisites are unfinished, the UI overwrites **every locked future component** to `"Up Next"`, erasing prerequisite structure!
   - Simultaneously, remedial `patch` components are filtered out (`LearnQuestPanel.tsx:98`), F4’s 3-role frontier cards (`fastest`, `patch`, `stretch` in `kc.py:2757-2802`) are gated behind `!learnMode` (`KcTutor.tsx:609-619`), and on viewports $\le 860\text{px}$ or `/learn-mobile`, `LearnQuestPanel` is hidden via `display: none` (`apps/web/app/globals.css:5917-5928`, `LearnMobileTutor.tsx:36`).
4. **Critical Cross-Repo Collision with Kinder 1.6.3’s Embedded `<webview>` Fence:**
   - `ChildHome.tsx:144-146` links `"Detailed progress"` to `/kc-progress?student=${student.id}` (the *only* place in `apps/web` that renders the DAG `KcNetwork.tsx`, Graph-2 `SkillRadar.tsx`, block breakdowns, and the link to Blind Pre/Post `/exam` at `KcCourseProgress.tsx:286-299`).
   - Under Kinder Desktop 1.6.3 (`docs/architecture/kinder-1.6.3-architecture.md:72-79`), the hardened `persist:kinder-tutor` `<webview>` **strictly restricts navigation and RSC fetches to `/learn/<studentId>` and `/learn/<studentId>/*`**—cancelling and snapping back any navigation to `/kc-progress` or `/learn`! Consequently, in Kinder Desktop (and for any child who misses the tiny `"Detailed progress"` link on web), **Pre/Post Blind Exams, Hake gain $g$, SkillRadar, and course DAG progress are 100% unreachable.**
5. **Intra-Stage `0%` Progress-Bar Freeze & Exposed Developer Chrome:**
   - In `KcTutor.tsx:692-720`, `!learnMode` renders `<BlockProgressBanner />` (`749-783`) with block pills and `session.active_substep_label`, whereas `learnMode` renders only `Step {k} of {N}` and `session.completion_pct` (`round(100 * completed / total)`, `kc.py:3349`). Inside multi-substep blocks (`worked_example`, `case_study`, `socratic`, `passage_ela`, `teach_back`), a child can work across **4–8 turns while the bar stays frozen at `0%`**. `/learn-mobile` (`LearnMobileTutor.tsx:79-96`) has no step bar at all.
   - Meanwhile, `LearnCourseBar` (`LearnQuestPanel.tsx:65-73`) exposes a raw **`Debug`** button to children, and `apps/web/app/learn/[studentId]/course/[courseId]/page.tsx:74-81` pays two extra API calls (`/kc/tutor/variables` and `/kc/sessions/${session.id}`) on every single child page refresh just to populate that developer drawer.
6. **Flattened Mastery Quality:**
   - `displayChildStatus()` (`apps/web/lib/learn.ts:132-141`) rightly hides the harsh word `"fragile"` from children, mapping it to `"Completed"`. However, because `"Completed"` (finished via reveals/scaffolds) and `"Mastered"` (`known` with zero reveals, earning `+15` `star_crown` in `learn_stars.py:47-51`) look nearly identical (`✓` checkmark in `LearnQuestPanel.tsx:125`), learners have no visual **Silver Guided vs. Gold Independent Crown** incentive to revisit assisted topics.

---

### 2.2 Root Cause Cluster B: Cold-Chat Fatigue & Inter-Block Latency (*"Feels like schoolwork... easy to get sidetracked"*)

1. **85%+ Freeform `<textarea>` Typing Burden & Unused `ChoiceWidget` Modes:**
   - `ChoiceWidget` (`apps/web/components/LessonBlocks.tsx:31-160`) *already* implements four interaction modes—`single` (radio), `multi` (checkboxes), `order` (reorderable step list), and `flaw` (spot-the-flaw picker)—plus an inline `explain: boolean` (`"Why?"`) field!
   - Yet `quizFor()` (`apps/web/lib/learn-mobile.ts:49-56`) hardcodes `type: "single", explain: false`, and `block_uses_choice_widget()` / `on_screen_choice()` (`apps/api/app/kc_prompt.py:542-616`) **only emit `session.choice` on 2 substeps across the entire platform**: `mcq:choice` and `case_study:predict`. Every other block and substep drops the child onto a blank `<textarea placeholder="Message">` (`KcLesson.tsx:415-433`).
2. **11 Rich Pedagogical Schemas Flattened into Plain `<p>` Chat Bubbles:**
   - `BLOCK_DATA_SCHEMAS` (`apps/api/app/block_catalog.py:311-431`) stores structured JSON per modality: `worked_example` (`problem_statement`, `steps[]`, `faded_step_index`, `solo_problem`), `spot_the_flaw` (`rookie_work`, `corrected_version`), `case_study` (`case_a`, `case_b`, `prediction_prompt`), `curiosity` (`phenomenon_hook`, `wonder_branches`), `explanation` (`topics[]` with `key_points` & `examples_or_analogies`), and `passage_ela` (`passage_title`, `passage_genre`, `passage_text` up to 4,000 chars, `verbatim_evidence_quotes`).
   - `KcLesson.tsx:290-308` renders *all* of them as `<div className="bubble assistant"><p>{message.content}</p></div>`—forcing children to read unformatted prose walls, scroll back up to re-read passages, and manually re-type verbatim literary quotes!
3. **Mandatory `summary_check` Drag + Double-LLM Inter-Block Latency (`4–10s` Dead Air):**
   - `_with_summary_check()` (`kc_prompt.py:333-401`) appends `"summary_check"` to almost every block (`topic_goal`, `mcq`, `case_study`, `socratic`, `curiosity`, `worked_example`, `spot_the_flaw`, `teach_back`, `retrieval_check`). After the learner *already passed* the block’s cognitive task, they must wait for a summary reply and click `"No final questions — let's continue!"` (`KcLesson.tsx:381-383`, `block_score.py:373-374`).
   - Mechanically, when `apply_decision()` (`apps/api/app/kc.py:4886, 4951-4953`) advances `session.step = resolution.next_step`, it saves the closing assistant message on the *old* `step=index`. Because the new `session.step` (`index + 1`) has zero assistant messages, `_needs_speech()` (`kc.py:3265-3269`) returns `True`. After `router.refresh()`, `KcLesson.tsx:134-179` displays `"Tutor is thinking…"` (`line 355`) and fires a **second sequential blocking LLM call** (`POST /api/kc/tutor/speak` $\rightarrow$ `generateText` in `apps/web/app/api/kc/tutor/speak/route.ts:122-128`) followed by a second `router.refresh()`—burning 4–10 seconds and extra tokens just to read aloud a block whose authored stimulus already sits in Postgres!
4. **Silent Fast-Tracks, Broken Trophy Link & Missing Habit Architecture:**
   - When F4’s Dylan Rule (`select_next_block()` in `kc_loop.py:3275-3339`) skips redundant lower-demand blocks (`outcome: "fast_tracked"`), the UI neither celebrates the skip nor awards block stars (`learn_stars.py:44` only counts `completed_blocks`, penalizing fast-tracked genius!).
   - At course completion, `KcLesson.tsx:344-346` renders `<a href={homeHref}>Course complete! View my trophy card →</a>`, routing back to `/learn/[studentId]` where **no trophy card exists**. And across both `apps/api` and `apps/web`, zero daily quest, streak, freeze shield, or sleep-spacing chest tables exist.

---

### 2.3 The Hidden Backend Goldmine Already Live in `apps/api`

The decisive advantage for `mv97hub/aitutor-mvp` is that **we do not need to invent fake gamification metrics**. Eight production-grade neuro-symbolic subsystems already persist rich, deterministic truth in Postgres:

| Existing Backend Subsystem | Verified Code Location (`apps/api/app/`) | What It Already Computes Today | Engagement Surface It Directly Powers |
| :--- | :--- | :--- | :--- |
| **1. Course DAG + Blueprint Units** | `models.py:970-1041` (`KcNode`, `KcEdge`), `kc.py:1211-1249` (`structure`), `kc_placement.py:458-553` (`build_course_dag`) | Thematic `KcBlueprintUnit` groupings, Kahn topological `depth_by_id`, `prerequisite_of` ($w=1.0$) & `encompasses` ($w=0.25$) credit (`_bump_encompassed`, `kc.py:3196-3206`) | **Layer A Winding S-Curve Path**, Sticky Unit Headers, Lock tooltips, & Encompasses auto-credit animations |
| **2. `mastery_spec` & 11 Block Schemas** | `block_catalog.py:311-465`, `mastery.py:48-59`, `kc.py:2889-2895` (`core_truth`, `outline`) | 5 component archetypes, observable `claims`, `target_level` (`0..3`), `core_truth`, & typed `BLOCK_DATA_SCHEMAS` | **Zero-LLM Unit Guidebooks**, **11 Interactive Stage Cards**, & Rung-4 Mastery Gates |
| **3. `freeze_requirements` Scoring v2** | `models.py:1239-1288` (`KcVisit`, `KcRequirement`), `block_score.py:174-310, 552-630`, `kc.py:1366-1467` | Per-substep `independent` / `assisted` / `participated` observations, `first_try_block()`, `remember_tutor_disclosures()` anti-spoiler caps, & `eliminated_choices` | **Honest Segmented Substep Progress Bar**, First-Try Lightning Combos, & **Silver (Guided) vs. Gold (Independent) Crowns** |
| **4. F4 Dynamic Block Router & 3 Cards** | `kc_loop.py:3221-3362` (`select_next_block`), `kc.py:2726-2802` (`progress().cards`) | `dylan_fast_track`, `modality_pivot` (via `block_affinity`), `broken_kc_redirect`, & `fastest` / `patch` / `stretch` frontier cards | **⚡ Fast-Track Warp Banner**, **Foundation Boost Side-Stones**, & Stretch Boss Stones |
| **5. F5 Placement & Bjork Decay** | `kc_placement.py:71-164, 347-450, 729-1031`, `kc.py:2903-2910, 3029-3030` | $\le 4$-probe DAG median search (`surmise` $SS_k=0.75$), hint-weighted $SS_k \in \{1.00, 0.70, 0.45\}$, $RS_k(t) = e^{-\text{days}/(7 \cdot SS_k)}$, `RS_k < 0.65` warmups ($SS_k \leftarrow 1.8 SS_k + 0.5$) | **`"JUMP HERE?"` Unit Skip Pills**, **Dumbbell Memory-Boost Stones**, **Bronze Daily Quest**, & **Anti-XP-Farming Gate** |
| **6. Graph 2 Skills & 4 Biomarkers** | `models.py:1716-1831`, `graph2/signals.py:36-54, 465-515`, `state.py:91-102, 358-370`, `judge.py:250-257` | 8 EMA thinking skills (`SkillRadar` + verbatim child quotes) & 4 biomarkers: `own_words_pass` (<0.20 3-gram overlap), `hard_recovery_pass`, `on_topic_inquiry_before_known`, `multi_perspective_synthesis` | **Gold Daily Quests**, **Bounce-Back Badges**, Post-Stage **Skill Radar Delta**, & **Course Trophy Card** |
| **7. F2 Quarantined Blind Pre/Post** | `models.py:1833-1906` (`BlindExam`, `BlindExamAttempt`), `blind_evaluator.py:45-69` | AST-quarantined Form A/B 10-item exams (`scenario_mcq`, `misconception_trap`, `short_transfer`) & Hake gain $g = \frac{\text{post}-\text{pre}}{\max(1-\text{pre}, 0.05)}$ | **Course Entry Pre-Check Stone** & **Summit Trophy Gate** proving real learning transfer |
| **8. F6 Active Parent Co-Pilot** | `models.py:1908-1978` (`ParentSessionDigest`, `TeacherShareToken`), `parent_copilot.py:42-84, 185-841` | 5 `trajectory_state` badges, 3 Dinner-Table Talking Points, 1-click Parent Policy Locks, & SHA-256 `/teacher/share/{token}` | **Real-World Dinner-Table Milestone Celebrations** & Household Co-Op Quests |


---

## 3. Product Architecture: The Four Engagement Layers to Build

### 3.0 End-to-End Learner Journey Architecture (Kinder `<webview>` & Mobile Safe)

To maintain **100% compatibility with Kinder Desktop 1.6.3’s embedded learner fence** (`persist:kinder-tutor`, which allows document/RSC loads *only* under `/learn/<studentId>` and `/learn/<studentId>/*` and denies `/kc-progress`, `/learn`, and `/parent`), every learner-facing journey, trophy, skill radar, guidebook, and exam surface lives cleanly inside `/learn/[studentId]/*` (mirrored in `/learn-mobile/[studentId]/*`):

```mermaid
flowchart TD
  HOME["Learner Home (/learn/studentId) - Daily Quests, Rhythm Pill, Course Cards"]
  PLACE["Cold-Start Placement Modal (Up to 4 DAG Median Probes)"]
  PATH["Winding Course Path Hub (/learn/studentId/course/courseId) - Sticky Unit Header, Guidebooks, Typed Stones"]
  GUIDE["Zero-LLM Unit Guidebook Drawer (Core Truths, Claims, Worked Steps, Common Traps)"]
  PRE["Optional Entry Pre-Check (/learn/studentId/course/courseId/exam?phase=pre)"]
  WARMUP["90-Sec Dumbbell Warmup Sprint (Inline Modal on Path when RS_k < 0.65)"]
  STUDIO["3-5 Min Stage Studio (/learn/studentId/course/courseId/stage/kcId) - Rung 1-4 Cards + Requirement Ticks"]
  CELEB["3-Beat Post-Stage Cascade (Crown + Quote + Quests + Rhythm Flame)"]
  POST["Summit Trophy Challenge (/learn/studentId/course/courseId/exam?phase=post)"]
  TROPHY["Course Trophy & SkillRadar Drawer (Hake Gain g + 8 Thinking Skills + Quotes)"]
  PARENT["Parent Co-Pilot Digest (/parent) - Dinner-Table Celebration Prompt"]

  HOME -->|"New Course (>=4 topics)"| PLACE
  PLACE -->|"Animates Credited Stones"| PATH
  HOME -->|"Continue / Open Course"| PATH
  PATH -->|"Tap Unit Guidebook"| GUIDE
  PATH -->|"Tap Entry Gate"| PRE
  PRE --> PATH
  PATH -->|"Tap Pulsing Dumbbell Stone"| WARMUP
  WARMUP -->|"SS_k <- 1.8*SS_k + 0.5"| PATH
  PATH -->|"Tap Active / Silver / Unlocked Stone"| STUDIO
  STUDIO -->|"Stage Complete"| CELEB
  CELEB -->|"Next Stone Animation"| PATH
  PATH -->|"All Target Stones Settled"| POST
  POST -->|"Computes Hake Gain g"| TROPHY
  CELEB -.->|"Milestone Trigger (F6)"| PARENT
  TROPHY -.->|"Course Summit Trigger (F6)"| PARENT
```

---

### 3.1 Layer A: The Winding Course Path, Sticky Unit Guidebooks & Mastery Crowns

Layer A eliminates cold-chat teleportation by turning `/learn/[studentId]/course/[courseId]` into an inviting, spatially memorable **Winding Course Path Hub** compiled deterministically from the existing course DAG.

#### 1. 4-Tier Visual Hierarchy on the Course Path
1. **Tier 1 — Course Mastery Header & Inline Trophy/Radar Drawer:**
   - Displays Course Title, **Course Mastery Score (`0–100`)**, Crown tally (`{crowns}/{total} Gold Crowns`), active `TutorAvatar` chip, and an inline **"My Skills & Trophy"** button that opens `CourseTrophyDrawer` (`SkillRadar.tsx` + `accomplishments` + Hake-$g$ badge) *without* leaving `/learn/[studentId]/course/[courseId]`.
   - When Kinder Desktop embeds `/learn/<studentId>`, `ChildHome` hides the `"Switch learner"` link (`basePath` / single-learner query or referrer check) so children never hit a blocked `/learn` snap-back.
2. **Tier 2 — Sticky Color-Shifting Unit Banner + Zero-LLM Unit Guidebooks:**
   - `progress()` (`apps/api/app/kc.py:2978`) is extended with `unit_groups`, merging `structure()` (`kc.py:1211-1249`, `goal.blueprint.units`) with `build_course_dag()` (`kc_placement.py:458-553`) topological depth ordering. Courses without `blueprint.units` automatically bucket into clean topological chapters of 4–6 components (`Unit 1: Foundations`, `Unit 2: Core Mechanisms`, `Unit 3: Synthesis`).
   - As the learner scrolls the S-curve, a **sticky color-themed Unit Header** pins to the top (`Unit 2 of 4 · How Supply & Demand Shift Prices`) with a prominent **`📖 Guidebook`** button.
   - **Zero-LLM Unit Guidebook Drawer (`UnitGuidebookDrawer.tsx`):** Assembled deterministically at API serialization time from authored metadata already in Postgres—**zero LLM cost, zero latency, zero answer spoilers**:
     - *"What You'll Be Able To Do"* $\leftarrow$ component `mastery_spec.claims[].statement` (`block_catalog.py:437-465`).
     - *"Core Ideas"* $\leftarrow$ `node.core_truth` / `explanation.topics[].key_points` (unlocked progressively or previewed cleanly).
     - *"Step-by-Step Pattern"* $\leftarrow$ non-faded steps of any `worked_example` in the unit (`steps` excluding `solo_expected_answer`).
     - *"Watch Out For Common Traps"* $\leftarrow$ `node.misconceptions[].wrong_move` (reframed as *"Common myth to test"* without revealing `corrected_version`).
3. **Tier 3 — Typed Stepping Stones on a Deterministic S-Curve:**
   - Every node on the winding SVG/CSS grid track wears a distinct silhouette, ring progress indicator (`completed_blocks / total_blocks`), and **3-Tier Mastery Crown**:
     - **Concept Stone (`★` Star Icon):** Standard target component (`!patch && kc_type != "synthesis"`).
       - *Locked:* Calm slate stone + lock icon (`LearnQuestPanel.tsx:117` bug fixed!). Tapping shows a friendly popover: *"Unlocks after finishing **{prerequisite_titles}**"*.
       - *Active Frontier (`fastest` card in `progress.cards`):* Pulsing primary ring with floating **`START`** or **`CONTINUE (Step 2/4)`** pill and the learner’s `TutorAvatar` standing right beside the stone.
       - *Silver Guided Crown (`status == "completed" && mastery == "fragile"` or `revealed_blocks_count > 0`):* Shimmering Silver Crown + encouraging popover: *"Guided Pass! Replay solo anytime to upgrade to a Gold Crown (+15 ★)"*.
       - *Gold Independent Crown (`status == "completed" && mastery == "known" && revealed_blocks_count == 0`):* Radiant Gold Crown (`star_crown` in `learn_stars.py:47-51`). When live `RS_k(t) >= 0.85`, wears a subtle sparkle halo.
     - **Dumbbell Memory-Boost Stone (`🏋️` Dynamic Spaced-Retrieval Node):** Materializes automatically beside the active frontier whenever `warmups.length > 0` (`RS_k(t) < 0.65`, `kc.py:2905-2910, 3029`). Tapping opens a crisp 90-second multi-card sprint (`MemoryWarmupSprintModal`, cycling through *all* due `warmups[]` rather than just `warmups[0]`) and animates the rescued stone’s freshness bar jumping back to `100%` ($SS_k \leftarrow 1.8 \cdot SS_k + 0.5$).
     - **Foundation Boost Side-Stone (`🧩` Remedial Patch Node):** Whenever F4’s `progress.cards` (`kc.py:2770-2784`) surfaces a `role == "patch"` component (e.g., from `broken_kc_redirect`), it renders as a warm side-stepping stone tethered to the active stone (*"2-Min Foundation Boost: {patch.title}"*) instead of being silently hidden (`LearnQuestPanel.tsx:98`).
     - **Synthesis Boss Stone (`⚡` Capstone Node):** Components with `kc_type == "synthesis"` or `normative_synthesis` archetype (`kc.py:2785-2802`), visually badged as the end-of-unit Boss Challenge.
     - **`"JUMP HERE?"` Unit Skip Gateway Pill:** Rendered on the first stone of every locked future Unit (`unit_index >= 1`). Tapping launches a unit-scoped F5 placement check ($\le 3$ probes drawn from that unit’s DAG prerequisites); passing triggers a **domino Gold/Silver credit cascade animation** down the skipped stones on the Path!
     - **Entry Pre-Check Gate & Summit Trophy Gate:** At the top of Unit 1 sits an optional **"3-Min Baseline Check"** stone (`/exam?phase=pre`); at the foot of the final Unit sits the **"Course Summit Trophy Gate"** (`/exam?phase=post`), turning orphaned F2 Blind Exams into the dramatic climax of every course.

---

### 3.2 Layer B: The 3–5 Minute Stage Studio & Activation-Energy Ladder

When a learner taps a stone on the Path, `/learn/[studentId]/course/[courseId]/stage/[kcId]` opens the **Stage Studio**—replacing the endless scrolling chat log with a focused, tactile card workspace where Socratic chat is the *responsive coach*, not a wall of prose.

#### 1. Substep-Granular Progress Bar & Intra-Stage Momentum
- **Fixing the `0%` Progress-Bar Freeze:** Instead of computing `round(100 * completed_blocks / total_blocks)` (`kc.py:3349`), `session_out()` exposes `stage_ticks`:
  $$\text{Progress \%} = \text{round}\!\left(100 \times \frac{\text{sealed\_requirements} + \text{endowed\_engage\_tick}}{\text{total\_stage\_requirements} + 1}\right)$$
  Every substep requirement sealed in `KcVisit` / `KcRequirement` (`block_score.py:174-265`—e.g., `predict` $\rightarrow$ `rule` $\rightarrow$ `transfer` in `case_study`, or `central_idea` $\rightarrow$ `cite_evidence` $\rightarrow$ `craft_or_inference` in `passage_ela`) visibly advances a **segmented top progress bar** with honest tick marks (avoiding Growth.Design’s deceptive stalling curve while preserving Nunes & Drèze’s endowed-progress momentum on Block 0 engagement).
- **Intra-Stage Momentum Cues:**
  - **First-Try Combo Pill (`⚡ 3 First-Try Streak`):** Flashes gold at 2, 3, and 5 consecutive `independent` first-try substep passes without interrupting flow.
  - **Bounce-Back Celebration (`🛡️ Tough Recovery!`):** Fires whenever a learner struggles on an early substep (`attempts >= 2` or hint) and then nails a harder downstream substep unaided (`hard_recovery_pass`, `graph2/signals.py:486-499`)—explicitly rewarding *productive struggle* instead of punishing mistakes.
- **Zero Dev Clutter:** Strip the `Debug` button from `LearnCourseBar` (`LearnQuestPanel.tsx:65-73`) and guard `/kc/tutor/variables` + `/kc/sessions/{id}` SSR fetches (`page.tsx:74-81`) behind creator/workbench mode only.

#### 2. Eliminating `"Tutor is thinking…"` Lag & Mandatory `summary_check` Drag

```mermaid
sequenceDiagram
  participant L as Learner (Stage Studio)
  participant W as Next.js Web (/api/kc/tutor/*)
  participant A as FastAPI (kc.py / kc_loop.py)
  participant M as LLM Provider

  Note over L,A: BEFORE (Today at a406e3f): 2 Extra Turns + 2 Sequential LLM Calls (4-10s Lag)
  L->>W: Submits final substep answer
  W->>M: LLM Call 1 (grades substep + writes summary_check question)
  L->>W: Forced click: "No final questions - let's continue!"
  W->>M: LLM Call 2 (acknowledges summary_check, advances step)
  L->>W: Auto-POST /api/kc/tutor/speak ("Tutor is thinking...")
  W->>M: LLM Call 3 (reads next block aloud)

  Note over L,A: AFTER (Stage Studio Architecture): <100ms Deterministic Card Transition
  L->>W: Taps Check on Block k
  W->>A: POST /turn -> LLM grades answer -> POST /decision
  A-->>W: Seals Block k + seeds static Block k+1 card & opening (<10ms)
  W-->>L: Instant <100ms Green Check Sheet ("Continue" or opt-in "Ask a Question?")
  L->>L: Taps "Continue" -> Block k+1 Interactive Card renders in 0ms!
```

- **Opt-In Curiosity Instead of Mandatory `summary_check`:** Remove automatic `_with_summary_check()` (`kc_prompt.py:333-401`) from assessment blocks in `scoring_version >= 2` (or auto-complete `summary_check` unless clicked). When a learner passes a block’s final requirement, slide up the **Green Check Bottom Sheet** with primary CTA **`Continue →`** (0ms transition to the next block!) and secondary ghost chip **`💬 Ask {tutor.name} a question about this`** (opening a bounded 1–2 turn curiosity exchange if the child genuinely wants deeper nuance).
- **Deterministic `<100ms` Block Openings (`active_block_card`):**
  - Extend `session_out()` (`kc.py:3462`) with a **strictly sanitized `active_block_card`** payload projecting only learner-safe stimulus fields from `block.data` (stripping `solo_expected_answer`, `flaw_description`, `underlying_misconception`, `corrected_version`, `expected_fact`, `expected_why_rationale`, `expected_central_idea`, `distractor_detail`, `verbatim_evidence_quotes`, `expected_analysis`, `target_synthesis`, `invariant_principle`, `transfer_expected`).
  - For the **10 static block types** (`mode != "dynamic"`), `open_session()` (`kc.py:3522`) and `apply_decision()` (`kc.py:4886`) deterministically seed the concise tutor lead-in via `record_speech()` (`kc.py:5210`, running `remember_tutor_disclosures` as usual) so `session.needs_speech` is immediately `False`!
  - Only `mcq` with `mode == "dynamic"` requires `/api/kc/tutor/speak`—and the client prefetches it in the background while the learner is viewing the prior block’s Check Sheet.

#### 3. The 4-Rung Activation-Energy Ladder Across All 11 Pedagogical Modalities

> [!TIP]
> **Why Format-Scaffolding Protects Rigor (Cognitive Load Theory):** Sweller’s Cognitive Load Theory distinguishes *extraneous load* (staring at an empty box wondering how to format an answer, re-typing a 25-word quote from a passage, scrolling back to compare Case A and Case B) from *germane load* (constructing a causal explanation or spotting a logical flaw). Our 4-Rung Stage Cards eliminate extraneous UI friction on Rungs 1–3 so 100% of the child’s working memory is saved for **Rung 4 Own-Words Synthesis**.

| Rung | Block Type (`block_catalog.py`) | New Stage Studio Component (`apps/web/components/learn/blocks/`) | Interactive Mechanics & `ChoiceWidget` / Backend Wiring |
| :--- | :--- | :--- | :--- |
| **Rung 1: Zero-Typing Hook & Encoding** | `curiosity` | `PhenomenonHookCard.tsx` | Spotlight card rendering `phenomenon_hook` + `prediction_question` with clickable hypothesis pills (`wonder_branches` + generated intuitive guesses via `on_screen_choice`) plus an optional *"My own hunch…"* chip. |
| **Rung 1: Chunked Encoding** | `explanation` | `InteractiveConceptDeck.tsx` | Replaces long chat paragraphs with stepped micro-cards (`Topic 1 of K`, markdown + math formatting, expandable *"Analogy / Example"* pill from `examples_or_analogies`, highlighted `key_points`) and 1-tap `Got it →` / `Explain differently`. |
| **Rung 2: Structured Selection** | `mcq` | `ChoiceWidget` (upgraded in `LessonBlocks.tsx` + `quizFor` in `learn-mobile.ts:49`) | Unlocks `single` & `multi` modes; crosses out `eliminated_choices` (`kc.py:1428-1447`) with a subtle strike-through badge on retry; enables `explain: true` inline `"Why?"` box when `confirm_why_on_correct == "always"` or retry. |
| **Rung 2: Contrast & Prediction** | `case_study` (`predict` $\rightarrow$ `contrast_and_rule`) | `CaseContrastSplitCard.tsx` | Side-by-side visual **Case A vs. Case B** comparison cards pinned above the interaction zone. `predict` is a 1-tap card pick; `contrast_and_rule` highlights the diff and prompts for the underlying rule. |
| **Rung 2 $\rightarrow$ 4: Tactile Textual Scholarship** | `passage_ela` | `SplitPassageReader.tsx` | Persistent scrollable reader pane (`passage_title`, `passage_genre` pill, numbered paragraphs/sentences). **Substep 1 (`central_idea`):** structured choice/short claim. **Substep 2 (`cite_evidence`):** **Tap-to-Cite Highlighter**—tapping any sentence in `passage_text` highlights it in gold and populates the quote slot (eliminating tedious re-typing while still grading genuine evidence selection!). **Substep 3 (`craft_or_inference`):** Rung-4 analytical synthesis. |
| **Rung 3: Faded Scaffolding** | `worked_example` | `FadedStepsWorkbench.tsx` | Displays `problem_statement` and numbered `steps[0..n]` cards. Step `faded_step_index` renders as an interactive blank slot (inline step entry on Try 1; `ChoiceWidget` `order` / tile scaffold on Try 2), then flips cleanly to the `solo_problem` card (`solo_solve`). |
| **Rung 3: Diagnostic Critique** | `spot_the_flaw` | `RookieWorkInspectorCard.tsx` | Renders `rookie_work` on styled grid/notebook lines. **Part 1 (`identify`):** Learner taps the exact line/claim where the rookie went wrong (`ChoiceWidget` `flaw` mode!). **Part 2 (`repair`):** Short targeted input *"Fix that step & explain why"*. |
| **Rung 3: Active Recall** | `retrieval_check` | `FlashRecallCard.tsx` | Clean cue card (`recall_prompt`) $\rightarrow$ crisp recall input $\rightarrow$ card flip into `elaborative_why_prompt` (*"Why does that rule hold?"*). |
| **Rung 4: Deep Own-Words Synthesis** | `teach_back`, `socratic`, `topic_goal`, `case_study:transfer` | `PeerPersonaCard.tsx` & `SocraticSynthesisCard.tsx` | **Explicit Top Badge:** **`🧠 Deep Thinking · Own Words (+Mastery Bonus)`**. In `teach_back`, renders a friendly confused-peer persona card (`peer_persona_prompt`) with live **Concept Check Pills** (`required_concepts[]` lighting up client-side as the child weaves each term into their own sentence, while backend `three_gram_overlap < 0.20` enforces authentic `own_words_pass`!). Optional sentence-starter chips (*"The key difference is…"* / *"If we changed X, then…"*) overcome blank-box paralysis without spoiling causal logic. |

#### 4. Celebrating `dylan_fast_track` & The 3-Beat Post-Stage Celebration Cascade
- **Visible `dylan_fast_track` Warp (`kc_loop.py:3338`):** Expose `last_pivot_reason` and `fast_tracked_count` in `session_out()`. When a learner aces a `HIGH_DEMAND_BLOCKS` step cleanly on Try 1 and skips $N$ redundant `LOWER_DEMAND_BLOCKS`, trigger an electric **`⚡ Fast-Tracked! You proved independent mastery—skipping {N} basic step(s)!`** banner and credit full `STAR_PER_BLOCK` (`+10 ★` per fast-tracked block in `learn_stars.py:44` so mastery is rewarded, never penalized with fewer stars!).
- **3-Beat Post-Stage Celebration Modal (`StageCelebrationModal.tsx`):**
  1. **Beat 1 — Mastery & Verbatim Proof:** Crown earned (*Gold Independent Crown* vs. *Silver Guided Crown*), Star breakdown (`+Block ★`, `+First-Try ★`, `+Zero-Reveal Crown ★`), `SkillEndCardView` (`SkillEndCard.tsx` showing $\le 3$ thinking skills + the child’s own verbatim quote!), and a live-updating mini `SkillRadar` pulse once `runPostCloseJudge` (`answer/route.ts:336-340`) completes.
  2. **Beat 2 — Daily Quests & Mastery Rhythm:** Animated Bronze/Silver/Gold Quest bars filling + Rhythm Streak flame ignition (if first qualifying completion today).
  3. **Beat 3 — Path Return or Course Summit Trophy:** 1-tap `Continue on Path →` (scrolling the Winding Path smoothly from the newly crowned stone to the next pulsing stone), OR—when `course_complete` is true—launching the **Course Summit Trophy Card** (`CourseTrophyModal.tsx` with full `SkillRadar`, total Crowns, verbatim highlight reel, and a glowing CTA to unlock the **Verified Hake-Gain Seal** via `/exam?phase=post`!).

---

### 3.3 Layer C: The Mastery-Aligned DAU/WAU Habit Engine

Layer C adapts Duolingo’s proven `CURR` compounding machinery (`#51`) while structurally rewiring every reward faucet to **epistemic progress** rather than raw drill volume.

```mermaid
stateDiagram-v2
  [*] --> New: First Stage / Warmup
  New --> Current_D1_D6: Returns Next Day (Clean 1-Goal UI)
  Current_D1_D6 --> Habitual_CURR: Hits Day-7 Rhythm Milestone (Unlocks Badges & Sleep Chests)
  Habitual_CURR --> Habitual_CURR: Completes >=1 Cognitive Unit / Day
  Habitual_CURR --> Shielded: Misses 1-2 Days (Auto-Consumes Freeze Shield, Zero Shame)
  Shielded --> Habitual_CURR: Resumes Next Day
  Habitual_CURR --> At_Risk_Repair: Shield Depleted (48h Window)
  At_Risk_Repair --> Habitual_CURR: Clears 2 Due RS_k < 0.65 Warmups (Warmup Repair)
  At_Risk_Repair --> Dormant: >7 Days Inactive (Hard Day-7 Reminder Stop-Loss)
  Dormant --> Resurrected: Returns via Curiosity Hook / Parent Co-Pilot Nudge
  Resurrected --> Habitual_CURR: Completes 1 Welcome-Back Warmup
```

1. **Markov Lifecycle Telemetry (`CURR` North Star):**
   - Daily rollup classifies active real students (`not is_harness_student_or_session`) into `{new, current, at_risk_wau, reactivated, resurrected, dormant}` based on **Mastery-Qualified Active Days** ($\ge 1$ completed Bjork warmup, $\ge 2$ sealed `KcRequirement` ticks, or $\ge 1$ closed Component/Blind Exam).
2. **Forgiving "Mastery Rhythm" Streaks (`MasteryRhythmPill.tsx`):**
   - **Days 1–7 Simplicity Rule (Shuttleworth 600-Experiment Finding):** During Days 1–6, learners see **one calm daily goal** (*"Complete 1 stage or memory boost today · ~4 min"*, onboarded with `"Commit to my rhythm"`). Secondary chrome (Monthly Badges, Sleep Chests, Rhythm Milestones) stays hidden until **Day 7** locks in the habit!
   - **2 Auto-Equipped Freeze Shields + Warmup Repair:** Every learner starts with **2 Freeze Shields** (max 2 equipped; refilled with earned Mastery Sparks—never paywalled). If a child misses a day after shields hit 0, a 48-hour **"Repair Rhythm via 2 Memory Warmups"** lifeline turns streak recovery into spaced retrieval rather than rage-quit shame.
3. **3 Tiered Daily Quests & The Psychological "Daily Done Line" (`DailyQuestsStrip.tsx`):**
   - Generated deterministically per local calendar day (`student_timezone`) across three cognitive tiers:
     - **🥉 Bronze Quest (Activation, ~90s–2m, `+1 Quest Pt`, `+10 Sparks`):** *Wake Up Memory* — Complete 1 due Bjork warmup (`RS_k < 0.65`) OR finish 1 Rung 1–2 block.
     - **🥈 Silver Quest (Forward Mastery, ~4–6m, `+2 Quest Pts`, `+20 Sparks`):** *Advance the Path* — Finish 1 forward Component stage OR seal 3 assessed `KcRequirement` substeps.
     - **🥇 Gold Quest (Deep Cognitive Stretch, `+3 Quest Pts`, `+35 Sparks`):** *Own-Words Scholar* — Earn any Graph-2 biomarker (`own_words_pass`, `hard_recovery_pass`, `on_topic_inquiry_before_known`, `multi_perspective_synthesis`) OR upgrade a Silver Guided stone to a **Gold Independent Crown**.
   - **Explicit "Daily Done Line":** Finishing Silver/Gold triggers a calm **"Brain Workout Complete for Today!"** state—reassuring kids and parents that focused 5–10 minute mastery beats mindless screen time.
4. **Anti-Farming Dual Economy: Mastery Stars (`★`) + Mastery Sparks (`✦`):**
   - **Mastery Stars (`★`, Permanent Competence Rank):** Expand `EXPLORER_RANKS` (`learn_stars.py:20-25`, `learn.ts:14-19`) from 4 coarse jumps (`0, 75, 250, 600`) into a smooth **10-Level Explorer Curve** (`0, 40, 100, 180, 280, 420, 600, 820, 1100, 1450`) so early learners level up within their first 2 sessions.
   - **Mastery Sparks (`✦`, Spendable Non-Paywalled Currency):** Earned via Daily Quests, Biomarkers, and Sleep Chests; spent in a wholesome **Scholar Workshop** on Freeze Shield refills, custom `TutorAvatar` hats/frames, Path trail themes, and bonus `curiosity` *"Wonder Side-Quests"*.
   - **Hard Anti-XP-Farming Gate:** Replaying an already-`known` Gold-Crown node while `RS_k(t) >= 0.65` enters **`Practice Mode`** yielding **0 Stars and 0 Sparks**. Rewards unlock *only* on forward DAG nodes, Silver $\rightarrow$ Gold Crown upgrades, or spaced rescues when `RS_k(t) < 0.65`!
5. **Sleep-Consolidated "Overnight Brain-Lock" Chests (Upgrading Early Bird / Night Owl):**
   - Completing a new Concept Stage in the afternoon/evening plants a glowing **🌙 Overnight Brain-Lock Chest** on the Course Path that matures **after overnight sleep (next day 6:00 AM – 2:00 PM)**. Opening it serves a single 45-second transfer/retrieval prompt on yesterday’s `core_truth`; passing boosts `SS_k` and awards **2x Bonus Sparks**—aligning Duolingo’s twice-daily chest loop directly with **sleep-dependent synaptic consolidation**.
6. **Monthly Mastery Badges, Household Co-Op Quests & F6 Parent Co-Pilot Celebrations:**
   - **Monthly Collectible Mastery Badges:** Adaptive monthly target (`25–45 Quest Points`, calibrated to prior-month velocity) awarding themed collectible badges (*November Causal Detective*, *December Systems Architect*).
   - **Cooperative Household / Study-Buddy Quests (`+5 Quest Pts`):** Optional shared weekly goal between siblings on the same parent account (e.g., *"Together, seal 12 Mastery Requirements this week!"*)—zero relative XP ranking, zero public handles.
   - **Parent Co-Pilot Dinner-Table Celebrations (`parent_copilot.py`):** Hitting a 7-Day Rhythm Milestone, Unit Trophy, Gold Biomarker streak, or Post-Exam Hake gain ($g \ge 0.40$) writes a parent-safe celebration card to `ParentSessionDigest` with a concrete **Dinner-Table Prompt** (*"Leo earned a Gold Independent Crown on Opportunity Cost today using his own words—ask him why a 'free' concert ticket still has a cost!"*), converting digital badges into real-world family pride.
7. **23.5-Hour Curiosity Reminders + Hard Day-7 Silence Rule:**
   - Opt-in parent/desktop notifications fire 23.5h after the learner’s last session using rotating, non-guilt curiosity hooks drawn from the next node’s `curiosity.phenomenon_hook` or decaying `core_truth`, with an automatic **Day-7 silence stop-loss** after 7 unengaged days.

---

### 3.4 Layer D: Guardrails Against Gamification Dark Patterns

Every feature in Layers A–C is bound by **six non-negotiable engineering invariants** enforced in code and automated tests:

| Dark Pattern / Failure Mode | Research & Empirical Warning | Hard Architectural Guardrail in `aitutor-mvp` |
| :--- | :--- | :--- |
| **1. Mistake & Meter Anxiety (`Hearts` / 2025 `Energy`)** | Beginners 2x more likely to lose all Hearts; 2025 25-unit Energy battery punished motivated learners after ~2–3 lessons. | **Zero Lives, Zero Session Caps.** Wrong answers never deduct currency, block progression, or cap daily stages. Productive recovery (`hard_recovery_pass`) earns *bonus* Sparks. |
| **2. Goodhart’s Law / Trivial XP Grinding** | Mogavi et al. (ACM L@S 2022): learners grind easy Level-1 nodes to farm leaderboard XP and avoid hard concepts. | **`RS_k(t) < 0.65` Reward Lock.** Repeating `known` Gold-Crown nodes while `RS_k >= 0.65` awards `0` Stars, `0` Sparks, and `0` Quest progress. |
| **3. Multiple-Choice Conceptual Dilution** | Loewen et al. (2019); Shortt et al. (2021/2023): pure recognition/tile drills fail to build causal transfer. | **Protected Rung-4 Mastery Gate.** Rungs 1–3 warm up the learner, *never* replace Rung 4. Any component with causal/interpretive/explanatory `mastery_spec.claims` requires passing its Rung 3–4 block (`worked_example:solo_solve`, `spot_the_flaw:repair`, `socratic`, `teach_back`, `passage_ela:craft_or_inference`) independently (`<0.20` 3-gram overlap cap in `graph2/signals.py:764-775`) to earn `mastery == "known"` and a Gold Crown. |
| **4. Hollow Midnight Streak-Saving** | Mogavi et al. (2022): 10-second meaningless taps before midnight breed cynicism and burnout. | **Minimum Epistemic Floor + 2 Shields + Warmup Repair.** A Rhythm Day requires $\ge 1$ graded warmup, $\ge 2$ sealed `KcRequirement`s, or 1 stage close—paired with 2 Freeze Shields and 48h Warmup Repair so honest busy days never cause shame-churn. |
| **5. Child Overjustification & Cutthroat Leagues** | Deci, Koestner & Ryan (1999): task-contingent extrinsic bribes undermine child intrinsic motivation; Hanus & Fox (2015): mandatory leaderboards hurt exam scores. | **Competence-First Feedback & Co-Op Only.** Zero public/stranger XP leaderboards. Celebrations foreground *what the child can now do* (verbatim quote + `SkillRadar` growth + Hake $g$) and route praise to **Parent Co-Pilot Dinner-Table Talking Points**. |
| **6. Spoiler Leakage, Fence Escape & Test Pollution** | Kinder 1.6.3 `<webview>` security fence (`#645`) & Graph-2 / F2 quarantine invariants (`models.py:1719, 1834, 1911`). | **Strict DTO Sanitization & Isolation.** `active_block_card` and `guidebook` serializers whitelist stimulus keys only (unit-tested against answer-key leakage); all learner routes stay inside `/learn/<studentId>/*`; `is_harness_student_or_session` never writes Habit, Graph-2, or Parent Digest rows. |

---

## 4. Phased Implementation Plan (`P0` $\rightarrow$ `P1` $\rightarrow$ `P2` $\rightarrow$ `P3`)

Each phase is scoped as narrow, independently shippable PR slices against `mv97hub/aitutor-mvp` (`origin/main` `a406e3f`, Alembic head `051_kc_sessions_affect_enum`), preserving all existing pytest and Next.js contracts.

```mermaid
flowchart LR
  P0["P0 (2 Days, Zero DB Migrations): Fix Locked Bug, Substep Bar, Inline Warmups, Trophy/Exam Un-Orphaning"]
  P1["P1 (4-5 Days, Zero DB Migrations): Winding Course Path Hub, Sticky Unit Guidebooks, Crowns & Jump-Here"]
  P2["P2 (1-1.5 Weeks, Zero/Light Migration): 11 Interactive Stage Cards (Rungs 1-4), <100ms Block Open & 3-Beat Cascade"]
  P3["P3 (1-1.5 Weeks, Migrations 052-053): Mastery Rhythm Streaks, 3 Daily Quests, Sleep Chests & Parent Celebrations"]

  P0 --> P1 --> P2 --> P3
```

---

### Phase `P0` — 2-Day Zero-Migration Web & API Surgical Fixes (Immediate UX Lift)

**Goal:** Eliminate the most painful broken affordances on `origin/main` in 48 hours with **zero Alembic migrations** and **100% Kinder 1.6.3 `/learn/<studentId>/*` fence safety**.

1. **Fix `"Locked" -> "Up Next"` Bug & Strip Child `Debug` Chrome:**
   - `apps/web/components/learn/LearnQuestPanel.tsx:65-73, 98, 116-135`: Remove the child-facing `Debug` button; preserve `label === "Locked"` (`disabled` button with lock badge + prerequisite tooltip from `unit.prerequisite_codes`); surface any active `patch` card from `progress.cards` (`role === "patch"`) at the top of the quest stack as a *"2-Min Foundation Boost"*; distinguish **Silver Crown (`Completed`)** vs. **Gold Crown (`Mastered` with `revealed_blocks_count === 0`)**.
   - `apps/web/app/learn/[studentId]/course/[courseId]/page.tsx:74-81`: Stop fetching `/kc/tutor/variables` and `/kc/sessions/${session.id}` on learner SSR loads (eliminating 2 wasted API round-trips per turn!).
2. **Fix Intra-Lesson `0%` Progress-Bar Freeze & Celebrate `dylan_fast_track`:**
   - `apps/api/app/kc.py:3320-3355` (`_session_block_progress`) & `apps/api/app/learn_stars.py:44`: Include `requirements_done`, `requirements_total`, `stage_completion_pct` (substep-granular across `KcRequirement` rows + endowed Block 0 tick), and `fast_tracked_blocks_count` (crediting `outcome == "fast_tracked"` in `completed_blocks` so fast-tracked learners earn full block stars!).
   - `apps/web/components/KcTutor.tsx:701-720` & `apps/web/components/learn/LearnMobileTutor.tsx:79-96`: Render segmented substep progress bar + `session.active_substep_label` in both desktop `/learn` and `/learn-mobile`, plus an animated **`⚡ Fast-Tracked!`** toast in `KcLesson.tsx` when `fast_tracked` blocks increment.
3. **Make Bjork Warmups Interactive on `ChildHome` & Un-Orphan Blind `/exam` + `CourseTrophyDrawer`:**
   - `apps/web/components/learn/MemoryWarmupCard.tsx:26-51`: Upgrade from single `warmups[0]` to step cleanly through `warmups[0..k-1]` (`Warmup 1 of {warmups.length}`) and mount an inline trigger directly on `CourseCard` (`ChildHome.tsx:300-331`).
   - `apps/web/components/learn/CourseTrophyDrawer.tsx` *(new)* + `ChildHome.tsx:132-146, 235-243` + `KcLesson.tsx:343-346`: Replace the `/kc-progress` exit link (blocked in Kinder `<webview>`!) with an inline **My Skills & Trophies Drawer** inside `/learn/[studentId]` rendering `SkillRadar.tsx`, `accomplishments`, and direct CTAs to `/learn/[studentId]/course/[courseId]/exam?phase=pre|post`!
- **Verification (`P0`):** `pytest apps/api/tests/test_learn_stars.py apps/api/tests/test_kc_progress.py` + Vitest/Playwright check verifying locked topics cannot be clicked, progress bar increments on substep 1 of `worked_example`/`case_study`, and zero links escape `/learn/[studentId]/*`.

---

### Phase `P1` — Winding Course Path Hub, Sticky Unit Guidebooks & `"JUMP HERE?"` Gateways

**Goal:** Give every course Duolingo’s unmistakable spatial journey clarity before a single chat bubble appears (**zero DB migrations required**—powered by existing `KcGoal.blueprint`, `KcNode`, `KcEdge`, `KcState`, and `LearnerCourseState`).

1. **Backend Path & Sanitized Guidebook Compiler (`apps/api`):**
   - `apps/api/app/course_path.py` *(new)* + `apps/api/app/kc.py:2978` (`progress()`):
     - Group `unit_rows` via `structure()` (`kc.py:1211-1249`) + `build_course_dag()` (`kc_placement.py:458-553`) into `unit_groups: [{ unit_index, title, theme_color, can_do_claims, guidebook, stones, jump_here_available }]`.
     - Build deterministic `guidebook` payloads from `core_truth`, `mastery_spec.claims`, `explanation.topics`, non-faded `worked_example.steps`, and `misconceptions[].wrong_move` (with unit-test assertion ensuring zero answer-key strings leak).
     - Add `crown_tier` (`"none" | "silver_guided" | "gold_independent"`), `freshness_pct` (`round(100 * RS_k)`), and `stone_kind` (`"concept" | "synthesis" | "patch" | "warmup" | "pre_exam" | "post_exam"`).
   - `apps/api/app/routes/kc.py` + `apps/api/app/kc_placement.py`:
     - Add `POST /kc/tutor/courses/{course_id}/placement/unit/{unit_index}` allowing `"JUMP HERE?"` gateway pills on locked future units to probe the ancestor subgraph of `unit_groups[unit_index]` ($\le 3$ questions) and surmise-credit passed ancestors (`SS_k = 0.75`).
2. **Frontend Winding Path & Route Split (`apps/web`):**
   - **Route Architecture:**
     - `apps/web/app/learn/[studentId]/course/[courseId]/page.tsx`: Instead of auto-POSTing `/kc/tutor/start`, renders **`CoursePathHub.tsx`** *(new)* when no `?session=` query is present (preserving backwards compatibility for existing `?session=` links!).
     - `apps/web/app/learn/[studentId]/course/[courseId]/stage/[kcId]/page.tsx` *(new)*: Dedicated **Stage Studio** route opening/resuming the component session cleanly.
     - `apps/web/components/learn/ChildHome.tsx:60-75`: `Continue` opens `/learn/${student.id}/course/${courseId}` (the Winding Path scrolled to the active pulsing stone, with 1-tap `START STAGE` + optional `"Jump straight into active stage"` secondary action).
   - **New Components (`apps/web/components/learn/path/`):**
     - `CoursePathHub.tsx`: S-curve SVG/CSS winding track + sticky scroll-spy Unit Header (`IntersectionObserver` shifting unit banner color & title as the learner scrolls).
     - `PathStoneNode.tsx`: Circular 3D tactile stepping stones with segmented block ring, Silver/Gold Crown badge, `TutorAvatar` companion landmark beside the active frontier stone, Lock popover, and `"JUMP HERE?"` gateway pill.
     - `UnitGuidebookDrawer.tsx`: Slide-over Reference & Worked-Pattern Guidebook accessible both from the Path Unit Header and *inside* Stage Studio’s top bar!

---

### Phase `P2` — Stage Studio: 11 Interactive Rung 1–4 Cards, `<100ms` Block Transitions & Celebration Cascade

**Goal:** Transform the 3–5 minute component session from a slow `<textarea>` chat log into a snappy, multimodal interactive studio while **strengthening** Rung-4 conceptual rigor.

1. **Backend Fast Block Transitions & Extended Choice/Card Payloads (`apps/api`):**
   - `apps/api/app/stage_cards.py` *(new)* + `apps/api/app/kc.py:3462` (`session_out`): Serialize learner-safe `active_block_card` (`rung: 1|2|3|4`, `block_type`, `substep`, whitelisted stimulus fields, `hard_exercise_badge: bool`).
   - `apps/api/app/kc_prompt.py:333-401, 542-616`:
     - Make `summary_check` opt-in (`ask_question_mode`) for `scoring_version >= 2` so passing the final assessed substep immediately seals the block without a redundant LLM turn.
     - Extend `on_screen_choice()` beyond `mcq:choice` and `case_study:predict` to emit typed `choice` payloads (`type: "single" | "multi" | "order" | "flaw"`, `explain: bool`) for `curiosity` (`wonder_branches` hypotheses), `spot_the_flaw:identify` (`flaw` line picker over `rookie_work` lines), and `worked_example:faded_step` retry scaffolds (`order` / step tiles).
   - `apps/api/app/kc.py:3522, 4886` (`open_session`, `apply_decision`): Seed concise deterministic opening messages on static blocks (`mode != "dynamic"`) via `record_speech()` so `needs_speech` is `False` on load (`<100ms` transitions); prefetch `/api/kc/tutor/speak` in background only when upcoming block is `mcq:dynamic`.
2. **Frontend Interactive Stage Cards & Celebration Cascade (`apps/web`):**
   - `apps/web/lib/learn-mobile.ts:49-56`: Fix `quizFor()` to preserve `choice.type` (`"single" | "multi" | "order" | "flaw"`) and `choice.explain` instead of hardcoding `"single"` / `false`.
   - **New Block Card Suite (`apps/web/components/learn/blocks/`):**
     - `PhenomenonHookCard.tsx` (`curiosity` — Rung 1)
     - `InteractiveConceptDeck.tsx` (`explanation` — Rung 1)
     - `CaseContrastSplitCard.tsx` (`case_study` — Rung 2 $\rightarrow$ 4)
     - `SplitPassageReader.tsx` (`passage_ela` — persistent passage + **Tap-to-Cite sentence highlighter** on `cite_evidence` $\rightarrow$ Rung 4 `craft_or_inference`)
     - `FadedStepsWorkbench.tsx` (`worked_example` — Rung 3 faded step $\rightarrow$ `solo_solve`)
     - `RookieWorkInspectorCard.tsx` (`spot_the_flaw` — Rung 3 tap-the-flawed-line + repair)
     - `FlashRecallCard.tsx` (`retrieval_check` — Rung 3 recall + why)
     - `PeerPersonaCard.tsx` & `SocraticSynthesisCard.tsx` (`teach_back`, `socratic` — Rung 4 **`🧠 Deep Thinking · Own Words`** badge + live `required_concepts` coverage chips + starter stems)
   - **Feedback & Celebration Components (`apps/web/components/learn/celebrate/`):**
     - `CheckFeedbackSheet.tsx`: `<100ms` slide-up bottom sheet on turn resolution (`First-Try Pass!`, `Tough Recovery!`, `Socratic Nudge`, `⚡ Fast-Tracked!`) with `Continue →` and opt-in `💬 Ask a follow-up`.
     - `StageCelebrationModal.tsx` & `CourseTrophyModal.tsx`: 3-beat post-stage cascade + real Course Trophy Card (replacing the broken link at `KcLesson.tsx:344-346`!) + live poll on `GET /kc/tutor/sessions/{id}` when `graph2_judge_status == "pending"` so the child sees their `SkillRadar` tick upward in real time.

---

### Phase `P3` — Mastery-Aligned Habit Engine: Rhythm Streaks, 3 Quests, Sleep Chests & Co-Pilot Celebrations

**Goal:** Ship the longitudinal DAU/WAU `CURR` habit engine via two clean Alembic migrations (`052` and `053`).

#### 1. Database Schema Additions (Alembic Migrations `052` & `053`)

```mermaid
erDiagram
  STUDENTS ||--o| LEARNER_HABIT_STATE : "1:1 rhythm & sparks"
  STUDENTS ||--o{ LEARNER_DAILY_QUESTS : "daily 3-tier quests"
  STUDENTS ||--o{ SLEEP_CONSOLIDATION_CHESTS : "overnight memory chests"
  STUDENTS ||--o{ PARENT_SESSION_DIGESTS : "F6 dinner-table milestones"

  LEARNER_HABIT_STATE {
    uuid student_id PK "FK to students.id"
    string timezone "IANA tz default UTC"
    string markov_state "new|current|at_risk_wau|reactivated|resurrected|dormant"
    int rhythm_streak_days "current streak"
    int longest_streak_days "all-time high"
    date last_qualified_date "local date of >=1 epistemic unit"
    int freeze_shields "0..2 default 2"
    boolean repair_eligible "48h warmup repair window"
    int sparks_balance "non-paywalled currency"
    json unlocked_cosmetics "avatar frames & trail themes"
    json monthly_badges "YYYY-MM -> quest_points & earned_at"
    datetime updated_at
  }

  LEARNER_DAILY_QUESTS {
    uuid id PK
    uuid student_id FK
    date local_date "uq(student_id, local_date)"
    json quests_json "bronze, silver, gold targets & progress"
    boolean daily_done_celebrated
    int quest_points_earned "0..6"
    datetime updated_at
  }

  SLEEP_CONSOLIDATION_CHESTS {
    uuid id PK
    uuid student_id FK
    uuid goal_id FK
    uuid kc_id FK
    string status "maturing|ready|claimed|expired"
    datetime unlocks_at "next morning 06:00 local"
    datetime expires_at "unlocks_at + 18h"
    datetime claimed_at
  }
```

- **Migration `052_learner_habit_engine.py` (`down_revision = "051_kc_sessions_affect_enum"`):** Creates `learner_habit_state`, `learner_daily_quests`, and `sleep_consolidation_chests` (with `CheckConstraint("freeze_shields >= 0 AND freeze_shields <= 2")` and `CheckConstraint("sparks_balance >= 0")`). Strictly skips writes when `is_harness_student_or_session(db, student=student)` is true!
- **Migration `053_parent_milestone_celebrations.py` (`down_revision = "052_learner_habit_engine"`):** Adds nullable `milestone_badge: JSON` column to `parent_session_digests` (`models.py:1908`) and optional `household_coop_quest: JSON` on `parents` for sibling cooperative weekly goals.

#### 2. Backend Habit Service & Endpoints (`apps/api`)
- `apps/api/app/habit_engine.py` *(new)* + hooks in `kc.py` (`_save_requirement_result`, `submit_warmup_check` in `kc_placement.py`, and `run_post_close_judge` in `graph2/judge.py`):
  - Enforces the **Anti-Farming `RS_k < 0.65` & Crown-Upgrade Gate** before crediting Sparks or Quest progress.
  - Updates Rhythm Streak, consumes Freeze Shield on missed day, opens 48h `repair_eligible` window when shields hit 0, and plants `SleepConsolidationChest` on afternoon/evening Concept Stage completions.
- `apps/api/app/routes/habits.py` *(new)* mounted under `/kc/tutor/learners/{student_id}/habits` (allowed by Kinder 1.6.3’s API origin rule `https://aitutor-mvp.onrender.com/*`, which blocks only `/parent/*` and `/admin/*`!):
  - `GET /kc/tutor/learners/{student_id}/habits` $\rightarrow$ returns `rhythm`, `daily_quests`, `ready_sleep_chests`, `monthly_badge`, `household_coop`, and `days_1_to_7_clean_mode: bool`.
  - `POST /kc/tutor/learners/{student_id}/habits/repair` $\rightarrow$ verifies 2 due warmups cleared within 48h and restores `rhythm_streak_days`.
  - `POST /kc/tutor/learners/{student_id}/habits/chests/{chest_id}/claim` $\rightarrow$ grades 1-item overnight retrieval check (`submit_warmup_check` logic), boosts `SS_k`, and awards `2x` Sparks.
  - `POST /kc/tutor/learners/{student_id}/habits/workshop/unlock` $\rightarrow$ spends Sparks on Freeze Shield refill (`max 2`) or avatar/trail cosmetics.
- `apps/api/app/parent_copilot.py`: Appends **Dinner-Table Milestone Celebration Cards** whenever a learner hits Day 7, completes a Unit Trophy, earns a Gold Biomarker Quest, or finishes a Post-Test with $g > 0$.

#### 3. Frontend Habit Surfaces (`apps/web/components/learn/habits/`)
- `MasteryRhythmPill.tsx`: Header pill on `ChildHome` and `CoursePathHub` (Days 1–7 clean mode hiding secondary chrome; Shield indicator; zero-shame `"Repair Rhythm (2 quick warmups)"` CTA).
- `DailyQuestsStrip.tsx`: 3-tier Bronze/Silver/Gold card on `ChildHome` with **"Today's Brain Workout Complete! 🎉"** done-line state.
- `OvernightChestBanner.tsx`: Glowing morning retrieval card on `ChildHome` & `CoursePathHub` when `ready_sleep_chests.length > 0`.
- `ScholarWorkshopModal.tsx` & `MonthlyBadgeCard.tsx` (unlocked Day 7+): Non-paywalled Spark sinks + cooperative sibling progress bar.

---

### 4.5 End-to-End Verification Matrix Across Phases

| Gate ID | Target Layer | Automated Verification Check (`pytest` + Playwright) |
| :--- | :--- | :--- |
| **`DFA-01`** | Kinder Fence Safety | Playwright navigating every `ChildHome` $\rightarrow$ `CoursePathHub` $\rightarrow$ `UnitGuidebook` $\rightarrow$ `StageStudio` $\rightarrow$ `CourseTrophyDrawer` $\rightarrow$ `BlindExam` flow asserts **100% of document/RSC URLs stay under `/learn/<studentId>/*`** with zero `/kc-progress` or `/learn` escapes. |
| **`DFA-02`** | DAG Lock & Jump-Here | `pytest` + UI test verifying `Locked` stones cannot open a session directly (`LearnQuestPanel.tsx:117` regression guard), while `"JUMP HERE?"` probes credit ancestor `KcState` rows with `SS_k = 0.75`. |
| **`DFA-03`** | Zero Spoiler Leakage | Unit test scanning `GET /kc/tutor/courses/{id}` (`guidebook`) and `GET /kc/tutor/sessions/{id}` (`active_block_card`) across all 11 block fixtures asserts **zero substring match** against hidden answer/rubric keys. |
| **`DFA-04`** | `<100ms` Static Block Open | Integration test confirming `open_session` and `apply_decision` on static block recipes return `needs_speech == False` with `active_block_card` populated, eliminating `/api/kc/tutor/speak` LLM round-trips on non-dynamic blocks. |
| **`DFA-05`** | Rung-4 Rigor Gate | `pytest` proving a component with causal/explanatory `mastery_spec.claims` cannot reach `mastery == "known"` (Gold Crown) via Rungs 1–2 alone or $>0.65$ 3-gram copied text. |
| **`DFA-06`** | Anti-Farming & Forgiveness | `pytest` proving replaying a `known` node at `RS_k >= 0.65` awards `0` Stars/Sparks, while `RS_k < 0.65` warmup rescues award Bronze Quest + Sparks, and 0-Shield misses enter 48h `repair_eligible` without punitive Hearts/Energy caps. |
