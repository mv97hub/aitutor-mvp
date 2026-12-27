import { useId } from "react";

import { MAP_OUTLINE_SHAPES, isMapOutline } from "@/lib/map-outlines";
import { MAP_VIEW_HEIGHT, MAP_VIEW_WIDTH, placeMapLabels } from "@/lib/map-label-layout";
import { outlineShape, type CourseOutline } from "@/lib/course-outlines";

export type MapCanvasPlace = { id: string; label: string; x: number; y: number };
export type MapCanvasRoute = { id: string; label: string; place_ids: string[] };
export type MapCanvasShape = {
  land: string[];
  borders: string[];
  regions: { id: string; paths: string[] }[];
};

export function MapCanvas({
  outline,
  places,
  routes = [],
  highlightPlaces = [],
  highlightRoutes = [],
  cropOutlines = [],
  shape: givenShape = null,
}: {
  outline: string;
  places: MapCanvasPlace[];
  routes?: MapCanvasRoute[];
  highlightPlaces?: string[];
  highlightRoutes?: string[];
  cropOutlines?: CourseOutline[];
  shape?: MapCanvasShape | null;
}) {
  const shape = givenShape
    ?? (isMapOutline(outline) ? MAP_OUTLINE_SHAPES[outline] : outlineShape(outline, cropOutlines));
  const byId = new Map(places.map((place) => [place.id, place]));
  const hotPlaces = new Set(highlightPlaces);
  const hotRoutes = new Set(highlightRoutes);
  const labels = placeMapLabels(places);
  const labelById = new Map(labels.map((label) => [label.id, label]));
  const clipId = useId().replace(/:/g, "");

  return (
    <svg
      className="il-diagram-svg il-diagram-map"
      viewBox={`0 0 ${MAP_VIEW_WIDTH} ${MAP_VIEW_HEIGHT}`}
      aria-hidden="true"
    >
      <defs>
        <clipPath id={clipId}>
          <rect x="0" y="0" width={MAP_VIEW_WIDTH} height={MAP_VIEW_HEIGHT} />
        </clipPath>
      </defs>
      <rect className="il-map-sea" x="0" y="0" width={MAP_VIEW_WIDTH} height={MAP_VIEW_HEIGHT} />
      <g clipPath={`url(#${clipId})`}>
        {shape?.land.map((path) => (
          <path key={path} className="il-map-land" d={path} />
        ))}
        {shape?.regions.flatMap((region) =>
          region.paths.map((path) => (
            <path key={`${region.id}-${path}`} className={`il-map-region il-map-region-${region.id}`} d={path} />
          )),
        )}
        {shape?.borders.map((path) => (
          <path key={`border-${path}`} className="il-map-border" d={path} />
        ))}
      </g>
      {routes.map((route) => {
        const points = route.place_ids
          .map((id) => byId.get(id))
          .filter((place): place is MapCanvasPlace => Boolean(place))
          .map((place) => `${(place.x / 100) * MAP_VIEW_WIDTH},${(place.y / 100) * MAP_VIEW_HEIGHT}`)
          .join(" ");
        const on = hotRoutes.has(route.id);
        return (
          <polyline
            key={route.id}
            className={on ? "il-map-route is-hot" : "il-map-route"}
            points={points}
          />
        );
      })}
      {places.map((place) => {
        const x = (place.x / 100) * MAP_VIEW_WIDTH;
        const y = (place.y / 100) * MAP_VIEW_HEIGHT;
        const on = hotPlaces.has(place.id);
        return (
          <g key={place.id}>
            <circle className={on ? "il-map-place is-hot" : "il-map-place"} cx={x} cy={y} r={on ? 6 : 4} />
            {on ? <circle className="il-map-place-ring" cx={x} cy={y} r="9" /> : null}
          </g>
        );
      })}
      {places.map((place) => {
        const label = labelById.get(place.id);
        if (!label) return null;
        return (
          <text
            key={`${place.id}-label`}
            className="il-map-label"
            x={label.x}
            y={label.y}
            textAnchor={label.anchor}
            fontSize={11}
          >
            {label.lines.map((line, index) => (
              <tspan key={`${place.id}-${index}`} x={label.x} dy={index === 0 ? 0 : 12}>
                {line}
              </tspan>
            ))}
          </text>
        );
      })}
    </svg>
  );
}
