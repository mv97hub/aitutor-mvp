import { useId } from "react";

import { lessonDiagramCaption, readLessonDiagram, type LessonDiagram as Diagram } from "@/lib/lesson-diagram";
import { adasLayout, marketLayout, ppcCurvePath, ppcEnds, ppcPoint } from "@/lib/lesson-diagram-geometry";
import { MAP_OUTLINE_SHAPES, isMapOutline } from "@/lib/map-outlines";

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

function PpcFigure({ diagram }: { diagram: Extract<Diagram, { kind: "ppc" }> }) {
  const markerId = useId().replace(/:/g, "");
  return (
    <svg className="il-diagram-svg" viewBox="0 0 280 196" aria-hidden="true">
      <Axes xLabel={diagram.x_label} yLabel={diagram.y_label} markerId={markerId} />
      <path d={ppcCurvePath(diagram.shape, ppcEnds("none"))} />
      {diagram.shift !== "none" ? (
        <path className="il-diagram-shift" d={ppcCurvePath(diagram.shape, ppcEnds(diagram.shift))} />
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
  const layout = marketLayout(diagram.shift);
  return (
    <svg className="il-diagram-svg" viewBox="0 0 280 196" aria-hidden="true">
      <Axes xLabel={diagram.x_label} yLabel={diagram.y_label} markerId={markerId} />
      <line x1={layout.supplyBase.x1} y1={layout.supplyBase.y1} x2={layout.supplyBase.x2} y2={layout.supplyBase.y2} />
      <line x1={layout.demandBase.x1} y1={layout.demandBase.y1} x2={layout.demandBase.x2} y2={layout.demandBase.y2} />
      {layout.shifted ? (
        <line
          className="il-diagram-shift"
          x1={layout.shifted.x1}
          y1={layout.shifted.y1}
          x2={layout.shifted.x2}
          y2={layout.shifted.y2}
        />
      ) : null}
      <circle cx={layout.equilibrium.x} cy={layout.equilibrium.y} r="3.5" />
      <text x="188" y="58">
        S
      </text>
      <text x="188" y="156">
        D
      </text>
    </svg>
  );
}

function AdasFigure({ diagram }: { diagram: Extract<Diagram, { kind: "adas" }> }) {
  const markerId = useId().replace(/:/g, "");
  const layout = adasLayout(diagram.shift);
  return (
    <svg className="il-diagram-svg" viewBox="0 0 280 196" aria-hidden="true">
      <Axes xLabel={diagram.x_label} yLabel={diagram.y_label} markerId={markerId} />
      <line x1={layout.adBase.x1} y1={layout.adBase.y1} x2={layout.adBase.x2} y2={layout.adBase.y2} />
      <line x1={layout.srasBase.x1} y1={layout.srasBase.y1} x2={layout.srasBase.x2} y2={layout.srasBase.y2} />
      <line x1={layout.lrasBaseX} y1="40" x2={layout.lrasBaseX} y2="168" />
      {diagram.shift.startsWith("ad") ? (
        <line className="il-diagram-shift" x1={layout.ad.x1} y1={layout.ad.y1} x2={layout.ad.x2} y2={layout.ad.y2} />
      ) : null}
      {diagram.shift.startsWith("sras") ? (
        <line className="il-diagram-shift" x1={layout.sras.x1} y1={layout.sras.y1} x2={layout.sras.x2} y2={layout.sras.y2} />
      ) : null}
      {diagram.shift.startsWith("lras") ? (
        <line className="il-diagram-shift" x1={layout.lrasX} y1="40" x2={layout.lrasX} y2="168" />
      ) : null}
      <circle cx={layout.shortRun.x} cy={layout.shortRun.y} r="3.5" />
      <text x="200" y="46">
        SRAS
      </text>
      <text x="200" y="158">
        AD
      </text>
      <text x={layout.lrasBaseX + 6} y="36">
        LRAS
      </text>
    </svg>
  );
}

function MapFigure({ diagram }: { diagram: Extract<Diagram, { kind: "map" }> }) {
  const outline = isMapOutline(diagram.outline) ? MAP_OUTLINE_SHAPES[diagram.outline] : null;
  const width = 280;
  const height = 200;
  const places = new Map(diagram.places.map((place) => [place.id, place]));
  const highlightedPlaces = new Set(diagram.highlight_places);
  const highlightedRoutes = new Set(diagram.highlight_routes);
  return (
    <svg className="il-diagram-svg il-diagram-map" viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <rect className="il-map-sea" x="0" y="0" width={width} height={height} />
      {outline?.land.map((path) => (
        <path key={path} className="il-map-land" d={path} transform="scale(2.8 2)" />
      ))}
      {diagram.routes.map((route) => {
        const points = route.place_ids
          .map((id) => places.get(id))
          .filter((place): place is NonNullable<typeof place> => Boolean(place))
          .map((place) => `${(place.x / 100) * width},${(place.y / 100) * height}`)
          .join(" ");
        const on = highlightedRoutes.has(route.id);
        return (
          <polyline
            key={route.id}
            className={on ? "il-map-route is-hot" : "il-map-route"}
            points={points}
          />
        );
      })}
      {diagram.places.map((place) => {
        const x = (place.x / 100) * width;
        const y = (place.y / 100) * height;
        const on = highlightedPlaces.has(place.id);
        return (
          <g key={place.id}>
            <circle className={on ? "il-map-place is-hot" : "il-map-place"} cx={x} cy={y} r={on ? 6 : 4} />
            {on ? <circle className="il-map-place-ring" cx={x} cy={y} r="9" /> : null}
            <text x={x} y={y - 10} textAnchor="middle">
              {place.label}
            </text>
          </g>
        );
      })}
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
  if (diagram.kind === "map") return <MapFigure diagram={diagram} />;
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
