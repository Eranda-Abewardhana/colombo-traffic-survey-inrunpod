"use client";

import React, { useEffect, useState } from "react";
import { Download, ShieldCheck, Waypoints } from "lucide-react";
import SurveySection, { Progress } from "@/components/SurveySection";
import { buildMediaUrl, fetchJunctions } from "@/lib/api";
import { Junction, JunctionSheet, PlaceKind, UICustomizationConfig, VideoSnapshot } from "@/types/pipeline";

const COLUMNS: [string, string][] = [
  ["MCL", "Motorbike"],
  ["TWL", "Three-wheel"],
  ["Car", "Car"],
  ["Van / SUV / Jeep / Pickup", "Van"],
  ["Bus", "Bus"],
  ["Freight", "Freight"],
];

const SECTIONS = {
  junction: { title: "Junctions", note: "Turning movements: a vehicle is counted when it drives over both lines of a movement", Icon: Waypoints },
  cordon: {
    title: "Cordon",
    note: "Traffic that enters or leaves the study area",
    Icon: ShieldCheck,
  },
};

interface JunctionPanelProps {
  kind: PlaceKind;
  config: UICustomizationConfig;
  videos: VideoSnapshot[]; // the videos of all junctions, or of all cordon points
  renderCards: (videos: VideoSnapshot[]) => React.ReactNode;
}

/** "Camera22_Lens1_2026-12-12_07-00_to_08-00.mp4" is a video of the camera "Camera22 Lens1". */
const isFrom = (camera: string, name: string) => name.startsWith(`${camera.replace(" ", "_")}_`);
/** What a camera view counts: its movements, or the lines across the road of a cordon point. */
const countedBy = (v: JunctionSheet["views"][number]) => v.counts || v.movements.join(", ") || `one ${v.count_mode} line`;
const hourOf = (name: string) => name.match(/_(\d\d)-(\d\d)_to_/)?.slice(1).join(":") ?? name;

/** Every junction (or cordon point) with its turning movements, combined from the camera views, its sheets (THRIVE "Junction"
 * or "Cordon" layout), its live monitoring and its videos. */
export default function JunctionPanel({ kind, config, videos, renderCards }: JunctionPanelProps) {
  const [junctions, setJunctions] = useState<Junction[]>([]);

  useEffect(() => {
    let stopped = false;
    const load = () =>
      fetchJunctions(config.backendUrl, kind)
        .then((j) => !stopped && setJunctions(j))
        .catch(() => {}); // an older backend has no junction movements
    load();
    const timer = window.setInterval(load, 15000);
    return () => {
      stopped = true;
      window.clearInterval(timer);
    };
  }, [config.backendUrl, kind]);

  if (videos.length === 0) return null;
  if (junctions.length === 0) return renderCards(videos);

  const known = junctions.map((j) => j.place_code);
  const others = videos.filter((v) => !known.includes(v.place_code || ""));
  const { title, note, Icon } = SECTIONS[kind];

  return (
    <SurveySection
      id={`${kind}s`}
      title={title}
      note={note}
      icon={<Icon className="h-5 w-5" />}
    >
      {junctions.map((j) => (
        <JunctionBlock
          key={j.place_code}
          kind={kind}
          junction={j}
          config={config}
          videos={videos.filter((v) => v.place_code === j.place_code)}
          renderCards={renderCards}
        />
      ))}
      {others.length > 0 && renderCards(others)}
    </SurveySection>
  );
}

