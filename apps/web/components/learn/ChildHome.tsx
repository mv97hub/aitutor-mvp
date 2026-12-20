"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import { BrandMark } from "@/components/BrandMark";
import { TutorAvatar } from "@/components/TutorAvatar";
import { KinderMascot, LearnTutorAvatar } from "@/components/learn/art/KinderCharacters";
import { BoltIcon, StarIcon, TrophyIcon } from "@/components/learn/art/KinderIcons";
import { SoundToggleButton } from "@/components/learn/art/SoundToggleButton";
import { BasicsFields, ChildMark, PersonaFields } from "@/components/learn/ChildFields";
import { LearnerNotes } from "@/components/learn/LearnerNotes";
import { CoursePlacementModal } from "@/components/learn/CoursePlacementModal";
import { CourseTrophyDrawer } from "@/components/learn/CourseTrophyDrawer";
import { MemoryWarmupCard } from "@/components/learn/MemoryWarmupCard";
import { LearnerHabitBar } from "@/components/learn/habits/LearnerHabitBar";
import { api } from "@/lib/api";
import { shouldOfferPlacementEntry, warmupBadgeLabel } from "@/lib/f5-placement";
import type { KcProgress, KcTutorCourse, KcWarmupItem } from "@/lib/kc";
import {
  STAR_TOOLTIP,
  activeCosmeticClasses,
  childDraftError,
  childWriteBody,
  courseMinutes,
  draftFromStudent,
  explorerFor,
  gradePill,
  sumStars,
  type ChildDraft,
} from "@/lib/learn";
import { LEARN_MOBILE } from "@/lib/learn-mobile";
import { playTap } from "@/lib/learn-sound";
import type { Student, TutorProfile } from "@/lib/types";

