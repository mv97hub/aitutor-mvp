"use client";

import { useState } from "react";

import { api } from "@/lib/api";
import { asCourseMaps, emptyCourseMap, nextMapId, outlineChoices, type CourseMap } from "@/lib/course-maps";
import type { KcCourse } from "@/lib/kc";
import { MAP_OUTLINE_SHAPES, isMapOutline } from "@/lib/map-outlines";

export function KcMapsPanel({
  course,
  savePath,
  onSaved,
}: {
  course: Pick<KcCourse, "id" | "maps">;
  savePath: string;
  onSaved?: (maps: CourseMap[]) => void;
}) {
  const [maps, setMaps] = useState<CourseMap[]>(() => asCourseMaps(course.maps));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");

  function update(index: number, patch: Partial<CourseMap>) {
    setMaps((current) => current.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patch } : item)));
  }

  async function save() {
    setBusy(true);
    setError("");
    setNote("");
    try {
      const saved = await api<{ maps: CourseMap[] }>(savePath, {
        method: "PUT",
        body: JSON.stringify({ maps }),
      });
      const next = asCourseMaps(saved.maps);
      setMaps(next);
      onSaved?.(next);
      setNote("Maps saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "The maps did not save.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="kc-maps-panel" aria-label="Course maps">
      <h2>Maps</h2>
      <p className="ds-quiet">
        Author a schematic map on a known outline. Lessons reuse a stored map. The tutor cannot invent a coastline.
      </p>
      {error ? (
        <div className="banner" role="alert">
          <p>{error}</p>
        </div>
      ) : null}
      {note ? <p className="ds-quiet">{note}</p> : null}
      {maps.map((item, index) => {
        const outline = isMapOutline(item.outline) ? MAP_OUTLINE_SHAPES[item.outline] : null;
        return (
          <article key={item.id} className="kc-outcome-card">
            <label>
              Title
              <input value={item.title} onChange={(event) => update(index, { title: event.target.value })} />
            </label>
            <label>
              Outline
              <select
                value={item.outline}
                onChange={(event) => update(index, { outline: event.target.value as CourseMap["outline"] })}
              >
                {outlineChoices().map((choice) => (
                  <option key={choice.id} value={choice.id}>
                    {choice.label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Caption
              <input value={item.caption} onChange={(event) => update(index, { caption: event.target.value })} />
            </label>
            {outline ? (
              <svg className="il-diagram-svg il-diagram-map" viewBox="0 0 280 200" aria-hidden="true">
                <rect className="il-map-sea" x="0" y="0" width="280" height="200" />
                {outline.land.map((path) => (
                  <path key={path} className="il-map-land" d={path} transform="scale(2.8 2)" />
                ))}
                {item.places.map((place) => (
                  <g key={place.id}>
                    <circle className="il-map-place" cx={(place.x / 100) * 280} cy={(place.y / 100) * 200} r="4" />
                    <text x={(place.x / 100) * 280} y={(place.y / 100) * 200 - 8} textAnchor="middle">
                      {place.label || place.id}
                    </text>
                  </g>
                ))}
              </svg>
            ) : null}
            <h3>Places</h3>
            {item.places.map((place, placeIndex) => (
              <div key={place.id} className="kc-map-place-row">
                <input
                  aria-label={`Place ${placeIndex + 1} label`}
                  value={place.label}
                  onChange={(event) =>
                    update(index, {
                      places: item.places.map((row, rowIndex) =>
                        rowIndex === placeIndex ? { ...row, label: event.target.value } : row,
                      ),
                    })
                  }
                />
                <input
                  aria-label={`Place ${placeIndex + 1} x`}
                  type="number"
                  min={0}
                  max={100}
                  value={place.x}
                  onChange={(event) =>
                    update(index, {
                      places: item.places.map((row, rowIndex) =>
                        rowIndex === placeIndex ? { ...row, x: Number(event.target.value) } : row,
                      ),
                    })
                  }
                />
                <input
                  aria-label={`Place ${placeIndex + 1} y`}
                  type="number"
                  min={0}
                  max={100}
                  value={place.y}
                  onChange={(event) =>
                    update(index, {
                      places: item.places.map((row, rowIndex) =>
                        rowIndex === placeIndex ? { ...row, y: Number(event.target.value) } : row,
                      ),
                    })
                  }
                />
              </div>
            ))}
            <button
              type="button"
              className="ghost"
              onClick={() =>
                update(index, {
                  places: [
                    ...item.places,
                    { id: `place-${item.places.length + 1}`, label: `Place ${item.places.length + 1}`, x: 50, y: 50 },
                  ],
                })
              }
            >
              Add a place
            </button>
            <h3>Routes</h3>
            {item.routes.map((route, routeIndex) => (
              <div key={route.id}>
                <input
                  aria-label={`Route ${routeIndex + 1} label`}
                  value={route.label}
                  onChange={(event) =>
                    update(index, {
                      routes: item.routes.map((row, rowIndex) =>
                        rowIndex === routeIndex ? { ...row, label: event.target.value } : row,
                      ),
                    })
                  }
                />
                <input
                  aria-label={`Route ${routeIndex + 1} places`}
                  value={route.place_ids.join(",")}
                  onChange={(event) =>
                    update(index, {
                      routes: item.routes.map((row, rowIndex) =>
                        rowIndex === routeIndex
                          ? { ...row, place_ids: event.target.value.split(",").map((part) => part.trim()).filter(Boolean) }
                          : row,
                      ),
                    })
                  }
                />
              </div>
            ))}
            <button
              type="button"
              className="ghost"
              onClick={() =>
                update(index, {
                  routes: [
                    ...item.routes,
                    {
                      id: `route-${item.routes.length + 1}`,
                      label: `Route ${item.routes.length + 1}`,
                      place_ids: item.places.slice(0, 2).map((place) => place.id),
                    },
                  ],
                })
              }
            >
              Add a route
            </button>
            <button type="button" className="ghost" onClick={() => setMaps((current) => current.filter((_, itemIndex) => itemIndex !== index))}>
              Remove map
            </button>
          </article>
        );
      })}
      <button type="button" className="button" onClick={() => setMaps((current) => [...current, emptyCourseMap(nextMapId(current))])}>
        Add a map
      </button>
      <button type="button" className="button" disabled={busy} onClick={() => void save()}>
        Save maps
      </button>
    </section>
  );
}
