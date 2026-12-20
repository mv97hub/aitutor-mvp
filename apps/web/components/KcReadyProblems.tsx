import type { GroupedReadyProblems } from "@/lib/kc-ready-problems";

export function KcReadyProblems({ groups }: { groups: GroupedReadyProblems }) {
  if (!groups.lessons.length && !groups.course.length) return null;
  return (
    <div className="banner kc-ready-problems" role="alert">
      <p>This course is not ready.</p>
      {groups.lessons.map((lesson) => (
        <section key={lesson.id}>
          <p>
            <a href={lesson.href}>{lesson.title}</a>
          </p>
          <ul>
            {lesson.problems.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        </section>
      ))}
      {groups.course.length ? (
        <ul aria-label="Course problems">
          {groups.course.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
