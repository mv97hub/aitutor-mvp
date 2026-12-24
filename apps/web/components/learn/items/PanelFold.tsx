"use client";

import { useId, useState, type ReactNode } from "react";

export function PanelFold({
  title,
  summary,
  defaultOpen = false,
  children,
}: {
  title: string;
  summary: string;
  defaultOpen?: boolean;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const bodyId = useId();
  return (
    <section className={`il-fold${open ? "" : " is-closed"}`}>
      <button
        type="button"
        className="il-fold-toggle"
        aria-expanded={open}
        aria-controls={bodyId}
        onClick={() => setOpen((current) => !current)}
      >
        <span className="il-fold-title">{title}</span>
        <span className="il-fold-chev" aria-hidden="true">
          {open ? "▾" : "▸"}
        </span>
        <span className="il-fold-sum">{summary}</span>
      </button>
      <div id={bodyId} className="il-fold-body" hidden={!open}>
        {children}
      </div>
    </section>
  );
}