export function ChildHome({
  student,
  courses,
  tutors,
  error,
  basePath = "/learn",
  initialTrophyCourseId = null,
  allowLearnerSwitch = false,
  headerSlot = null,
}: {
  student: Student;
  courses: KcTutorCourse[];
  tutors: TutorProfile[];
  error: string | null;
  basePath?: string;
  initialTrophyCourseId?: string | null;
  allowLearnerSwitch?: boolean;
  headerSlot?: React.ReactNode;
}) {
  const phone = basePath === LEARN_MOBILE;
  const router = useRouter();
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [trophyOpen, setTrophyOpen] = useState(Boolean(initialTrophyCourseId));
  const [trophyCourseId, setTrophyCourseId] = useState<string | null>(initialTrophyCourseId);
  const [picker, setPicker] = useState<{ course: KcTutorCourse; mode: "start" | "change" } | null>(null);
  const [placementEntry, setPlacementEntry] = useState<{ course: KcTutorCourse; tutorId: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [completedOpen, setCompletedOpen] = useState(false);
  const [showAllCatalog, setShowAllCatalog] = useState(false);
  const [unlockedCosmetics, setUnlockedCosmetics] = useState<string[]>([]);
  const cosmetics = activeCosmeticClasses(unlockedCosmetics);

  const stars = sumStars(courses);
  const rank = explorerFor(stars);
  const inProgress = courses
    .filter((course) => course.started && !course.course_complete)
    .sort((a, b) => (b.last_active_at || "").localeCompare(a.last_active_at || ""));
  const fresh = courses.filter((course) => !course.started);
  const done = courses.filter((course) => course.course_complete);
  const hero = inProgress[0];
  const rest = inProgress.slice(1);

  async function continueCourse(courseId: string) {
    setBusy(true);
    setNotice(null);
    try {
      router.push(`${basePath}/${student.id}/course/${courseId}`);
    } finally {
      setBusy(false);
    }
  }

  async function chooseTutor(tutorId: string) {
    if (!picker) return;
    setBusy(true);
    setNotice(null);
    try {
      if (picker.mode === "change") {
        await api(`/kc/tutor/courses/${picker.course.id}/tutor`, {
          method: "POST",
          body: JSON.stringify({ student_id: student.id, tutor_profile_id: tutorId }),
        });
        setPicker(null);
        router.refresh();
      } else if (shouldOfferPlacementEntry(picker.course)) {
        const chosenCourse = picker.course;
        setPicker(null);
        setPlacementEntry({ course: chosenCourse, tutorId });
      } else {
        await launchCourseWithTutor(picker.course.id, tutorId);
        setPicker(null);
      }
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not save that tutor.");
    } finally {
      setBusy(false);
    }
  }

  async function launchCourseWithTutor(courseId: string, tutorId: string, kcId?: string) {
    await api("/kc/tutor/start", {
      method: "POST",
      body: JSON.stringify({
        student_id: student.id,
        course_id: courseId,
        tutor_profile_id: tutorId,
        ...(kcId ? { kc_id: kcId } : {}),
      }),
    });
    setPlacementEntry(null);
    router.push(`${basePath}/${student.id}/course/${courseId}`);
    router.refresh();
  }

  return (
    <main className={phone ? "learn-shell learn-mobile-shell dfa-home-shell" : "learn-shell dfa-home-shell"}>
      <header className="learn-home-bar dfa-home-topbar">
        <div className="learn-who">
          <BrandMark />
          <div className={cosmetics.avatarFrameClass ? `dfa-avatar-frame ${cosmetics.avatarFrameClass}` : undefined}>
            <ChildMark
              name={student.display_name}
              preset={student.child_profile?.avatar_preset}
              avatarUrl={student.child_profile?.avatar_url}
              size="lg"
            />
          </div>
          <div>
            <h1>Hi, {student.display_name}!</h1>
            <p className="learn-quiet">{gradePill(student.age, student.child_profile?.grade_band || student.grade_band)}</p>
            {allowLearnerSwitch ? (
              <Link href={basePath} className="learn-switch">
                Switch learner
              </Link>
            ) : null}
          </div>
        </div>
        <div className="learn-home-actions">
          <span className="learn-stars" title={STAR_TOOLTIP}>
            <StarIcon size={17} />
            <span>{stars}</span>
          </span>
          <button
            type="button"
            className="learn-btn"
            onClick={() => {
              playTap();
              setTrophyCourseId(done[0]?.id ?? hero?.id ?? courses[0]?.id ?? null);
              setTrophyOpen(true);
            }}
          >
            <TrophyIcon size={17} />
            <span>My Skills &amp; Trophies</span>
          </button>
          <SoundToggleButton compact />
          <button
            type="button"
            className="learn-btn ghost"
            onClick={() => {
              playTap();
              setSettingsOpen(true);
            }}
          >
            My Settings
          </button>
        </div>
      </header>

      <div className="dfa-path-layout dfa-home-layout">
        <div className="dfa-path-main">
          <section className="learn-rank dfa-rank-hero" aria-label="Explorer level">
            <div className="dfa-rank-mascot">
              <KinderMascot mood={stars > 0 ? "celebrating" : "curious"} size={84} prop={stars >= 75 ? "crown" : "star"} interactive />
            </div>
            <div className="dfa-rank-body">
              <p className="eyebrow">Mastery stars</p>
              <h2>
                Level {rank.explorer_level}: {rank.explorer_rank}
              </h2>
              <div className="learn-rank-bar" title={STAR_TOOLTIP}>
                <span style={{ width: `${rank.explorer_percent}%` }} />
              </div>
              <p className="learn-quiet">
                {rank.explorer_next == null
                  ? `${stars} stars`
                  : `${stars} stars · ${rank.explorer_next - stars} to the next level`}
              </p>
            </div>
          </section>

          {error || notice ? (
            <div className="banner" role="alert">
              <p>{error || notice}</p>
            </div>
          ) : null}

          <section className="learn-section">
            <h2>Continue learning</h2>
            {inProgress.length === 0 ? (
              <p className="learn-quiet">No courses in progress yet. Start one below.</p>
            ) : (
              <div className="learn-continue">
                {hero ? (
                  <CourseCard
                    studentId={student.id}
                    course={hero}
                    hero
                    busy={busy}
                    onContinue={() => {
                      playTap();
                      void continueCourse(hero.id);
                    }}
                    onChangeTutor={() => {
                      playTap();
                      setPicker({ course: hero, mode: "change" });
                    }}
                    onOpenTrophy={() => {
                      playTap();
                      setTrophyCourseId(hero.id);
                      setTrophyOpen(true);
                    }}
                  />
                ) : null}
                {rest.map((course) => (
                  <CourseCard
                    key={course.id}
                    studentId={student.id}
                    course={course}
                    busy={busy}
                    onContinue={() => {
                      playTap();
                      void continueCourse(course.id);
                    }}
                    onChangeTutor={() => {
                      playTap();
                      setPicker({ course, mode: "change" });
                    }}
                    onOpenTrophy={() => {
                      playTap();
                      setTrophyCourseId(course.id);
                      setTrophyOpen(true);
                    }}
                  />
                ))}
              </div>
            )}
          </section>

          <section className="learn-section">
            <div className="dfa-stage-card-head">
              <h2>Start a new course</h2>
              {fresh.length > 6 ? (
                <button
                  type="button"
                  className="learn-btn ghost"
                  onClick={() => {
                    playTap();
                    setShowAllCatalog((prev) => !prev);
                  }}
                >
                  {showAllCatalog ? "Show fewer" : `Browse all ${fresh.length} courses →`}
                </button>
              ) : null}
            </div>
            {fresh.length === 0 ? (
              <p className="learn-quiet">Every ready course is already started.</p>
            ) : (
              <div className="learn-catalog">
                {(showAllCatalog ? fresh : fresh.slice(0, 6)).map((course) => (
                  <article key={course.id} className="learn-course-card">
                    {course.is_new || course.made_by ? (
                      <p className="learn-card-labels">
                        {course.is_new ? <span className="learn-card-label">New</span> : null}
                        {course.made_by ? <span className="learn-card-label is-made">Made by {course.made_by}</span> : null}
                      </p>
                    ) : null}
                    <h3>{course.title}</h3>
                    <p>{course.description || "A new set of topics to explore."}</p>
                    <p className="learn-meta">
                      {(course.component_count ?? 0) === 1 ? "1 topic" : `${course.component_count ?? 0} topics`} · ~{courseMinutes(course)} min
                    </p>
                    <button
                      type="button"
                      className="learn-btn primary"
                      disabled={busy}
                      onClick={() => {
                        playTap();
                        setPicker({ course, mode: "start" });
                      }}
                    >
                      Choose tutor &amp; start
                    </button>
                  </article>
                ))}
              </div>
            )}
          </section>

          {done.length > 0 ? (
            <section className="learn-section">
              <button type="button" className="learn-disclosure" onClick={() => setCompletedOpen((open) => !open)}>
                Completed courses ({done.length})
              </button>
              {completedOpen ? (
                <ul className="learn-done-list">
                  {done.map((course) => (
                    <li key={course.id}>
                      <strong>{course.title}</strong>
                      <span className="dfa-inline-eyebrow">
                        Finished · <StarIcon size={15} /> {course.stars ?? 0}
                      </span>
                      <div className="learn-actions">
                        <button
                          type="button"
                          className="learn-btn primary"
                          onClick={() => {
                            playTap();
                            setTrophyCourseId(course.id);
                            setTrophyOpen(true);
                          }}
                        >
                          <TrophyIcon size={16} />
                          <span>Trophy &amp; Exam</span>
                        </button>
                        <button type="button" className="learn-btn" disabled={busy} onClick={() => void continueCourse(course.id)}>
                          Review Path
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : null}
            </section>
          ) : null}
        </div>

        <aside className="dfa-path-rail" aria-label="Daily quests and rhythm">
          {headerSlot ?? (
            <LearnerHabitBar
              studentId={student.id}
              variant="rail"
              onCosmeticsChange={setUnlockedCosmetics}
            />
          )}
        </aside>
      </div>

      {settingsOpen ? (
        <SettingsModal
          student={student}
          onClose={() => setSettingsOpen(false)}
          onSaved={() => {
            setSettingsOpen(false);
            router.refresh();
          }}
        />
      ) : null}
      {picker ? (
        <TutorPicker
          course={picker.course}
          mode={picker.mode}
          tutors={tutors}
          preferredId={student.preferred_tutor_profile_id}
          busy={busy}
          onClose={() => setPicker(null)}
          onChoose={(tutorId) => void chooseTutor(tutorId)}
        />
      ) : null}
      {placementEntry ? (
        <CoursePlacementModal
          studentId={student.id}
          course={placementEntry.course}
          tutorId={placementEntry.tutorId}
          onClose={() => setPlacementEntry(null)}
          onLaunch={(kcId) => launchCourseWithTutor(placementEntry.course.id, placementEntry.tutorId, kcId)}
        />
      ) : null}
      {trophyOpen ? (
        <CourseTrophyDrawer
          studentId={student.id}
          studentName={student.display_name}
          courses={courses}
          selectedCourseId={trophyCourseId}
          basePath={basePath}
          onSelectCourse={setTrophyCourseId}
          onClose={() => setTrophyOpen(false)}
        />
      ) : null}
    </main>
  );
}

function CourseCard({
  studentId,
  course,
  hero,
  busy,
  onContinue,
  onChangeTutor,
  onOpenTrophy,
}: {
  studentId: string;
  course: KcTutorCourse;
  hero?: boolean;
  busy: boolean;
  onContinue: () => void;
  onChangeTutor: () => void;
  onOpenTrophy: () => void;
}) {
  const total = course.component_count ?? 0;
  const completed = course.completed_count ?? 0;
  const percent = course.percent ?? 0;
  const topic = course.current_topic?.title;
  const warmupNote = warmupBadgeLabel(course.warmup_count);
  const [warmups, setWarmups] = useState<KcWarmupItem[] | null>(null);
  const [loadingWarmups, setLoadingWarmups] = useState(false);

  async function openInlineWarmup() {
    if (warmups !== null) {
      setWarmups(null);
      return;
    }
    setLoadingWarmups(true);
    try {
      const prog = await api<KcProgress>(
        `/kc/tutor/courses/${encodeURIComponent(course.id)}?student_id=${encodeURIComponent(studentId)}`,
      );
      setWarmups(prog.warmups ?? []);
    } catch {
      setWarmups([]);
    } finally {
      setLoadingWarmups(false);
    }
  }

  return (
    <article className={`learn-course-card${hero ? " is-hero" : ""}`}>
      {hero ? <p className="eyebrow">Jump right back in</p> : null}
      <h3>{course.title}</h3>
      {warmupNote ? <span className="learn-warmup-pill">{warmupNote}</span> : null}
      {course.tutor ? (
        <p className="learn-guided">
          <LearnTutorAvatar
            preset={course.tutor.avatar_preset}
            avatarUrl={course.tutor.avatar_url}
            name={course.tutor.name}
            size="sm"
          />
          Guided by {course.tutor.name === "Default" ? "Kinder" : course.tutor.name}
        </p>
      ) : null}
      {topic ? <p className="learn-meta">Currently on: {topic}</p> : null}
      <div className="learn-progress" aria-hidden="true">
        <span style={{ width: `${percent}%` }} />
      </div>
      <p className="learn-meta dfa-inline-eyebrow">
        <span>
          {completed} of {total} {total === 1 ? "topic" : "topics"} complete · {percent}% ·
        </span>
        <StarIcon size={15} />
        <span>{course.stars ?? 0}</span>
      </p>
      {warmups && warmups.length > 0 ? (
        <MemoryWarmupCard
          studentId={studentId}
          courseId={course.id}
          warmups={warmups}
          defaultExpanded
          onAllComplete={() => setWarmups(null)}
        />
      ) : null}
      <div className="learn-actions">
        <button type="button" className="learn-btn primary" disabled={busy} onClick={onContinue}>
          Open Course Path →
        </button>
        {(course.warmup_count ?? 0) > 0 ? (
          <button
            type="button"
            className="learn-btn"
            disabled={busy || loadingWarmups}
            onClick={() => {
              playTap();
              void openInlineWarmup();
            }}
          >
            <BoltIcon size={15} />
            <span>{loadingWarmups ? "Loading boost…" : warmups ? "Hide boost" : "Boost Memory (2 min)"}</span>
          </button>
        ) : null}
        <button type="button" className="learn-btn" disabled={busy} onClick={onChangeTutor}>
          Change tutor
        </button>
        <button type="button" className="learn-btn ghost" disabled={busy} onClick={onOpenTrophy}>
          Skills &amp; Exam
        </button>
      </div>
    </article>
  );
}

function TutorPicker({
  course,
  mode,
  tutors,
  preferredId,
  busy,
  onClose,
  onChoose,
}: {
  course: KcTutorCourse;
  mode: "start" | "change";
  tutors: TutorProfile[];
  preferredId?: string | null;
  busy: boolean;
  onClose: () => void;
  onChoose: (tutorId: string) => void;
}) {
  const [picked, setPicked] = useState(course.tutor?.id || preferredId || tutors.find((tutor) => tutor.is_default)?.id || tutors[0]?.id || "");
  const selected = tutors.find((tutor) => tutor.id === picked);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const ordered = useMemo(() => tutors, [tutors]);

  return (
    <div className="prompt-backdrop" role="presentation" onMouseDown={onClose}>
      <div
        className="prompt-dialog learn-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="pick-tutor-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header>
          <div>
            <h2 id="pick-tutor-title">Choose your tutor for {course.title}</h2>
            <p>Pick who will teach this course. You can change them later.</p>
          </div>
          <button type="button" className="learn-btn ghost" onClick={onClose}>
            Close
          </button>
        </header>
        <div className="prompt-body">
          {ordered.length === 0 ? <p>No tutors are available yet.</p> : null}
          <div className="learn-tutor-grid">
            {ordered.map((tutor) => {
              const id = tutor.id || "";
              const active = id === picked;
              return (
                <button
                  key={id}
                  type="button"
                  className={`learn-tutor-card${active ? " is-selected" : ""}`}
                  aria-pressed={active}
                  onClick={() => setPicked(id)}
                >
                  <TutorAvatar preset={tutor.avatar_preset} avatarUrl={tutor.avatar_url} name={tutor.name} size="lg" />
                  <strong>{tutor.name || "Tutor"}</strong>
                  <span className="learn-badge-row">
                    {tutor.is_default ? <span className="learn-badge">Recommended</span> : null}
                    {preferredId && id === preferredId ? <span className="learn-badge">Last used</span> : null}
                  </span>
                  <p>{tutor.description || "A patient guide for this course."}</p>
                </button>
              );
            })}
          </div>
          <div className="learn-actions">
            <span />
            <button
              type="button"
              className="learn-btn primary"
              disabled={busy || !picked}
              onClick={() => onChoose(picked)}
            >
              {mode === "change"
                ? `Learn with ${selected?.name || "this tutor"}`
                : `Start learning with ${selected?.name || "this tutor"}`}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

function SettingsModal({
  student,
  onClose,
  onSaved,
}: {
  student: Student;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [draft, setDraft] = useState<ChildDraft>(draftFromStudent(student));
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function save() {
    const problem = childDraftError(draft);
    if (problem) {
      setNotice(problem);
      return;
    }
    setSaving(true);
    setNotice(null);
    try {
      await api(`/students/${student.id}`, {
        method: "PATCH",
        body: JSON.stringify(childWriteBody(draft, { includeName: false })),
      });
      onSaved();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not save settings.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="prompt-backdrop" role="presentation" onMouseDown={onClose}>
      <div
        className="prompt-dialog learn-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="child-settings-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header>
          <div>
            <h2 id="child-settings-title">My Settings</h2>
            <p>Avatar, interests, and how {student.display_name} likes to learn.</p>
          </div>
          <button type="button" className="learn-btn ghost" onClick={onClose}>
            Close
          </button>
        </header>
        <form
          className="prompt-body"
          onSubmit={(event) => {
            event.preventDefault();
            void save();
          }}
        >
          <BasicsFields draft={draft} onChange={setDraft} lockName />
          <PersonaFields draft={draft} onChange={setDraft} showAll showAvatar />
          <LearnerNotes
            studentId={student.id}
            onAccept={(field, value) => {
              if (field === "interests") setDraft((current) => ({ ...current, interests: value }));
            }}
          />
          {notice ? (
            <div className="banner" role="alert">
              <p>{notice}</p>
            </div>
          ) : null}
          <div className="learn-actions">
            <span />
            <button className="learn-btn primary" type="submit" disabled={saving}>
              {saving ? "Saving…" : "Save settings"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
