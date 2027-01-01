"use client";

import React, { useEffect, useState } from "react";
import { Download, Waypoints } from "lucide-react";
import { buildMediaUrl, fetchJunctions } from "@/lib/api";
import { Junction, JunctionSheet, UICustomizationConfig } from "@/types/pipeline";

const COLUMNS: [string, string][] = [
  ["MCL", "Motorbike"],
  ["TWL", "Three-wheel"],
  ["Car", "Car"],
  ["Van / SUV / Jeep / Pickup", "Van"],
  ["Bus", "Bus"],
  ["Freight", "Freight"],
];

/** Turning movements of a junction, combined from its camera views, as CSV files in the THRIVE "Junction" layout. */
export default function JunctionPanel({ config }: { config: UICustomizationConfig }) {
  const [junctions, setJunctions] = useState<Junction[]>([]);

  useEffect(() => {
    let stopped = false;
    const load = () =>
      fetchJunctions(config.backendUrl)
        .then((j) => !stopped && setJunctions(j))
        .catch(() => {}); // an older backend has no junction movements
    load();
    const timer = window.setInterval(load, 15000);
    return () => {
      stopped = true;
      window.clearInterval(timer);
    };
  }, [config.backendUrl]);

  const border = { borderColor: "var(--ui-border)" };
  const muted = { color: "var(--ui-muted)" };

  return junctions.map((j) => (
    <section
      key={j.place_code}
      className="rounded-2xl border-2 p-3.5 sm:p-4"
      style={{ backgroundColor: "var(--ui-surface)", ...border }}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="flex items-center gap-2 text-sm font-black uppercase tracking-wide">
            <Waypoints className="h-4 w-4" style={{ color: "var(--ui-accent)" }} /> Junction movements
          </h2>
          <p className="mt-0.5 text-xs" style={muted}>
            {j.place_code} · {j.name}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {j.sheets.map((s) => (
            <a
              key={s.name}
              href={buildMediaUrl(config.backendUrl, `/api/junctions/${encodeURIComponent(s.name)}`)}
              className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-black text-black"
              style={{ backgroundColor: "var(--ui-accent)" }}
            >
              <Download className="h-3.5 w-3.5" /> {s.day_type} format (CSV)
              {s.date && j.sheets.filter((o) => o.day_type === s.day_type).length > 1 && ` ${s.date}`}
            </a>
          ))}
        </div>
      </div>

      {j.sheets.map((s) =>
        s.date ? (
          <Movements key={s.name} sheet={s} arms={j.arms} />
        ) : (
          <p key={s.name} className="mt-2 text-xs" style={muted}>
            No {s.day_type.toLowerCase()} videos of this junction yet: the {s.day_type.toLowerCase()} file is the empty form.
          </p>
        )
      )}
    </section>
  ));
}

function Movements({ sheet, arms }: { sheet: JunctionSheet; arms: Record<string, string> }) {
  const border = { borderColor: "var(--ui-border)" };
  const muted = { color: "var(--ui-muted)" };
  const number = "px-2 py-1.5 text-right font-mono tabular-nums";
  const counted = sheet.movements.filter((m) => m.bins_counted > 0);
  const sum = (of: (m: JunctionSheet["movements"][number]) => number) => counted.reduce((n, m) => n + of(m), 0);

  return (
    <div className="mt-3 rounded-xl border p-3 text-xs" style={border}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <b className="text-sm">{sheet.day_type}</b>
        <span style={muted}>
          {sheet.weekday} {sheet.date}
        </span>
      </div>

      <div className="mt-2 overflow-x-auto">
        <table className="w-full min-w-[760px] border-collapse">
          <thead>
            <tr className="border-b text-left" style={{ ...border, ...muted }}>
              <th className="px-2 py-1.5">Movement</th>
              {COLUMNS.map(([head]) => (
                <th key={head} className="px-2 py-1.5 text-right">
                  {head}
                </th>
              ))}
              <th className="px-2 py-1.5 text-right">Total</th>
              <th className="px-2 py-1.5 text-right">Quarter-hours</th>
              <th className="px-2 py-1.5">Camera view</th>
            </tr>
          </thead>
          <tbody>
            {sheet.movements.map((m) => (
              <tr key={m.id} className="border-b align-top" style={border}>
                <td className="px-2 py-1.5">
                  <b style={{ color: "var(--ui-accent)" }}>{m.id}</b> {m.origin} → {m.dest}
                  <div style={muted}>
                    {arms[m.origin]} → {arms[m.dest]}
                  </div>
                </td>
                {COLUMNS.map(([head, category]) => (
                  <td key={head} className={number}>
                    {m.bins_counted ? m.counts[category] : "–"}
                  </td>
                ))}
                <td className={`${number} font-black`}>{m.bins_counted ? m.total : "–"}</td>
                <td className={number} style={muted}>
                  {m.bins_counted}/{sheet.bins}
                </td>
                <td className="px-2 py-1.5">
                  {m.views.join(" + ") || "–"}
                  {m.overlap && (
                    <div
                      style={muted}
                      title={`Both cameras film this movement. In the ${m.overlap.bins} quarter-hours that both have counted, view ${m.overlap.views[0]} has ${m.overlap.totals[0]} vehicles and view ${m.overlap.views[1]} has ${m.overlap.totals[1]}. Only one of them is used, they are not added.`}
                    >
                      check: {m.overlap.totals[0]} / {m.overlap.totals[1]} (view {m.overlap.views[0]} / {m.overlap.views[1]})
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
          {counted.length > 0 && (
            <tfoot>
              <tr className="font-black">
                <td className="px-2 py-1.5">Junction total</td>
                {COLUMNS.map(([head, category]) => (
                  <td key={head} className={number}>
                    {sum((m) => m.counts[category])}
                  </td>
                ))}
                <td className={number}>{sum((m) => m.total)}</td>
                <td className={number} style={muted}>
                  {sheet.bins_counted}/{sheet.bins}
                </td>
                <td />
              </tr>
            </tfoot>
          )}
        </table>
      </div>
      <p className="mt-2" style={muted}>
        {sheet.bins_counted} of {sheet.bins} quarter-hours are counted for all movements. What is not counted yet is empty in
        the file.
      </p>

      <div className="mt-2 grid gap-2 lg:grid-cols-2">
        {sheet.views.map((v) => (
          <div key={v.view} className="rounded-lg border p-2" style={border}>
            <b>View {v.view}</b>{" "}
            <span style={muted}>
              {v.camera} · {v.movements.join(", ")}
            </span>
            <div className="mt-1 flex flex-wrap gap-1" aria-label={`Hours of view ${v.view}`}>
              {v.hours.length === 0 && <span style={muted}>No videos loaded</span>}
              {v.hours.map((h) => (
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
          </div>
        ))}
      </div>
    </div>
  );
}
