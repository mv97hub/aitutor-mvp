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

function TimelineFigure({ diagram }: { diagram: Extract<Diagram, { kind: "timeline" }> }) {
  const width = 280;
  const rowH = 36;
  const height = 16 + diagram.events.length * rowH;
  const x = 78;
  return (
    <svg className="il-diagram-svg" viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <line x1={x} y1="10" x2={x} y2={height - 10} />
      {diagram.events.map((event, index) => {
        const y = 22 + index * rowH;
        return (
          <g key={`${event.when}-${index}`}>
            <circle cx={x} cy={y} r="4.5" />
            <text x={x - 10} y={y + 4} textAnchor="end">
              {event.when}
            </text>
            <text x={x + 12} y={y + 4}>
              {event.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function BarsFigure({ diagram }: { diagram: Extract<Diagram, { kind: "bars" }> }) {
  const width = 280;
  const height = 168;
  const left = 28;
  const bottom = 132;
  const top = 18;
  const max = Math.max(...diagram.bars.map((bar) => bar.value), 1);
  const slot = (width - left - 12) / diagram.bars.length;
  const barW = Math.min(36, slot - 10);
  return (
    <svg className="il-diagram-svg" viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <line x1={left} y1={top} x2={left} y2={bottom} />
      <line x1={left} y1={bottom} x2={width - 8} y2={bottom} />
      {diagram.bars.map((bar, index) => {
        const h = ((bottom - top - 8) * bar.value) / max;
        const x = left + 10 + index * slot + (slot - barW) / 2;
        const y = bottom - h;
        return (
          <g key={`${bar.label}-${index}`}>
            <rect className="il-diagram-bar" x={x} y={y} width={barW} height={Math.max(h, 0)} rx="3" />
            <text x={x + barW / 2} y={y - 4} textAnchor="middle">
              {bar.value}
            </text>
            <BoxLabel text={bar.label} x={x + barW / 2} y={bottom + 16} />
          </g>
        );
      })}
    </svg>
  );
}

function Axes({
  xLabel,
  yLabel,
  markerId,
}: {
  xLabel: string;
  yLabel: string;
  markerId: string;
}) {
  return (
    <>
      <defs>
        <marker id={markerId} markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">
          <path d="M0 0 L7 3.5 L0 7 Z" />
        </marker>
      </defs>
      <path d="M36 168 H252" markerEnd={`url(#${markerId})`} />
      <path d="M36 168 V22" markerEnd={`url(#${markerId})`} />
      <text x="236" y="188" textAnchor="end">
        {xLabel}
      </text>
      <text x="44" y="16">
        {yLabel}
      </text>
    </>
  );
}

type PpcEnds = { top: number; right: number };

function ppcEnds(shift: "out" | "in" | "none"): PpcEnds {
  if (shift === "out") return { top: 28, right: 244 };
  if (shift === "in") return { top: 56, right: 204 };
  return { top: 40, right: 228 };
}

function ppcCurve(shape: "bowed" | "straight", ends: PpcEnds): string {
  if (shape === "straight") return `M 36 ${ends.top} L ${ends.right} 168`;
  return `M 36 ${ends.top} Q ${ends.right - 8} ${ends.top + 8} ${ends.right} 168`;
}

function quadPoint(
  t: number,
  p0: { x: number; y: number },
  p1: { x: number; y: number },
  p2: { x: number; y: number },
): { x: number; y: number } {
  const u = 1 - t;
  return {
    x: u * u * p0.x + 2 * u * t * p1.x + t * t * p2.x,
    y: u * u * p0.y + 2 * u * t * p1.y + t * t * p2.y,
  };
}

function ppcOnCurve(shape: "bowed" | "straight", ends: PpcEnds, t: number): { x: number; y: number } {
  if (shape === "straight") {
    return { x: 36 + (ends.right - 36) * t, y: ends.top + (168 - ends.top) * t };
  }
  return quadPoint(t, { x: 36, y: ends.top }, { x: ends.right - 8, y: ends.top + 8 }, { x: ends.right, y: 168 });
}

function ppcPoint(
  role: "on" | "inside" | "outside",
  shape: "bowed" | "straight",
  index: number,
): { x: number; y: number } {
  const t = 0.42 + index * 0.12;
  const on = ppcOnCurve(shape, ppcEnds("none"), Math.min(t, 0.72));
  if (role === "on") return on;
  if (role === "inside") return { x: on.x - 38 - index * 8, y: on.y + 28 + index * 6 };
  return { x: on.x + 28 + index * 8, y: on.y - 26 - index * 4 };
}

function PpcFigure({ diagram }: { diagram: Extract<Diagram, { kind: "ppc" }> }) {
  const markerId = useId().replace(/:/g, "");
  return (
    <svg className="il-diagram-svg" viewBox="0 0 280 196" aria-hidden="true">
      <Axes xLabel={diagram.x_label} yLabel={diagram.y_label} markerId={markerId} />
      <path d={ppcCurve(diagram.shape, ppcEnds("none"))} />
      {diagram.shift !== "none" ? (
        <path className="il-diagram-shift" d={ppcCurve(diagram.shape, ppcEnds(diagram.shift))} />
      ) : null}
      {diagram.points.map((point, index) => {
        const same = diagram.points.slice(0, index).filter((item) => item.role === point.role).length;
        const at = ppcPoint(point.role, diagram.shape, same);
        return (
          <g key={`${point.label}-${index}`}>
            <circle cx={at.x} cy={at.y} r="4" />
            <text
              x={point.role === "on" ? at.x - 8 : at.x + 8}
              y={point.role === "on" ? at.y + 14 : at.y - 6}
              textAnchor={point.role === "on" ? "end" : "start"}
            >
              {point.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function MarketFigure({ diagram }: { diagram: Extract<Diagram, { kind: "market" }> }) {
  const markerId = useId().replace(/:/g, "");
  const supply = { x1: 58, y1: 150, x2: 214, y2: 46 };
  const demand = { x1: 58, y1: 46, x2: 214, y2: 150 };
  const dx =
    diagram.shift === "supply_right" || diagram.shift === "demand_right"
      ? 22
      : diagram.shift === "supply_left" || diagram.shift === "demand_left"
        ? -22
        : 0;
  const shiftedSupply = diagram.shift.startsWith("supply");
  const shiftedDemand = diagram.shift.startsWith("demand");
  return (
    <svg className="il-diagram-svg" viewBox="0 0 280 196" aria-hidden="true">
      <Axes xLabel={diagram.x_label} yLabel={diagram.y_label} markerId={markerId} />
      <line x1={supply.x1} y1={supply.y1} x2={supply.x2} y2={supply.y2} />
      <line x1={demand.x1} y1={demand.y1} x2={demand.x2} y2={demand.y2} />
      {shiftedSupply ? (
        <line className="il-diagram-shift" x1={supply.x1 + dx} y1={supply.y1} x2={supply.x2 + dx} y2={supply.y2} />
      ) : null}
      {shiftedDemand ? (
        <line className="il-diagram-shift" x1={demand.x1 + dx} y1={demand.y1} x2={demand.x2 + dx} y2={demand.y2} />
      ) : null}
      <circle cx="136" cy="98" r="3.5" />
      <text x="188" y="58">
        S
      </text>
      <text x="188" y="148">
        D
      </text>
    </svg>
  );
}

function AdasFigure({ diagram }: { diagram: Extract<Diagram, { kind: "adas" }> }) {
  const markerId = useId().replace(/:/g, "");
  const ad = { x1: 58, y1: 48, x2: 214, y2: 148 };
  const sras = { x1: 58, y1: 148, x2: 214, y2: 52 };
  const lrasX = 136;
  const dx =
    diagram.shift.endsWith("_right") ? 20 : diagram.shift.endsWith("_left") ? -20 : 0;
  return (
    <svg className="il-diagram-svg" viewBox="0 0 280 196" aria-hidden="true">
      <Axes xLabel={diagram.x_label} yLabel={diagram.y_label} markerId={markerId} />
      <line x1={ad.x1} y1={ad.y1} x2={ad.x2} y2={ad.y2} />
      <line x1={sras.x1} y1={sras.y1} x2={sras.x2} y2={sras.y2} />
      <line x1={lrasX} y1="40" x2={lrasX} y2="168" />
      {diagram.shift.startsWith("ad") ? (
        <line className="il-diagram-shift" x1={ad.x1 + dx} y1={ad.y1} x2={ad.x2 + dx} y2={ad.y2} />
      ) : null}
      {diagram.shift.startsWith("sras") ? (
        <line className="il-diagram-shift" x1={sras.x1 + dx} y1={sras.y1} x2={sras.x2 + dx} y2={sras.y2} />
      ) : null}
      {diagram.shift.startsWith("lras") ? (
        <line className="il-diagram-shift" x1={lrasX + dx} y1="40" x2={lrasX + dx} y2="168" />
      ) : null}
      <text x="200" y="46">
        SRAS
      </text>
      <text x="200" y="158">
        AD
      </text>
      <text x={lrasX + 6} y="36">
        LRAS
      </text>
    </svg>
  );
}

function Figure({ diagram }: { diagram: Diagram }) {
  if (diagram.kind === "boxes") return <BoxesFigure diagram={diagram} />;
  if (diagram.kind === "compare") return <CompareFigure diagram={diagram} />;
  if (diagram.kind === "timeline") return <TimelineFigure diagram={diagram} />;
  if (diagram.kind === "bars") return <BarsFigure diagram={diagram} />;
  if (diagram.kind === "ppc") return <PpcFigure diagram={diagram} />;
  if (diagram.kind === "market") return <MarketFigure diagram={diagram} />;
  return <AdasFigure diagram={diagram} />;
}

export function LessonDiagram({ diagram }: { diagram: unknown }) {
  const checked = readLessonDiagram(diagram);
  if (!checked) return null;
  const caption = lessonDiagramCaption(checked);
  return (
    <figure className="il-diagram" role="img" aria-label={caption}>
      <Figure diagram={checked} />
      <figcaption>{caption}</figcaption>
    </figure>
  );
}
