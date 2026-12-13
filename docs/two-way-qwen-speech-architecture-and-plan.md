# Two-Way Speech in Tutor (`Qwen Audio 3.1` ASR + Prompt-Driven TTS) — Architecture & E2E TDD Engineering Scope

- **Date:** 2026-12-12
- **Status:** Owner-Approved Specification (Approved 2026-12-13 · Ready for E2E TDD Implementation)
- **Target Repository:** `mv97hub/aitutor-mvp` (*"Duolingo for Anything"* — Web & Mobile Tutor)
- **Models Selected (via OpenRouter):**
  - **Speech Production (TTS Primary):** `qwen/qwen-audio-3.1-tts-next` (`POST https://openrouter.ai/api/v1/audio/speech`, `$0.93/M` input · `$1.87/M` output)
  - **Speech Production (TTS Automatic Failover):** `qwen/qwen-audio-3.1-tts-flash` (`POST https://openrouter.ai/api/v1/audio/speech`, `$0.23/M` input · `$1.87/M` output)
  - **Speech Recognition (ASR / STT):** `qwen/qwen-audio-3.1-asr-flash` (`POST https://openrouter.ai/api/v1/audio/transcriptions`, `$0.15/M` input · `$0.47/M` output)

---

## 1. Locked Design Decisions (Owner Alignment Summary)

