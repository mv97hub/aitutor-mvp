# Pedagogy as Computation: Vision, Abstractions, and Infrastructure for Near-Zero-Cost Learning

**System Vision & Technical Architecture** · December 2026

---

## 1. The Vision, the Constraints, and the Strategy

We began this project with a straightforward, ambitious question. Would it be possible to build a world where every person has a system that genuinely knows them, understands their educational potential, and guides them iteratively toward it — in a way that actively involves the significant people in their lives, notably for children their parents and teachers — while delivering all of this as close to **zero marginal cost** as possible?

That question immediately forces a harder set of engineering questions. If this vision is so obviously valuable, why does it not already exist? Why can the next generation of foundation models not simply accomplish it on their own? What infrastructure actually needs to be built today, and what are the underlying computational abstractions of teaching and learning that allow us to build it on firm ground?

Historically, individualized mastery tutoring was constrained by scarce human labor. A skilled human tutor who knows a student well, calibrates challenge turn by turn, remembers what faded last month, and briefs parents with honesty cannot be scaled to every household. Generative language models broke the first bottleneck by driving the marginal cost of fluent explanation toward zero. Yet explanation is not learning.

Foundation models will continue to improve in speed, cost efficiency, and raw factual breadth. However, scaling next-token prediction does not solve the structural constraints of real instruction. Most AI tutoring systems place a language model inside a lengthy system prompt and ask a stochastic generator to manage curriculum topology, withhold answers under social pressure, verify genuine transfer, remember a learner across months, enforce adult safety rules, and stay affordable at scale. That approach looks persuasive in a five-minute demonstration. Under real instructional load, it fails systematically. Without structural constraints, language models flatter partial guesses, leak answers after two hesitant turns, drift off syllabus, stall in polite loops when learners disengage, and mistake conversational polish for retrievable understanding. Worse still, software whose core asset is a clever system prompt remains fragile and easily displaced with every model release.

Our overriding strategy followed directly from those constraints. Rather than starting with a feature list or a monetization wedge, we asked whether we could first understand the actual computational process of teaching and learning, lock down the abstractions and mathematical models that fit that process, and build verifiable infrastructure around them. Once the process, abstractions, and models hold together in practice, the product — and eventually a sustainable operating model — becomes tractable. Our default institutional posture reflects that founding aim: operate as a **Public Benefit Corporation (PBC)** oriented toward broad-scale distribution and near-zero marginal cost rather than short-term revenue maximization.

Our architectural bet is therefore narrower and more structural: **treat pedagogy itself as a computational discipline**. Formally, learning and teaching together form a **Partially Observable Markov Decision Process (POMDP)**. Learning is a hidden, decaying cognitive state inside the learner's mind that can never be observed directly, only inferred through noisy turns, retries, phrasing, and delayed transfer. Teaching is closed-loop decision control over that hidden state. Solving an unrestricted POMDP directly over free-text conversation is intractable. Instead, we decompose the problem into a deterministic **control plane** paired with a foundation model acting strictly as a **bounded linguistic actuator**, organized around five concrete architectural pillars:

```mermaid
flowchart LR
    P["Topological DAG Placement &\nBjork Decay Scheduler"] --> C["Pillar I: Curriculum DAG &\nBlock-Independent Mastery Spec"]
    C --> R["Pillar II: Deterministic Router\n(Fast-Track · Affinity Pivot · Redirect)"]
    R --> I["Pillar II: Inner Control Plane\n(Forecast ≡ Resolve · 11 Block Automata\n· Bounded LLM Actuator)"]
    I --> V["Pillar II: Committed Verdict\n(block_score.py · Frozen Requirements)"]
    V --> G2["Pillar III: Graph 2 Epistemic State\n(8 Reasoning Skills · 4 Biomarkers)"]
    G2 -->|"Pillar IV: Frozen 3-Line Note\n(Copied Once at Session Open)"| I
    V -->|"Pillar III: Attempt-Weighted SS_k"| P
    G2 --> GOV["Pillar IV: Scoped Human Governance\n(Precedence Locks · SHA-256 Teacher Share)"]
    GOV -->|"Per-Course Policy Locks"| R
    C -->|"Pillar V: AST-Quarantined Spec Only\n(Zero Access to Blocks or Chats)"| E["Pillar V: Self-Play Harness &\nBlind Epistemic Sandbox"]
    E --> GOV
```

