import { expect, test, type Page } from "@playwright/test";
import path from "node:path";

const API_BASE = process.env.PLAYWRIGHT_API_URL || "http://127.0.0.1:8000";
const SHOT_DIR = process.env.PLAYWRIGHT_SHOT_DIR || "";

type DemoIds = {
  studentId: string;
  parentId: string;
  courseId: string;
  stage3KcId: string;
  exoCourseId: string;
  exoStageKcId: string;
};

let ids: DemoIds;

async function snap(page: Page, name: string, fullPage = false) {
  if (!SHOT_DIR) return;
  await page.screenshot({ path: path.join(SHOT_DIR, name), fullPage });
}

async function assertNoHorizontalOverflow(page: Page, label: string) {
  const overflow = await page.evaluate(() => {
    return document.documentElement.scrollWidth - window.innerWidth;
  });
  expect(overflow, `${label} horizontal overflow (px)`).toBeLessThanOrEqual(2);
}

async function assertLearnerUrlFence(page: Page, studentId: string, basePath: "/learn" | "/learn-mobile" = "/learn") {
  const hrefs = await page.evaluate(() =>
    Array.from(document.querySelectorAll("a[href]"))
      .map((el) => el.getAttribute("href") || "")
      .filter((href) => href.startsWith("/")),
  );
  const allowedRe = new RegExp(`^${basePath}/${studentId}(/.*|\\?.*)?$`);
  for (const href of hrefs) {
    expect(href, `DFA-GATE-FENCE violation: ${href}`).toMatch(allowedRe);
  }
}

