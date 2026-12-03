import Link from "next/link";

export const metadata = { title: "Parent course builder · Documentation · AI Tutor" };

export default function ParentCourseBuilderDocsPage() {
  return (
    <main className="ds-landing">
      <article className="ds-landing-card is-wide">
        <p>
          <Link href="/documentation">Documentation</Link>
        </p>
        <h1>Parent course builder</h1>
        <p>
          A parent builds a course from the Courses tab and publishes it onto every child&apos;s learning page, under
          Start a new course. The builder is at <Link href="/parent">/parent</Link>, then Courses, then the course.
        </p>
        <p>
          <strong>There is no login yet.</strong> Anyone who can open the parent page can open the builder. Add a real
          login before families use it.
        </p>

        <h2>The steps</h2>
        <ul>
          <li>
            <strong>Describe.</strong> The parent says what the child should learn. The page reads that note when a model
            is set up, then the parent can answer a few questions.
          </li>
          <li>
            <strong>Shape.</strong> Age band, length, reading level, and which activity types are on.
          </li>
          <li>
            <strong>Outline.</strong> The lessons, in order. A chat change is only a proposal until Apply.
          </li>
          <li>
            <strong>Build.</strong> Lesson descriptions, the course check, then the activities. Two lessons are written at
            a time. Closing the page does not stop the build. After a restart it continues from the last saved lesson
            and does not rewrite a lesson that is already finished.
          </li>
          <li>
            <strong>Review and publish.</strong> Read each lesson, change activities by hand, or ask for a change. Nothing
            from that request is stored until Apply.
          </li>
        </ul>

        <h2>Publish</h2>
        <p>
          Publish course puts the course on the learning page for every child. The only audience today is Everyone. Only
          my children is not available, because a course has no privacy setting.
        </p>
        <ul>
          <li>
            The card can show <strong>Made by</strong> and the parent&apos;s name. The parent can switch that off.{" "}
            <strong>New</strong> shows for 14 days after the first publish.
          </li>
          <li>
            A course with the same name warns the parent and does not block. Two courses may share a title.
          </li>
          <li>
            A lesson that still has placeholder text, or the stock passage, is not published. The page names the lesson
            and offers Fix this lesson.
          </li>
          <li>
            An edit of a course that is already on the list is checked and published again in the same step. The course
            stays on the learning page when the lesson still passes those checks. The first publish date stays.
          </li>
        </ul>
      </article>
    </main>
  );
}