First, **decouple mastery claims from teaching surfaces** so curricula compile cleanly across disciplines. Second, **govern instructional moves with forecast-aligned finite state automata** so every turn and block closure obeys verifiable invariants. Third, **measure durable state across orthogonal knowledge and reasoning graphs** so the system actually comes to know a learner over time. Fourth, **enforce multi-timescale, efficiency, and authority controls** so inference approaches zero marginal cost while parents and teachers remain sovereign stakeholders. Fifth, **verify learning behind an epistemically quarantined wall** using automated self-play and blind transfer exams. Deployed today across ten live curricula spanning elementary social sciences, Shakespearean literature, introductory AI systems, GCSE History, AP Psychology, and AP Macroeconomics (`181` curriculum components, `967` typed instructional blocks, `362` explicit mastery claims), these five pillars govern every layer of the system below.

---

## 2. Pillar I: Decoupling Mastery Claims from Teaching Surfaces

Conventional educational software welds subject knowledge, interactive exercises, and grading logic into a single artifact. Rewriting an activity breaks assessment continuity, and adapting a lesson to a different learner becomes nearly impossible without duplicating the entire curriculum. To build infrastructure that works across any domain and adapts to any learner, the first abstraction must separate **what a learner must prove** from **how the system teaches it**.

### 2.1 Representation of the Curriculum

In our data model, every curriculum component (`KcNode`) begins with backward design encoded as an explicit data contract. Before a single instructional block is generated, each component declares a structured **mastery specification** (`mastery_spec`). That contract records five elements: a concise `core_truth` capturing the invariant concept, one of five domain-independent Knowledge-Learning-Instruction (`archetype`) classifications, two to three atomic observable `claims` (each tagged with an `id`, a behavioral `statement`, and the subset of transferable reasoning `skills` that claim explicitly exercises), an integer `target_level` from `0` to `3`, and structured domain `misconceptions` pairing each common `wrong_move` with its underlying `broken_kc` prerequisite code.

```json
{
  "archetype": "causal_systems",
  "target_level": 3,
  "skills": ["causes", "transfer", "errors"],
  "claims": [
    {
      "id": "c1",
      "statement": "Distinguish an actual GDP contraction from a slower rate of positive growth.",
      "skills": ["causes", "errors"]
    },
    {
      "id": "c2",
      "statement": "Predict how shifts in spending and interest rates move an economy across business-cycle phases.",
      "skills": ["causes", "transfer"]
    }
  ]
}
```

A four-stage authoring pipeline (`brief → blueprint → unit → review`) compiles raw syllabi, standards documents, or domain source texts into validated prerequisite graphs and `mastery_spec` contracts, then drafts instructional blocks tagged with the exact `claim_ids` each block teaches or verifies. All courses serialize losslessly through versioned JSON export and import. Because mastery semantics bind strictly to `mastery_spec.claims` rather than fixed worksheets, the runtime engine can compress, reorder, or substitute instructional surfaces without corrupting what mastery means.

### 2.2 Static Assembly of Blocks Across Different Subjects

A single instructional sequence cannot serve elementary vocabulary, high-school mathematics, AP Macroeconomics, and Shakespeare equally well. Different disciplines break down in distinct ways: procedural learners memorize brittle steps without understanding structure; causal-science learners recite inert definitions while confusing underlying mechanisms; humanities readers assert interpretations unanchored in textual evidence.

During curriculum compilation, each component's `mastery_spec.archetype` maps deterministically onto a focused three-to-five block **Golden Recipe** (`ARCHETYPE_RECIPES` in `block_catalog.py`), filtered against the course's permitted block types. Static archetype compilation prevents cross-domain leakage (for example, ensuring reading-comprehension passages never appear unsolicited inside physics or psychology components) while guaranteeing that no learner ever sits through every block format in a single lesson.

| KLI Archetype (`mastery_spec.archetype`) | Representative Domains | Primary Failure Prevented | Compiled Block Sequence (`ARCHETYPE_RECIPES`) |
| :--- | :--- | :--- | :--- |
| **`procedural_conceptual`** | Math, coding, physics, formal logic, quantitative econ | Memorizing brittle steps without structural insight | `curiosity` → `explanation` → `worked_example` → `spot_the_flaw` → `mcq` |
| **`causal_systems`** | AP Psychology, Macroeconomics, biology, AI systems | Reciting inert definitions while confusing causal links | `curiosity` → `explanation` → `case_study` → `spot_the_flaw` → `teach_back` |
| **`textual_interpretive`** | ELA, Shakespeare, primary-source history, ethics | Unsubstantiated "vibes" detached from textual evidence | `curiosity` → `passage_ela` → `case_study` → `socratic` → `teach_back` |
| **`factual_terminological`** | Foundational vocabulary, anatomy, notation, timelines | Rapid forgetting and term interference without fake dilemmas | `curiosity` → `explanation` → `mcq` → `retrieval_check` |
| **`normative_synthesis`** | Unit capstones, policy trade-offs, applied ethics | Shallow multiple-choice closure on genuine value trade-offs | `case_study` → `socratic` → `teach_back` |

