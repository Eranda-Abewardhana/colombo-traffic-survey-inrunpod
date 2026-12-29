"use client";

import React from "react";
import { BarChart3 } from "lucide-react";
import { PipelineStatus, UICustomizationConfig } from "@/types/pipeline";

interface AnalyticsChartsProps {
  config: UICustomizationConfig;
  status: PipelineStatus | null;
}

export default function AnalyticsCharts({ config, status }: AnalyticsChartsProps) {
  if (!status || !config.widgets.analyticsCharts || status.videos.length === 0) return null;

  const visibleCats = config.categoryOrder.filter(
    (c) => !config.hiddenCategories.includes(c)
  );

  const inLabel = config.overrideDirections
    ? config.inboundLabel || "INBOUND"
    : status.dir_labels?.in || "INBOUND";
  const outLabel = config.overrideDirections
    ? config.outboundLabel || "OUTBOUND"
    : status.dir_labels?.out || "OUTBOUND";

  const rows = visibleCats.map((cat) => {
    const vIn = status.totals_in?.[cat] || 0;
    const vOut = status.totals_out?.[cat] || 0;
    return {
      cat,
      label: config.categoryLabels[cat] || status.labels?.[cat] || cat,
      vIn,
      vOut,
      total: vIn + vOut,
    };
  });

  const totalVehicles = rows.reduce((acc, r) => acc + r.total, 0);
  const maxCatTotal = Math.max(1, ...rows.map((r) => r.total));

  return (
    <section
      className="rounded-xl border p-4"
      style={{
        backgroundColor: "var(--ui-surface)",
        borderColor: "var(--ui-border)",
      }}
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-black uppercase tracking-wide">
          <BarChart3 className="h-4 w-4" style={{ color: "var(--ui-accent)" }} />
          <span>Directional Flow Distribution</span>
        </div>
        <div className="flex items-center gap-4 text-xs font-bold">
          <span className="flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ backgroundColor: "var(--ui-accent)" }}
            />
            {inLabel}
          </span>
          <span className="flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm border"
              style={{ backgroundColor: "#FFFFFF", borderColor: "#000000" }}
            />
            {outLabel}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
        {rows.map((r) => {
          const inWidth = (r.vIn / maxCatTotal) * 100;
          const outWidth = (r.vOut / maxCatTotal) * 100;
          return (
            <div
              key={r.cat}
              className="rounded-lg border p-2.5 text-xs"
              style={{
                backgroundColor: "var(--ui-surface-alt)",
                borderColor: "var(--ui-border)",
              }}
            >
              <div className="mb-1.5 flex items-center justify-between font-bold">
                <span style={{ color: "var(--ui-accent)" }}>{r.label}</span>
                <span className="font-mono">
                  {r.total.toLocaleString()}{" "}
                  <span style={{ color: "var(--ui-muted)" }}>
                    ({totalVehicles > 0 ? ((r.total / totalVehicles) * 100).toFixed(1) : "0.0"}%)
                  </span>
                </span>
              </div>

              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="w-10 font-mono text-[10px] font-bold" style={{ color: "var(--ui-muted)" }}>
                    IN
                  </span>
                  <div className="h-2 flex-1 overflow-hidden rounded-full bg-black/40">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${inWidth}%`, backgroundColor: "var(--ui-accent)" }}
                    />
                  </div>
                  <span className="w-10 text-right font-mono font-bold">{r.vIn}</span>
                </div>

                <div className="flex items-center gap-2">
                  <span className="w-10 font-mono text-[10px] font-bold" style={{ color: "var(--ui-muted)" }}>
                    OUT
                  </span>
                  <div className="h-2 flex-1 overflow-hidden rounded-full bg-black/40">
                    <div
                      className="h-full rounded-full bg-white transition-all duration-300"
                      style={{ width: `${outWidth}%` }}
                    />
                  </div>
                  <span className="w-10 text-right font-mono font-bold">{r.vOut}</span>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
