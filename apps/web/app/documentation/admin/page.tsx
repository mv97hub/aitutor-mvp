import Link from "next/link";

export const metadata = { title: "Admin · Documentation · AI Tutor" };

export default function AdminDocsPage() {
  return (
    <main className="ds-landing">
      <article className="ds-landing-card is-wide">
        <p>
          <Link href="/documentation">Documentation</Link>
        </p>
        <h1>Admin</h1>
        <p>
          Admin opens KC View Chats at <Link href="/admin">/admin</Link> and{" "}
          <Link href="/admin/kc-chats">/admin/kc-chats</Link>. The bar also links to{" "}
          <Link href="/admin/agent-customizations">Agent customizations</Link>,{" "}
          <Link href="/admin/ai-safety">AI Safety</Link>, and{" "}
          <Link href="/admin/token-usage">Token usage</Link>.
        </p>

        <h2>How it works</h2>
        <p>
          KC View Chats lists goals-lesson sessions. Choosing a row opens the stored transcript, the score, and the
          prompt that turn sent to the model. Tester Feedback notes stay on that chat.
        </p>
        <p>
          Agent customizations holds one tutor profile. Saving it changes how the goals tutor speaks, for every child.
          The page says that name, age, reading level, and interests stay on the child.
        </p>

        <h2>Settings you can change</h2>
        <p>Agent customizations groups the shared profile by layer.</p>
        <ul>
          <li>Layer 3, Voice: persona, vocabulary register, interest weaving, metaphor set, humor, and sidekick.</li>
          <li>Layer 4, Guidance: overarching teaching policy, including explanation depth and check-in prompt style.</li>
        </ul>

        <h2>What to know when using it</h2>
        <ul>
          <li>A child starts a lesson from a ready goals course.</li>
          <li>Saving the profile says it applies to every student.</li>
          <li>The default tutor model is GPT-6 Luna.</li>
        </ul>
      </article>
    </main>
  );
}