---

## 3. Pillar II: Governing Instructional Moves with Forecast-Aligned Finite State Automata

Once a component's claims and block sequence are specified, the system must execute live instruction without surrendering pedagogical standards to stochastic drift. Rather than letting a foundation model improvise both conversation and lesson control, we treat the LLM as a **bounded linguistic actuator** operating inside deterministic **finite state automata**.

### 3.1 Definition and Structure of Educational Blocks

Every instructional interaction inside a component executes from a closed catalog of **11 typed pedagogical micro-automata** (`apps/api/app/block_catalog.py`). Think of these eleven blocks as a compact instruction set for teaching. Each block type carries a strict JSON schema, a typed substep progression, an explicit distinction between participation-only and assessed requirements, and a fixed `BLOCK_CAPABILITY_MATRIX` declaration specifying which cross-domain reasoning skills it is legally permitted to observe.

| Block Type (`type`) | Pedagogical Role & Schema Structure | Typed Substep / Requirement Flow | Graph 2 Sensor Scope |
| :--- | :--- | :--- | :--- |
| **`curiosity`** | Opens with a surprising phenomenon, prediction prompt, and bridge into the unit | Participation only (`hook_and_predict`) | `inquiry`, `causes` |
| **`explanation`** | Structured walkthrough of `1–8` focused mini-topics with analogies; strictly zero quiz or score | Participation only (`walkthrough`) | `causes` |
| **`topic_goal`** | Introduces a single concept or causal link and requires an own-words justification | Assessed (`goal`) | *Excluded* (none) |
| **`mcq`** | `static` (authored stem + misconception-tagged choices) or `dynamic` (target difficulty) | Assessed (`choice`, optional `why`) | `evidence` *(claim-gated)* |
| **`retrieval_check`** | Cold factual recall paired immediately with elaborative interrogation ("why does that hold?") | Assessed (`recall` → `elaborate_why`) | `evidence`, `calibration` |
| **`worked_example`** | Solved `2–6` step model with one omitted step followed by a fresh unassisted problem | Assessed (`faded_step` → `solo_solve`) | `errors` (`faded_step`), `transfer` (`solo_solve`) |
| **`case_study`** | Contrasting Case A vs. Case B to surface an invariant rule, followed by novel transfer | Assessed (`predict` → `rule` → `transfer`) | `evidence`, `perspectives`, `causes`, `transfer` |
| **`spot_the_flaw`** | Plausible rookie solution embedding a targeted misconception for critique and repair | Assessed (`identify` → `repair`) | `errors` |
| **`passage_ela`** | Grade-scaled text (`informational`, `literary`, `argumentative`, `historical_primary`) | Assessed (`central_idea` → verbatim `cite_evidence` → `craft_or_inference`) | `evidence` |
| **`socratic`** | Central dilemma tested against `1–3` counterexamples toward a nuanced synthesis | Assessed (`initial_thesis` → `counterexample_probe`s) | `perspectives`, `inquiry` |
| **`teach_back`** | Learner explains the idea to a novice peer persona covering required concepts plus follow-up | Assessed (`initial_explanation` → `peer_follow_up`) | `explaining`, `transfer` |

From the learner's side, these eleven automata create disciplined cognitive variety — moving smoothly from guided analogy to error diagnosis, close reading, Socratic tension, and Feynman explanation. From a systems perspective, every block functions as a **typed behavioral sensor** whose finite state machine constrains both the tutor's next speech move and the evidence admissible to the learner's longitudinal state.

### 3.2 How Educational Blocks Are Closed

The most failure-prone boundary in AI tutoring is block closure: determining whether a student actually proved a substep, requires another hint, has disengaged, or is ready to advance. When a language model simultaneously writes tutor prose and decides state transitions, split-brain drift appears immediately — congratulating a learner in chat while leaving the step open in the database, or leaking the solution while recording an independent pass. We prevent that entire failure class through a four-stage deterministic pipeline spanning `kc_loop.py` and `block_score.py`.

