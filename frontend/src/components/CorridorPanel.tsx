"use client";

import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet } from "lucide-react";
import { buildMediaUrl, fetchCorridorSheets, placeSheetUrl } from "@/lib/api";
import { Corridor, CorridorSheet, UICustomizationConfig } from "@/types/pipeline";

/** Corridor counts as CSV files in the layout of the THRIVE "Corridor" data entry sheets. */
export default function CorridorPanel({ config }: { config: UICustomizationConfig }) {
  const [corridors, setCorridors] = useState<Corridor[]>([]);
  const [sheets, setSheets] = useState<CorridorSheet[]>([]);

  useEffect(() => {
    let stopped = false;
    const load = () =>
      fetchCorridorSheets(config.backendUrl)
        .then((data) => {
          if (stopped) return;
          setCorridors(data.corridors);
          setSheets(data.sheets);
        })
        .catch(() => {}); // an older backend has no corridor sheets
    load();
    const timer = window.setInterval(load, 15000);
    return () => {
      stopped = true;
      window.clearInterval(timer);
    };
  }, [config.backendUrl]);

  if (corridors.length === 0) return null;
  const border = { borderColor: "var(--ui-border)" };
  const link = "inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 font-bold transition hover:border-[#FFD600]";

  return (
    <div className="rounded-2xl border-2 p-3.5 sm:p-4" style={{ backgroundColor: "var(--ui-surface)", ...border }}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-black uppercase tracking-wide">
          <FileSpreadsheet className="h-4 w-4" style={{ color: "var(--ui-accent)" }} /> Corridor sheets (CSV)
        </h3>
        <a
          href={buildMediaUrl(config.backendUrl, "/api/corridor.zip")}
          className={`${link} text-xs`}
          style={{ backgroundColor: "var(--ui-surface-alt)", ...border }}
        >
          <Download className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} /> All directions (ZIP)
        </a>
      </div>

      <div className="mt-3 grid gap-3 lg:grid-cols-2">
        {corridors.map((c) => (
          <div key={c.place_code} className="rounded-xl border p-3 text-xs" style={border}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <b className="text-sm">{c.place_code} Corridor</b>
              <div className="flex flex-wrap gap-2">
                {c.files.map((f) => (
                  <a
                    key={f.name}
                    href={placeSheetUrl(config.backendUrl, c.place_code, f.day_type, f.date)}
                    title={`${f.name}: both directions, one below the other`}
                    className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-black text-black"
                    style={{ backgroundColor: "var(--ui-accent)" }}
                  >
                    <Download className="h-3.5 w-3.5" /> {f.day_type} format (CSV)
                    {c.files.filter((o) => o.day_type === f.day_type).length > 1 && ` ${f.date}`}
                  </a>
                ))}
              </div>
            </div>
            {c.files
              .filter((f) => !f.date)
              .map((f) => (
                <p key={f.name} className="mt-2" style={{ color: "var(--ui-muted)" }}>
                  No {f.day_type.toLowerCase()} videos of this corridor yet: the {f.day_type.toLowerCase()} file is the empty form.
                </p>
              ))}
            {sheets
              .filter((s) => s.place_code === c.place_code)
              .map((s) => (
                <div key={s.date} className="mt-3 border-t pt-2" style={border}>
                  <b>{s.day_type}</b>{" "}
                  <span style={{ color: "var(--ui-muted)" }}>
                    {s.weekday} {s.date}
                  </span>
                  <div className="mt-2 flex flex-wrap gap-1" aria-label="Hours">
                    {s.hours.map((h) => (
                      <span
                        key={h.hour}
                        title={`Video ${h.video_no}: ${h.state}, ${h.pct}%`}
                        className="rounded px-1.5 py-0.5 font-mono text-[10px] font-bold"
                        style={
                          h.pct >= 100
                            ? { backgroundColor: "var(--ui-accent)", color: "#000000" }
                            : { backgroundColor: "var(--ui-surface-alt)", color: "var(--ui-muted)" }
                        }
                      >
                        {h.hour}
                        {h.pct > 0 && h.pct < 100 ? ` ${Math.floor(h.pct)}%` : ""}
                      </span>
                    ))}
                  </div>
                  <p className="mt-2" style={{ color: "var(--ui-muted)" }}>
                    {s.bins_counted} of {s.bins} quarter-hours counted.
                    {s.bins_counted < s.bins && " The others are empty in the file."} {s.notes.join(" ")}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {s.files.map((f) => (
                      <a
                        key={f.name}
                        href={buildMediaUrl(config.backendUrl, `/api/corridor/${encodeURIComponent(f.name)}`)}
                        className={link}
                        style={{ backgroundColor: "var(--ui-surface-alt)", ...border }}
                      >
                        <Download className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} />
                        Direction {f.direction} · {f.label} ({f.total})
                      </a>
                    ))}
                  </div>
                </div>
              ))}
          </div>
        ))}
      </div>
    </div>
  );
}
