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

function makeSilentWav(durationSec = 0.5): Buffer {
  const sampleRate = 16_000;
  const numSamples = Math.max(1600, Math.round(sampleRate * durationSec));
  const dataBytes = numSamples * 2;
  const buf = Buffer.alloc(44 + dataBytes);
  buf.write("RIFF", 0, "ascii");
  buf.writeUInt32LE(36 + dataBytes, 4);
  buf.write("WAVE", 8, "ascii");
  buf.write("fmt ", 12, "ascii");
  buf.writeUInt32LE(16, 16);
  buf.writeUInt16LE(1, 20);
  buf.writeUInt16LE(1, 22);
  buf.writeUInt32LE(sampleRate, 24);
  buf.writeUInt32LE(sampleRate * 2, 28);
  buf.writeUInt16LE(2, 32);
  buf.writeUInt16LE(16, 34);
  buf.write("data", 36, "ascii");
  buf.writeUInt32LE(dataBytes, 40);
  return buf;
}

type AssessmentFixtureIds = {
  studentId: string;
  parentId: string;
  ecoCourseId: string;
  exoCourseId: string;
  exoStageKcId: string;
  origChildProfile: Record<string, unknown>;
};

let ids: AssessmentFixtureIds;

async function restorePolicy(request: {
  patch: (url: string, opts: { data: unknown }) => Promise<unknown>;
  post: (url: string, opts: { data: unknown }) => Promise<unknown>;
}) {
  if (!ids) return;
  await request.patch(`${API_BASE}/students/${ids.studentId}`, {
    data: {
      speech_mode: "two_way",
      child_profile: {
        ...ids.origChildProfile,
        speech_mode: "two_way",
      },
    },
  });
  await request.post(`${API_BASE}/parents/${ids.parentId}/children/${ids.studentId}/interventions/apply`, {
    data: {
      course_id: ids.exoCourseId,
      locks: { speech_mode: null },
    },
  });
}

async function recordAndStop(page: Page, micIndex = 0) {
  const mic = page.getByTestId("speech-mic-btn").nth(micIndex);
  await expect(mic).toBeVisible();
  await mic.click();
  const stopBtn = page.getByTestId("speech-stop-btn");
  await expect(stopBtn).toBeVisible();
  await page.waitForTimeout(400);
  await stopBtn.click();
}