```mermaid
flowchart LR
    S["Automaton State\n(substep · retries · stalls · frozen reqs)"] --> F["1. Pre-Turn Forecast\nforecast_this_turn()\nRuns exact transition logic\nEmits legal speech move only"]
    F --> L["2. Bounded LLM Actuator\nByte-Static Prefix (KV Cache)\nProse, Analogy & Tone"]
    L --> R["3. Deterministic Resolve\nresolve_block_turn()\nMCQ & Verbatim Quote Match\nSticky Giveaway & Stall Caps"]
    R -->|"Open substeps or retries"| S
    R -->|"Block closed:\nClean mid-component pass\nadvances seamlessly"| B["4. Single Committed Verdict\nblock_score.py\nMonotonic assisted Latch\nknown / fragile / unassessed → SS_k"]
```

**Forecast and Resolve Parity:** Prior to model inference on every turn, `forecast_this_turn()` runs the exact same state-transition logic as `resolve_block_turn()`. It previews what the learner's message achieves — substep pass, Tier-1 nudge, Tier-2 scaffold, side-question pause, or block close — and passes *only* the legal speech move into the turn directive. After inference, `resolve_block_turn()` validates the turn against deterministic matchers (exact MCQ choice indices, verbatim quote spans in `passage_ela`, blank/filler holds) and commits the state transition.

**Bounded Termination and Non-Reveal Safety Rails:** Three deterministic guards protect every block automaton. Retry budgets are strictly bounded per substep before a controlled reveal fires. A sticky `tutor_gave_away_answer` detector inspects tutor prose so that any premature answer leak permanently blocks independent credit for that substep. A capped disengaged-stall budget tracks repeated non-substantive acknowledgements or navigation prompts (`"ok"`, `"next"`, `"skip"`), closing or transitioning cleanly rather than trapping a disengaged student in an endless polite loop.

**Clean Progression Versus Closing Summary:** Mid-component blocks that pass cleanly without reveal or giveaway close immediately and open the next block in the same transition, eliminating repetitive `"Any questions before we move on?"` friction. Structured closing confirmation is reserved for the final block of a component or for revealed blocks where the learner needs space to consolidate a correction.

**Frozen Requirements and Single Committed Verdict:** At block open, `block_score.py` invokes `freeze_requirements()` to lock the exact participation and assessed requirements that block must satisfy. Each assessed requirement tracks an observation state (`open`, `independent`, `assisted`, or `insufficient`) under a **monotonic latch**: once a requirement flips to `assisted` (via reveal, giveaway, or assisted citation), no subsequent message can overwrite it back to `independent`. An open session holds no verdict. Only at component finish does `block_score.py` fold all frozen requirements into **one auditable verdict** (`known`, `fragile`, or `unassessed`) — never trusting LLM self-praise — and pass Try-1 independence back into Graph 1's memory model.

### 3.3 Runtime Assembly Through Deterministic Block Routing

Compiled archetype recipes provide a disciplined starting plan, yet real learners do not move at uniform speed or respond identically to every teaching modality. At each block transition, `select_next_block()` executes identically inside both forecast and resolve over a frozen session snapshot at **zero additional LLM cost**. Three bounded policies adapt the remaining path on the fly.

**Fast-Track Compression** skips redundant lower-demand checks (`outcome = "fast_tracked"`, `attempts = 0`) when a learner sweeps a high-demand block cleanly on Try 1 with high confidence or stretch affect — preserving Graph 1 completion credit while refusing to fabricate Graph 2 skill evidence for skipped activities. **Modality-Affinity Pivoting** reorders remaining unstarted blocks after struggle toward modalities with stronger Laplace-smoothed independent pass rates for that learner. **Guarded Prerequisite Redirects** detect when a revealed miss matches a declared `broken_kc` misconception and route the learner back to the prerequisite component before advancing.

---

## 4. Pillar III: Measuring Durable State Across Orthogonal Knowledge and Reasoning Graphs

A system cannot guide a person iteratively toward their educational potential if it forgets them between sessions or reduces their learning to a flat checklist of completed pages. To solve the POMDP belief-state problem cleanly, we factor durable learner state into **two orthogonal graphs**: **Graph 1** tracks what subject knowledge a learner holds and how retrievable it remains over time; **Graph 2** tracks how they reason across subjects and years.

