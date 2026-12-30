"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, Cpu, Gauge, Loader2, Minus, Plus } from "lucide-react";
import { PipelinePhase, PipelineStatus, UICustomizationConfig } from "@/types/pipeline";

interface TelemetryStripProps {
  config: UICustomizationConfig;
  status: PipelineStatus | null;
  onControl: (action: string, extra?: Record<string, unknown>) => void;
}

const STAGES: { id: PipelinePhase; label: string }[] = [
  { id: "initializing", label: "Boot & GPU" },
  { id: "downloading_model", label: "YOLO26n Model" },
  { id: "ready", label: "Ready for URLs" },
  { id: "running", label: "Live Counting" },
  { id: "completed", label: "Session Saved" },
];

function formatDuration(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  return h > 0
    ? `${h}h ${String(m).padStart(2, "0")}m ${String(r).padStart(2, "0")}s`
    : `${String(m).padStart(2, "0")}m ${String(r).padStart(2, "0")}s`;
}

export default function TelemetryStrip({ config, status, onControl }: TelemetryStripProps) {
  if (!status) return null;

  const normalizedPhase: PipelinePhase =
    status.phase === "downloading_videos" || status.phase === "detecting_lines"
      ? "ready"
      : status.phase;
  const currentIdx = STAGES.findIndex((s) => s.id === normalizedPhase);

  return (
    <div className="flex flex-col gap-3">
      {config.widgets.pipelineStepper && (
        <div
          className="rounded-xl border p-3.5"
          style={{
            backgroundColor: "var(--ui-surface)",
            borderColor: "var(--ui-border)",
          }}
        >
          <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-2 font-bold">
              <span style={{ color: "var(--ui-accent)" }}>RUNPOD GPU ENGINE</span>
              {status.verify_van_freight && (
                <span
                  className="rounded px-2 py-0.5 text-[10px] font-black uppercase"
                  style={{
                    backgroundColor: "var(--ui-accent)",
                    color: "#000000",
                  }}
                >
                  CLIP Van/Freight Verifier ON
                </span>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-x-1.5 gap-y-0.5 font-mono text-[11px] sm:text-xs" style={{ color: "var(--ui-muted)" }}>
              <span>
                Uptime: <b style={{ color: "var(--ui-text)" }}>{formatDuration(status.uptime_s)}</b>
              </span>
              <span>·</span>
              <b style={{ color: "var(--ui-accent)" }}>{status.fps.toFixed(1)} det/s</b>
              <span>·</span>
              <span>
                CPU <b>{status.cpu_pct}%</b>
              </span>
              <span>·</span>
              <span>
                RAM{" "}
                <b>
                  {status.ram_used_gb}/{status.ram_total_gb}GB
                </b>
              </span>
              {typeof status.disk_free_gb === "number" && (
                <>
                  <span>·</span>
                  <span>
                    Disk <b style={{ color: "var(--ui-accent)" }}>{status.disk_free_gb}GB free</b>
                  </span>
                </>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
            {STAGES.map((st, idx) => {
              const isDone =
                status.phase === "completed" || (currentIdx > idx && status.phase !== "failed");
              const isActive = normalizedPhase === st.id && status.phase !== "completed";
              const isLastOdd = idx === STAGES.length - 1;
              return (
                <div
                  key={st.id}
                  className={`flex items-center gap-2 rounded-lg border px-2.5 py-2 text-xs font-bold transition sm:px-3 ${
                    isLastOdd ? "col-span-2 sm:col-span-1" : ""
                  }`}
                  style={{
                    backgroundColor: isActive ? "var(--ui-accent)" : "var(--ui-surface-alt)",
                    borderColor: isActive || isDone ? "var(--ui-accent)" : "var(--ui-border)",
                    color: isActive ? "#000000" : "var(--ui-text)",
                  }}
                >
                  {isDone ? (
                    <CheckCircle2
                      className="h-4 w-4 shrink-0"
                      style={{ color: isActive ? "#000000" : "var(--ui-accent)" }}
                    />
                  ) : isActive ? (
                    <Loader2 className="h-4 w-4 shrink-0 animate-spin text-black" />
                  ) : (
                    <span
                      className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] font-black"
                      style={{
                        backgroundColor: "var(--ui-border)",
                        color: "var(--ui-muted)",
                      }}
                    >
                      {idx + 1}
                    </span>
                  )}
                  <span className="truncate">{st.label}</span>
                </div>
              );
            })}
          </div>

          {status.error && (
            <div className="mt-3 flex items-start gap-2 rounded-lg border-2 border-[#FFD600] bg-black p-3 text-xs text-white">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#FFD600]" />
              <div>
                <div className="font-black uppercase text-[#FFD600]">Pipeline Error</div>
                <div className="mt-0.5 font-mono">{status.error}</div>
              </div>
            </div>
          )}
        </div>
      )}

      {config.widgets.gpuTelemetry && (
        <div
          className="flex flex-col justify-between gap-3 rounded-xl border p-3.5 lg:flex-row lg:items-center"
          style={{
            backgroundColor: "var(--ui-surface)",
            borderColor: "var(--ui-border)",
          }}
        >
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <div className="flex items-center gap-1.5 font-bold">
              <Gauge className="h-4 w-4" style={{ color: "var(--ui-accent)" }} />
              <span>GPU Governor:</span>
            </div>
            <span style={{ color: "var(--ui-muted)" }}>{status.governor_note}</span>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            {status.gpus.map((g) => {
              const vramPct = Math.min(100, Math.round((g.used_gb / Math.max(g.total_gb, 0.1)) * 100));
              return (
                <div
                  key={g.id}
                  className="flex w-full flex-wrap items-center gap-x-2 gap-y-1 rounded-lg border px-2.5 py-1.5 sm:w-auto"
                  style={{
                    backgroundColor: "var(--ui-surface-alt)",
                    borderColor: "var(--ui-border)",
                  }}
                >
                  <Cpu className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--ui-accent)" }} />
                  <span className="truncate font-bold">
                    GPU{g.id} ({g.name})
                  </span>
                  <span className="font-mono text-[11px]" style={{ color: "var(--ui-muted)" }}>
                    {g.used_gb}/{g.total_gb}GB ({vramPct}%)
                  </span>
                  <span className="font-mono text-[11px] font-bold" style={{ color: "var(--ui-accent)" }}>
                    util {g.util ?? "?"}% · dec {g.dec ?? "?"}% · enc {g.enc ?? "?"}%
                  </span>
                </div>
              );
            })}

            <div
              className="flex items-center gap-1.5 rounded-lg border px-2.5 py-1"
              style={{
                backgroundColor: "var(--ui-surface-alt)",
                borderColor: "var(--ui-border)",
              }}
            >
              <span style={{ color: "var(--ui-muted)" }}>Parallel:</span>
              <button
                onClick={() => onControl("add_parallel", { delta: -1 })}
                className="rounded p-1.5 transition hover:opacity-80 sm:p-0.5"
              >
                <Minus className="h-3.5 w-3.5" />
              </button>
              <span className="font-mono font-black" style={{ color: "var(--ui-accent)" }}>
                {status.effective_parallel}/{status.max_parallel}
              </span>
              <button
                onClick={() => onControl("add_parallel", { delta: 1 })}
                className="rounded p-1.5 transition hover:opacity-80 sm:p-0.5"
              >
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>

            <button
              onClick={() => onControl("toggle_governor")}
              className="rounded-lg border px-2.5 py-1.5 font-black transition"
              style={{
                backgroundColor: status.auto_governor ? "var(--ui-accent)" : "var(--ui-surface-alt)",
                borderColor: "var(--ui-accent)",
                color: status.auto_governor ? "#000000" : "var(--ui-text)",
              }}
            >
              Governor: {status.auto_governor ? "AUTO" : "MANUAL"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
