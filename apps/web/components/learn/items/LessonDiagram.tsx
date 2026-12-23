import { useId } from "react";

import { lessonDiagramCaption, readLessonDiagram, type LessonDiagram as Diagram } from "@/lib/lesson-diagram";

function edgeGap(dx: number, dy: number, halfW: number, halfH: number): number {
  const length = Math.hypot(dx, dy) || 1;
  const ux = Math.abs(dx / length);
  const uy = Math.abs(dy / length);
  const tx = ux > 0.001 ? halfW / ux : Number.POSITIVE_INFINITY;
  const ty = uy > 0.001 ? halfH / uy : Number.POSITIVE_INFINITY;
  return Math.min(tx, ty) + 3;
}

function labelLines(text: string): string[] {
  if (text.length <= 20) return [text];
  const cut = text.lastIndexOf(" ", 20);
  if (cut <= 0) return [text.slice(0, 20), text.slice(20)];
  return [text.slice(0, cut), text.slice(cut + 1)];
}

function BoxLabel({ text, x, y }: { text: string; x: number; y: number }) {
  const lines = labelLines(text);
  const start = y - (lines.length - 1) * 6;
  return (
    <text x={x} y={start} textAnchor="middle">
      {lines.map((line, index) => (
        <tspan key={`${line}-${index}`} x={x} dy={index === 0 ? 0 : 12}>
          {line}
        </tspan>
      ))}
    </text>
  );
}

function BoxesFigure({ diagram }: { diagram: Extract<Diagram, { kind: "boxes" }> }) {
  const count = diagram.labels.length;
  const markerId = useId().replace(/:/g, "");
  if (diagram.layout === "cycle") {
    const width = 280;
    const height = 220;
    const cx = 140;
    const cy = 108;
    const radius = 72;
    const centers = diagram.labels.map((_, index) => {
      const angle = -Math.PI / 2 + (index * 2 * Math.PI) / count;
      return { x: cx + radius * Math.cos(angle), y: cy + radius * Math.sin(angle) };
    });
    return (
      <svg className="il-diagram-svg" viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
        <defs>
          <marker id={markerId} markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">
            <path d="M0 0 L7 3.5 L0 7 Z" />
          </marker>
        </defs>
        {diagram.labels.map((text, index) => {
          const { x, y } = centers[index];
          return (
            <g key={`${text}-${index}`}>
              <rect x={x - 48} y={y - 18} width="96" height="36" rx="8" />
              <BoxLabel text={text} x={x} y={y + 4} />
            </g>
          );
        })}
        {centers.map((from, index) => {
          const to = centers[(index + 1) % count];
          const dx = to.x - from.x;
          const dy = to.y - from.y;
          const length = Math.hypot(dx, dy) || 1;
          const inset = edgeGap(dx, dy, 48, 18);
          return (
            <path
              key={`arrow-${index}`}
              d={`M ${from.x + (dx / length) * inset} ${from.y + (dy / length) * inset} L ${to.x - (dx / length) * inset} ${to.y - (dy / length) * inset}`}
              markerEnd={`url(#${markerId})`}
            />
          );
        })}
      </svg>
    );
  }
  const boxW = 96;
  const gap = 18;
  const width = count * boxW + (count - 1) * gap + 16;
  const height = 60;
  return (
    <svg className="il-diagram-svg" viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      {diagram.labels.map((text, index) => {
        const x = 8 + index * (boxW + gap);
        return (
          <g key={`${text}-${index}`}>
            <rect x={x} y="12" width={boxW} height="36" rx="8" />
            <BoxLabel text={text} x={x + boxW / 2} y={34} />
            {index < count - 1 ? <path d={`M ${x + boxW + 2} 30 H ${x + boxW + gap - 4}`} /> : null}
          </g>
        );
      })}
    </svg>
  );
}

function CompareFigure({ diagram }: { diagram: Extract<Diagram, { kind: "compare" }> }) {
  const width = 280;
  const rowH = 36;
  const height = 44 + diagram.rows.length * rowH;
  return (
    <svg className="il-diagram-svg" viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <text x="70" y="18" textAnchor="middle">
        {diagram.left_title}
      </text>
      <text x="210" y="18" textAnchor="middle">
        {diagram.right_title}
      </text>
      {diagram.rows.map((row, index) => {
        const y = 28 + index * rowH;
        return (
          <g key={`${row.left}-${index}`}>
            <rect x="4" y={y} width="132" height="30" rx="6" />
            <rect x="144" y={y} width="132" height="30" rx="6" />
            <BoxLabel text={row.left} x={70} y={y + 19} />
            <BoxLabel text={row.right} x={210} y={y + 19} />
          </g>
        );
      })}
    </svg>
  );
}

export function LessonDiagram({ diagram }: { diagram: unknown }) {
  const checked = readLessonDiagram(diagram);
  if (!checked) return null;
  const caption = lessonDiagramCaption(checked);
  return (
    <figure className="il-diagram" role="img" aria-label={caption}>
      {checked.kind === "boxes" ? <BoxesFigure diagram={checked} /> : <CompareFigure diagram={checked} />}
      <figcaption>{caption}</figcaption>
    </figure>
  );
}