### 4.1 Graph 1: Domain Content DAG and Bjork Memory Dynamics

Every course on Graph 1 is a weighted Directed Acyclic Graph of curriculum nodes (`kc_nodes`) linked by typed dependency edges (`kc_edges`). Hard prerequisite edges (`prerequisite_of`) enforce conceptual ordering, while encompassing edges (`encompasses`) propagate fractional mastery credit (`+0.25` trickle) downward to simpler foundations whenever a learner proves mastery of an advanced component that implicitly exercises them.

Before an unstarted multi-component course begins, a **topological median binary search** over the Kahn-sorted prerequisite DAG locates the learner's Zone of Proximal Development frontier in at most $\min(4, \lceil\log_2 N\rceil)$ jargon-free scenario probes. Demonstrated mastery propagates surmise credit (`stability = 0.75`) down to transitive prerequisites, paired with a zero-shame escape hatch whenever a learner prefers to start at the beginning.

After component completion, Graph 1 rejects binary "passed forever" checkboxes. Grounded in Bjork's two-factor New Theory of Disuse, each mastered component records an attempt-weighted **Storage Strength** ($SS_k$) derived from independent substep performance (`1.00` for an independent Try-1 sweep, `0.70` after a single retry or light nudge, `0.45` under heavy scaffolding) and computes live wall-clock **Retrieval Strength** over elapsed days $\Delta t_{\text{days}}$:

$$RS_k(t) = \exp\left(-\frac{\Delta t_{\text{days}}}{7.0 \cdot SS_k}\right)$$

Whenever $RS_k(t)$ drops below `0.65`, the scheduler inserts a focused two-minute spaced retrieval warmup before new material begins. Passing that retrieval check strengthens durable storage ($SS_k \leftarrow 1.8 \cdot SS_k + 0.5$) and resets decay, ensuring hard-won understanding stays genuinely retrievable weeks later.

### 4.2 Graph 2: The Domain-General Epistemic Graph

While Graph 1 initializes anew for each subject a learner studies, **Graph 2** compounds across their entire educational journey. Isolated inside a dedicated package (`apps/api/app/graph2/`) verified in CI by static AST inspection never to import live tutoring prompts, turn loops, or verdict internals, Graph 2 tracks **eight transferable reasoning primitives** alongside **four behavioral biomarkers**.

| Graph 2 Primitive | Core Rubric Question Evaluated (`0–3` Anchored Scale) | Top-Level Evidence (`3 / 3`) |
| :--- | :--- | :--- |
| **`evidence`** | Did the learner ground their claim in a specific line, number, or fact from the material? | Anchors reasoning in concrete material details and links them clearly to the claim |
| **`perspectives`** | Did the learner represent a second viewpoint fairly so both sides remain real? | Weighs competing viewpoints fairly and synthesizes the underlying trade-off |
| **`causes`** | Did the learner identify what produces the outcome or what shifts when one cause changes? | Traces the causal mechanism accurately, including counterfactual removal |
| **`inquiry`** | Did the learner question a claim, source, or assumption with genuine curiosity? | Probes boundary cases, assumptions, or unverified claims with sharp on-topic questions |
| **`errors`** | Did the learner locate and explain the broken step in flawed reasoning? | Pinpoints the broken step, explains why it fails, and repairs it cleanly |
| **`transfer`** | Did the learner carry the underlying invariant principle into an unfamiliar case? | Maps the invariant principle onto a novel scenario and justifies why it holds |
| **`explaining`** | Did the learner explain the idea clearly for someone else in their own words? | Delivers a lucid, audience-aware explanation in own words with a concrete framing |
| **`calibration`** | Did the learner realistically gauge certainty or name what evidence would revise their view? | Matches certainty to verified evidence and specifies concrete revision triggers |

In parallel, deterministic post-close analyzers compute four binary biomarkers of genuine cognitive unlock: `own_words_pass` (passing a generative substep with less than `20%` word 3-gram overlap against prior tutor lines), `hard_recovery_pass` (struggling on an early substep then passing a harder downstream substep cleanly), `on_topic_inquiry_before_known` (asking a substantive `why` or `what if` question during a component that closes as `known`), and `multi_perspective_synthesis` (integrating competing premises at `3/3` depth).

