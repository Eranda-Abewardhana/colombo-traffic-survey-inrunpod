"use client";

import React from "react";
import { PipelineStatus, UICustomizationConfig } from "@/types/pipeline";

interface FleetSummaryCardsProps {
  config: UICustomizationConfig;
  status: PipelineStatus | null;
}

export default function FleetSummaryCards({ config, status }: FleetSummaryCardsProps) {
  if (!status || !config.widgets.fleetKpis) return null;

  const visibleCats = config.categoryOrder.filter(
    (c) => !config.hiddenCategories.includes(c)
  );

  const inShort = config.overrideDirections
    ? config.inboundShort || "IN"
    : status.dir_short?.in || "IN";
  const outShort = config.overrideDirections
    ? config.outboundShort || "OUT"
    : status.dir_short?.out || "OUT";

  const grandIn = status.totals_in?.Total || 0;
  const grandOut = status.totals_out?.Total || 0;
  const grandBoth = Math.max(1, grandIn + grandOut);

  const padClass =
    config.density === "compact"
      ? "p-2.5"
      : config.density === "spacious"
      ? "p-5"
      : "p-3.5";

  return (
    <section className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 sm:gap-3 lg:grid-cols-7">
      {visibleCats.map((cat) => {
        const label = config.categoryLabels[cat] || status.labels?.[cat] || cat;
        const vIn = status.totals_in?.[cat] || 0;
        const vOut = status.totals_out?.[cat] || 0;
        const vSum = vIn + vOut;
        const sharePct = grandIn + grandOut > 0 ? Math.round((vSum / grandBoth) * 100) : 0;

        return (
          <div
            key={cat}
            className={`rounded-xl border transition ${padClass}`}
            style={{
              backgroundColor: "var(--ui-surface)",
              borderColor: "var(--ui-border)",
              borderLeftWidth: "4px",
              borderLeftColor: "var(--ui-accent)",
            }}
          >
            <div className="flex items-center justify-between gap-1">
              <span
                className="truncate text-xs font-black uppercase tracking-wider"
                style={{ color: "var(--ui-accent)" }}
              >
                {label}
              </span>
              <span className="font-mono text-[11px]" style={{ color: "var(--ui-muted)" }}>
                {sharePct}%
              </span>
            </div>

            <div className="mt-1.5 text-xl font-black tracking-tight sm:text-2xl">
              {vSum.toLocaleString()}
            </div>

            <div
              className="mt-1.5 flex items-center justify-between text-xs font-semibold"
              style={{ color: "var(--ui-muted)" }}
            >
              <span>
                <b style={{ color: "var(--ui-text)" }}>{vIn.toLocaleString()}</b> {inShort}
              </span>
              <span>
                <b style={{ color: "var(--ui-text)" }}>{vOut.toLocaleString()}</b> {outShort}
              </span>
            </div>

            <div
              className="mt-2 h-1.5 w-full overflow-hidden rounded-full"
              style={{ backgroundColor: "var(--ui-surface-alt)" }}
            >
              <div
                className="h-full rounded-full transition-all duration-300"
                style={{ width: `${sharePct}%`, backgroundColor: "var(--ui-accent)" }}
              />
            </div>
          </div>
        );
      })}

      {/* High-Contrast Yellow Grand Total Card */}
      <div
        className={`col-span-2 rounded-xl border-2 transition sm:col-span-1 ${padClass}`}
        style={{
          backgroundColor: "var(--ui-accent)",
          borderColor: "#000000",
          color: "#000000",
        }}
      >
        <div className="flex items-center justify-between">
          <span className="text-xs font-black uppercase tracking-wider text-black">
            TOTAL COUNTED
          </span>
          <span className="font-mono text-[11px] font-bold text-black/80">100%</span>
        </div>

        <div className="mt-1.5 text-xl font-black tracking-tight text-black sm:text-2xl">
          {(grandIn + grandOut).toLocaleString()}
        </div>

        <div className="mt-1.5 flex items-center justify-between text-xs font-bold text-black/85">
          <span>
            <b>{grandIn.toLocaleString()}</b> {inShort}
          </span>
          <span>
            <b>{grandOut.toLocaleString()}</b> {outShort}
          </span>
        </div>

        <div className="mt-2 flex h-1.5 w-full overflow-hidden rounded-full bg-black/20">
          <div
            className="h-full bg-black transition-all duration-300"
            style={{
              width: `${grandIn + grandOut > 0 ? Math.round((grandIn / grandBoth) * 100) : 50}%`,
            }}
          />
          <div
            className="h-full bg-white transition-all duration-300"
            style={{
              width: `${grandIn + grandOut > 0 ? Math.round((grandOut / grandBoth) * 100) : 50}%`,
            }}
          />
        </div>
      </div>
    </section>
  );
}
