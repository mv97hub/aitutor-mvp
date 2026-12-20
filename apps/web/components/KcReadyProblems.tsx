import type { GroupedReadyProblems } from "@/lib/kc-ready-problems";

export function KcReadyProblems({ groups }: { groups: GroupedReadyProblems }) {
  if (!groups.lessons.length && !groups.course.length) return null;
  return (
    <div className="kc-ready-problems" role="alert">
      <p>This course is not ready.</p>
      <ul>
        {groups.lessons.map((lesson) => (
          <li key={lesson.id}>
            <a href={lesson.href}>{lesson.title}</a>
            {lesson.problems[0] ? ` — ${lesson.problems[0]}` : ""}
            {lesson.problems.length > 1 ? ` (${lesson.problems.length - 1} more)` : ""}
          </li>
        ))}
        {groups.course.map((problem) => (
          <li key={problem}>{problem}</li>
        ))}
      </ul>
    </div>
  );
}