test.describe("Duolingo for Anything — End-to-End Browser Verification", () => {
  test.beforeAll(async ({ request }) => {
    const studentsRes = await request.get(`${API_BASE}/students`);
    expect(studentsRes.ok()).toBeTruthy();
    const students = (await studentsRes.json()) as { id: string; slug: string; display_name: string }[];
    const nova = students.find((s) => s.slug === "nova-dfa-demo");
    expect(nova, "Seed nova-dfa-demo before running E2E suite").toBeTruthy();

    const coursesRes = await request.get(`${API_BASE}/kc/tutor/courses?student_id=${nova!.id}`);
    expect(coursesRes.ok()).toBeTruthy();
    const courses = (await coursesRes.json()) as { id: string; code: string; title: string }[];
    const eco = courses.find((c) => c.code === "dfa-demo-ecosystems");
    const exo = courses.find((c) => c.code === "dfa-demo-exoplanets");
    expect(eco).toBeTruthy();
    expect(exo).toBeTruthy();

    const ecoProgRes = await request.get(`${API_BASE}/kc/tutor/courses/${eco!.id}?student_id=${nova!.id}`);
    const ecoProg = (await ecoProgRes.json()) as { units: { id: string; code: string }[] };
    const stage3 = ecoProg.units.find((u) => u.code === "dfa-eco-u1-s3");
    expect(stage3).toBeTruthy();

    const exoProgRes = await request.get(`${API_BASE}/kc/tutor/courses/${exo!.id}?student_id=${nova!.id}`);
    const exoProg = (await exoProgRes.json()) as { units: { id: string; code: string }[] };
    const exoStage = exoProg.units.find((u) => u.code === "dfa-exo-u1-s1");
    expect(exoStage).toBeTruthy();

    const parentsRes = await request.get(`${API_BASE}/parents`);
    expect(parentsRes.ok()).toBeTruthy();
    const parents = (await parentsRes.json()) as { id: string; name: string }[];
    const demoParent = parents.find((p) => p.name.includes("Duolingo Demo Parent"));
    expect(demoParent).toBeTruthy();

    ids = {
      studentId: nova!.id,
      parentId: demoParent!.id,
      courseId: eco!.id,
      stage3KcId: stage3!.id,
      exoCourseId: exo!.id,
      exoStageKcId: exoStage!.id,
    };
  });

  test("Journey 1: ChildHome Habit Bar, Live Cosmetics, Trophy Drawer & DFA-GATE-FENCE", async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => consoleErrors.push(err.message));

    await page.goto(`/learn/${ids.studentId}`, { waitUntil: "networkidle" });
    await expect(page.getByText(/7 Day Rhythm/i)).toBeVisible();
    await expect(page.getByText(/2\/2 Shields/i)).toBeVisible();
    await expect(page.getByText(/Sparks/i).first()).toBeVisible();
    await expect(page.getByText(/Overnight Memory Chest Ready/i)).toBeVisible();
    await expect(page.getByText(/Family Team Quest/i)).toBeVisible();
    await expect(page.locator(".dfa-avatar-frame.dfa-frame-botanical")).toBeVisible();
    await expect(page.getByText(/Living Ecosystems: Solar Fuel to Trophic Cascades/i)).toBeVisible();

    await assertLearnerUrlFence(page, ids.studentId, "/learn");
    await assertNoHorizontalOverflow(page, "ChildHome desktop");
    await snap(page, "e2e_01_child_home.png", true);

    // Open My Skills & Trophies Drawer (in-fence Graph-2 Skill Radar)
    await page.getByRole("button", { name: /My Skills & Trophies/i }).click();
    const trophyDialog = page.getByRole("dialog", { name: /Mastery Showcase/i });
    await expect(trophyDialog).toBeVisible();
    await expect(trophyDialog.getByText(/Durable Thinking Skills/i)).toBeVisible();
    await snap(page, "e2e_02_trophy_drawer.png");
    await trophyDialog.getByRole("button", { name: /Close/i }).click();
    await expect(trophyDialog).toBeHidden();

    // Check 375px mobile overflow on ChildHome
    await page.setViewportSize({ width: 375, height: 812 });
    await assertNoHorizontalOverflow(page, "ChildHome mobile 375px");
    expect(consoleErrors, "Zero console errors on ChildHome").toEqual([]);
  });

  test("Journey 2: Winding Course Path Hub, SVG Trail Ribbon, Unit Guidebook, Lock Popover & Jump-Here", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    await page.goto(`/learn/${ids.studentId}/course/${ids.courseId}`, { waitUntil: "networkidle" });
    await expect(page.locator(".dfa-sticky-unit-banner")).toBeVisible();
    await expect(page.locator(".dfa-trail-svg path.dfa-trail-curve").first()).toBeVisible();
    await expect(page.getByText(/CONTINUE STAGE/i)).toBeVisible();
    await expect(page.getByText(/Mastered · Gold Crown/i)).toBeVisible();
    await expect(page.getByText(/Completed · Guided/i)).toBeVisible();
    await expect(page.getByRole("button", { name: /JUMP HERE\?/i })).toBeVisible();

    await assertLearnerUrlFence(page, ids.studentId, "/learn");
    await assertNoHorizontalOverflow(page, "CoursePathHub desktop");
    await snap(page, "e2e_03_winding_path.png", true);

    // Open Unit Guidebook Drawer & assert zero internal spoiler tokens (DFA-GATE-SPOILER)
    await page.locator(".dfa-sticky-unit-banner").getByRole("button", { name: /Guidebook/i }).click();
    const guidebook = page.getByRole("dialog", { name: /Unit 1: Solar Fuel/i });
    await expect(guidebook).toBeVisible();
    await expect(guidebook.getByText(/What You'll Be Able To Do/i)).toBeVisible();
    await expect(guidebook.getByText(/Key Concepts/i)).toBeVisible();
    await expect(guidebook.getByText(/Common Traps to Watch Out For/i)).toBeVisible();
    const gbText = await guidebook.innerText();
    expect(gbText).not.toContain("internal_soil_mass");
    expect(gbText).not.toContain("internal_energy_conservation");
    await snap(page, "e2e_04_unit_guidebook.png");
    await guidebook.getByRole("button", { name: /Close/i }).click();

    // Locked stone has aria-disabled=true and reveals prerequisite popover on click without navigating away
    const lockedBtn = page.getByRole("button", { name: /Yellowstone Trophic Cascades \(Locked\)/i });
    await expect(lockedBtn).toHaveAttribute("aria-disabled", "true");
    await lockedBtn.click({ force: true });
    await expect(page.getByText(/Finish first:/i)).toBeVisible();
    expect(page.url()).toContain(`/learn/${ids.studentId}/course/${ids.courseId}`);

    // Open Unit Jump-Here modal cleanly
    await page.getByRole("button", { name: /JUMP HERE\?/i }).click();
    const jumpDialog = page.getByRole("dialog", { name: /Jump to Unit 2/i });
    await expect(jumpDialog).toBeVisible();
    await expect(jumpDialog.getByText(/Question 1 of/i)).toBeVisible();
    await jumpDialog.getByRole("button", { name: /Close/i }).click();

    // Verify 375px mobile layout has zero horizontal overflow
    await page.setViewportSize({ width: 375, height: 812 });
    await assertNoHorizontalOverflow(page, "CoursePathHub mobile 375px");
    expect(consoleErrors, "Zero console errors on CoursePathHub").toEqual([]);
  });

  test("Journey 3: Stage Studio Tap-to-Cite SplitPassageReader & Mid-Lesson Guidebook", async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    await page.goto(`/learn/${ids.studentId}/course/${ids.courseId}/stage/${ids.stage3KcId}`, {
      waitUntil: "networkidle",
    });

    await expect(page.getByRole("progressbar", { name: /Stage progress/i })).toBeVisible();
    await expect(page.getByText(/Guardians of the Pacific Kelp Canopy/i)).toBeVisible();
    await expect(page.getByText(/Tap a sentence to cite evidence/i)).toBeVisible();

    // Tap the causal evidence sentence -> gold highlight + quote confirmation bar
    const evidenceSentence = page.locator(".dfa-passage-sentence", { hasText: /urchin barrens/i });
    await evidenceSentence.click();
    await expect(evidenceSentence).toHaveClass(/is-cited/);
    await expect(page.getByRole("button", { name: /Submit Cited Evidence/i })).toBeVisible();
    await assertNoHorizontalOverflow(page, "Stage Studio desktop");
    await snap(page, "e2e_05_stage_tap_to_cite.png");

    // Mid-lesson Guidebook button opens right over Stage Studio without navigating away
    await page.getByRole("button", { name: /Guidebook/i }).click();
    await expect(page.getByRole("dialog", { name: /Unit 1: Solar Fuel/i })).toBeVisible();
    await page.keyboard.press("Escape");
    expect(page.url()).toContain(`/stage/${ids.stage3KcId}`);
    expect(consoleErrors, "Zero console errors on Stage Studio").toEqual([]);
  });

  test("Journey 4: Rung-4 Deep Thinking Own-Words Live Concept Pills & Sentence Starters", async ({ page }) => {
    await page.goto(`/learn/${ids.studentId}/course/${ids.exoCourseId}/stage/${ids.exoStageKcId}`, {
      waitUntil: "networkidle",
    });

    await expect(page.getByText(/Deep Thinking · Own Words/i)).toBeVisible();
    await expect(page.getByText(/0\/3 key ideas woven in/i)).toBeVisible();

    // Tap a sentence starter chip -> inserts into composer
    await page.getByRole("button", { name: /The key reason is/i }).click();
    const draft = page.getByLabel(/Your answer/i);
    await expect(draft).toHaveValue(/The key reason is/i);

    // Type explanation covering all 3 required concepts -> live green checkmarks!
    await draft.fill(
      "The key reason is astronomers spot a tiny transit dip when a planet crosses its star, check if it sits in the habitable zone, and use spectroscopy to read its air.",
    );
    await expect(page.getByText(/3\/3 key ideas woven in/i)).toBeVisible();
    await expect(page.locator(".dfa-concept-pill.is-covered")).toHaveCount(3);
    await snap(page, "e2e_06_rung4_live_pills.png");
  });

  test("Journey 5: Mobile Winding Path Hub & Mobile Stage Studio at 375x812", async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 812 });
    await page.goto(`/learn-mobile/${ids.studentId}/course/${ids.courseId}`, { waitUntil: "networkidle" });

    await expect(page.locator(".dfa-sticky-unit-banner")).toBeVisible();
    await expect(page.getByText(/CONTINUE STAGE/i)).toBeVisible();
    await assertLearnerUrlFence(page, ids.studentId, "/learn-mobile");
    await assertNoHorizontalOverflow(page, "Mobile CoursePathHub 375px");
    await snap(page, "e2e_07_mobile_path_375px.png", true);

    // Click active frontier stone -> lands on /learn-mobile/.../stage/...
    await page.getByRole("button", { name: /Kelp Forest Evidence Lab/i }).click();
    await page.waitForURL(new RegExp(`/learn-mobile/${ids.studentId}/course/${ids.courseId}/stage/${ids.stage3KcId}`));
    await expect(page.getByRole("button", { name: /Unit Guidebook/i })).toBeVisible();
    await expect(page.getByText(/Guardians of the Pacific Kelp Canopy/i)).toBeVisible();
    await assertNoHorizontalOverflow(page, "Mobile Stage Studio 375px");
  });

  test("Journey 6: Parent Co-Pilot Dinner-Table Milestone, Skill Radar & Household Co-Op Quest (Zero Leaderboards)", async ({
    page,
  }) => {
    await page.goto(`/parent/${ids.parentId}`, { waitUntil: "networkidle" });
    await page.getByRole("button", { name: /Nova/i }).click();
    await expect(page.getByText(/7-Day Mastery Rhythm!/i)).toBeVisible();
    await expect(page.getByText(/Household Cooperative Quest/i)).toBeVisible();
    const bodyText = (await page.locator("body").innerText()).toLowerCase();
    expect(bodyText).not.toContain("leaderboard");
    await assertNoHorizontalOverflow(page, "Parent Dashboard Co-Pilot desktop");
    await snap(page, "e2e_08_parent_copilot.png", true);

    await page.goto(`/parent/${ids.parentId}/child/${ids.studentId}/progress`, { waitUntil: "networkidle" });
    await expect(page.getByRole("img", { name: /Eight-skill radar chart/i })).toBeVisible();
    await assertNoHorizontalOverflow(page, "Parent Progress desktop");
  });
});
