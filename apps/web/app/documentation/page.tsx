import Link from "next/link";

export const metadata = { title: "Documentation · AI Tutor" };

const sections = [
  { href: "/documentation/admin", label: "Admin" },
  { href: "/documentation/ai-safety", label: "AI Safety" },
  { href: "/documentation/parent-portal", label: "Parent portal" },
  { href: "/documentation/parent-course-builder", label: "Parent course builder" },
  { href: "/documentation/view-kc-chats", label: "View KC chats" },
  { href: "/documentation/kc-studio", label: "KC Course Creator" },
  { href: "/documentation/manage-kc-courses", label: "Manage KC courses" },
  { href: "/documentation/kc-creator", label: "KC Creator" },
  { href: "/documentation/kc-tutor", label: "KC Tutor" },
  { href: "/documentation/ai-test-children", label: "AI Test Children" },
  { href: "/documentation/harness-agent", label: "Harness agent" },
] as const;

export default function DocumentationPage() {
  return (
    <main className="ds-landing">
      <article className="ds-landing-card">
        <h1>Documentation</h1>
        <nav aria-label="Sections">
          <ul>
            {sections.map((section) => (
              <li key={section.href}>
                <Link href={section.href}>{section.label}</Link>
              </li>
            ))}
          </ul>
        </nav>
      </article>
    </main>
  );
}