To prevent ungrounded AI scoring, Graph 2 enforces three deterministic safeguards. First, **opportunity gating** computes the strict intersection between the block's declared capabilities and the claim's declared skills (`Block Capabilities ∩ Claim Skills`); if a session never genuinely exercised a skill, the rubric judge is barred from scoring it. Second, **deterministic ceilings** cap observation credit in Python before any score updates: blocks involving reveal or answer giveaway hard-cap credit at `0.20`, and replies with `0.65` or higher 3-gram wording overlap against prior tutor turns (parroting) hard-cap credit at `0.40`. Third, eligible evidence is evaluated once post-close on the single `0–3` anchored rubric ($y = \text{grade} / 3$), persisted idempotently (`UNIQUE(session_id, skill)`), and aggregated through a slow confidence-weighted moving average:

$$\theta_m^{(t+1)} = (1 - \alpha_n)\,\theta_m^{(t)} + \alpha_n \, y_m, \qquad \alpha_n = \max\left(0.08,\; \frac{1}{n_m + 3}\right)$$

Each axis stays visually hollow until at least three independent observations accumulate. When a student moves from AP Macroeconomics to Shakespeare or Clinical Medicine, Graph 1 opens a fresh curriculum graph while Graph 2 keeps building a durable portrait of how they think.

---

## 5. Pillar IV: Enforcing Multi-Timescale, Near-Zero-Cost, and Authority Controls

Serving every learner near zero marginal cost while earning the trust of parents, teachers, and schools requires hard engineering discipline. Efficiency and governance cannot be bolted on afterward; they must be encoded directly into how prompts cache, how models route, and who holds write authority over state.

**Multi-Timescale Control and KV Prefix-Cache Purity:** Classical control theory separates fast inner loops from slow outer loops so noisy turn-level readings never trigger erratic oscillation. Modern LLM serving imposes a parallel systems law: inference providers cache Key-Value (KV) attention matrices for a prompt prefix only while leading tokens stay byte-identical across turns. Naive per-turn "personalization" mutates the system prompt on every message, shattering prefix-cache hit rates and multiplying token spend and latency. We stratify adaptation strictly across **three timescales**. The **inner turn loop** (per turn, zero extra LLM calls) runs deterministic block automata while holding leading prompt sections — safety rules, learner profile, tutor voice, and block contracts — byte-identical across turns (`>70%` prefix-cache reuse). The **tactical router** (between blocks, zero LLM cost) adjusts block order over a frozen session snapshot. The **outer longitudinal loop** (between sessions) updates Bjork decay and Graph 2 asynchronously after component close, compiling a **frozen three-line plain-English coaching note** (one strength, one growth focus, one active misconception watch-out, with zero numeric scores) copied once when the next session opens.

**Model-Tier Economics Toward Zero Marginal Cost:** Because pedagogical discipline lives in deterministic Python rather than model weights, choosing a foundation model becomes a clean configuration policy keyed to domain rigor rather than an architectural rewrite. Lightweight Flash-tier models execute early-reading domains and high-volume verification sweeps for roughly three cents per complete lesson, while Frontier reasoning models handle dense conceptual subjects like AP Macroeconomics and Shakespeare for nineteen cents — with deterministic fast-tracking cutting turns another `17%` to `27%` and inference spend `22%` to `33%`. As underlying inference costs continue to fall, this decoupled control plane pushes the true marginal cost of high-rigor mastery tutoring steadily toward zero.

**Immutable Canonical State and a Six-Level Precedence Lattice:** Shared rows in a relational database carry the same aliasing hazard as shared mutable pointers in memory: mutating a shared tutor preset silently corrupts every student linked to it. In our schema, shared `tutor_profiles`, curriculum `kc_nodes`, and human-set accessibility settings on `students.child_profile` (`dyslexia_reading_friendly`, `adhd_focus_friendly`, `ell_language_support`, `math_or_test_anxiety`) are strictly **AI-immutable**. Machine adaptations write exclusively to scoped `(student_id)` and `(student_id, goal_id)` overlay rows. At turn time, policy resolution merges six authority layers in strict descending priority — `Safety Guardrails > Time-Boxed Constraints > Parent/UDL Locks > Block Overrides > AI Adaptive Deltas > Shared Defaults` — ensuring automated inference can never weaken safety rules or overwrite an adult-configured accommodation.

