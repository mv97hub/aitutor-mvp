import type { ReactNode } from "react";

/** Desktop keeps the section open. The phone creator puts a long section in an accordion. */
export function KcMobileFold({
  mobile,
  title,
  defaultOpen = false,
  children,
}: {
  mobile: boolean;
  title: string;
  defaultOpen?: boolean;
  children: ReactNode;
}) {
  if (!mobile) return children;
  return (
    <details className="kc-mobile-acc" open={defaultOpen}>
      <summary>
        <span className="kc-mobile-acc-title">{title}</span>
        <span className="kc-mobile-acc-arrow" aria-hidden="true" />
      </summary>
      <div className="kc-mobile-acc-body">{children}</div>
    </details>
  );
}
