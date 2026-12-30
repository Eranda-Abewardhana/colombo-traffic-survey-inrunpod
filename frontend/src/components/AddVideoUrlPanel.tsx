"use client";

import React, { useState } from "react";
import {
  AlertCircle,
  ArrowLeftRight,
  ArrowRight,
  CheckCircle2,
  Loader2,
  Plus,
  PlusCircle,
  Sparkles,
  Trash2,
} from "lucide-react";
import { addVideoUrls } from "@/lib/api";
import { CountMode, IngestTask, UICustomizationConfig } from "@/types/pipeline";

interface AddVideoUrlPanelProps {
  config: UICustomizationConfig;
  ingestTasks: IngestTask[];
  modelReady: boolean;
  onAdded: () => void;
  onToast: (msg: string) => void;
}

interface VideoInputRow {
  id: string;
  url: string;
  count_mode: CountMode | "auto";
  inbound: "auto" | "left" | "right" | "up" | "down";
}

export default function AddVideoUrlPanel({
  config,
  ingestTasks,
  modelReady,
  onAdded,
  onToast,
}: AddVideoUrlPanelProps) {
  const [rows, setRows] = useState<VideoInputRow[]>([
    { id: "row_1", url: "", count_mode: "auto", inbound: "auto" },
  ]);
  const [startMin, setStartMin] = useState<string>("0");
  const [endMin, setEndMin] = useState<string>("60");
  const [fullDuration, setFullDuration] = useState<boolean>(true);
  const [autoStart, setAutoStart] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState(false);

  const addRow = () => {
    setRows((prev) => [
      ...prev,
      {
        id: `row_${Date.now()}_${prev.length}`,
        url: "",
        count_mode: "auto",
        inbound: "auto",
      },
    ]);
  };

  const updateRow = (id: string, patch: Partial<VideoInputRow>) => {
    setRows((prev) => prev.map((r) => (r.id === id ? { ...r, ...patch } : r)));
  };

  const removeRow = (id: string) => {
    setRows((prev) => (prev.length > 1 ? prev.filter((r) => r.id !== id) : prev));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const validItems = rows
      .filter((r) => r.url.trim().length > 0)
      .map((r) => ({
        url: r.url.trim(),
        count_mode: (r.count_mode === "auto" ? "" : r.count_mode) as CountMode | "",
        inbound: r.inbound === "auto" ? "" : r.inbound,
      }));

    if (validItems.length === 0) {
      onToast("Paste at least one video URL (Google Drive link, folder link, or MP4 URL).");
      return;
    }

    setSubmitting(true);
    try {
      await addVideoUrls(config.backendUrl, config.authPinOrToken, {
        items: validItems,
        start_min: Number(startMin) || 0,
        end_min: fullDuration ? "full" : Number(endMin) || 60,
        auto_start: autoStart,
      });
      setRows([{ id: `row_${Date.now()}`, url: "", count_mode: "auto", inbound: "auto" }]);
      onToast(
        `Queued ${validItems.length} video URL(s) — downloading & auto-detecting yellow counting lines!`
      );
      onAdded();
    } catch (err: unknown) {
      onToast(err instanceof Error ? err.message : "Failed to add video URL");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section
      className="rounded-2xl border-2 p-3 sm:p-5"
      style={{
        backgroundColor: "var(--ui-surface)",
        borderColor: "var(--ui-accent)",
      }}
    >
      <div className="mb-3.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span
            className="flex h-8 w-8 items-center justify-center rounded-lg font-black text-black"
            style={{ backgroundColor: "var(--ui-accent)" }}
          >
            <PlusCircle className="h-4 w-4 stroke-[2.5]" />
          </span>
          <div>
            <h2 className="text-sm font-black uppercase tracking-wide">
              Add Video URLs & Per-Video Direction Mode
            </h2>
            <p className="text-xs" style={{ color: "var(--ui-muted)" }}>
              Select <b style={{ color: "var(--ui-text)" }}>Inbound Only</b>,{" "}
              <b style={{ color: "var(--ui-text)" }}>Outbound Only</b>, or{" "}
              <b style={{ color: "var(--ui-text)" }}>Both</b> independently for each video. Every URL automatically detects its{" "}
              <b style={{ color: "var(--ui-accent)" }}>Yellow Counting Line Boundary</b> (and lets you drag handles manually).
            </p>
          </div>
        </div>

        <div
          className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[11px] font-bold"
          style={{
            backgroundColor: "var(--ui-surface-alt)",
            borderColor: "var(--ui-border)",
          }}
        >
          <Sparkles className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} />
          <span>{modelReady ? "YOLO26n Auto-Line Detector Ready" : "Loading YOLO26n Model..."}</span>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-3">
        {/* Per-Video URL + Independent Direction Selector Rows */}
        <div className="space-y-2">
          {rows.map((row, idx) => (
            <div
              key={row.id}
              className="flex flex-col gap-2 rounded-xl border p-2.5 lg:flex-row lg:items-center"
              style={{
                backgroundColor: "var(--ui-surface-alt)",
                borderColor: "var(--ui-border)",
              }}
            >
              <span
                className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md font-mono text-xs font-black text-black"
                style={{ backgroundColor: "var(--ui-accent)" }}
              >
                #{idx + 1}
              </span>

              <input
                type="text"
                value={row.url}
                onChange={(e) => updateRow(row.id, { url: e.target.value })}
                placeholder="Paste Video URL (Google Drive file/folder link or direct MP4/stream URL)..."
                className="min-w-0 flex-1 rounded-lg border px-3 py-2 font-mono text-xs outline-none focus:border-[#FFD600]"
                style={{
                  backgroundColor: "var(--ui-surface)",
                  borderColor: "var(--ui-border)",
                  color: "var(--ui-text)",
                }}
              />

              {/* Per-Row Direction Mode Pills */}
              <div className="flex flex-wrap items-center gap-1.5 text-xs">
                {(
                  [
                    { id: "auto", label: "Auto (Cam ID)", icon: Sparkles },
                    { id: "both", label: "Both", icon: ArrowLeftRight },
                    { id: "inbound", label: "Inbound Only", icon: ArrowRight },
                    { id: "outbound", label: "Outbound Only", icon: ArrowRight },
                  ] as const
                ).map((opt) => {
                  const active = row.count_mode === opt.id;
                  const Icon = opt.icon;
                  return (
                    <button
                      type="button"
                      key={opt.id}
                      onClick={() => updateRow(row.id, { count_mode: opt.id })}
                      className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 font-extrabold transition"
                      style={{
                        backgroundColor: active ? "var(--ui-accent)" : "var(--ui-surface)",
                        borderColor: active ? "var(--ui-accent)" : "var(--ui-border)",
                        color: active ? "#000000" : "var(--ui-text)",
                      }}
                    >
                      <Icon
                        className={`h-3.5 w-3.5 ${opt.id === "outbound" ? "rotate-180" : ""}`}
                      />
                      {opt.label}
                    </button>
                  );
                })}

                <select
                  value={row.inbound}
                  onChange={(e) =>
                    updateRow(row.id, {
                      inbound: e.target.value as "auto" | "left" | "right" | "up" | "down",
                    })
                  }
                  className="rounded-lg border px-2 py-1.5 font-bold outline-none"
                  style={{
                    backgroundColor: "var(--ui-surface)",
                    borderColor: "var(--ui-border)",
                    color: "var(--ui-text)",
                  }}
                  title="Inbound arrow axis on screen"
                >
                  <option value="auto">Axis: Auto</option>
                  <option value="left">Axis: Left</option>
                  <option value="right">Axis: Right</option>
                  <option value="up">Axis: Up</option>
                  <option value="down">Axis: Down</option>
                </select>

                {rows.length > 1 && (
                  <button
                    type="button"
                    onClick={() => removeRow(row.id)}
                    className="rounded-lg border p-1.5 transition hover:border-[#FFD600]"
                    style={{ borderColor: "var(--ui-border)" }}
                    title="Remove row"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>

        {/* Footer Actions: Add Another Video Row + Time Window + Submit */}
        <div className="flex flex-col items-stretch justify-between gap-3 pt-1 text-xs sm:flex-row sm:flex-wrap sm:items-center">
          <button
            type="button"
            onClick={addRow}
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border-2 px-3 py-2 font-black transition hover:opacity-90 sm:w-auto sm:py-1.5"
            style={{
              backgroundColor: "#000000",
              borderColor: "var(--ui-accent)",
              color: "var(--ui-accent)",
            }}
          >
            <Plus className="h-3.5 w-3.5" /> Add Another Video URL
          </button>

          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-1.5 font-semibold">
              <span style={{ color: "var(--ui-muted)" }}>Window (min):</span>
              <input
                type="number"
                min={0}
                step={1}
                value={startMin}
                onChange={(e) => setStartMin(e.target.value)}
                className="w-14 rounded-lg border px-2 py-1 font-mono outline-none"
                style={{
                  backgroundColor: "var(--ui-surface-alt)",
                  borderColor: "var(--ui-border)",
                }}
              />
              <span>to</span>
              {!fullDuration && (
                <input
                  type="number"
                  min={1}
                  step={1}
                  value={endMin}
                  onChange={(e) => setEndMin(e.target.value)}
                  className="w-16 rounded-lg border px-2 py-1 font-mono outline-none"
                  style={{
                    backgroundColor: "var(--ui-surface-alt)",
                    borderColor: "var(--ui-border)",
                  }}
                />
              )}
              <label className="ml-1 flex cursor-pointer items-center gap-1">
                <input
                  type="checkbox"
                  checked={fullDuration}
                  onChange={(e) => setFullDuration(e.target.checked)}
                />
                <span>Full Video (15-min intervals)</span>
              </label>
            </div>

            <label className="flex cursor-pointer items-center gap-1.5 font-semibold">
              <input
                type="checkbox"
                checked={autoStart}
                onChange={(e) => setAutoStart(e.target.checked)}
              />
              <span>Auto-Start Counting</span>
            </label>

            <button
              type="submit"
              disabled={submitting}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-black uppercase tracking-wide text-black shadow-md transition hover:opacity-90 disabled:opacity-50 sm:w-auto sm:py-2"
              style={{ backgroundColor: "var(--ui-accent)" }}
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Sparkles className="h-4 w-4 stroke-[2.5]" />
              )}
              {submitting ? "Adding..." : "Load Videos & Auto-Detect Yellow Lines"}
            </button>
          </div>
        </div>
      </form>

      {/* Active URL Download / Yellow-Line Auto-Detection Progress Strip */}
      {ingestTasks && ingestTasks.length > 0 && (
        <div className="mt-3.5 space-y-1.5 border-t pt-3" style={{ borderColor: "var(--ui-border)" }}>
          {ingestTasks.slice(0, 3).map((t) => (
            <div
              key={t.task_id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs"
              style={{
                backgroundColor: "var(--ui-surface-alt)",
                borderColor:
                  t.status === "downloading" || t.status === "detecting_line"
                    ? "var(--ui-accent)"
                    : "var(--ui-border)",
              }}
            >
              <div className="flex items-center gap-2">
                {t.status === "downloading" || t.status === "detecting_line" ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" style={{ color: "var(--ui-accent)" }} />
                ) : t.status === "ready" ? (
                  <CheckCircle2 className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} />
                ) : (
                  <AlertCircle className="h-3.5 w-3.5 text-white" />
                )}
                <span className="font-semibold">{t.message}</span>
              </div>
              <span
                className="rounded px-2 py-0.5 font-mono text-[10px] font-black uppercase"
                style={{
                  backgroundColor: "var(--ui-accent)",
                  color: "#000000",
                }}
              >
                {String(t.count_mode).toUpperCase()}
              </span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