**Involving Parents and Teachers Without Degrading Trust:** Guiding a child toward their potential is a human endeavor shared with family and educators, never an isolated relationship between a child and a screen. Our governance layer exposes the same underlying state through non-mutating, **capability-scoped projections**. Learners experience a distraction-free workspace and a concise evidence-backed completion card — never live numeric skill meters during instruction. Parents receive structured session digests, the eight-skill Graph 2 radar, plain-English dinner-table discussion prompts, and per-course policy locks persisted strictly on `(student_id, goal_id)`. External teachers receive parent-minted, immediately revocable, SHA-256-hashed snapshot links (`/teacher/share/[token]`) exposing mastery, misconceptions, radar profiles, and blind gains with **zero raw chat transcript leakage**. High tech works when it enables high touch.

---

## 6. Pillar V: Verifying Learning Behind an Epistemically Quarantined Wall

A tutoring platform cannot improve reliably by hand-clicking sample chats, nor can it claim educational rigor by letting the same prompt surface that delivered a lesson grade its own success. We paired an automated **self-play development loop** with a **compile-time quarantined blind evaluator** running directly against production endpoints.

**Fourteen-Persona Self-Play Harness:** To engineer and harden every automaton transition, prompt edit, routing policy, and model upgrade systematically, we maintain fourteen parameterized synthetic learners encoding realistic behavioral edges: age constraints down to age 6, reading-level variance, boredom, non-compliance, repeated disengagement stalls, and off-topic drift. Synthetic learners execute full multi-component courses against production endpoints under strict table isolation (`student_id = null`, zero writes to real learner state). Automated post-run checks inspect every transcript for stalled loops, answer giveaways, schema errors, false passes, and cost regressions before code reaches human learners.

**AST-Quarantined Blind Evaluator and Epistemic Sandbox:** Objective truth measurement sits behind two structural walls. First, `blind_evaluator.py` is enforced in continuous integration via static Python AST checks proving it can **never import** tutor prompts, turn loops, block contents, or chat transcripts. It builds cached, isomorphic `40/30/30` (scenario recall, misconception discrimination, and open-ended transfer) Pre-Test and Post-Test forms exclusively from course metadata and `mastery_spec.claims`, keeping answer keys strictly on the backend and measuring genuine conceptual transfer through **Hake Normalized Gain**:

$$g = \frac{\text{PostScore} - \text{PreScore}}{\max(1.0 - \text{PreScore},\; 0.05)}$$

Second, when a self-play course finishes, an **epistemic sandbox** constructs a blank-slate exam agent conditioned *strictly* on the tutor's assistant utterances from that course run (forbidding outside pre-trained knowledge) and administers the blind Post-Test. If the tutor glossed over a causal link, leaked an answer without building understanding, or closed a block superficially, the blind exam exposes the failure directly.

| Live Production Verification Benchmark | Observed Metrics | Architectural Takeaway |
| :--- | :--- | :--- |
| **Production Stack & Migration Integrity** *(All 10 live courses, PostgreSQL)* | **`724`** backend tests, **`248`** frontend tests passing; `181` components, `967` blocks, `362` claims backfilled with **`0`** unintended content diffs | Confirms schema, automaton, and contract stability across ten diverse subjects |
| **Full-Course Epistemic Rollup** *(How AI Works, 5 components × 2 personas)* | **`10/10` (`100%`) completed**, `211` turns, **`$0.0555`** total; `0` errors, `0` giveaways, `0` stuck; **`96.2%`** blind Post-Test average (top cohort: **`100.0%`**) | Verifies end-to-end conceptual transfer across multi-component DAGs on an AST-quarantined exam |
| **Age-Constrained Stress Run** *(Treaty of Versailles, 4 personas incl. age 6)* | **`4/4` (`100%`) completed**, `93` turns, **`$0.0304`** total; `0` errors, `0` giveaways, `0` false fails; **`86.5%`** blind Post-Test average | Confirms strict response-length and expression guardrails (`bite_sized`, `one_word_or_taps`) hold without breaking scoring |
| **Dynamic Router & Memory Stability** *(Paired before/after, multi-substep nodes)* | **`-17%` to `-27%` turns**, **`-22%` to `-33%` inference cost** via `outcome="fast_tracked"`; intact `SS_k = 1.00` (`RS = 0.9999`) | Proves deterministic fast-tracking lowers latency and token spend while preserving full mastery integrity |
| **Paired Three-Model Head-to-Head** *(Exact paired seeds: AP Macro & Shakespeare)* | Flash (`deepseek-flash`): `3.11/5` (`2.5/5` correctness, **`$0.03`**) · Mid (`gpt-4.1`): `3.46/5` (`4.0/5`, **`$0.17`**) · Frontier (`gpt-6.1-sol`): **`3.79/5`** (**`5.0/5` correctness, `0` factual errors**, **`$0.19`**) | Maps the exact boundary between control plane and weights: state machines stop pedagogical drift; high-rigor subjects need Frontier reasoning |

