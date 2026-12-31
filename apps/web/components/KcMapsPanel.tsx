"use client";

import { useMemo, useState } from "react";

import { MapCanvas } from "@/components/learn/items/MapCanvas";
import { api } from "@/lib/api";
import {
  asCourseOutlines,
  asPendingMapOutline,
  outlineShape,
  type CourseOutline,
  type PendingMapOutline,
} from "@/lib/course-outlines";
import { asCourseMaps, emptyCourseMap, knownOutline, nextMapId, outlineChoices, type CourseMap } from "@/lib/course-maps";
import type { KcCourse } from "@/lib/kc";
import { isMapOutline } from "@/lib/map-outlines";

type CourseMaps = Pick<KcCourse, "id" | "maps" | "map_outlines" | "pending_map_outline">;

export function KcMapsPanel({
  course,
  savePath,
  previewPath,
  acceptPath,
  discardPath,
  onSaved,
}: {
  course: CourseMaps;
  savePath: string;
  previewPath?: string;
  acceptPath?: string;
  discardPath?: string;
  onSaved?: (maps: CourseMap[]) => void;
}) {
  const cropPreviewPath = previewPath ?? `/kc/courses/${course.id}/map-outlines/preview`;
  const cropAcceptPath = acceptPath ?? `/kc/courses/${course.id}/map-outlines/accept`;
  const cropDiscardPath = discardPath ?? `/kc/courses/${course.id}/map-outlines/discard`;
  const [maps, setMaps] = useState<CourseMap[]>(() => asCourseMaps(course.maps));
  const [crops, setCrops] = useState<CourseOutline[]>(() => asCourseOutlines(course.map_outlines));
  const [pending, setPending] = useState<PendingMapOutline | null>(() => asPendingMapOutline(course.pending_map_outline));
  const [region, setRegion] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const choices = useMemo(() => outlineChoices(crops), [crops]);

  function update(index: number, patch: Partial<CourseMap>) {
    setMaps((current) => current.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patch } : item)));
  }

  function takeCourse(saved: {
    maps?: unknown;
    map_outlines?: unknown;
    pending_map_outline?: unknown;
    status?: string;
    catalog_id?: string;
    message?: string;
  }) {
    if (saved.maps) {
      const next = asCourseMaps(saved.maps);
      setMaps(next);
      onSaved?.(next);
    }
    setCrops(asCourseOutlines(saved.map_outlines));
    setPending(asPendingMapOutline(saved.pending_map_outline));
    if (saved.status === "catalog" && saved.catalog_id) {
      setNote(`That region is the catalog outline ${saved.catalog_id}. Pick it on a map.`);
    }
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

  async function previewCrop(name = region) {
    setBusy(true);
    setError("");
    setNote("");
    try {
      const saved = await api<{
        maps?: CourseMap[];
        map_outlines?: unknown;
        pending_map_outline?: unknown;
        status?: string;
        catalog_id?: string;
        message?: string;
      }>(cropPreviewPath, {
        method: "POST",
        body: JSON.stringify({ region: name }),
      });
      takeCourse(saved);
      if (saved.status === "pending") setNote("Natural Earth crop ready. Accept it to store the outline on this course.");
      if (saved.status === "ambiguous") setNote(saved.message || "Pick one of the matching regions.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "The crop preview failed.");
    } finally {
      setBusy(false);
    }
  }

  async function acceptCrop() {
    setBusy(true);
    setError("");
    setNote("");
    try {
      const saved = await api<{ maps?: CourseMap[]; map_outlines?: unknown; pending_map_outline?: unknown }>(cropAcceptPath, {
        method: "POST",
        body: JSON.stringify({}),
      });
      takeCourse(saved);
      setNote("Crop outline stored on this course. Add a map and place labels on it.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "The crop was not accepted.");
    } finally {
      setBusy(false);
    }
  }

  async function discardCrop() {
    setBusy(true);
    setError("");
    setNote("");
    try {
      const saved = await api<{ map_outlines?: unknown; pending_map_outline?: unknown }>(cropDiscardPath, {
        method: "POST",
        body: JSON.stringify({}),
      });
      takeCourse(saved);
      setNote("Crop discarded.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "The crop was not discarded.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="kc-maps-panel" aria-label="Course maps">
      <h2>Maps</h2>
      <p className="ds-quiet">
        Author a schematic map on a known outline. If none of the seven catalog outlines fit, name the region in words.
        The app crops Natural Earth land and borders, shows a preview, and waits for you to accept. The model does not
        draw the coastline.
      </p>
      {error ? (
        <div className="banner" role="alert">
          <p>{error}</p>
        </div>
      ) : null}
      {note ? <p className="ds-quiet">{note}</p> : null}
      <div className="kc-map-crop">
        <label>
          Region
          <input
            aria-label="Region name"
            value={region}
            placeholder="East Asia, Japan, Silk Road"
            onChange={(event) => setRegion(event.target.value)}
          />
        </label>
        <button type="button" className="button" disabled={busy || !region.trim()} onClick={() => void previewCrop()}>
          Preview crop
        </button>
      </div>
      {pending?.status === "ambiguous" ? (
        <div className="kc-map-crop-pending" aria-label="Region choices">
          <p>{pending.message}</p>
          {pending.candidates.map((candidate) => (
            <button
              key={candidate.id}
              type="button"
              className="ghost"
              disabled={busy}
              onClick={() => {
                setRegion(candidate.region);
                void previewCrop(candidate.region);
              }}
            >
              {candidate.label}
            </button>
          ))}
          <button type="button" className="ghost" disabled={busy} onClick={() => void discardCrop()}>
            Discard
          </button>
        </div>
      ) : null}
      {pending?.status === "pending" ? (
        <div className="kc-map-crop-pending" aria-label="Crop preview">
          <h3>Crop preview: {pending.outline.label}</h3>
          <p className="ds-quiet">Natural Earth land and borders. Accept to store this outline on the course.</p>
          <div className="kc-map-preview">
            <MapCanvas outline={pending.outline.id} places={[]} cropOutlines={[pending.outline]} />
          </div>
          <button type="button" className="button" disabled={busy} onClick={() => void acceptCrop()}>
            Accept crop
          </button>
          <button type="button" className="ghost" disabled={busy} onClick={() => void discardCrop()}>
            Discard
          </button>
        </div>
      ) : null}
      {crops.length ? (
        <p className="ds-quiet">Accepted crops: {crops.map((item) => item.label).join(", ")}</p>
      ) : null}
      {maps.map((item, index) => {
        const catalog = isMapOutline(item.outline);
        const crop = outlineShape(item.outline, crops);
        const outline = catalog || Boolean(crop) || knownOutline(item.outline, crops);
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
                onChange={(event) => update(index, { outline: event.target.value })}
              >
                {choices.map((choice) => (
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
              <div className="kc-map-preview">
                <MapCanvas
                  outline={item.outline}
                  places={item.places.map((place) => ({ ...place, label: place.label || place.id }))}
                  routes={item.routes}
                  cropOutlines={crops}
                />
              </div>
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
      <button
        type="button"
        className="button"
        onClick={() =>
          setMaps((current) => {
            const next = emptyCourseMap(nextMapId(current));
            if (crops[0]) next.outline = crops[0].id;
            return [...current, next];
          })
        }
      >
        Add a map
      </button>
      <button id="kc-save-maps" type="button" className="button" disabled={busy} onClick={() => void save()}>
        Save maps
      </button>
    </section>
  );
}