/** One junction or cordon point: sheets and movement table, live monitoring, video cards. */
function JunctionBlock({
  kind,
  junction: j,
  config,
  videos,
  renderCards,
}: JunctionPanelProps & { junction: Junction }) {
  const [camera, setCamera] = useState<string | null>(null); // only the videos of this camera, null = all
  // The cameras of all days. Two days filmed from other places both have a view 1, so those get the day in their name.
  const views = j.sheets
    .flatMap((s) => s.views.map((v) => ({ ...v, day: s.day_type })))
    .filter((v, i, all) => all.findIndex((o) => o.camera === v.camera) === i);
  const dayInName = new Set(views.map((v) => v.view)).size < views.length;
  const nameOf = (v: (typeof views)[number]) => `${dayInName ? `${v.day} ` : ""}view ${v.view}`;
  const viewOf = (name: string) => views.find((v) => isFrom(v.camera, name));
  const shown = camera === null ? videos : videos.filter((v) => viewOf(v.name)?.camera === camera);

  const border = { borderColor: "var(--ui-border)" };
  const muted = { color: "var(--ui-muted)" };
  const box = { backgroundColor: "var(--ui-surface)", ...border };

  return (
    <section id={j.place_code} aria-label={`${j.place_code} ${kind}`} className="flex scroll-mt-24 flex-col gap-3.5 sm:gap-5">
      <div className="rounded-2xl border-2 p-3.5 sm:p-4" style={box}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-black uppercase tracking-wide">
              <span style={{ color: "var(--ui-accent)" }}>{j.place_code}</span> {kind}
            </h3>
            <p className="mt-0.5 text-xs" style={muted}>
              {j.name}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {j.sheets.map((s) => (
              <a
                key={s.name}
                href={buildMediaUrl(config.backendUrl, `/api/${kind}s/${encodeURIComponent(s.name)}`)}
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
            <Movements key={s.name} kind={kind} sheet={s} arms={j.arms} />
          ) : (
            <p key={s.name} className="mt-2 text-xs" style={muted}>
              No {s.day_type.toLowerCase()} videos are in the {j.place_code} sheet yet: the {s.day_type.toLowerCase()} file is the empty form.
            </p>
          )
        )}
      </div>

      {videos.length > 0 && (
        <div className="rounded-2xl border-2 p-3.5 sm:p-4" style={box}>
          <h4 className="mb-2 text-sm font-black uppercase tracking-wide">{j.place_code} live monitoring</h4>
          <Progress
            videos={videos}
            label={(v) => {
              const own = viewOf(v.name);
              return own ? `${nameOf(own)} ${hourOf(v.name)}` : `V${v.no}`;
            }}
          />
          {views.length > 1 && (
            <div className="mt-3 flex flex-wrap gap-2 text-xs" role="group" aria-label="Show the videos of one camera">
              {[null, ...views].map((own) => {
                const count = own ? videos.filter((v) => viewOf(v.name) === own).length : videos.length;
                const active = camera === (own?.camera ?? null);
                return (
                  <button
                    key={own?.camera ?? "all"}
                    onClick={() => setCamera(own?.camera ?? null)}
                    aria-pressed={active}
                    title={own ? `${own.camera}: ${countedBy(own)}` : "The videos of all cameras"}
                    className="rounded-lg border px-2.5 py-1.5 font-bold transition first-letter:uppercase hover:border-[#FFD600]"
                    style={
                      active
                        ? { backgroundColor: "var(--ui-accent)", borderColor: "var(--ui-accent)", color: "#000000" }
                        : { backgroundColor: "var(--ui-surface-alt)", ...border }
                    }
                  >
                    {own ? `${nameOf(own)} (${count})` : `All views (${count})`}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}
      {shown.length > 0 && renderCards(shown)}
    </section>
  );
}

function Movements({ kind, sheet, arms }: { kind: PlaceKind; sheet: JunctionSheet; arms: Record<string, string> }) {
  const border = { borderColor: "var(--ui-border)" };
  const muted = { color: "var(--ui-muted)" };
  const number = "px-2 py-1.5 text-right font-mono tabular-nums";
  const counted = [...sheet.movements, ...sheet.totals].some((c) => c.bins_counted > 0);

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
              <th className="px-2 py-1.5">{sheet.movements.length > 0 ? "Movement" : "Count"}</th>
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
                  {m.type !== "internal" && <span className="ml-1.5 font-bold capitalize">{m.type}</span>}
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
          {(counted || sheet.movements.length === 0) && (
            <tfoot>
              {sheet.totals.map((t) => (
                <tr key={t.label} className="font-black">
                  <td className="px-2 py-1.5">
                    {t.label}
                    {kind === "cordon" && ` (${t.made_of.join(" + ")})`}
                  </td>
                  {COLUMNS.map(([head, category]) => (
                    <td key={head} className={number}>
                      {counted ? t.counts[category] : "–"}
                    </td>
                  ))}
                  <td className={number}>{counted ? t.total : "–"}</td>
                  <td className={number} style={muted}>
                    {t.bins_counted}/{sheet.bins}
                  </td>
                  <td />
                </tr>
              ))}
            </tfoot>
          )}
        </table>
      </div>
      <p className="mt-2" style={muted}>
        {sheet.bins_counted} of {sheet.bins} quarter-hours are counted{sheet.movements.length > 0 && " for all movements"}. What is
        not counted yet is empty in the file. {sheet.notes.join(" ")}
      </p>

      <div className="mt-2 grid gap-2 lg:grid-cols-2">
        {sheet.views.map((v) => (
          <div key={v.view} className="rounded-lg border p-2" style={border}>
            <b>View {v.view}</b>{" "}
            <span style={muted}>
              {v.camera} · {countedBy(v)}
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
