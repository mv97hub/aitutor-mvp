import { expect, test, type Page, type Route } from "@playwright/test";

const API_BASE = process.env.PLAYWRIGHT_API_URL || "http://127.0.0.1:8000";

test.use({
  permissions: ["microphone"],
  launchOptions: {
    args: [
      "--use-fake-ui-for-media-stream",
      "--use-fake-device-for-media-stream",
      "--autoplay-policy=no-user-gesture-required",
    ],
  },
});

/** Build a valid silent 16kHz 16-bit mono PCM WAV buffer so Chromium <audio> plays natively. */
function makeSilentWav(durationSec = 0.6): Buffer {
  const sampleRate = 16_000;
  const numSamples = Math.max(1600, Math.round(sampleRate * durationSec));
  const dataBytes = numSamples * 2;
  const buf = Buffer.alloc(44 + dataBytes);
  buf.write("RIFF", 0, "ascii");
  buf.writeUInt32LE(36 + dataBytes, 4);
  buf.write("WAVE", 8, "ascii");
  buf.write("fmt ", 12, "ascii");
  buf.writeUInt32LE(16, 16);
  buf.writeUInt16LE(1, 20); // PCM
  buf.writeUInt16LE(1, 22); // mono
  buf.writeUInt32LE(sampleRate, 24);
  buf.writeUInt32LE(sampleRate * 2, 28);
  buf.writeUInt16LE(2, 32);
  buf.writeUInt16LE(16, 34);
  buf.write("data", 36, "ascii");
  buf.writeUInt32LE(dataBytes, 40);
  return buf;
}

type SpeechFixtureIds = {
  studentId: string;
  exoCourseId: string;
  exoStageKcId: string;
  origAge: number | null;
  origChildProfile: Record<string, unknown>;
};

let ids: SpeechFixtureIds;

async function restoreStudent(request: { patch: (url: string, opts: { data: unknown }) => Promise<unknown> }) {
  if (!ids) return;
  await request.patch(`${API_BASE}/students/${ids.studentId}`, {
    data: {
      age: ids.origAge ?? 11,
      speech_mode: "two_way",
      learning_support: String(ids.origChildProfile.learning_support ?? "none"),
      child_profile: {
        ...ids.origChildProfile,
        speech_mode: "two_way",
      },
    },
  });
}

async function recordAndStopMic(page: Page, holdMs = 400) {
  const mic = page.getByTestId("speech-mic-btn");
  await expect(mic).toBeVisible();
  await mic.click();
  const stopBtn = page.getByTestId("speech-stop-btn");
  await expect(stopBtn).toBeVisible();
  await page.waitForTimeout(holdMs);
  await stopBtn.click();
}