| # | Decision Branch | Locked Owner Choice | Architectural Consequence |
| :--- | :--- | :--- | :--- |
| **D1** | **Product Surface Scope** | **Standalone Web & Mobile Tutor only**; disable both TTS and microphone when embedded inside Kinder Desktop (`Electron <webview>`). | Zero changes to `lunr-studio/kinder-computers` (`apps/kinder-1-6`), Build 50 signing entitlements, or `child-data-policy.md`. Embedded Electron guests are detected deterministically via `User-Agent` (`/\bElectron\//i`) and `X-Kinder-Embedded` guard. |
| **D2** | **Model Pipeline Topology** | **Modular Edge Transducers around existing POMDP Loop:** `qwen-audio-3.1-asr-flash` → deterministic `kc_loop.py` → streamed `qwen-audio-3.1-tts-next` (with automatic `tts-flash` fallback). | Preserves `100%` of deterministic Python invariants (`forecast ≡ resolve`, JSON schema structured outputs, `>= 65%` 3-gram parroting caps, monotonic `REVEAL_CAP` Gold-Crown latches, and `turn_receipt.py` idempotency). Reuses existing `OPENROUTER_API_KEY` on `apps/web`. |
| **D3** | **Spoken Input & Turn Submission UX** | **Transcribe-to-Composer by default** (populates `<textarea>` for glance/edit/append + explicit Send), **PLUS opt-in `"Hands-Free Voice Mode"`** with a `1.5s` cancelable auto-send countdown. | Prevents noisy household background audio or ASR slips from unfairly burning a scored retry (`max_retries_before_reveal`), Silver/Gold Crown attempt, or exam answer while supporting low-friction conversational flow. |
| **D4** | **TTS Playback Policy & Readable Surfaces** | **Smart UDL Auto-Play + Tap-to-Listen (`🔊`) everywhere:** tap-to-listen by default; **auto-play ON** for Hands-Free Mode, `age <= 8`, or `dyslexia_reading_friendly` / `ell_language_support` profiles, with **instant barge-in stop** on mic/typing. | Avoids slowing down fluent Grade 6–12 silent readers (`~240 wpm` vs. `~150 wpm` speech) and respects browser first-gesture autoplay rules, while giving early readers and UDL learners seamless read-aloud across chat replies, `StageStimulusCard` stimuli, warmups, placement, and exams. |
| **D5** | **Prompt-Driven Voice Identity (`tts-next`)** | **5 Seed-Pinned Educator Voice Presets** mapped deterministically from `TutorProfile.voice.persona` & UDL tone (*Warm Coach, Calm Mentor, Storyteller, Curious Explorer, Gentle Guide*) + learner speed pill (`0.85x` / `1.0x` / `1.15x`; auto `0.9x` for `age <= 8`, Dyslexia, or ELL). | Eliminates turn-to-turn timbre drift inherent in unconstrained prompt-driven TTS and bounds cache key cardinality to `5` presets so static curriculum openings and passages achieve high `SHA-256` cache hit rates. |
| **D6** | **Activity Coverage & Spoiler Quarantine** | **Enable 2-way speech across all 4 learner surfaces** (`KcLesson`, `MemoryWarmupCard`, `CoursePlacementModal`, `BlindExamClient`), enforcing **spoiler-quarantined ASR context hints** on assessments. | Teaching turns pass active `KcNode` domain vocabulary to boost child pronunciation accuracy; `retrieval_check:recall`, `MemoryWarmupCard`, `CoursePlacementModal`, and `BlindExamClient` pass **course title only (`0` target answer terms)** so ASR priors never auto-correct a mumble into the answer key. |
| **D7** | **Child Privacy, Retention & Parent Governance** | **Zero child-audio storage** (ephemeral RAM-only ASR + OpenRouter `provider.data_collection: "deny"`; cache only Tutor's synthetic TTS), **2-way speech ON by default**, and **Parent Portal override** (`"two_way"` \| `"listen_only"` \| `"off"`). | Zero raw child voice bytes ever write to Postgres, disk, object storage, or logs (avoiding COPPA `16 CFR Part 312` persistent voiceprint/media liability). Parent override is enforced at **Level 3** of the Six-Level Precedence Lattice (`child_profile` + `parent_policy_locks`). |
| **D8** | **Render Caching & Outage Resilience** | **Zero-new-service 2-tier TTS cache** (Next.js in-memory LRU + bounded Postgres `tts_audio_cache` for shared static openings & stimulus passages, logged in `token_usage.py`), with `tts-next → tts-flash` failover and clean text-only toast on full outage (never robotic browser `speechSynthesis`). | Works natively on Render's existing **Next.js + FastAPI + Postgres** topology (`0` Redis/S3 dependencies), survives container deploys for shared curriculum audio, and maintains consistent human voice quality. |

---

## 2. End-to-End System Architecture & Service Boundary Discovery

### 2.1 Aligning With `aitutor-mvp`'s Actual Render Topology

Codebase inspection revealed a critical service split that dictates where the OpenRouter audio calls must execute:
1. **`apps/web` (Next.js Node Runtime, `aitutor-mvp-web.onrender.com`):** Holds `process.env.OPENROUTER_API_KEY` (see `apps/web/lib/language-model.ts`) and executes all external model I/O (`apps/web/app/api/kc/tutor/speak/route.ts`, `answer/route.ts`, `exam/*/route.ts`).
2. **`apps/api` (FastAPI + SQLAlchemy/Postgres, `aitutor-mvp.onrender.com`):** Owns the deterministic Python POMDP state machine (`kc_loop.py`, `kc_prompt.py`), spoiler-free stimulus compilation (`stage_cards.py`), `effective_child_profile` & `parent_policy_locks` (`models.py`, `parent_copilot.py`), `TutorTokenUsage` cost accounting (`token_usage.py`), and the new bounded `tts_audio_cache` Postgres table.

> [!IMPORTANT]
> **Keep External Provider Credentials Single-Homed in `apps/web`:** Routing `/api/kc/speech/asr` and `/api/kc/speech/tts` through Next.js Node Route Handlers (`export const runtime = "nodejs"`) means **zero Render secret duplication** is required, streaming audio chunks pipe straight from OpenRouter to the browser over HTTP chunked transfer, and FastAPI stays `100%` deterministic and network-hermetic during `pytest` runs.

```mermaid
flowchart LR
    subgraph Browser["Web & Mobile Browser (Non-Electron Only)"]
        MIC["Mic Recorder (WebM/WAV <= 60s)"]
        COMP["Answer Composer + 1.5s Hands-Free Pill"]
        PLAY["Streaming Audio Player + Barge-In Controller"]
    end

    subgraph WebNode["apps/web Next.js Node API (Holds OPENROUTER_API_KEY)"]
        ASR_RT["POST /api/kc/speech/asr"]
        TTS_RT["POST /api/kc/speech/tts"]
        LRU["Process RAM LRU Cache (256 Clips / 16 MB)"]
        TURN_RT["Existing /api/kc/tutor/answer & speak"]
    end

    subgraph OpenRouter["OpenRouter Audio APIs (data_collection: deny)"]
        OR_ASR["qwen/qwen-audio-3.1-asr-flash"]
        OR_TTS1["qwen/qwen-audio-3.1-tts-next (Primary)"]
        OR_TTS2["qwen/qwen-audio-3.1-tts-flash (Fallback)"]
    end

    subgraph FastAPI["apps/api Deterministic Python + Postgres"]
        CTX["GET /kc/speech/context (Policy + Spoiler-Safe Hints)"]
        PG_CACHE["tts_audio_cache (Shared Static MP3 BYTEA)"]
        POMDP["kc_loop.py + blind_evaluator.py"]
        USAGE["tutor_token_usage (kind: tts | asr)"]
    end

    MIC -->|"Ephemeral FormData"| ASR_RT
    ASR_RT -->|"Verify speech_mode == two_way & spoiler-safe hints"| CTX
    ASR_RT -->|"RAM bytes only"| OR_ASR
    OR_ASR -->|"Transcript JSON"| ASR_RT
    ASR_RT -->|"Fire-and-forget token log"| USAGE
    ASR_RT -->|"Transcript text (0 audio stored)"| COMP
    COMP -->|"Reviewed or 1.5s Auto-Send"| TURN_RT
    TURN_RT <-->|"Deterministic POMDP"| POMDP
    TURN_RT -->|"Tutor reply / Stimulus"| PLAY
    PLAY -->|"Speak request"| TTS_RT
    TTS_RT <-->|"Tier 1 RAM"| LRU
    TTS_RT <-->|"Tier 2 Shared Static"| PG_CACHE
    TTS_RT -->|"Cache Miss (stream_format: audio)"| OR_TTS1
    OR_TTS1 -.->|"Timeout > 3.5s or 5xx"| OR_TTS2
    TTS_RT -->|"Log generation usage"| USAGE
```

### 2.2 Two-Way Turn Sequence (With Barge-In & Hands-Free Countdown)

```mermaid
sequenceDiagram
    participant L as Learner (Browser)
    participant W as apps/web (/api/kc/speech/*)
    participant A as apps/api (FastAPI Policy & Cache)
    participant OR as OpenRouter (Qwen Audio 3.1)

    Note over L: Barge-In Rule: Tapping Mic or typing immediately pauses active TTS audio
    L->>L: Hold/Tap Mic -> record <= 60s audio in browser RAM
    L->>W: POST /api/kc/speech/asr (multipart audio + studentId + surface + sessionId?)
    W->>A: GET /kc/speech/context (check speech_mode & build spoiler-safe vocab hint)
    A-->>W: { allowed_asr: true, context_hint: "Living Ecosystems: kelp, sea otter..." }
    W->>OR: POST /api/v1/audio/transcriptions (qwen-audio-3.1-asr-flash, data_collection: deny)
    OR-->>W: { text: "Sea otters keep sea urchins from eating all the kelp." }
    Note over W: Discard audio buffer in finally{} block (0 bytes persisted)
    W--)A: POST /kc/speech/usage (kind="asr", tokens)
    W-->>L: { text, duration_ms }
    alt Default Mode (Review & Send)
        L->>L: Populate textarea (learner edits/appends & taps Send)
    else Hands-Free Voice Mode ON
        L->>L: Show 1.5s progress ring ("Sending... Tap to edit/cancel") -> auto-submit
    end
    L->>W: POST /api/kc/tutor/answer (standard deterministic POMDP turn)
    W-->>L: Updated session reply
    L->>W: POST /api/kc/speech/tts (text, preset_id, speed, cache_scope)
    W->>W: Check Tier-1 RAM LRU -> Tier-2 Postgres tts_audio_cache (if static/shared)
    alt Cache Miss
        W->>OR: POST /api/v1/audio/speech (qwen-audio-3.1-tts-next, mp3, stream_format="audio")
        OR-->>W: Streamed audio/mpeg chunks + X-Generation-Id
        W-->>L: Stream audio/mpeg to HTMLAudioElement / MediaSource
        W--)A: Save static clip (if shared) + POST /kc/speech/usage (kind="tts")
    else Cache Hit
        W-->>L: Instant audio/mpeg (< 30ms, $0.00 OpenRouter cost)
    end
```

---

## 3. Detailed Component & Contract Specifications

### 3.1 Kinder Desktop `<webview>` Exclusion Guard (Decision D1)

Both client UI and Next.js `/api/kc/speech/*` endpoints enforce standalone Web/Mobile isolation without touching `apps/kinder-1-6`:

1. **Client Capability Detector (`apps/web/lib/speech-capabilities.ts`):**
   ```ts
   export function isEmbeddedKinderDesktop(userAgent?: string): boolean {
     const ua = userAgent ?? (typeof navigator !== "undefined" ? navigator.userAgent : "");
     return /\bElectron\//i.test(ua) || /\bKinderComputers\//i.test(ua);
   }
   ```
   - When `isEmbeddedKinderDesktop()` is `true`, `useTutorSpeech` returns `{ ttsAvailable: false, asrAvailable: false, reason: "embedded_desktop" }`. Neither `🔊` buttons, voice speed pills, Hands-Free toggles, nor `🎤` microphone buttons render inside Kinder Desktop's `<webview>`.
2. **Server-Side Defense-in-Depth (`apps/web/app/api/kc/speech/_guard.ts`):**
   - Inspects `req.headers.get("user-agent")`; if `/\bElectron\//i` matches, returns `403 Forbidden` (`{ detail: "Speech endpoints are disabled inside embedded desktop guests." }`).

---

### 3.2 OpenRouter Wire Contracts, Privacy Headers & Failover (Decisions D2, D5, D7, D8)

#### A. Prompt-Driven Voice Presets (`apps/api/app/speech_policy.py` & `apps/web/lib/qwen-voices.ts`)

Because `qwen/qwen-audio-3.1-tts-next` conditions vocal timbre on text instructions rather than opaque preset IDs, unconstrained dynamic prompts cause speaker drift across turns and bust content caches. We define **5 closed, seed-pinned voice presets** mapped deterministically from `TutorProfile.voice.persona` and `effective_child_profile(student)`:

| Preset ID | Mapped From `TutorProfile.voice.persona` / UDL Override | Deterministic Seed | `qwen-audio-3.1-tts-next` Speaker Conditioning Prompt | `tts-flash` Fallback Voice |
| :--- | :--- | :---: | :--- | :--- |
| `gentle_guide` | **UDL Priority Override:** selected automatically whenever `learning_support == "math_or_test_anxiety"` or `communication_tone == "calm_and_gentle"`, or `persona == "patient-explainer"` | `4101` | `"Warm, calm, reassuring human tutor voice; unhurried cadence, gentle encouraging inflection, zero sharp emphasis or theatrical urgency, clear articulation for a young learner."` | `"Cherry"` |
| `warm_coach` | `coach`, `tactical-coach`, `sibling` *(system default)* | `4102` | `"Friendly, upbeat human learning coach; clear natural conversational warmth, steady supportive energy, crisp consonants, encouraging without sounding childish."` | `"Ethan"` |
| `calm_mentor` | `socratic_mentor`, `debate-moderator` | `4103` | `"Thoughtful, composed academic mentor; clear measured pacing, warm intellectual curiosity, natural pauses at clause boundaries."` | `"Serena"` |
| `storyteller` | `storyteller`, `wizard` | `4104` | `"Expressive, engaging audiobook narrator for young readers; vivid warmth, clear sentence rhythm, natural wonder on questions without exaggerated cartoon voices."` | `"Chelsie"` |
| `curious_explorer` | `explorer`, `detective`, `curious-co-explorer` | `4105` | `"Bright, curious science and field-guide companion; observant friendly tone, crisp diction on technical terms, inviting and collaborative."` | `"Cherry"` |

- **Text Sanitization Before TTS (`sanitizeTextForSpeech`):**
  - Strips Markdown formatting (`**`, `*`, `` ` ``, `#`), converts LaTeX/math symbols (`->` / `→` to `"leads to"`, `>=` to `"greater than or equal to"`, fractions like `3/4` to `"three fourths"` in non-date contexts, `RS_k(t)` / code blocks skipped or summarized if `> 2` lines of raw code), normalizes whitespace, and caps single-request synthesis at `1,600` characters (`~250` words; longer `passage_ela` texts chunk cleanly on paragraph boundaries so playback starts within `< 900 ms`).
- **Speed Normalization:**
  - Base speed defaults to **`0.90`** when `student.age is not None and student.age <= 8` OR `learning_support in {"dyslexia_reading_friendly", "ell_language_support"}`; otherwise **`1.00`**.
  - Learner session speed pill selects among **`0.85`**, **`1.00`**, and **`1.15`** (clamped to `[0.75, 1.25]`).

#### B. TTS Request Payload & `tts-next → tts-flash` Failover (`POST /api/kc/speech/tts`)

```json
{
  "model": "qwen/qwen-audio-3.1-tts-next",
  "input": "[Speaker style: Friendly, upbeat human learning coach; clear natural conversational warmth, steady supportive energy, crisp consonants.]\n\nWhat do you think happens to the kelp forest when sea otters disappear?",
  "response_format": "mp3",
  "speed": 1.0,
  "stream_format": "audio",
  "provider": {
    "data_collection": "deny",
    "allow_fallbacks": false
  }
}
```

- **Failover State Machine:**
  1. Primary call targets `qwen/qwen-audio-3.1-tts-next` with a **first-byte deadline of `3,500 ms`**.
  2. If `tts-next` fails to emit its first audio byte within `3,500 ms` or returns HTTP `429` / `5xx`, abort the primary request and retry **once** against `qwen/qwen-audio-3.1-tts-flash` (passing the mapped `voice` identifier and clean `input` text without the bracketed style prefix, `2,500 ms` first-byte deadline).
  3. If both fail, return HTTP `503` (`{ detail: "Voice playback is temporarily resting — keep reading below!", code: "TTS_UNAVAILABLE" }`). The UI shows a calm non-blocking toast for `3s` and **never** falls back to robotic browser `window.speechSynthesis`.

#### C. Ephemeral Zero-Storage ASR Request Payload (`POST /api/kc/speech/asr`)

- **Browser Capture Rules (`useVoiceRecorder.ts`):**
  - Captures single-channel `16 kHz` audio (`echoCancellation: true`, `noiseSuppression: true`, `autoGainControl: true`).
  - Hard client & server caps: **max duration `60 seconds`**, **max payload `2.5 MB`** (preferring `audio/webm;codecs=opus` or `16 kHz` mono PCM-WAV conversion `< 1.9 MB` for maximum provider compatibility across iOS Safari, Android Chrome, and Desktop Chrome/Firefox/Safari).
  - Releases `MediaStreamTrack.stop()` immediately when recording stops (so the browser's red hardware mic indicator extinguishes immediately, never lingering in the tab bar!).
- **OpenRouter ASR Call:**
  ```json
  {
    "model": "qwen/qwen-audio-3.1-asr-flash",
    "input_audio": {
      "data": "<ephemeral base64 audio buffer>",
      "format": "wav"
    },
    "language": "en",
    "prompt": "Course: Living Ecosystems. Vocabulary terms: ecosystem, producer, consumer.",
    "response_format": "json",
    "provider": {
      "data_collection": "deny",
      "allow_fallbacks": false
    }
  }
  ```
- **Zero-Persistence Memory Guarantee:**
  - Next.js `POST /api/kc/speech/asr` reads `await req.arrayBuffer()` strictly in local function scope, encodes in memory, awaits OpenRouter's `{ text }`, zeroes/drops references in `finally {}`, logs **zero** audio payloads or base64 fragments, and writes **zero** temporary files to `/tmp` or Postgres.

---

### 3.3 Spoiler-Quarantined ASR Context Biasing (Decision D6)

Passing domain vocabulary to `qwen/qwen-audio-3.1-asr-flash` prevents frustrating misrecognitions when a child pronounces unfamiliar terms (*"photosynthesis"*, *"stoichiometry"*, *"Hester Prynne"*). However, conditioning ASR on target answer keywords during closed-book recall or testing creates an **epistemic spoiler side-channel**.

FastAPI's new `GET /kc/speech/context` endpoint computes `context_hint` deterministically under four strict quarantine tiers:

| Surface & Active Block State | Allowed ASR Context Biasing (`context_hint`) | Explicitly Excluded (Quarantined) |
| :--- | :--- | :--- |
| **1. Open Teaching & Elaboration Turns** (`KcLesson`: `curiosity`, `explanation`, `worked_example`, `case_study`, `passage_ela`, `spot_the_flaw`, `socratic`, `teach_back`) | `goal.title` + `kc_node.title` + non-spoiler terms already visible on screen (`StageStimulusCard` title/passage proper nouns, max `180` chars). | `core_truth`, `bridge_to_unit`, `distractor_rationale`, `target_misconceptions`, and unrevealed faded answers. |
| **2. Closed-Book Recall Substeps** (`KcLesson`: `retrieval_check` when `substep == "recall"`) | **`goal.title` only** (e.g., `"Course: Living Ecosystems."`). | `kc_node.title`, `claim_ids`, key concepts, and target recall terms. |
| **3. Spaced Memory Warmups & Placement Probes** (`MemoryWarmupCard`, `CoursePlacementModal`) | **`goal.title` only**. | Active `kc_node.title` (preserving blind mixed-skill discrimination!) and rubric answer terms. |
| **4. AST-Quarantined Blind Pre/Post Exams** (`BlindExamClient`) | **`goal.title` only** (served without importing `kc_prompt`, `kc_loop`, or `BlindExam.rubric_key`). | All exam rubric keys, misconception codes, and `KcNode` titles. `test_blind_evaluator_ast_quarantine` continues to pass untouched. |

---

### 3.4 Six-Level Precedence Lattice, Parent Governance & UDL Defaults (Decisions D4, D7)

Speech behavior integrates directly into Kinder's **Six-Level Precedence Lattice** (`Safety > Time-Boxed > Parent/UDL Locks > Block Overrides > AI Deltas > Defaults`):

1. **Per-Child Profile Field (`Student.child_profile["speech_mode"]` in `apps/api/app/models.py`):**
   - Enum: `SPEECH_MODES = ("two_way", "listen_only", "off")`, default **`"two_way"`**.
2. **Per-Course Parent Policy Lock (`learner_course_state.parent_policy_locks["speech_mode"]` in `apps/api/app/parent_copilot.py`):**
   - Added to `ALLOWED_LOCK_KEYS`. When set by a parent on a specific course (e.g., locking a language-arts spelling/writing course to `"listen_only"` or `"off"`), it overrides `child_profile["speech_mode"]`.
3. **Effective Speech Policy Resolution (`resolve_speech_policy(student, course_state)`):**

| Effective `speech_mode` | `tts_enabled` (`🔊` Read-Aloud) | `asr_enabled` (`🎤` Mic + Hands-Free) | Default `auto_play_replies` | Default `tts_speed` |
| :--- | :---: | :---: | :---: | :---: |
| `"two_way"` *(default)* | `true` | `true` | `true` iff `age <= 8` or `learning_support in {"dyslexia_reading_friendly", "ell_language_support"}`; else `false` (learner-togglable in session) | `0.90` iff `age <= 8` or Dyslexia/ELL; else `1.00` |
| `"listen_only"` | `true` | `false` *(mic hidden & `403` on `/asr`)* | Same UDL rule above | Same UDL rule above |
| `"off"` | `false` *(TTS hidden & `403` on `/tts`)* | `false` *(mic hidden & `403` on `/asr`)* | `false` | `1.00` |

4. **Interaction With `SoundToggleButton` (`apps/web/lib/learn-sound.ts`):**
   - `SoundToggleButton` currently mutes Web Audio celebratory UI chimes (`kinder-sound-change`).
   - To avoid unexpected noise in a quiet room, **muting global sound (`isSoundMuted() === true`) suppresses *automatic* TTS auto-play** (and turns off Hands-Free auto-play), while **explicitly tapping a `🔊 Listen` button on a message or passage always plays that requested clip** (an explicit user intent gesture).

---

### 3.5 Two-Tier Zero-New-Service TTS Cache & Token Accounting (Decision D8)

#### A. What Gets Cached vs. Streamed Ephemerally

| Audio Category | Examples | Cache Key (`SHA-256`) | Tier 1 (Next.js RAM LRU) | Tier 2 (Postgres `tts_audio_cache`) | Why |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **Shared Static Curriculum Audio** (`cache_scope = "shared_static"`) | Static block openings (`kc_blocks.py`), `StageStimulusCard` passages/prompts (`passage_ela`, `case_study`, `worked_example`), `MemoryWarmupCard` stems, `CoursePlacementModal` stems, `BlindExamClient` stems. | `sha256("v1|" + model + "|" + preset_id + "|" + speed_str + "|" + normalized_text)` | **Yes** (`256` entries, `16 MB` max) | **Yes** (bounded to `5,000` rows / `~150 MB`, pruned by `last_accessed_at` LRU) | `100%` child-PII-free curriculum text shared across all learners in a course; synthesized once, replayed forever at `$0.00` and `< 30 ms` across Render deploys. |
| **Dynamic Personal Tutor Replies** (`cache_scope = "ephemeral_turn"`) | Dynamic LLM replies inside `KcLesson` (which may weave the learner's `display_name` or specific answer quote). | `sha256("v1|" + model + "|" + preset_id + "|" + speed_str + "|" + normalized_text)` | **Yes** (short `15 min` TTL in RAM for instant `"Replay 🔊"` taps) | **No (`0` DB storage)** | Avoids bloating Postgres with one-off personalized replies and ensures zero learner names/quotes enter shared audio rows. |

#### B. Alembic Migration `058_two_way_speech_cache_and_usage.py`

1. **New Table `tts_audio_cache`:**
   - `cache_key`: `String(64)` Primary Key (`SHA-256` hex)
   - `model`: `String(120)` (`NOT NULL`)
   - `voice_preset`: `String(40)` (`NOT NULL`)
   - `speed`: `String(8)` (`NOT NULL`, e.g., `"0.90"`, `"1.00"`)
   - `mime_type`: `String(32)` (`NOT NULL`, default `"audio/mpeg"`)
   - `byte_length`: `Integer` (`NOT NULL`, `CheckConstraint("byte_length > 0 AND byte_length <= 524288")`)
   - `audio_bytes`: `LargeBinary` (`BYTEA`, `NOT NULL`)
   - `hit_count`: `Integer` (`NOT NULL`, default `0`)
   - `created_at`: `DateTime(timezone=True)` (`server_default=func.now()`)
   - `last_accessed_at`: `DateTime(timezone=True)` (`server_default=func.now()`, indexed for bounded LRU eviction above `5,000` rows)
2. **Safe Widening of `tutor_token_usage` (`apps/api/app/models.py` & `token_usage.py`):**
   - Alter `tutor_token_usage.session_id` to `nullable=True` **strictly for non-session speech calls** (Warmups, Placement, Blind Exams) while keeping `'speak'`, `'answer'`, and `'judge'` strictly `session_id IS NOT NULL` via composite check constraint:
     ```sql
     CHECK (
       (kind IN ('speak', 'answer', 'judge') AND session_id IS NOT NULL)
       OR kind IN ('tts', 'asr')
     )
     ```
   - Add published OpenRouter Qwen Audio 3.1 rates (`checked 2026-12-12`) to `MODEL_TOKEN_PRICES` in `apps/api/app/token_usage.py`:
     ```python
     "qwen/qwen-audio-3.1-tts-next": (Decimal("0.93"), Decimal("0.93"), Decimal("1.87")),
     "qwen/qwen-audio-3.1-tts-flash": (Decimal("0.23"), Decimal("0.23"), Decimal("1.87")),
     "qwen/qwen-audio-3.1-asr-flash": (Decimal("0.15"), Decimal("0.15"), Decimal("0.47")),
     ```
   - Token count resolution: For `/audio/transcriptions`, parse `usage` if returned or query OpenRouter `GET /api/v1/generation?id=<X-Generation-Id>` asynchronously (falling back to deterministic character/duration token estimation if OpenRouter generation metadata lags) so every billed call appears accurately in Admin Token Usage reports.

---

### 3.6 Learner & Parent UX Details Across All 4 Surfaces (Decisions D3, D4, D5, D6)

1. **Shared `<VoiceComposerControls />` Component (`KcLesson.tsx`, `MemoryWarmupCard.tsx`, `CoursePlacementModal.tsx`, `BlindExamClient.tsx`):**
   - Sits inside `.ds-card-row` (and the footer action bar of Warmup, Placement, and Blind Exam textareas) right beside the Submit button:
     - **`🎤 Speak` Button:** Tap once to start recording (or press-and-hold on mobile/tablet; releases cleanly on tap/pointerup). Shows a subtle live waveform level pill (`0:04 / 1:00`) + `Cancel (✕)` button so a kid who coughs or changes their mind can discard without transcribing.
     - **Transcribing State:** Calm `<1s` shimmer pill (`"Listening to your words..."`) in the composer; appends to existing `draft` text (with a space separator) rather than overwriting prior typed sentences!
     - **Hands-Free Voice Mode Toggle (`🎧 Hands-Free`, inside `KcLesson` header / `SessionPanels`):**
       - When ON: (a) auto-plays every new Tutor reply (`🔊`), (b) upon finishing transcription of a non-empty answer, displays a **`1.5s` circular progress pill (`"Sending in 1.5s — Tap anywhere to edit"`)**. Tapping the textarea, backspace, or `Edit` cancels auto-send immediately and leaves the transcript ready to edit; otherwise `sendAnswer(draft)` fires automatically!
       - **Safety rule on MCQs & High-Stakes Final Exam Submit:** On `BlindExamClient.tsx` (`Submit post-test` / `Save pre-test`), speech populates individual question textareas via Review-Before-Send and **never** auto-submits the entire multi-question exam form prematurely.
2. **Shared `<ListenButton />` & Barge-In Audio Manager (`apps/web/lib/audio-manager.ts`):**
   - Singleton `TutorAudioManager` guarantees **at most one audio clip plays at a time** across the entire page.
   - **Instant Barge-In:** Starting microphone recording, typing in `<textarea>`, submitting an answer, or closing a modal immediately stops active TTS playback (`audio.pause()`).
   - Placement of `<ListenButton />`:
     - On every Tutor message bubble in `KcLesson.tsx` (`🔊 Listen` / `⏸ Pause` + compact `0.85x · 1x · 1.15x` speed cycler when playing).
     - In `.dfa-stage-card-head` on `StageStimulusCard.tsx` (reads the passage, worked example, or case briefing aloud).
     - On `MemoryWarmupCard.tsx`, `CoursePlacementModal.tsx`, and each item card in `BlindExamClient.tsx`.
3. **Parent Portal Controls (`apps/web/components/parent/`):**
   - In Child Profile & Per-Course Policy Locks: simple 3-way segmented selector **Voice & Read-Aloud**: `Two-Way Voice (Default)` · `Read-Aloud Only (No Mic)` · `Off`.

---

## 4. Unit Economics & Latency Impact Analysis

| Metric | Value with Qwen Audio 3.1 on OpenRouter | Impact on `$100/yr` Paid & Free-Tier Economics |
| :--- | :--- | :--- |
| **Per-Turn ASR Cost** (`qwen-audio-3.1-asr-flash`, `~15s` spoken answer) | `~250` audio/prompt tokens in (`$0.15/M`) + `~45` text tokens out (`$0.47/M`) = **`~$0.00006` / turn** | `10` spoken turns/lesson = **`~$0.0006` / lesson** (`< 0.1` cent). |
| **Per-Turn Uncached TTS Cost** (`qwen-audio-3.1-tts-next`, `~65` words tutor reply) | `~120` text tokens in (`$0.93/M`) + `~350` audio tokens out (`$1.87/M`) = **`~$0.00077` / turn** | With `~40%` static opening & stimulus cache hits, blended 10-turn spoken lesson = **`~$0.0045` / lesson**. |
| **Annual All-In COGS Delta** (`160` full lessons/yr, assuming `60%` of lessons use full 2-way voice) | `96` voice lessons × `~$0.0051` = **`~$0.49/yr` per active learner** (`~$0.82/yr` even at `100%` voice usage) | Paid tier (`$100/yr`) COGS moves from `$14.80/yr` to **`~$15.29/yr`**, preserving **`~84.7%` Gross Margin** (vs. `85.2%` baseline) and keeping active free-tier COGS within **`$3.80–$5.50/yr`**. |
| **Target End-to-End Latency** | **ASR:** `~350–700 ms` · **TTS Cache Hit:** `< 30 ms` · **TTS Streamed First Audio Chunk:** `~650–1,100 ms` | Chunked `stream_format: "audio"` begins speaking before full paragraph synthesis finishes. |

---

## 5. Phased End-to-End Test-Driven Development (E2E TDD) Plan

Every slice follows **Red → Green → Refactor** across real API, Postgres, and Playwright UI boundaries, with deterministic mock OpenRouter audio fixtures in CI (zero live billing or flaky network dependency in automated suites, plus a bounded live-key smoke script).

### Slice 1 — Policy, Alembic `058`, Spoiler-Safe Context & Parent Governance (`Backend Foundation`)
- **Files:** `apps/api/alembic/versions/058_two_way_speech_cache_and_usage.py`, `apps/api/app/models.py`, `apps/api/app/speech_policy.py`, `apps/api/app/routes/speech.py`, `apps/api/app/parent_copilot.py`, `apps/api/app/token_usage.py`, `apps/api/app/main.py`.
- **Red Tests First (`apps/api/tests/test_speech_policy_and_cache.py`):**
  1. `test_speech_default_and_udl_autoplay`: verifies `age=7`, `dyslexia_reading_friendly`, and `ell_language_support` resolve `auto_play_replies=True` and `tts_speed=0.90`, while `age=12` default resolves `auto_play_replies=False, tts_speed=1.00`, and `math_or_test_anxiety` forces preset `gentle_guide`.
  2. `test_parent_lock_overrides_child_speech_mode`: verifies `parent_policy_locks["speech_mode"] = "listen_only"` or `"off"` overrides `child_profile["speech_mode"] = "two_way"`.
  3. `test_asr_context_hint_spoiler_quarantine`: proves `explanation` / `case_study` include visible lesson terms, whereas `retrieval_check:recall`, `warmup`, `placement`, and `blind_exam` emit **course title only** (`0` target answer tokens) and `test_blind_evaluator_ast_quarantine` stays green.
  4. `test_tts_audio_cache_roundtrip_and_lru_bound`: verifies `PUT/GET` binary `BYTEA` round-trip, `512 KB` max row guard, and LRU eviction above cap.
  5. `test_token_usage_accepts_non_session_tts_and_asr`: verifies `kind in {"tts", "asr"}` succeeds with `session_id=None` while `kind="answer"` with `session_id=None` still fails the DB check constraint.

### Slice 2 — Next.js OpenRouter TTS Streamer, 2-Tier Cache, Failover & Electron Fence
- **Files:** `apps/web/lib/speech-capabilities.ts`, `apps/web/lib/qwen-voices.ts`, `apps/web/lib/tts-lru-cache.ts`, `apps/web/app/api/kc/speech/_guard.ts`, `apps/web/app/api/kc/speech/tts/route.ts`.
- **Red Tests First (`apps/web/__tests__/speech-tts-route.test.ts`):**
  1. `test_electron_user_agent_rejected_403`: proves requests bearing `Electron/` or `KinderComputers/` in `User-Agent` fail closed before touching OpenRouter.
  2. `test_tts_sends_data_collection_deny_and_streams_audio`: verifies exact OpenRouter `/api/v1/audio/speech` wire body (`model: "qwen/qwen-audio-3.1-tts-next"`, `provider.data_collection: "deny"`, sanitized math/markdown input) and streamed `audio/mpeg` response.
  3. `test_tts_shared_static_two_tier_cache_hit`: proves second request for identical `(preset, speed, text)` returns cached bytes with **`0` extra OpenRouter HTTP calls**.
  4. `test_tts_failover_to_tts_flash_and_clean_503`: simulates `tts-next` `502` / timeout → verifies automatic retry on `qwen/qwen-audio-3.1-tts-flash` → simulates dual failure → verifies structured `503 TTS_UNAVAILABLE` JSON.

### Slice 3 — Ephemeral Zero-Storage ASR Route & Policy Enforcement
- **Files:** `apps/web/app/api/kc/speech/asr/route.ts`, `apps/web/lib/wav-encoder.ts`.
- **Red Tests First (`apps/web/__tests__/speech-asr-route.test.ts`):**
  1. `test_asr_rejects_when_parent_sets_listen_only_or_off`: proves `403` when FastAPI `speech_mode != "two_way"` or `User-Agent` is Electron.
  2. `test_asr_enforces_size_and_duration_caps`: rejects `> 2.5 MB` or empty audio buffers with `413` / `422`.
  3. `test_asr_ephemeral_transcription_zero_disk_or_db_persistence`: verifies OpenRouter `/api/v1/audio/transcriptions` receives `qwen/qwen-audio-3.1-asr-flash`, `provider.data_collection: "deny"`, and spoiler-quarantined `prompt`, writes **zero** files or DB audio rows, and logs `kind="asr"` usage counts.

### Slice 4 — `<ListenButton />`, Barge-In Audio Manager & `<VoiceComposerControls />` in `KcLesson`
- **Files:** `apps/web/lib/audio-manager.ts`, `apps/web/components/learn/speech/ListenButton.tsx`, `apps/web/components/learn/speech/VoiceComposerControls.tsx`, `apps/web/components/learn/KcLesson.tsx`, `apps/web/components/learn/blocks/StageStimulusCard.tsx`, `apps/web/components/learn/LearnMobileTutor.tsx`, `apps/web/components/learn/SessionPanels.tsx`.
- **Red Playwright E2E Tests First (`e2e/speech-lesson.spec.ts`):**
  1. `SPEECH-E2E-01 (Web/Mobile Visible vs. Electron Hidden)`: launching `/learn/<id>` with standard Chrome UA renders `🔊` and `🎤`; launching with Kinder Desktop `Electron/44.9.1` UA renders **neither** `🔊` nor `🎤`.
  2. `SPEECH-E2E-02 (Transcribe-to-Composer Default)`: clicking `🎤`, feeding synthetic audio via Chromium `--use-fake-device-for-media-stream`, and stopping populates `.ds-draft` `<textarea>` **without** auto-submitting; learner edits text and clicks `Send` to complete the scored POMDP turn.
  3. `SPEECH-E2E-03 (Hands-Free 1.5s Cancelable Countdown)`: toggling `🎧 Hands-Free` ON auto-plays the tutor reply, shows the `1.5s` countdown ring after speech transcription, cancels cleanly when the learner taps the textarea, and auto-submits when untouched for `1.5s`.
  4. `SPEECH-E2E-04 (Barge-In & UDL Auto-Play)`: for an `age=7` or `dyslexia_reading_friendly` learner, new tutor replies auto-play (unless `SoundToggleButton` is muted) and stop instantaneously (`audio.paused === true`) the moment `🎤` or keyboard typing begins.

### Slice 5 — Rollout to Warmups, Placement, Blind Exams & Parent Portal + Live Smoke Check
- **Files:** `apps/web/components/learn/MemoryWarmupCard.tsx`, `apps/web/components/learn/CoursePlacementModal.tsx`, `apps/web/components/learn/BlindExamClient.tsx`, `apps/web/components/parent/` child & course settings panels, `scripts/smoke_qwen_speech_openrouter.py`.
- **Red Playwright E2E Tests First (`e2e/speech-assessments-and-parent.spec.ts`):**
  1. `SPEECH-E2E-05 (Warmups, Placement & Blind Exam No-Auto-Submit)`: verifies `🔊` read-aloud and `🎤` dictate-to-textarea work across all three assessment surfaces, pass spoiler-free context hints, and never auto-submit the whole `BlindExamClient` form.
  2. `SPEECH-E2E-06 (Parent Co-Pilot Speech Lock)`: parent switches child/course to `Read-Aloud Only` → learner reload shows `🔊` intact and `🎤` + `🎧 Hands-Free` removed; parent switches to `Off` → all speech UI disappears.
  3. **Live OpenRouter Smoke Check (`scripts/smoke_qwen_speech_openrouter.py`):** 10-second manual/release verification against live `OPENROUTER_API_KEY` confirming real `qwen/qwen-audio-3.1-tts-next` `audio/mpeg` byte header (`ID3` / `0xFFFB`), real `qwen/qwen-audio-3.1-asr-flash` JSON transcript round-trip, and `X-Generation-Id` cost attribution.

---

## 6. Explicit Success Criteria Checklist

- [ ] **Zero Desktop Regression:** `0` files modified in `lunr-studio/kinder-computers`; `0` voice controls or `/api/kc/speech/*` calls permitted inside Electron `<webview>` (`SPEECH-E2E-01`).
- [ ] **100% POMDP & Blind-Exam Parity:** All existing `972+` `aitutor-mvp` backend & frontend tests (including `test_blind_evaluator_ast_quarantine`) pass unmodified.
- [ ] **Zero Child Voice Persistence:** `0` bytes of child audio written to disk, Postgres, or logs under both success and exception paths; every OpenRouter audio request sends `provider.data_collection: "deny"`.
- [ ] **Spoiler-Free Assessment ASR:** Network assertion proves `retrieval_check:recall`, Warmups, Placement, and Blind Exams never include target answer terms in ASR `prompt` hints.
- [ ] **Sub-Second Perceived Responsiveness:** Cached shared openings/stimuli play in `< 50 ms` at `$0.00`; uncached streamed `tts-next` replies start audio playback within `< 1.2s` p50 (or fail over cleanly to `tts-flash` → calm non-robotic toast).