That three-model paired experiment makes the boundary between software architecture and model weights concrete. Across every model tier, the deterministic control plane eliminated pedagogical failures cleanly — zero stuck loops, zero premature answer leaks, and consistent verdicting. Yet no state machine can supply domain knowledge that a small model lacks. On AP Macroeconomics and *Romeo and Juliet*, the three-cent Flash model executed every automaton transition cleanly while committing genuine subject errors (misidentifying a dramatic pronoun referent and conflating a GDP contraction with slower growth). Switching only the model route to Frontier reasoning (`gpt-6.1-sol`) eliminated every factual error (`5.0/5` correctness, `100%` component mastery, `26%` fewer turns) at nineteen cents per complete lesson.

### Generalizability and Open Engineering Boundaries

Because the engine depends only on three domain-supplied artifacts — a prerequisite DAG of mastery claims, archetype-mapped block recipes, and a quarantined blind rubric — K–12 and AP tutoring is simply the first vertical running on general-purpose learning infrastructure. Extending the platform into medical, legal, or engineering training, regulated enterprise reskilling, or independent technical research requires authoring grounded claims and source materials, never rebuilding the state machines, memory scheduler, reasoning graph, authority lattice, or quarantined evaluation harness.

| Learning Vertical | Graph 1 (Domain DAG & Block Automata) | Graph 2 (Compounding Primitives) | Verification & Stakeholder Governance |
| :--- | :--- | :--- | :--- |
| **K–12 & AP Self-Study** *(Live in Production)* | ELA, History, Macroeconomics, Psychology, and CS across all 11 block types | `evidence`, `causes`, `perspectives`, `inquiry`, `calibration` | Blind Hake gain; Parent Co-Pilot + revocable Teacher Share link |
| **Medical, Legal & Engineering Training** | Diagnostic decision trees, case law, code and proof debugging (`spot_the_flaw`, `case_study`, `teach_back`) | `errors`, `causes`, `transfer`, `calibration` | Board-style quarantined transfer exams; preceptor read-only cohorts |
| **Enterprise & Regulated Reskilling** | Clinical guidelines, security runbooks, compliance; topological placement skips redundant seat-time | `errors`, `transfer`, `explaining`, `calibration` | Bjork decay warmups for safety-critical retention; zero-transcript manager views |
| **Independent Technical & Research Learning** | Uploaded syllabi, papers, or specifications compiled into claim-tagged DAGs | `inquiry`, `causes`, `perspectives`, `explaining` | Personal Hake gain ledger and spaced retrieval queue |

Honest systems engineering requires stating plainly what remains unproven alongside what is running. Three boundaries define our next phase of work. First, **synthetic validation versus longitudinal human cohorts**: self-play harnesses and epistemic sandboxes prove state-machine termination, non-reveal enforcement, and instructional completeness, but they do **not** prove sustained human engagement, emotional resonance, or multi-month retention in real families and classrooms — validating Hake gains and Bjork warmup durability with real learners over time is our immediate priority. Second, **worker concurrency at scale**: background harness orchestration currently runs in-process on a single web container (stable at `concurrency: 2`, stalling under `concurrency: 4` due to local worker contention); scaling automated self-play and post-close Graph 2 batch jobs requires shifting background execution onto dedicated worker queues without altering the control plane. Third, **empirical recalibration of cognitive priors**: our initial Bjork half-life constant (`7.0` days), warmup threshold (`0.65`), and Graph 2 EMA floor (`0.08`) are principled priors from cognitive-science literature that should be fitted empirically once multi-month human Pre-Test, Post-Test, and delayed-warmup data accumulates.

---

## Closing Perspective

Foundation models will continue to improve in speed, cost efficiency, and raw factual breadth. Software whose core asset is a clever system prompt will remain fragile and easily displaced with every model release. Our bet is narrower and more structural: **treat pedagogy itself as a computational discipline**. Decouple mastery claims from teaching surfaces, govern instructional moves with forecast-aligned finite state automata, measure durable state across orthogonal knowledge and reasoning graphs, enforce multi-timescale and authority controls, and verify learning behind an epistemically quarantined wall. Everything else is mechanism. The core engine is live, measured, and ready for the harder work ahead — testing these abstractions with real learners over real time.
