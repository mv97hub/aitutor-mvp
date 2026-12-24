import Link from "next/link";

export const metadata = { title: "KC Creator · Documentation · AI Tutor" };

export default function KcCreatorDocsPage() {
  return (
    <main className="ds-landing">
      <article className="ds-landing-card is-wide">
        <p>
          <Link href="/documentation">Documentation</Link>
        </p>
        <h1>KC Creator</h1>
        <p>
          Older KC Creator links, at <Link href="/kc-creator">/kc-creator</Link> and{" "}
          <Link href="/kc-creator-mobile">/kc-creator-mobile</Link>, open the learning-goals course creator at{" "}
          <Link href="/kc-studio">/kc-studio</Link> or <Link href="/kc-studio-mobile">/kc-studio-mobile</Link>.
          Lessons are outcomes and key items. There is no block list to edit.
        </p>
        <p>
          Use <Link href="/documentation/kc-studio">KC Course Creator</Link> for the current editor, the lesson
          draft, and the ready check.
        </p>
      </article>
    </main>
  );
}
