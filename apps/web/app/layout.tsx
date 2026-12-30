import type { Metadata } from "next";
import "./globals.css";
import "./dfa.css";

export const metadata: Metadata = {
  title: "AI Tutor",
  description: "A goals tutor with learner lessons, a parent portal, and a course creator.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
