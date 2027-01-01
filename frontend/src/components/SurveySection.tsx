"use client";

import React from "react";

/** A part of the survey on the workspace page, e.g. "Corridors" or "Junctions", with its own tables and video cards. */
export default function SurveySection({
  id,
  title,
  note,
  icon,
  children,
}: {
  id: string;
  title: string;
  note: string;
  icon: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section id={id} aria-label={title} className="flex scroll-mt-24 flex-col gap-3.5 sm:gap-5">
      <div
        className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b-4 pb-2 pt-3"
        style={{ borderColor: "var(--ui-accent)" }}
      >
        <h2 className="flex items-center gap-2 text-lg font-black uppercase tracking-wide sm:text-xl">
          <span style={{ color: "var(--ui-accent)" }}>{icon}</span> {title}
        </h2>
        <span className="text-xs" style={{ color: "var(--ui-muted)" }}>
          {note}
        </span>
      </div>
      {children}
    </section>
  );
}

/** How far counting has come for a group of videos, and what is being counted now. */
export function Progress({
  videos,
  label,
}: {
  videos: { no: number; name: string; state: string; pct: number }[];
  label: (v: { no: number; name: string }) => string;
}) {
  const finished = videos.filter((v) => v.state === "done").length;
  const running = videos.filter((v) => v.state === "running");
  const failed = videos.filter((v) => v.state === "failed").length;
  const pct = videos.reduce((sum, v) => sum + Math.min(100, v.pct || 0), 0) / Math.max(1, videos.length);
  const muted = { color: "var(--ui-muted)" };

  return (
    <div className="text-xs">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span>
          <b>{finished}</b> of <b>{videos.length}</b> videos finished · <b>{running.length}</b> counting now
          {failed > 0 && (
            <>
              {" "}
              · <b style={{ color: "var(--ui-accent)" }}>{failed} failed</b>
            </>
          )}
        </span>
        <b className="font-mono tabular-nums">{pct.toFixed(1)}%</b>
      </div>
      <div
        role="progressbar"
        aria-valuenow={Math.round(pct)}
        aria-valuemin={0}
        aria-valuemax={100}
        className="mt-1 h-2 overflow-hidden rounded-full"
        style={{ backgroundColor: "var(--ui-surface-alt)" }}
      >
        <div className="h-full" style={{ width: `${pct}%`, backgroundColor: "var(--ui-accent)" }} />
      </div>
      {running.length > 0 && (
        <p className="mt-1.5" style={muted}>
          Counting now: {running.map((v) => `${label(v)} (${Math.floor(v.pct || 0)}%)`).join(" · ")}
        </p>
      )}
    </div>
  );
}