test.describe("Two-Way Qwen Speech — Assessments & Parent Policy (SPEECH-E2E-05 to 06)", () => {
  test.beforeAll(async ({ request }) => {
    const studentsRes = await request.get(`${API_BASE}/students`);
    expect(studentsRes.ok()).toBeTruthy();
    const students = (await studentsRes.json()) as Array<{
      id: string;
      slug: string;
      child_profile?: Record<string, unknown>;
    }>;
    const nova = students.find((s) => s.slug === "nova-dfa-demo");
    expect(nova, "Seed nova-dfa-demo before running speech E2E tests").toBeTruthy();

    const coursesRes = await request.get(`${API_BASE}/kc/tutor/courses?student_id=${nova!.id}`);
    const courses = (await coursesRes.json()) as Array<{ id: string; code: string }>;
    const eco = courses.find((c) => c.code === "dfa-demo-ecosystems");
    const exo = courses.find((c) => c.code === "dfa-demo-exoplanets");
    expect(eco && exo).toBeTruthy();

    const exoProgRes = await request.get(`${API_BASE}/kc/tutor/courses/${exo!.id}?student_id=${nova!.id}`);
    const exoProg = (await exoProgRes.json()) as { units: Array<{ id: string; code: string }> };
    const exoStage = exoProg.units.find((u) => u.code === "dfa-exo-u1-s1");
    expect(exoStage).toBeTruthy();

    const parentsRes = await request.get(`${API_BASE}/parents`);
    const parents = (await parentsRes.json()) as Array<{ id: string; name: string }>;
    const demoParent = parents.find((p) => p.name.includes("Duolingo Demo Parent"));
    expect(demoParent).toBeTruthy();

    ids = {
      studentId: nova!.id,
      parentId: demoParent!.id,
      ecoCourseId: eco!.id,
      exoCourseId: exo!.id,
      exoStageKcId: exoStage!.id,
      origChildProfile: { ...(nova!.child_profile ?? {}) },
    };

    await restorePolicy(request);
  });

  test.afterAll(async ({ request }) => {
    await restorePolicy(request);
  });

  test("SPEECH-E2E-05: Warmup, Placement & Blind Exam show Listen/Mic with spoiler-free hints and never auto-submit", async ({
    page,
    request,
  }) => {
    // 1) Verify backend spoiler quarantine across warmup, placement, and blind_exam surfaces
    for (const surface of ["warmup", "placement", "blind_exam"] as const) {
      const ctxRes = await request.get(
        `${API_BASE}/kc/speech/context?student_id=${ids.studentId}&course_id=${ids.ecoCourseId}&surface=${surface}`,
      );
      expect(ctxRes.ok()).toBeTruthy();
      const ctx = (await ctxRes.json()) as { context_hint: string; tts_enabled: boolean; asr_enabled: boolean };
      expect(ctx.tts_enabled).toBe(true);
      expect(ctx.asr_enabled).toBe(true);
      expect(ctx.context_hint).toBe("Course: Living Ecosystems: Solar Fuel to Trophic Cascades.");
      expect(ctx.context_hint.toLowerCase()).not.toContain("kelp");
      expect(ctx.context_hint.toLowerCase()).not.toContain("otter");
      expect(ctx.context_hint.toLowerCase()).not.toContain("photosynthesis");
    }

    const ttsBodies: Array<Record<string, unknown>> = [];
    let asrCalls = 0;
    let examSubmitCalls = 0;

    await page.route("**/api/kc/speech/tts", async (route: Route) => {
      ttsBodies.push(route.request().postDataJSON() as Record<string, unknown>);
      await route.fulfill({
        status: 200,
        contentType: "audio/wav",
        headers: { "X-Speech-Cache": "MISS", "X-Speech-Model": "qwen/qwen-audio-3.1-tts-next" },
        body: makeSilentWav(0.3),
      });
    });

    await page.route("**/api/kc/speech/asr", async (route: Route) => {
      asrCalls += 1;
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          text: "Removing sea otters causes sea urchins to overgraze the kelp forest.",
          duration_ms: 900,
          model: "qwen/qwen-audio-3.1-asr-flash",
        }),
      });
    });

    await page.route("**/api/kc/exam/submit", async (route: Route) => {
      examSubmitCalls += 1;
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ id: "stub" }) });
    });

    // 2) Warmup surface on CoursePathHub or ChildHome
    await page.goto(`/learn/${ids.studentId}`, { waitUntil: "networkidle" });
    const warmupBtn = page.getByRole("button", { name: /Do 2-min boost|Start \d+ memory boosts|Open Overnight Memory Chest/i });
    if ((await warmupBtn.count()) > 0) {
      await warmupBtn.first().click();
      const warmupListen = page.locator(".learn-warmup-card [data-testid='speech-listen-btn']").first();
      if ((await warmupListen.count()) > 0) {
        await warmupListen.click();
        await expect.poll(() => ttsBodies.some((b) => b.surface === "warmup")).toBe(true);
      }
    }

    // 3) Blind Exam surface with guaranteed short_transfer + mcq items (via /api/kc/exam/prepare mock if needed)
    await page.route("**/api/kc/exam/prepare", async (route: Route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          exam: {
            id: "e2e-speech-blind-exam",
            course_id: ids.ecoCourseId,
            phase: "post",
            items: [
              {
                id: "q-transfer-1",
                kc_id: "kc-1",
                kind: "short_transfer",
                prompt: "Explain what happens to a kelp forest when sea otters disappear from the reef.",
                choices: [],
              },
              {
                id: "q-mcq-2",
                kc_id: "kc-2",
                kind: "mcq",
                prompt: "Which organism captures sunlight directly to build food energy?",
                choices: [
                  { id: "a", text: "Primary producer" },
                  { id: "b", text: "Apex predator" },
                ],
              },
            ],
          },
        }),
      });
    });

    // Post-test has no pre-seeded exam so BlindExamClient calls /api/kc/exam/prepare cleanly
    await page.goto(`/learn/${ids.studentId}/course/${ids.ecoCourseId}/exam?phase=post`, {
      waitUntil: "networkidle",
    });

    const examListenBtns = page.getByTestId("speech-listen-btn");
    await expect(examListenBtns).toHaveCount(2);
    await examListenBtns.first().click();
    await expect
      .poll(() => ttsBodies.some((b) => b.surface === "blind_exam" && b.cacheScope === "shared_static"))
      .toBe(true);

    // Hands-Free MUST NEVER appear on BlindExamClient
    await expect(page.getByTestId("speech-handsfree-toggle")).toHaveCount(0);

    // Dictate into short_transfer textarea -> appends cleanly and NEVER auto-submits the exam form
    await recordAndStop(page, 0);
    await expect.poll(() => asrCalls).toBe(1);
    await expect(page.locator(".blind-exam-textarea").first()).toHaveValue(
      "Removing sea otters causes sea urchins to overgraze the kelp forest.",
    );
    await page.waitForTimeout(1800);
    expect(examSubmitCalls).toBe(0);
  });

  test("SPEECH-E2E-06: Parent Read-Aloud Only hides Mic + returns 403 on ASR; per-course Off hides all speech UI", async ({
    page,
    request,
  }) => {
    try {
      // 1) Parent sets Nova to Read-Aloud Only in Parent Settings
      await page.goto(`/parent/${ids.parentId}/settings`, { waitUntil: "networkidle" });
      const modeGroup = page.getByTestId(`parent-speech-mode-${ids.studentId}`);
      await expect(modeGroup).toBeVisible();
      await modeGroup.getByRole("button", { name: "Read-Aloud Only" }).click();
      await expect(modeGroup.getByRole("button", { name: "Read-Aloud Only" })).toHaveAttribute("aria-pressed", "true");
      await page.getByRole("button", { name: /Save children/i }).click();
      await page.waitForURL(new RegExp(`/parent/${ids.parentId}$`), { timeout: 15_000 });

      // 2) Learner lesson shows Listen ONLY (0 Mic, 0 Hands-Free) and real ASR route returns 403
      const lessonUrl = `/learn/${ids.studentId}/course/${ids.exoCourseId}/stage/${ids.exoStageKcId}`;
      await page.goto(lessonUrl, { waitUntil: "networkidle" });
      await expect(page.getByTestId("speech-listen-btn").first()).toBeVisible();
      await expect(page.getByTestId("speech-mic-btn")).toHaveCount(0);
      await expect(page.getByTestId("speech-handsfree-toggle")).toHaveCount(0);

      const asrForbidden = await page.request.post("/api/kc/speech/asr", {
        multipart: {
          audio: { name: "clip.wav", mimeType: "audio/wav", buffer: makeSilentWav(0.3) },
          studentId: ids.studentId,
          courseId: ids.exoCourseId,
          surface: "lesson",
        },
      });
      expect(asrForbidden.status()).toBe(403);

      // 3) Parent overrides Exoplanets course to Off in Parent Co-Pilot Panel
      await page.goto(`/parent/${ids.parentId}`, { waitUntil: "networkidle" });
      await page.getByRole("button", { name: /Nova/i }).click();
      const courseSelect = page.getByLabel("Course for guidance controls");
      await expect(courseSelect).toBeVisible();
      await courseSelect.selectOption(ids.exoCourseId);

      const overrideGroup = page.getByTestId("copilot-course-speech-mode");
      await expect(overrideGroup).toBeVisible();
      await overrideGroup.getByRole("button", { name: "Off" }).click();
      await expect(page.getByText(/Voice: Off/i)).toBeVisible();

      // 4) Learner lesson in overridden course renders ZERO Listen and ZERO Mic controls
      await page.goto(lessonUrl, { waitUntil: "networkidle" });
      await expect(page.locator(".ds-draft")).toBeVisible();
      await expect(page.getByTestId("speech-listen-btn")).toHaveCount(0);
      await expect(page.getByTestId("speech-mic-btn")).toHaveCount(0);
      await expect(page.getByTestId("speech-handsfree-toggle")).toHaveCount(0);
    } finally {
      await restorePolicy(request);
    }
  });
});
