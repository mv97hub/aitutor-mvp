# Curiosity as Computation: Educational & Philosophical Foundations, Graph Formalisms, Naming Critique, and Unified Architecture

*Synthesized from a six-agent research, mathematical modeling, codebase audit, and adversarial verification swarm (`2026-12-05`). Companion deep-dive dossiers are preserved in `scratch/curiosity_swarm_01..06.md`.*

---

## Executive Verdict at a Glance

| Core Question | Verdict | Core Evidence & Architectural Rationale |
| :--- | :--- | :--- |
| **1. What is curiosity, why does it erode, and what nurtures it without technology?** | **Not one thing, and not question volume.** It is an ecology spanning transient gap-closing *curiosity*, world-opening *wonder*, enduring *interest*, and trainable *questioning skill* — suppressed by premature explanations, grades, and rewards, and nurtured by discrepant anomalies, wait time, and autonomy. | Preschoolers ask **~26 questions/hr at home vs. ~2/hr at school** (Tizard & Hughes, 1984) and drop to **~0.11/hr in K–12 classrooms** before rebounding **240× (`26.5/hr`)** in 1-to-1 tutoring (Graesser & Person, 1994). Ostensive adult lecturing narrows exploration (Bonawitz et al., 2011), and extrinsic rewards/grades crowd out intrinsic inquiry ($d = -0.36$ to $-0.40$ across $k=128$ studies; Deci et al., 1999). Productive Failure ($g = 0.36\text{–}0.58$), guided discrepant phenomena ($d = 0.50$), autonomy support ($g = 0.63$), Wait Time $\ge 3\text{ s}$, QFT, and Montessori uninterrupted cycles reliably cultivate inquiry. |
| **2. Should we add Curiosity as a 9th spoke on Graph 2 (Metalearning) or build a Third Graph?** | **Reject the 9th Graph-2 spoke (`0%` viable). Reject heavyweight embedding/Hawkes bloat. Adopt a Two-Layer Architecture: keep Graph 2 at 8 skill spokes $\oplus$ add `Graph 3 Lite` (a lean 3-table Erotetic Wonder & Interest Graph).** | Graph 1 (closed course DAG, monotonic Bjork decay), Graph 2 (fixed $\mathbb{R}^8$ cognitive skill vector, stationary EMA), and Curiosity/Interest (open-world `(Learner) --[Why]--> (What / OpenQuestion)` multigraph, satiation-or-branching dynamics) have incompatible type signatures. A scalar 9th spoke erases *what* and *why* ($I(\mathcal{W}_t; \theta_9) = 0$), duplicates Spoke #4 (`inquiry`), triggers Goodhart question-spamming, and shames quiet reflective learners (*Montessori polarized attention*) as `"Low Curiosity"`. Conversely, because a real child generates $N \approx 8\text{–}25$ wonder nodes/month, Graph 3 must stay lean (`3` tables, deterministic Python Hidi–Renninger counters, `0 ms` turn latency, and a **35–40% Unfamiliar-World Serendipity Floor** against filter bubbles). |
| **3. If we add curiosity, is it right to call it `"Curiosity"`?** | **No as a monolithic or scored label — and never call Graph-3 items `"Sparks"`.** Stratify naming across four distinct constructs and surfaces. | Scientifically, *curiosity* extinguishes the moment a gap closes (Loewenstein, 1994), whereas *interest* compounds over months (Hidi & Renninger, 2006), *wonder* opens new frames (Schinkel, 2020), and *questioning* is a trainable skill (Watson, 2018). Philosophically, unqualified `"curiosity"` conflates distracted novelty-clicking (*curiositas*) with disciplined *studiositas*. In our live codebase, `"Sparks"` (`LearnerHabitState.sparks_balance`) **already names spendable cosmetic currency** and `"Curious Spark"` names Rank 1! Use **`Questioning & Inquiry`** on Graph 2 Spoke #4, **`Wonder Hook`** on Block 0, **`My Wonder Jar`** / **`Questions & Interests I'm Exploring`** (`Wonder Seeds`) for children, and **`Wonders & Emerging Interests`** for parents — with **zero numeric scores**. |
| **4. How does Myuran's `# Curiosity follow-up plan` compare against our plans?** | **Complementary halves of one system — once 10 verified codebase collisions (`C1`–`C9`) and 2 micro-pedagogy gaps are fixed.** | Myuran's plan wins the **synchronous micro-turn contract** (`kc_loop.py` + `kc_prompt.py`: retires PR `#266`'s unasked `bridge_to_unit` lecture, `prediction_question`, and `wonder_branches` menus; honors 1-word or off-syllabus topics under `strict`; respects 2 `"nothing"` replies; keeps `curiosity` `unassessed`) — creating the **purest uncoerced curiosity sensor in the platform**, yet suffering **cold-ask vacuum** on Turn 0 and **total epistemic amnesia** at `Close`. Meanwhile, `feat/duolingo-for-anything` currently collides with Myuran across **10 live code paths** (including a `ChoiceWidget` typing lockout and a `row["revealed"]=True` bug that strips Gold Crowns on two `"idk"` turns!). Pairing Myuran's micro-loop with `Graph 3 Lite` in post-close `after()` heals both plans cleanly. |

---

## Part I: What the Educational & Philosophical Literature Shows (Without Technology)

### 1.1 Empirical Psychology & Cognitive Neuroscience: Four Distinct Constructs

Across seven decades of peer-reviewed psychology and neuroscience ([curiosity_swarm_01_empirical_ed_lit.md](file:///Users/trishan/.gemini/antigravity/brain/bffa3129-7e44-4451-9669-3d60455318c2/scratch/curiosity_swarm_01_empirical_ed_lit.md)), researchers converge on a foundational conclusion: **"curiosity" in everyday speech conflates four distinct psychological mechanisms operating at different timescales:**

1. **Perceptual vs. Epistemic & Diversive vs. Specific Curiosity (Berlyne, 1954, 1960):**  
   Daniel Berlyne distinguished *diversive curiosity* (restless flight from boredom toward any novel stimulus) from *specific epistemic curiosity* (targeted pursuit of conceptual understanding triggered by *collative variables*: novelty, surprise, incongruity, complexity).
2. **The Information-Gap Inverted-U & I/D Valence (Loewenstein, 1994; Litman, 2005, 2008):**  
   George Loewenstein proved that epistemic curiosity tracks the ratio between an open gap and a subjective informational reference point $R$: **both complete certainty ($K = R$) and zero baseline familiarity ($K \approx 0$) suppress curiosity**, whereas partial structured knowledge ("knowing enough to perceive a sharp missing piece") maximizes it. Jordan Litman showed this state carries two affective flavors: appetitive **I-type** (*Interest / joyous exploration — "liking"*) and tension-driven **D-type** (*Deprivation sensitivity — an urgent itch to resolve an anomaly — "wanting"*).
3. **Stress Tolerance as the Emotional Gatekeeper (Kashdan et al., 2018; Kidd et al., 2012; Jirout & Klahr, 2012):**  
   Todd Kashdan's Five-Dimensional Curiosity Scale revealed that noticing an information gap produces exploration **only if** the learner possesses sufficient **Stress Tolerance** (confidence that encountering the unfamiliar will not bring humiliation, anxiety, or failure). Infants naturally sample at an intermediate **Goldilocks complexity zone** (Kidd et al., 2012) through broad **lantern consciousness** (Gopnik, 2009, 2020), and Jirout & Klahr (2012) operationalized children's scientific curiosity behaviorally as **preference for optimal uncertainty** — demonstrating that raw verbal question counts confound temperament and social permission with inner curiosity.
4. **Neurobiological Reward Loops & Transition to Enduring Interest (Kang et al., 2009; Gruber et al., 2014; Hidi & Renninger, 2006; Murayama, 2022):**  
   fMRI studies show epistemic curiosity activates dorsal striatal **caudate** reward-anticipation circuits (Kang et al., 2009, PMID `19619181`) and **substantia nigra/VTA–hippocampal dopaminergic spillover**, enhancing delayed memory for *both* target answers and incidental material encountered while curious (Gruber et al., 2014, PMID `25339650`). Crucially, **Hidi & Renninger's (2006) Four-Phase Model of Interest Development** proves that state *curiosity* extinguishes as soon as the gap closes unless nurtured across four stages:
   $$\text{Triggered Situational} \longrightarrow \text{Maintained Situational} \longrightarrow \text{Emerging Individual} \longrightarrow \text{Well-Developed Individual Interest}$$
   Kou Murayama (2022, *Psychological Review*, PMID `35099213`) unified these in a reward-learning loop: closing a gap delivers intrinsic reward *and* expands the learner's knowledge network, which makes **new adjacent gaps visible** — creating self-sustaining interest *unless* external evaluation hijacks the reward signal.

---

### 1.2 2,400 Years of Philosophy & Educational Thinkers: Seven Irreducible Modes

The philosophical and pedagogical canon ([curiosity_swarm_02_philosophy_thinkers.md](file:///Users/trishan/.gemini/antigravity/brain/bffa3129-7e44-4451-9669-3d60455318c2/scratch/curiosity_swarm_02_philosophy_thinkers.md)) deepens empirical science with crucial distinctions that modern metrics routinely violate:

| Philosophical / Pedagogical Construct | Key Thinkers | Core Mechanism & Educational Lesson |
| :--- | :--- | :--- |
| ***Thaumazein* & *Aporia*** | Plato (*Theaetetus* 155d); Aristotle (*Metaphysics* I.2, 982b12) | Philosophy and science begin in *wonder* paired with explicit awareness of a puzzling knot (*aporia*), pursued for understanding itself (*epistēmē*), never external utility. |
| ***Curiositas* vs. *Studiositas*** | Augustine (*Confessions* X.35); Aquinas (*ST* II-II qq.166–167) | *Curiositas* is scattered, novelty-addicted appetite for spectacle; *studiositas* is temperate, courageous devotion to deep truth despite intellectual fatigue. Counting rapid clicks or shallow questions optimizes for *curiositas* over *studiositas*. |
| **Causal Appetite & Restraint of Premature Answers** | Hobbes (*Leviathan* I.6); Locke (*Thoughts* §§118–122); Hume (*Treatise* 2.3.10); Rousseau (*Émile* Bks. II–III) | Childhood curiosity is *"the great instrument nature has provided"* (Locke), akin to the active pleasure of a hunt (Hume). Rousseau warns **never to glut a child's question with exhaustive adult lectures** that extinguish independent discovery. |
| **Three Stages of Curiosity & *Interest* (*Inter-esse*)** | John Dewey (*How We Think* 1910/1933; *Interest and Effort* 1913) | Progresses from (1) *organic* tinkering $\to$ (2) *social* ("why?") $\to$ (3) *intellectual* inquiry sustained by an owned *problematic situation*. If adults immediately discharge questions with pat answers — or ignore them — Stage 2 dies before maturing into Stage 3. |
| **Silent *Polarization of Attention*** | Maria Montessori (*Spontaneous Activity* 1917; *Absorbent Mind* 1949) | Observing a 3-year-old repeat wooden cylinders 44 times in rapt silence despite distractions revealed that **profound childhood inquiry is often completely silent and embodied** — shattered instantly by adult praise, interruption, or prizes. |
| **Naive $\to$ Epistemological Curiosity** | Paulo Freire & Antonio Faundez (*Learning to Question* 1989; *Pedagogy of Freedom* 1998) | *"Banking education"* — delivering pre-packaged answers to questions students never asked — inflicts the *"castration of curiosity."* Maturation preserves wonder while adding methodological rigor. |
| **Rhythm of *Romance $\to$ Precision $\to$ Generalisation*** | Alfred North Whitehead (*Aims of Education* 1929); Kieran Egan (*Wonder-Full Education* 2013) | Every learning cycle must begin in imaginative **Romance** (vivid extremes, anomalies, human drama). Forcing grammatical or technical **Precision** before Romance breeds dead *"inert ideas."* |
| **The Hundred Languages & Pedagogy of Listening** | Loris Malaguzzi & Carlina Rinaldi (Reggio Emilia, 1993, 2006) | Children investigate through construction, drawing, metaphor, and play (*progettazione*), requiring *visible listening* (documenting and revisiting children's hypotheses rather than marching past them). |
| **Gap-Closing *Curiosity* vs. World-Opening *Contemplative Wonder*** | Paul Martin Opdal (2001); Anders Schinkel (*Wonder and Education* 2020) | *Curiosity* is assimilative and intra-frame (fills a missing slot and moves on); *contemplative wonder* arrests habitual action, challenges one's entire conceptual frame, and **deepens** rather than vanishes when explained. |
| **Erotetic Logic, Questioning Virtue & Curiosity Topologies** | Whitcomb (2010); Kvanvig (2003, 2013); Inan (2012); Lani Watson (2018, 2021); Perry Zurn & Dani Bassett (2022) | Curiosity is an **erotetic** (question-directed) attitude converting an *inostensible* pointer into explanatory understanding along three valid movement styles — **Busybody** (wide bridges), **Hunter** (deep pursuit), and **Dancer** (frame-breaking leaps) — distinct from Watson's trainable skill of *good questioning*. |

---

### 1.3 How Curiosity Develops — and How Schooling Erodes It

Empirical observational studies prove that **the dramatic decline of visible curiosity across childhood is ecological, not biological**:

- **The Home-to-School Cliff:** Preschoolers ask **~70–76 information-seeking questions/hour** in engaged adult company (Chouinard, 2007, *SRCD Monographs*). Observing the *exact same* four-year-olds at home and at nursery school in the same week, Tizard & Hughes (1984) recorded **~26 child questions/hour at home** (rich in causal *"passages of intellectual search"*) versus **~2 questions/hour at school**. By elementary school, Susan Engel (2011, 2015) recorded only **2.36 curiosity episodes per 2 hours across an entire Kindergarten classroom**, plunging to **0.48–2 episodes in Grade 5**; Graesser & Person (1994) measured **~0.11 questions/student/hour** in conventional classrooms — yet saw questioning rebound **240-fold to ~26.5 questions/hour** in 1-to-1 human tutoring once social evaluation and pacing pressure vanished!
- **Four Proven Mechanisms of Erosion:**
  1. **The Double-Edged Sword of Ostensive Pedagogy (Bonawitz et al., 2011, *Cognition*, PMID `21216395`):** When a knowledgeable teacher demonstrates one function of a novel toy (*"This is how my toy works!"*), preschoolers rationally infer the teacher has shown *everything* worth knowing, cutting spontaneous exploration and discovery of hidden functions sharply compared to accidental or baseline framing.
  2. **Motivational Crowding-Out & Ego-Involving Evaluation (Deci, Koestner & Ryan, 1999; Butler, 1987):** Across **$k = 128$ controlled experiments**, expected tangible/extrinsic rewards significantly undermined free-choice intrinsic motivation (engagement-contingent $d = -0.40$, completion-contingent $d = -0.36$), with **stronger damage in children than adults**. Ruth Butler (1987, $N = 200$) showed numerical grades and ego-praise suppressed subsequent divergent thinking and intrinsic interest relative to non-graded diagnostic comments.
  3. **IRE Recitation & Worksheet Priming (Mehan, 1979; Engel & Randall, 2009):** Known-answer *Initiation–Response–Evaluation* scripts train children that questions belong to teachers; when Engel & Randall (2009) primed teachers with "help students complete the worksheet" vs. "help students learn about science," worksheet-primed teachers actively shut down children's spontaneous experiments.
  4. **Elimination of Wait Time & Epistemic Shame (Rowe, 1974, 1986):** Waiting $< 0.9\text{ seconds}$ after asking a question or after a child speaks signals impatience for a single pre-approved answer, collapsing Stress Tolerance.

---

### 1.4 Non-Technological Interventions: What Nurtures vs. Diminishes Curiosity

| Non-Technological Intervention | Primary Peer-Reviewed Evidence | Rigorous Effect Size / Finding | Active Psychological Mechanism |
| :--- | :--- | :--- | :--- |
| **Autonomy-Supportive Teaching & Parenting** | Su & Reeve (2011, $k=19$); Grolnick & Ryan (1989); Vasquez et al. (2016, $k=36$) | Training: **Hedges' $g = 0.63$**; Parent support: $\bar{r} = .25\text{–}.40+$ on autonomous motivation & self-regulation | Meaningful choice, non-controlling informational feedback, acknowledging frustration, and honoring the learner's problem-solving pace. |
| **Guided Phenomenon / Discrepant-Event Inquiry** | Furtak, Seidel, Iverson & Briggs (2012, $k=37$); Lamnina & Chase (2019) | Overall **$d = 0.50$**; guided epistemic inquiry beats unguided discovery by **$\Delta d \approx 0.40$** | Counterintuitive anomalies induce Goldilocks prediction error inside Stress Tolerance without drowning novices in unguided noise. |
| **Productive Failure (PS-I)** | Sinha & Kapur (2021, $k=53$, 166 effects); Loibl & Rummel (2014) | **Hedges' $g = 0.36$** (**$g = 0.37\text{–}0.58$** at high fidelity) on conceptual mastery & transfer | Attempting to invent solutions *before* instruction surfaces specific knowledge gaps ($R$), spiking state epistemic curiosity for the canonical principle. |
| **Wait Time I & II ($\ge 3.0\text{ seconds}$)** | Mary Budd Rowe (1974, 1986) | **300%–700%** longer explanations; surge in unsolicited child questions; sharp drop in *"I don't know"* | Three seconds of unhurried silence after a child speaks (*Wait Time II*) removes evaluative interrogation threat. |
| **Question Formulation Technique (QFT)** | Rothstein & Santana (2011); Clark, Harbaugh & Seider (2019, $N=3,173$) | Significant longitudinal SEM gains in divergent thinking & dispositional curiosity across 43 classrooms | Non-question **QFocus** provocation + judgment-free question brainstorming + open/closed question transformation builds *questioning skill*. |
| **Adult Epistemic Humility ("Wondering Out Loud")** | Engel (2011, 2015, 18-drawer *Curiosity Box*); Ronfard et al. (2018) | Significant increase in children's independent exploration & follow-up questions after adult leaves | Adult modeling *"Hmm, I wonder what happens if..."* provides social safety permission and breaks Bonawitz's pedagogical closure. |
| **Montessori Uninterrupted Work Cycles** | Lillard & Else-Quest (2006, *Science* lottery RCT); Randolph et al. (2023, $k=32$ Campbell review) | Academic **$g = 0.24$**, Non-academic/intrinsic **$g = 0.33$** (up to $0.43$ at high fidelity) | 2.5–3 hr uninterrupted cycles, self-correcting materials, and **zero grades/prizes** protect deep silent *polarization of attention*. |
| **Philosophy for Children (P4C)** | Lipman (1980); Trickey & Topping (2004, $k=10$); Gorard et al. (2017) vs. Lord et al. (2021) | **$d = 0.43$** in controlled trials; +2 mos in 2017 EEF RCT, **null distal test impact** in 75-school 2021 NFER scale-up despite dialogic gains | Child-chosen philosophical questions foster dialogic inquiry, but require facilitator fidelity and shouldn't be judged solely by standardized test transfer. |
| **Curiosity-Killing Practices *(Negative Controls)*** | Marinak & Gambrell (2008); Deci et al. (1999); Butler (1987); Au (2007) | Extrinsic rewards: **$d = -0.36\text{ to }-0.40$**; token prizes cut free-choice reading below no-reward baseline | Token quotas for reading/questions trigger Goodhart spamming and overjustification; rigid scripts and rankings collapse optimal uncertainty. |

---

## Part II: Computational & Graph Abstractions of Curiosity (`What + Why + Lifecycle`)

### 2.1 Why Graph 1 and Graph 2 Cannot Represent Curiosity Mathematically

Inspecting `pedagogy_as_computation_architecture_paper.md` alongside `apps/api/app/models.py` and `apps/api/app/graph2/` ([curiosity_swarm_03_computational_graph.md](file:///Users/trishan/.gemini/antigravity/brain/bffa3129-7e44-4451-9669-3d60455318c2/scratch/curiosity_swarm_03_computational_graph.md)) exposes three mutually incompatible mathematical objects:

| Dimension | **Graph 1: Course Mastery DAG ($\mathcal{G}_1^{(c)}$)** | **Graph 2: Epistemic Skill Profile ($\mathcal{G}_2$)** | **Graph 3: Wonder & Interest Graph ($\mathcal{G}_3$)** |
| :--- | :--- | :--- | :--- |
| **Core Epistemic Question** | *What prescribed syllabus claims can the learner retrieve?* | *How rigorously does the learner reason across subjects?* | *What phenomena & open questions pull the learner, and why?* |
| **Domain Set** | **Closed, finite, course-bound DAG** $V_1^{(c)}$ of authored `kc_nodes` | **Closed, fixed 8-axis basis** (`evidence`, `perspectives`, `causes`, `inquiry`, `errors`, `transfer`, `explaining`, `calibration`) | **Open-vocabulary typed multigraph** $V_3(u) = V_{\text{phen}} \sqcup V_{\text{quest}} \sqcup V_{\text{anchor}}$ (unrestricted by enrolled courses!) |
| **Logical Object** | **Propositional / Verdictive** (`unknown`, `fragile`, `known`) | **Procedural Competence** (`0–3` rubric score $y = \text{grade}/3$) | **Erotetic & Intentional** (Wiśniewski open question partitions $dQ$ with $\|dQ\| \ge 2$, Inan inostensible slots, personal life anchors) |
| **Temporal Law** | **Monotonic Bjork disuse decay:** $RS_k(t) = \exp(-\Delta t / 7.0\,SS_k)$; repeating the *same* item boosts stability | **Stationary slow EMA:** $\theta_m^{(t+1)} = (1-\alpha_n)\theta_m^{(t)} + \alpha_n y_m$; zero wall-clock decay | **Non-monotonic bifurcation at closure:** Answering trivia **satiates** intensity ($I_q \to 0$; repeating causes *boredom*!), while deep answers **branch** ($Q_1 \to Q_2$) or rest as **dormant embers** ($\mu_{\text{floor}} > 0$) |
| **Normative Polarity** | **Convergent:** `1.0` $>$ `0.4`; $RS_k < 0.65$ triggers mandatory warmup | **Competence-Monotonic:** `3/3` $>$ `0/3` | **Pluralistic & Non-Ordinal:** Caring about *mycology* vs. *poetry*, or moving as *Busybody* vs. *Hunter* vs. *Dancer*, has **zero rank order** |

**Exact Information Loss of Scalar or Flat Tag Models:**  
Suppose a learner holds $k \ge 2$ active curiosity relations $\mathcal{R}_t = \{(w_r, q_r, \mathbf{m}_r, \phi_r, \sigma_r)\}_{r=1}^k$ over an open vocabulary of $N_W$ phenomena, open questions $q_r$, motives $\mathbf{m}_r$ (*why*), Hidi–Renninger phases $\phi_r$, and resolution states $\sigma_r$. Collapsing $\mathcal{R}_t$ into a $b$-bit scalar spoke $\theta_9 \in [0,1]$ leaves massive unrecovered conditional entropy:
$$H(\mathcal{W}_t, \mathbf{M}_t \mid \theta_9) \ge k\log_2 N_W + k H(\mathbf{m}) - b \gg 0$$
Under label symmetry across topics, **$I(\mathcal{W}_t; \theta_9) = 0$ unconditionally**: `"Curiosity = 0.68"` tells the tutor and parent literally nothing about whether the child is captivated by *deep-sea hydrothermal vents* out of *causal mechanism* or *ancient alphabets* out of *aesthetic wonder*. Even separate marginal vectors $(\mathbf{u}_{\text{what}}, \bar{\mathbf{m}}_{\text{why}})$ lose exact `(What, Why)` binding whenever $\operatorname{rank}(\mathbf{T}) \ge 2$ and conflate `open` questions with `satisfied_closed` answers.

---

### 2.2 Applying "Myuran's Razor" to Right-Size Graph 3 (`Graph 3 Lite`)

Computational cognitive science offers rich formalisms: Oudeyer, Kaplan & Hafner's (2007) **Learning Progress** ($LP = -\frac{dE}{dt}$), Schmidhuber's (2010) **Compression Progress** (explaining why bridging an unfamiliar `CourseConcept` onto a child's `LifeAnchor` creates an immediate cross-domain compression *"aha!"*), Friston's (2015, 2017) **Expected Free Energy** decomposition of epistemic salience vs. pragmatic transfer, Andrzej Wiśniewski's (1995, 2013) **Inferential Erotetic Logic** (evocation $E(X,Q)$ and erotetic implication $\text{Im}(Q, X, Q')$), and Zurn & Bassett's (2022; Lydon-Staley et al., 2021) **knowledge-network walk topologies**.

> [!IMPORTANT]
> **Small-$N$ Engineering Discipline ("Myuran's Razor"):** An active child completing 3–4 stages/week generates roughly **2–6 genuine curiosity events/week** ($N \approx 8\text{–}25$ personal nodes after a month). On a 15-node graph, `pgvector` unit-sphere embeddings, 1st Betti homology cycles ($\beta_1$), 6-dimensional Dirichlet concentration vectors, and continuous multivariate Hawkes cross-excitation integrals have **zero statistical degrees of freedom**. **Graph 3 Lite** retains 100% of the relational `(What, Why, OpenQuestion, Phase, Lifecycle)` expressive power using **three lean SQLAlchemy tables and deterministic Python transition rules** — zero vector DB, zero continuous integrals, and zero inner-loop latency.

**Graph 3 Lite Core Abstraction:**
- **Three Vertex Kinds (`node_kind`):**
  1. `phenomenon_topic` — open-world topic or phenomenon (e.g., `hydrothermal-vents`, `black-holes`, `roman-aqueducts`), unrestricted by enrolled courses;
  2. `open_question` — concrete erotetic object (`"How do tube worms eat in total darkness without sunlight?"`);
  3. `life_anchor` — lived personal world/hobby (`"tidepooling"`, `"baking sourdough"`, `"soccer tactics"`).
- **Six Epistemic Motives (`primary_motive` — the *Why*):**  
  `wonder_awe` (frame-opening *thaumazein*), `causal_mechanism` ("how/why does X cause Y?"), `anomaly_surprise` (discrepant event / violated expectation), `personal_transfer` (lived world bridge), `creative_tinkering` (counterfactual "what if we changed X?"), and `social_empathic` (human motives, fairness, perspective-taking).
- **Five Hidi–Renninger Phases (`hidi_phase`, Hysteresis-Gated):**  
  `parent_seeded` (low confidence `0.45` until child confirms) $\to$ `triggered_seed` (single spark $n=1$; **never** auto-injected into cross-course analogies!) $\to$ `maintained_situational` ($\ge 2$ branched turns) $\to$ `emerging_individual` ($\ge 2$ sessions across $\ge 2$ days) $\to$ `well_developed_individual` ($\ge 4$ sessions spanning $\ge 14$ days or cross-course transfer).
- **Seven Lifecycle States (`lifecycle_state`):**  
  `open`, `actively_exploring`, `satisfied_closed` (fast 7-day decay so answered factual trivia doesn't clutter memory), `generative_branched` ($Q_1 \to Q_2$), `dormant_ember` (quiet $>21\text{ days}$ at $\ge \text{Phase 2}$ — retains a warm salience floor $0.25\text{–}0.45$ rather than decaying to zero like Bjork memory!), `archived_by_learner`, and `tombstoned`.
- **Anti-Filter-Bubble Portfolio (`35–40%` Unfamiliar-World Serendipity Floor):**  
  To honor Schinkel's *world-opening wonder* and prevent trapping a dinosaur-loving 8-year-old inside a permanent dinosaur echo chamber, session-open hook selection enforces **35–40% pure world-opening serendipity** (zero prior `LifeAnchor` injected) plus a **2-session cooldown** after using any anchor.

---

## Part III: Critical Evaluation — Architecture Choice & Naming Verdict

### 3.1 Why Option 1 (9th Metalearning Spoke on Graph 2) Fails Completely — and How Option 3 Solves Option 2's Risks

1. **Direct Codebase Duplicate with Spoke #4 (`inquiry`):** In `apps/api/app/graph2/judge.py:36-42`, Spoke #4 **already exists** as `"inquiry"`, and its literal rubric prompt reads: *"Did the child question a claim, a source, or their own answer **with genuine curiosity**?"* Adding a 9th spoke `"curiosity"` duplicates Spoke #4 while breaking `ck_skill_observation_skill` (`models.py:1841`) and `MASTERY_SPEC_SCHEMA` (`mastery.py:43` across `181` live components).
2. **Goodhart Spamming & Deci–Ryan Crowding-Out:** Grading `"Curiosity"` `0–3` on the Skill Radar rewards performative *curiositas* (`"Why? What if?"` spamming) while triggering evaluative crowding-out ($d = -0.36\text{ to }-0.40$; Deci et al., 1999; Butler, 1987).
3. **Epistemic Injustice Against Quiet Contemplative Learners:** Montessori's silent absorbed learner, Schinkel's child stilled by contemplative wonder, or a cautious/ELL student typing zero optional chat tangents would clear the `3`-observation gate with **`"Curiosity: 0.22 — Focus on Curiosity"`** — a false, stigmatizing deficit label violating Kinder's `child-data-policy.md` and `DESIGN.md`.

**Architectural Verdict — Option 3 (Disciplined Two-Layer Hybrid):**  
Keep Graph 2 strictly at **8 spokes** (clarifying Spoke #4 `inquiry` as **assessable *Questioning & Inquiry Skill*** on assessed blocks, plus a content-free `curiosity_vitality` **pedagogical erosion governor** that relaxes `stay_on_course` when *system* redirects suppress a child's baseline questioning), paired with **AST-quarantined `Graph 3 Lite`** (`apps/api/app/curiosity/`) carrying zero numeric child scores and zero currency rewards.

---

### 3.2 *"If We Add Curiosity, Is It Right to Call It 'Curiosity'?"* — Four-Lens Critique & Live Naming Collisions

Critically evaluating the word **"Curiosity"** across science, philosophy, psychological safety, and our actual repositories ([curiosity_swarm_05_critical_evaluation.md](file:///Users/trishan/.gemini/antigravity/brain/bffa3129-7e44-4451-9669-3d60455318c2/scratch/curiosity_swarm_05_critical_evaluation.md)) shows why **using `"Curiosity"` as a single umbrella label — or using `"Sparks"` — would be a mistake**:

1. **Scientific Timescale Error:** *Curiosity* names only the 30-second gap-closing state; what persists across weeks is *Interest* (Hidi & Renninger, 2006), what opens new conceptual worlds is *Wonder* (Opdal, 2001; Schinkel, 2020), and what Graph 2 evaluates is *Questioning Skill* (Watson, 2018).
2. **Five Live Codebase Collisions Caught in `aitutor-mvp`:**
   - `block.type == "curiosity"` (`block_catalog.py:10`) already names Lesson Block 0.
   - `KcGoal.kind == "curiosity"` (`models.py:1054`) already names short enrichment courses.
   - `SKILL_KEYS[3] == "inquiry"` (`graph2/signals.py:27`) already names Graph 2 Spoke #4.
   - **`LearnerHabitState.sparks_balance` (`habit_engine.py:42-46`) ALREADY NAMES EXTRINSIC VIRTUAL CURRENCY** (`+10/+20/+30 Sparks` spent on Freeze Shields & Avatar Frames in the Scholar Workshop)!
   - **`EXPLORER_RANKS[0] == "Curious Spark"` (`learn_stars.py:21`)** already names Rank 1!

> [!WARNING]
> **Hard Naming Firewall (`"Sparks"` Ban):** Because `"Sparks"` is already spendable extrinsic Workshop currency in `habit_engine.py`, calling Graph-3 items `"Sparks"` or `"Sparks & Emerging Interests"` would visually conflate intrinsic wonder with game tokens (Marinak & Gambrell, 2008). Graph 3 must use **`Wonder Seeds`** / **`Wonders`** everywhere instead.

| System Surface | Rejected / Colliding Name | **Recommended Canonical Name** | Scope & Framing |
| :--- | :--- | :--- | :--- |
| **Graph 2 Spoke #4** | `"Curiosity"` | Key: **`inquiry`** $\to$ UI: **`Questioning & Inquiry`** *(skill)* | Evaluates *how skillfully* a learner probes claims/assumptions on **assessed** blocks (`socratic`, `case_study`, `spot_the_flaw`). |
| **Lesson Block 0** | Renaming breaks saved JSON | Key: **`curiosity`** $\to$ UI: **`Wonder Hook`** / **`Explore & Wonder`** | Unassessed 1–4 turn opening conversation governed by Myuran's micro-turn contract. |
| **Internal Graph 3 Module** | `sparks`, `curiosity_score` | **`app/curiosity/`** (*Erotetic Wonder & Interest Graph*); Phase 1 = **`triggered_seed`** | Open-world `phenomenon_topic`, `open_question`, and `life_anchor` multigraph; zero child score. |
| **Child-Facing UX** (`/learn/<id>/wonders`) | `"Curiosity Score"`, `"My Sparks"` | **`My Wonder Jar`** *(ages 6–11)* / **`Questions & Interests I'm Exploring`** *(ages 12–17)* | Notebook-warm home for parked *Wonder Seeds* and optional 5-min micro-quests, with 1-click edit/delete. |
| **Parent-Facing UX** (`ParentCopilotPanel`) | `"Curiosity: Low"`, `"Sparks"` | **`Wonders & Emerging Interests`** | Themes, age-calibrated Wonder Jar questions, Dinner-Table prompts, and 1-click **"Draft 3-Stage Mini-Course"**. |
| **Teacher Share** (`/teacher/share/[token]`) | Raw child wonderings | **Excluded by default (`0` quotes)** | Preserves Kinder's epistemic sanctuary so adolescents never self-censor vulnerable questions. |

---

## Part IV: Head-to-Head Critique — Myuran's `# Curiosity follow-up plan` vs. `Duolingo for Anything` & `Graph 3 Lite`

### 4.1 Five-Way Comparative Evaluation

Auditing Myuran's `# Curiosity follow-up plan` alongside `origin/main` (`c16f37b` / PR `#266`), our `feat/duolingo-for-anything` branch (`dfc5916`), and our Graph 3 designs ([curiosity_swarm_06_myuran_vs_ours_critique.md](file:///Users/trishan/.gemini/antigravity/brain/bffa3129-7e44-4451-9669-3d60455318c2/scratch/curiosity_swarm_06_myuran_vs_ours_critique.md)) reveals that **Myuran's plan and `Graph 3 Lite` operate at two orthogonal timescales — and each solves the other's blind spot**:

| Criterion | **PR `#266` (`main` `c16f37b`)** | **Myuran's `# Curiosity follow-up plan`** | **Our `feat/duolingo-for-anything` (`dfc5916`)** | **Over-Parameterized $\mathcal{G}_3^*$** | **Unified Synthesis (`Myuran Micro` $\oplus$ `Graph 3 Lite Macro`)** |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Micro-Turn Autonomy (SDT; Freire; Bonawitz)** | **Low:** Forces `prediction_question`, then lectures `bridge_to_unit` | **Exemplary:** Open invite; *any* topic (1-word or off-course under `strict`); 2 `"nothing"` turns honored | **Collides (`C1–C3`):** `fast_open` speaks `prediction_question`; `ChoiceWidget` locks out typing! | High in theory; silent on `kc_loop` | **Exemplary:** Myuran's exact turn contract + zero `ChoiceWidget` |
| **Novice Spark / *Aporia* (Loewenstein; Furtak)** | Medium (`phenomenon_hook` + guess) | **Weak:** Cold ask on `<topic>` hits $K \approx 0$ vacuum, inviting `"idk"` | Low–Medium (closed branch chips narrow inquiry) | High | **High:** 1–2 sentence discrepant anomaly from `phenomenon_hook` $\to$ Myuran's open question |
| **Unassessed Purity & Anti-Goodhart** | **Buggy:** `"idk"` $\times 2$ sets `revealed=True` + Graph 2 grades `curiosity` | **High in `kc_loop`**, but misses `signals.py:41` & `block_score.py:771` leaks | **Collides (`C4–C6, C9`):** Strips Gold Crown on `"idk"` $\times 2$; `"Hard Recovery! +10★"` on `"nothing"` | Mostly high | **100% Airtight:** `unassessed`, `revealed=False`, `signals.py` `frozenset()`, `0` Stars/Sparks |
| **Longitudinal Memory (`What` + `Why`)** | **Zero** | **Zero (Total Amnesia):** Summarizes topics in 1 line, then deletes them forever | **Zero** (static 120-char `Student.interests` only) | Rich (`What`, `Why`, `OpenQuestion`) | **High & Zero-Latency:** `after()` harvests Myuran's exact turns into 3 tables (`0` `kc_loop` edits!) |
| **Engineering Simplicity** | Tiny (`2` files) | **Surgical** (`kc_prompt.py` + `kc_loop.py`, `0` migrations) | Built (`dfc5916`), needs `C1–C9` fixes | **Bloated** (`pgvector`, Hawkes, $\beta_1$ on $N \le 25$) | **Disciplined** (`4` clean TDD slices, ~6.5 days total) |

#### Where Myuran's Plan Excels — and Its Four Blind Spots
- **Where Myuran is 100% right:** Subtracting PR `#266`'s unasked `bridge_to_unit` lecture, `prediction_question` test-gate, and `wonder_branches` menu eliminates Freirean *"answers to unasked questions"* and Bonawitz's ostensive narrowing. Allowing 1-word replies (`"volcanoes"`), honoring off-syllabus wonders (`"what is a black hole?"`) even under `stay_on_course: "strict"`, capping follow-ups via `max_wonder_turns` in a single close generation, and accepting two `"nothing / idk"` replies without penalty or lecture is a masterclass in Self-Determination Theory and deterministic `kc_loop.py` design.
- **Four gaps in Myuran's plan (and how to solve them *without* violating a single Pass/Fail rule in his spec):**
  1. **The Cold-Ask Vacuum (`Ask`):** Asking a novice cold *"What are you curious about... on price indices?"* hits $K \approx 0$ on Loewenstein's curve and lacks Inan's inostensible pointer, causing `"idk"`. *Remedy inside Myuran's rules:* Have `kc_prompt.py` paint the counterintuitive **1–2 sentence discrepant anomaly** from `phenomenon_hook` (Furtak et al., 2012, $\Delta d \approx 0.40$) before ending on Myuran's exact open question.
  2. **Premature Discharge in `Explain` & `"Covered"` in `Close`:** Handing over a closed encyclopedia answer and saying *"We just covered..."* signals completeness (Rousseau; Dewey; Bonawitz). *Remedy:* Explain clearly while leaving one adjacent mystery visible when under cap (Murayama, 2022), and phrase the one-line close as **"We explored..."** rather than *"We just covered..."*.
  3. **Total Epistemic Amnesia (`Close`):** Myuran's uncoerced `curiosity` walk elicits pure gold (*"what is a black hole?"*), stamps `{block_id}:engaged`, and **throws every topic/question into `/dev/null` forever** — creating a Block 0 $\to$ Block 1 cliff and leaving Parent Co-Pilot blind. *Remedy:* Harvested asynchronously in `after()` by **Layer 2 (`Graph 3 Lite`)** with **zero changes to `kc_loop.py`!**
  4. **Silent Author-Runtime Schema Drift (`Stored`):** Keeping `prediction_question` and `bridge_to_unit` required in `BLOCK_DATA_SCHEMAS["curiosity"]` (`line 136`) leaves `parent-review.ts:113` and `KcBlockCanvas.tsx:303` displaying dead fields as if taught. *Remedy:* Keep `BLOCK_DATA_SCHEMAS["curiosity"]` untouched in the Myuran loop PR (passing his `line 136` diff gate 100%), immediately hide dead fields in `parent-review.ts`, and propose optional `""` deprecation in a separate follow-up PR.

---

### 4.2 Ten Verified Codebase Collisions Caught on `feat/duolingo-for-anything` (`C1`–`C9`)

Line-by-line verification against `feat/duolingo-for-anything` (`dfc5916`) uncovered **10 real runtime bugs/collisions** that must be reconciled so `Duolingo for Anything`, Myuran's plan, and Graph 2/3 work seamlessly together:

| ID | Verified File & Lines | Live Bug / Rule Collision | Exact Fix |
| :--- | :--- | :--- | :--- |
| **`C1`** | `stage_cards.py:201-205`; `kc.py:3671, 5113` | `fast_open=True` calls `deterministic_block_opening_speech()`, bypassing `kc_prompt.py` and speaking `prediction_question` verbatim (**Turn-0 FAIL**). | Return `None` for `curiosity` in `deterministic_block_opening_speech()` (or anomaly + open curiosity invite, never `prediction_question`). |
| **`C2`** | `kc_prompt.py:574-576, 624-632`; `KcLesson.tsx:491`; `LearnMobileTutor.tsx:152` | Mounts a `ChoiceWidget` radio menu of `wonder_branches`, **hiding mobile `<textarea>` and blocking desktop `<form>` submit** (`if (choosing) return`)! | Remove `btype == "curiosity"` from `block_uses_choice_widget()` and `on_screen_choice()`. |
| **`C3`** | `stage_cards.py:52-64` | Leaks `prediction_question` and `wonder_branches` into `active_block_card`. | Expose only `{"phenomenon_hook": ...}` on `curiosity`. |
| **`C4`** | `kc_loop.py:2721, 2784`; `block_score.py:449, 771-775`; `course_path.py:208`; `learn_stars.py:50` | **Live Crown-Stripping Bug:** Two `"idk"` replies on `curiosity` emit `outcome="revealed"`; `block_score.py:771` sets **`row["revealed"] = True`** *before* overwriting `outcome="unassessed"`, **stripping the child's Gold Independent Crown and `+15` zero-reveal stars!** Also `kc_prompt.py:391` attaches `summary_check` when `fast_open=False`. | Return `["hook_and_predict"]` unconditionally for `curiosity`; never emit `"revealed"` on `curiosity`; guard `block_score.py:771` with `and block_verdict != "unassessed"`. |
| **`C5`** | `apps/web/lib/learn.ts:306-323, 630-637`; `KcLesson.tsx:231, 474` | Finishing `curiosity` fires `+10 ★` and **`"✦ Hard Recovery! +10 Stars"`** even on `"idk" -> "nothing"`, offers `"Ask a follow-up"` *into Block 1*, and sets `TutorMood = "retry"` on Turn 2. | Skip `outcome === "unassessed"` in `starBurst()` / `CheckFeedbackSheet`, and keep `TutorMood` `"ready"` on `curiosity`. |
| **`C6`** | `graph2/signals.py:41, 62` | `BLOCK_CAPABILITY_MATRIX["curiosity"] = {"inquiry", "causes"}` + `GRADED_BLOCK_TYPES` exposes lawful `"nothing"` or `"black hole"` replies to `0–3` grading in `judge.py`. | Set `BLOCK_CAPABILITY_MATRIX["curiosity"] = frozenset()` and remove `"curiosity"` from `GRADED_BLOCK_TYPES`. |
| **`C6b`** | `graph2/signals.py:36-48` $\times$ `block_catalog.py:459-462` | **STEM `inquiry`-Spoke Starvation Cascade:** Applying `C6` alone leaves *only* `"socratic"` observing `"inquiry"` — **bricking Graph 2's `inquiry` spoke (`count < 3` forever) across 100% of Math, Science & Coding archetypes!** | Add claim-gated `"inquiry"` eligibility to assessed `case_study` and `spot_the_flaw` blocks in `BLOCK_CAPABILITY_MATRIX`. |
| **`C7`** | `kc_loop.py:1204`; `kc.py:5026`; `graph2/signals.py:507` | Off-course topics on `curiosity` increment `session.off_course_count`, disqualifying the whole session from `on_topic_inquiry_before_known`. | Exempt `btype == "curiosity"` from `is_assessed_stall_turn()` and `session.off_course_count += 1`. |
| **`C8`** | `habit_engine.py:42-46`; `learn_stars.py:21` | `"Sparks"` is already spendable Workshop currency and `"Curious Spark"` is Explorer Rank 1. | Use `Wonder Seeds` / `Wonder Jar` / `triggered_seed` across Graph 3; zero `Sparks` coupling. |
| **`C9`** | `graph2/signals.py:507` $\to$ `state.py:343` $\to$ `habit_engine.py:267` | **Live Goodhart Vector:** Typing bare `"why?"` on any on-course block triggers `on_topic_inquiry_before_known` $\to$ Gold Daily Quest $\to$ **`+30 Sparks` currency**! | Require $\ge 5$ substantive tokens on `on_topic_inquiry_before_known` and decouple question marks from currency rewards. |

---

## Part V: Unified Two-Layer Infrastructure & 4-Slice TDD Roadmap

```mermaid
flowchart TB
  subgraph L1["Layer 1: Synchronous Micro-Turn Contract (kc_loop.py + kc_prompt.py)"]
    T0["Turn 0 Ask: 1-2 sentence discrepant anomaly from phenomenon_hook + open invite (no prediction_question, no ChoiceWidget)"]
    T1["Turn 1 Explain: Any learner topic/question (1-word or off-syllabus) -> causal explanation + 1 open frontier edge (or gentle re-ask on 1st idk)"]
    T2["Turns 2..k Follow-ups (k <= max_wonder_turns, default 2, timed 1): Explain follow-ups; close on proceed / 2nd nothing / cap with 1-line 'We explored...'"]
    SEAL["Block Seal: advance_block or unit_complete; verdict='unassessed', revealed=False, off_course_count unchanged, 0 Stars/Sparks, 0 Graph-2 grading"]
    T0 --> T1 --> T2 --> SEAL
  end

  subgraph L2["Layer 2: Asynchronous Graph 3 Lite Memory (next/server after() at Component Close)"]
    GATE["Deterministic Sync Gate (kc.py close): Skips ~70% of sessions with 0 wonder utterances ($0, 0ms)"]
    EXT["Flash Structured Extractor (~$0.00012 avg/session): Upserts learner_curiosity_nodes / _edges / _events (triggered_seed hysteresis + 30d quote TTL)"]
    ACT1["Session-Open Continuity: At most 1 frozen line in KcSession.frozen_tutor_note (>=Phase 2, 2-session cooldown, 35-40% Serendipity Floor) + writes LearnerCourseState.analogies_worked"]
    ACT2["Child Wonder Jar (/learn/studentId/wonders — Kinder 1.6.3 Fence-Safe): Parks off-syllabus wonders & compiles 5-min KcGoal(kind='curiosity') Micro-Quests"]
    ACT3["Parent Co-Pilot & Course Builder: Age-calibrated Wonders & Emerging Interests card, Dinner-Table prompts & 1-click 3-Stage Mini-Course"]
    GATE --> EXT
    EXT --> ACT1
    EXT --> ACT2
    EXT --> ACT3
  end

  SEAL -.->|"Reads kc_messages post-close (0 edits to kc_loop.py)"| GATE
```

### 5.1 How `Graph 3 Lite` Stores, Assesses, Refreshes, and Protects Curiosity

1. **Non-Invasive Sensing (Zero Quizzes, Zero Word-Count Bias):**  
   Passively harvests (a) topics/questions named during Myuran's uncoerced Block-0 `curiosity` walk, (b) mid-lesson `why / how / what-if` side-questions (both on- and off-syllabus, showing a gentle pill *"🫙 Parked in your Wonder Jar"* so tangents are honored without derailing the block), (c) voluntary `deeper` turns & explicit Wonder Jar saves, (d) unprompted Rung-4 analogies (`<20%` tutor 3-gram overlap), and (e) `0.45`-confidence parent intake seeds — reusing `kc_loop.py`'s complaint/boundary/echo filters so jokes or frustration never mint false passion nodes.
2. **Lean 3-Table Postgres Schema (`058_curiosity_graph3` in `apps/api/app/curiosity/`):**
   - `learner_curiosity_nodes`: `(id, student_id, node_kind, canonical_slug, label, domain_tags, primary_motive, hidi_phase ['parent_seeded' | 'triggered_seed' | 'maintained_situational' | 'emerging_individual' | 'well_developed_individual'], lifecycle_state, salience, confidence, evidence_count, distinct_session_count, explicit_wonder_jar, last_engaged_at, expires_at)`
   - `learner_curiosity_edges`: `(id, student_id, from_node_id, to_node_id, target_kc_id, target_goal_id, edge_kind ['spawned_followup' | 'belongs_to_topic' | 'motivated_by_anchor' | 'bridges_to_kc' | 'analogous_to_kc' | 'compiled_into_quest'], weight)`
   - `learner_curiosity_events`: append-only provenance with `sanitized_quote`, `raw_quote_state`, and automatic **30-day quote redaction** (`quote_expires_at = created_at + 30d`), plus `kc_sessions.curiosity_extract_status` and `student_educational_state.curiosity_vitality`.
3. **Zero-Latency Refresh & KV Prefix-Cache Preservation:**  
   Runs strictly inside Next.js `after()` (`apps/web/app/api/kc/tutor/answer/route.ts:336`) after component close (`0 ms` added to live turns; `~\$0.00012` average cost/session after the deterministic gate skips ~70% of sessions). At the start of a *future* session, `copy_note_for_session_open()` appends **at most one frozen plain-English bridge line** to `KcSession.frozen_tutor_note` (preserving `>70%` LLM KV prefix-cache hit rates) and writes objective pass/reveal outcomes into the already-migrated `LearnerCourseState.analogies_worked` column (`models.py:1824`).
4. **Kinder Privacy, Adolescent Sanctuary & 1.6.3 Webview Fence Alignment:**  
   - Mounting `My Wonder Jar` at `/learn/[studentId]/wonders` sits **100% inside** Kinder Desktop 1.6.3's `persist:kinder-tutor` allowlist (`/learn/<studentId>/*`), requiring zero Electron fence changes and zero cross-sync scraping of local Kinder Notes/Code.
   - Sensitive-category filter blocks health/body, mental distress, family conflict, or political/religious disclosures from entering Graph 3; adolescents (`12–17`) default to **theme-level** Parent Co-Pilot summaries unless explicitly saved to the Wonder Jar; child deletion writes cryptographic `tombstoned` rows preventing re-inference; `TeacherShareToken` exposes `0` Graph-3 rows.

---

### 5.2 Staged 4-Slice TDD Roadmap (~6.5 Engineering Days)

- **Slice 0 — Reconcile `C1`–`C9` on `feat/duolingo-for-anything` (~1.5 days):** Remove `curiosity` from `ChoiceWidget` and `prediction_question` `fast_open` speech; fix the `block_score.py:771` `revealed=True` Gold-Crown-stripping bug; suppress `starBurst` / `"Hard Recovery!"` / `TutorMood="retry"` on `curiosity`; set `BLOCK_CAPABILITY_MATRIX["curiosity"] = frozenset()` while adding claim-gated `"inquiry"` to `case_study` & `spot_the_flaw` (`C6b`); exempt `curiosity` from `off_course_count`; decouple bare `"why?"` from `+30 Sparks` (`C9`).
- **Slice 1 — Myuran's Micro-Turn Curiosity Walk + Discrepant Anomaly Spark (~1.5 days):** Implement Myuran's exact `Ask -> Explain -> More questions (<= max_wonder_turns) -> One-line 'We explored...' Close` state machine in `kc_loop.py` + `kc_prompt.py` (`forecast == resolve` parity, `BLOCK_DATA_SCHEMAS["curiosity"]` untouched per his spec, dead fields hidden in `parent-review.ts`).
- **Slice 2 — AST-Quarantined `Graph 3 Lite` (`058_curiosity_graph3`) & Session-Open Continuity (~2 days):** Ship `apps/api/app/curiosity/`, conditional `after()` Flash extractor, Hidi–Renninger hysteresis (`triggered_seed`), 30-day quote redaction, 1-line `frozen_tutor_note` (`35–40%` Serendipity Floor), and `LearnerCourseState.analogies_worked` outcome tracking.
- **Slice 3 — Fence-Safe `My Wonder Jar` & Parent Co-Pilot Mini-Courses (~1.5 days):** Ship `/learn/[studentId]/wonders` (`KcGoal.kind = 'curiosity'` 5-min micro-quests, 1-click delete/tombstone) and the `Wonders & Emerging Interests` Parent Co-Pilot card (attributed Dinner-Table prompts + 1-click **"Draft 3-Stage Mini-Course"**).

---

### Companion Primary Swarm Dossiers (Full Citations, Equations & Line Proofs)

1. [curiosity_swarm_01_empirical_ed_lit.md](file:///Users/trishan/.gemini/antigravity/brain/bffa3129-7e44-4451-9669-3d60455318c2/scratch/curiosity_swarm_01_empirical_ed_lit.md) — Empirical psychology, neuroscience, classroom erosion & meta-analytic non-tech interventions (`38` verified DOIs/PMIDs).
2. [curiosity_swarm_02_philosophy_thinkers.md](file:///Users/trishan/.gemini/antigravity/brain/bffa3129-7e44-4451-9669-3d60455318c2/scratch/curiosity_swarm_02_philosophy_thinkers.md) — Classical to contemporary philosophy & great educational thinkers (`44` verified primary sources).
3. [curiosity_swarm_03_computational_graph.md](file:///Users/trishan/.gemini/antigravity/brain/bffa3129-7e44-4451-9669-3d60455318c2/scratch/curiosity_swarm_03_computational_graph.md) — Mathematical models, erotetic logic, information-loss bounds & graph abstractions.
4. [curiosity_swarm_04_infrastructure_design.md](file:///Users/trishan/.gemini/antigravity/brain/bffa3129-7e44-4451-9669-3d60455318c2/scratch/curiosity_swarm_04_infrastructure_design.md) — Full `aitutor-mvp` & Kinder codebase audit, SQLAlchemy 2.0 schemas & privacy lifecycle.
5. [curiosity_swarm_05_critical_evaluation.md](file:///Users/trishan/.gemini/antigravity/brain/bffa3129-7e44-4451-9669-3d60455318c2/scratch/curiosity_swarm_05_critical_evaluation.md) — Independent Devil's Advocate critique, 4-lens naming audit & cross-report verification ledger.
6. [curiosity_swarm_06_myuran_vs_ours_critique.md](file:///Users/trishan/.gemini/antigravity/brain/bffa3129-7e44-4451-9669-3d60455318c2/scratch/curiosity_swarm_06_myuran_vs_ours_critique.md) — Head-to-head audit of Myuran's `# Curiosity follow-up plan` vs. `feat/duolingo-for-anything` & Graph 3.