test.describe("Two-Way Qwen Speech — Lesson Journeys (SPEECH-E2E-01 to 04)", () => {
  test.beforeAll(async ({ request }) => {
    const studentsRes = await request.get(`${API_BASE}/students`);
    expect(studentsRes.ok()).toBeTruthy();
    const students = (await studentsRes.json()) as Array<{
      id: string;
      slug: string;
      age: number | null;
      child_profile?: Record<string, unknown>;
    }>;
    const nova = students.find((s) => s.slug === "nova-dfa-demo");
    expect(nova, "Seed nova-dfa-demo before running speech E2E tests").toBeTruthy();

    const coursesRes = await request.get(`${API_BASE}/kc/tutor/courses?student_id=${nova!.id}`);
    expect(coursesRes.ok()).toBeTruthy();
    const courses = (await coursesRes.json()) as Array<{ id: string; code: string }>;
    const exo = courses.find((c) => c.code === "dfa-demo-exoplanets");
    expect(exo, "dfa-demo-exoplanets demo course must exist").toBeTruthy();

    const exoProgRes = await request.get(`${API_BASE}/kc/tutor/courses/${exo!.id}?student_id=${nova!.id}`);
    const exoProg = (await exoProgRes.json()) as { units: Array<{ id: string; code: string }> };
    const exoStage = exoProg.units.find((u) => u.code === "dfa-exo-u1-s1");
    expect(exoStage, "dfa-exo-u1-s1 demo stage must exist").toBeTruthy();

    ids = {
      studentId: nova!.id,
      exoCourseId: exo!.id,
      exoStageKcId: exoStage!.id,
      origAge: nova!.age,
      origChildProfile: { ...(nova!.child_profile ?? {}) },
    };

    // Ensure clean baseline speech_mode = two_way
    await restoreStudent(request);
  });

  test.afterAll(async ({ request }) => {
    await restoreStudent(request);
  });

  test("SPEECH-E2E-01: Standalone Chrome shows Listen & Mic; Electron Kinder Desktop hides both and gets 403", async ({
    browser,
    page,
  }) => {
    const lessonUrl = `/learn/${ids.studentId}/course/${ids.exoCourseId}/stage/${ids.exoStageKcId}`;
    await page.goto(lessonUrl, { waitUntil: "networkidle" });

    // Standalone Chrome renders both Listen and Mic controls + Hands-Free toggle
    await expect(page.getByTestId("speech-listen-btn").first()).toBeVisible();
    await expect(page.getByTestId("speech-mic-btn")).toBeVisible();
    await expect(page.getByTestId("speech-handsfree-toggle")).toBeVisible();

    // Embedded Kinder Desktop (Electron UA) renders ZERO speech controls and gets 403 from real route handlers
    const electronCtx = await browser.newContext({
      userAgent:
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) KinderComputers/1.6.1 Electron/44.9.1 Chrome/138.0.0.0 Safari/537.36",
    });
    const electronPage = await electronCtx.newPage();
    try {
      await electronPage.goto(lessonUrl, { waitUntil: "networkidle" });
      await expect(electronPage.locator(".ds-draft")).toBeVisible();
      await expect(electronPage.getByTestId("speech-listen-btn")).toHaveCount(0);
      await expect(electronPage.getByTestId("speech-mic-btn")).toHaveCount(0);
      await expect(electronPage.getByTestId("speech-handsfree-toggle")).toHaveCount(0);

      // Direct calls to real Next.js speech endpoints from Electron UA must return HTTP 403
      const electronHeaders = {
        "User-Agent":
          "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) KinderComputers/1.6.1 Electron/44.9.1 Chrome/138.0.0.0 Safari/537.36",
      };
      const ttsRes = await electronCtx.request.post("/api/kc/speech/tts", {
        headers: electronHeaders,
        data: { text: "Hello learner", studentId: ids.studentId, surface: "lesson" },
      });
      expect(ttsRes.status()).toBe(403);

      const asrRes = await electronCtx.request.post("/api/kc/speech/asr", {
        headers: electronHeaders,
        multipart: {
          audio: { name: "clip.wav", mimeType: "audio/wav", buffer: makeSilentWav(0.3) },
          studentId: ids.studentId,
          surface: "lesson",
        },
      });
      expect(asrRes.status()).toBe(403);
    } finally {
      await electronCtx.close();
    }
  });

  test("SPEECH-E2E-02: Transcribe-to-Composer appends to textarea without auto-submitting; learner edits and sends", async ({
    page,
  }) => {
    let asrCalls = 0;
    let lastAnswerText = "";
    let answerCalls = 0;

    await page.route("**/api/kc/speech/asr", async (route: Route) => {
      asrCalls += 1;
      const body = route.request().postDataBuffer();
      expect(body && body.length > 0, "ASR upload must contain recorded audio bytes").toBeTruthy();
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          text: "The transit dip shows a planet crossing its star.",
          duration_ms: 850,
          model: "qwen/qwen-audio-3.1-asr-flash",
        }),
      });
    });

    await page.route("**/api/kc/tutor/answer", async (route: Route) => {
      answerCalls += 1;
      const body = route.request().postDataJSON() as { answer?: string } | null;
      lastAnswerText = String(body?.answer || "");
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ok: true }) });
    });

    await page.goto(`/learn/${ids.studentId}/course/${ids.exoCourseId}/stage/${ids.exoStageKcId}`, {
      waitUntil: "networkidle",
    });

    const draft = page.locator(".ds-draft");
    await expect(draft).toBeVisible();
    await draft.fill("");

    await recordAndStopMic(page, 400);
    await expect(draft).toHaveValue("The transit dip shows a planet crossing its star.");
    expect(asrCalls).toBe(1);

    // Wait >1.5s to verify Transcribe-to-Composer default NEVER auto-submits
    await page.waitForTimeout(1800);
    expect(answerCalls).toBe(0);

    // Learner edits transcribed text and clicks Send
    await draft.fill("The transit dip shows a planet crossing its star, and spectroscopy reads its air.");
    await page.locator(".ds-send").click();
    await expect.poll(() => answerCalls).toBe(1);
    expect(lastAnswerText).toContain("spectroscopy reads its air");
  });

  test("SPEECH-E2E-03: Opt-in Hands-Free auto-plays replies, shows cancelable 1.5s countdown, and auto-sends if untouched", async ({
    page,
  }) => {
    let ttsCalls = 0;
    let answerCalls = 0;
    const sentAnswers: string[] = [];

    await page.route("**/api/kc/speech/tts", async (route: Route) => {
      ttsCalls += 1;
      await route.fulfill({
        status: 200,
        contentType: "audio/wav",
        headers: { "X-Speech-Cache": "MISS", "X-Speech-Model": "qwen/qwen-audio-3.1-tts-next" },
        body: makeSilentWav(0.4),
      });
    });

    await page.route("**/api/kc/speech/asr", async (route: Route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          text: "Planets in the habitable zone can hold liquid water.",
          duration_ms: 800,
          model: "qwen/qwen-audio-3.1-asr-flash",
        }),
      });
    });

    await page.route("**/api/kc/tutor/answer", async (route: Route) => {
      answerCalls += 1;
      const body = route.request().postDataJSON() as { answer?: string };
      sentAnswers.push(String(body.answer || ""));
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ok: true }) });
    });

    await page.goto(`/learn/${ids.studentId}/course/${ids.exoCourseId}/stage/${ids.exoStageKcId}`, {
      waitUntil: "networkidle",
    });

    // Enable Hands-Free mode -> should auto-play latest tutor message
    const hfBtn = page.getByTestId("speech-handsfree-toggle");
    await expect(hfBtn).toBeVisible();
    await hfBtn.click();
    await expect(hfBtn).toHaveAttribute("aria-pressed", "true");
    await expect.poll(() => ttsCalls).toBeGreaterThanOrEqual(1);

    // 1) Record + stop -> cancelable 1.5s countdown appears -> click Edit to cancel -> does NOT auto-submit
    await page.locator(".ds-draft").fill("");
    await recordAndStopMic(page, 400);
    await expect(page.getByTestId("speech-autosend-countdown")).toBeVisible();
    await page.getByTestId("speech-cancel-autosend-btn").click();
    await expect(page.getByTestId("speech-autosend-countdown")).toHaveCount(0);
    await page.waitForTimeout(1800);
    expect(answerCalls).toBe(0);

    // 2) Record + stop again -> leave untouched -> auto-submits after 1.5s
    await page.locator(".ds-draft").fill("");
    await recordAndStopMic(page, 400);
    await expect(page.getByTestId("speech-autosend-countdown")).toBeVisible();
    await expect.poll(() => answerCalls, { timeout: 5000 }).toBe(1);
    expect(sentAnswers[0]).toContain("habitable zone");
  });

  test("SPEECH-E2E-04: Young/UDL learner auto-plays replies, respects SoundToggleButton mute, and stops on barge-in", async ({
    page,
    request,
  }) => {
    let ttsCalls = 0;

    // Temporarily configure Nova as age=7 + dyslexia_reading_friendly
    const patchRes = await request.patch(`${API_BASE}/students/${ids.studentId}`, {
      data: {
        age: 7,
        learning_support: "dyslexia_reading_friendly",
        speech_mode: "two_way",
        child_profile: {
          ...ids.origChildProfile,
          learning_support: "dyslexia_reading_friendly",
          speech_mode: "two_way",
        },
      },
    });
    expect(patchRes.ok()).toBeTruthy();

    try {
      await page.route("**/api/kc/speech/tts", async (route: Route) => {
        ttsCalls += 1;
        await route.fulfill({
          status: 200,
          contentType: "audio/wav",
          headers: { "X-Speech-Cache": "MISS", "X-Speech-Model": "qwen/qwen-audio-3.1-tts-next" },
          body: makeSilentWav(2.5),
        });
      });

      // Ensure SoundToggleButton starts unmuted on first load only (preserve later mute across reload)
      await page.addInitScript(() => {
        if (!window.sessionStorage.getItem("__speech_e2e_04_inited")) {
          window.localStorage.setItem("kinder_learn_sound_muted", "0");
          window.sessionStorage.setItem("kinder_tutor_hands_free", "0");
          window.sessionStorage.setItem("__speech_e2e_04_inited", "1");
        }
      });

      await page.goto(`/learn/${ids.studentId}/course/${ids.exoCourseId}/stage/${ids.exoStageKcId}`, {
        waitUntil: "networkidle",
      });

      // Smart UDL Auto-Play fires automatically for age <= 8 / dyslexia_reading_friendly
      await expect.poll(() => ttsCalls).toBeGreaterThanOrEqual(1);
      const activeListen = page.locator('[data-testid="speech-listen-btn"][aria-pressed="true"]');
      await expect(activeListen).toHaveCount(1);

      // Instant barge-in: typing in composer stops audio immediately
      await page.locator(".ds-draft").type("Barge in!");
      await expect(activeListen).toHaveCount(0);

      // Mute SoundToggleButton -> reload -> auto-play is suppressed, explicit Listen tap still plays
      await page.evaluate(() => {
        window.localStorage.setItem("kinder_learn_sound_muted", "1");
      });
      ttsCalls = 0;
      await page.reload({ waitUntil: "networkidle" });
      await expect(page.getByTestId("speech-listen-btn").first()).toBeVisible();
      await page.waitForTimeout(600);
      expect(ttsCalls).toBe(0);

      // Explicit tap overrides mute
      await page.getByTestId("speech-listen-btn").first().click();
      await expect.poll(() => ttsCalls).toBe(1);
    } finally {
      await restoreStudent(request);
    }
  });
});
