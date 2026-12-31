import Link from "next/link";

export const metadata = { title: "KC Course Creator · Documentation · AI Tutor" };

export default function KcStudioDocsPage() {
  return (
    <main className="ds-landing">
      <article className="ds-landing-card is-wide">
        <p>
          <Link href="/documentation">Documentation</Link>
        </p>
        <h1>KC Course Creator</h1>
        <p>
          KC Course Creator, at <Link href="/kc-studio">/kc-studio</Link>, is the structure page for a
          learning-goals course. Phone authors use <Link href="/kc-studio-mobile">/kc-studio-mobile</Link>.
          Older topic-creator links open this same course creator. A blue banner with the Kinder Computers mark sits
          across the top of this screen and of KC Tutor.
        </p>

        <h2>How it works</h2>
        <p>
          Desktop authors see Courses, Outline, and Work together. The AI column opens beside Work and can be hidden.
          New course opens a popup with the name, what the kid should come away able to do, the audience, the kind, and
          Learning goals as the lesson format. Minutes show in that popup only when the kind is Time boxed. Course
          settings sit in Work when no lesson is open. Save writes those fields. Mark ready calls the ready check.
          Disable takes a ready course off the child list and the parent library. Delete asks for the course delete
          password. Network stays a view-only picture: target nodes, patches, a solid line for a prerequisite, a dashed
          line for encompasses, and the edge list under the picture.
        </p>
        <p>
          The banner has the creator debug control. Lessons are drafted as outcomes and key items.
        </p>
        <p>
          Outline lists Course settings, Maps, Import / Export, History, and each lesson. A lesson row shows Complete or
          the gap strings. Up, Down, and Remove sit in the row menu. A row opens that lesson in Work.
        </p>
        <p>
          Wizard drafts the component list. Kind sets how full the list is. Mastery is the fuller rigorous breakdown.
          Time boxed fits the minutes. Curiosity is a path through the subject. A requested count is honored. Each
          component gets a short summary. Push draft writes the list. Nothing is saved until you push it. Each lesson
          is then drafted as outcomes and key items. Chat is the other AI tab. A proposal is stored only after Apply.
        </p>
        <p>
          Steering mode is under Advanced in Course settings. Disable and Delete sit on the Work header.
        </p>
        <p>
          Older <Link href="/kc-creator">/kc-creator</Link> links open this same course creator.
        </p>

        <h2>Settings you can change</h2>
        <p>A course, new or saved, has:</p>
        <ul>
          <li>Name, required.</li>
          <li>What the kid should come away able to do.</li>
          <li>Audience: 6-8, 9-11, 12-14, or 15-17. A new course starts at 12-14.</li>
          <li>Kind: Mastery, Time boxed, or Curiosity. A new course starts at Mastery.</li>
          <li>Minutes, optional. A blank value is allowed. A number has to be greater than zero. The new-course popup asks for minutes only when the kind is Time boxed.</li>
        </ul>
        <p>
          Lessons are edited as learning goals on this page. Each lesson can also keep optional YouTube or other
          http(s) video links. Readiness on an outline row is the gap strings, Marked complete, or Complete.
        </p>

        <h2>What to know when using it</h2>
        <ul>
          <li>Open a course before asking for a draft. With no course selected, the page says to choose a course or create one.</li>
          <li>A draft is not stored until Push draft.</li>
          <li>The course list marks each course Draft, Ready, or Disabled.</li>
          <li>Mark ready is what makes the course appear in KC Tutor. Enable uses the same check after Disable.</li>
          <li>Network does not edit edges. Prerequisites are saved with the lesson outline.</li>
          <li>An outline row opens that lesson in Work.</li>
        </ul>
      </article>
    </main>
  );
}
