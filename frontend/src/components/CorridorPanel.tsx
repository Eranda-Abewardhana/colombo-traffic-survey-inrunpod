"use client";

import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet } from "lucide-react";
import { buildMediaUrl, fetchCorridorSheets } from "@/lib/api";
import { CorridorSheet, UICustomizationConfig } from "@/types/pipeline";

/** Corridor counts as CSV files in the layout of the THRIVE "Corridor" data entry sheets. */
export default function CorridorPanel({ config }: { config: UICustomizationConfig }) {
  const [sheets, setSheets] = useState<CorridorSheet[]>([]);

  useEffect(() => {
    let stopped = false;
    const load = () =>
      fetchCorridorSheets(config.backendUrl)
        .then((s) => !stopped && setSheets(s))
        .catch(() => {}); // an older backend has no corridor sheets
    load();
    const timer = window.setInterval(load, 15000);
    return () => {
      stopped = true;
      window.clearInterval(timer);
    };
  }, [config.backendUrl]);

  if (sheets.length === 0) return null;
  const border = { borderColor: "var(--ui-border)" };
  const link = "inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 font-bold transition hover:border-[#FFD600]";

  return (
    <section className="rounded-2xl border-2 p-3.5 sm:p-4" style={{ backgroundColor: "var(--ui-surface)", ...border }}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-sm font-black uppercase tracking-wide">
          <FileSpreadsheet className="h-4 w-4" style={{ color: "var(--ui-accent)" }} /> Corridor sheets (CSV)
        </h2>
        <a
          href={buildMediaUrl(config.backendUrl, "/api/corridor.zip")}
          className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-black text-black"
          style={{ backgroundColor: "var(--ui-accent)" }}
        >
          <Download className="h-3.5 w-3.5" /> All sheets (ZIP)
        </a>
      </div>

      <div className="mt-3 grid gap-3 lg:grid-cols-2">
        {sheets.map((s) => (
          <div key={`${s.place_code}_${s.date}`} className="rounded-xl border p-3 text-xs" style={border}>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <b className="text-sm">
                {s.place_code} Corridor · {s.day_type}
              </b>
              <span style={{ color: "var(--ui-muted)" }}>
                {s.weekday} {s.date}
              </span>
            </div>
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
                  download={f.name}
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
    </section>
  );
}
