"use client";

import React, { useMemo, useState } from "react";
import {
  ArrowLeftRight,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FolderOpen,
  Loader2,
  MapPin,
  Play,
  Sparkles,
} from "lucide-react";
import { addVideoUrls } from "@/lib/api";
import {
  CountMode,
  DefaultVideoPreset,
  PresetsPayload,
  UICustomizationConfig,
  VideoSnapshot,
} from "@/types/pipeline";

interface SurveyPresetsPanelProps {
  config: UICustomizationConfig;
  presets: PresetsPayload | null;
  activeVideos: VideoSnapshot[];
  onAdded: () => void;
  onToast: (msg: string) => void;
}

function ModeBadge({ mode }: { mode: CountMode }) {
  const isBoth = mode === "both";
  const isIn = mode === "inbound";
  const label = isBoth ? "BOTH" : isIn ? "INBOUND ONLY" : "OUTBOUND ONLY";
  return (
    <span
      className="inline-flex items-center gap-1 rounded px-2 py-0.5 font-mono text-[10px] font-black uppercase"
      style={{
        backgroundColor: isBoth ? "#FFD600" : isIn ? "#FFFFFF" : "#1F1F1F",
        color: isBoth || isIn ? "#000000" : "#FFD600",
        border: isBoth || isIn ? "1px solid transparent" : "1px solid #FFD600",
      }}
    >
      {isBoth ? (
        <ArrowLeftRight className="h-3 w-3" />
      ) : (
        <ArrowRight className={`h-3 w-3 ${!isIn ? "rotate-180" : ""}`} />
      )}
      {label}
    </span>
  );
}

export default function SurveyPresetsPanel({
  config,
  presets,
  activeVideos,
  onAdded,
  onToast,
}: SurveyPresetsPanelProps) {
  const [collapsed, setCollapsed] = useState(false);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [expandedPlace, setExpandedPlace] = useState<string | null>("C5");
  const [startMin, setStartMin] = useState<string>("0");
  const [endMin, setEndMin] = useState<string>("60");
  const [fullDuration, setFullDuration] = useState<boolean>(true);
  const [autoStart, setAutoStart] = useState<boolean>(false);
  const [loadingIds, setLoadingIds] = useState<string[]>([]);

  const loadedSet = useMemo(() => {
    const s = new Set<string>();
    for (const v of activeVideos) {
      if (v.name) s.add(v.name.toLowerCase());
      if (v.url) s.add(v.url.trim());
    }
    return s;
  }, [activeVideos]);

  if (!presets) {
    return null;
  }

  const isVideoLoaded = (v: DefaultVideoPreset) =>
    loadedSet.has(v.name.toLowerCase()) || loadedSet.has(v.url.trim());

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const selectAllUnloaded = () => {
    setSelectedIds(presets.videos.filter((v) => !isVideoLoaded(v)).map((v) => v.id));
  };

  const clearSelection = () => setSelectedIds([]);

  const submitPresets = async (targets: DefaultVideoPreset[]) => {
    if (targets.length === 0) {
      onToast("Select at least one preset video to load.");
      return;
    }
    const ids = targets.map((t) => t.id);
    setLoadingIds((prev) => [...prev, ...ids]);
    try {
      await addVideoUrls(config.backendUrl, config.authPinOrToken, {
        items: targets.map((v) => ({
          url: v.url,
          name: v.name,
          place_code: v.place_code,
          count_mode: v.count_mode,
          inbound: v.inbound,
          line: v.line,
        })),
        start_min: Number(startMin) || 0,
        end_min: fullDuration ? "full" : Number(endMin) || 60,
        auto_start: autoStart,
      });
      onToast(
        `Queued ${targets.length} preset video(s) with mapped direction & yellow counting boundary!`
      );
      setSelectedIds((prev) => prev.filter((id) => !ids.includes(id)));
      onAdded();
    } catch (err: unknown) {
      onToast(err instanceof Error ? err.message : "Failed to load preset videos");
    } finally {
      setLoadingIds((prev) => prev.filter((id) => !ids.includes(id)));
    }
  };

  const handleLoadSelected = () => {
    const targets = presets.videos.filter((v) => selectedIds.includes(v.id));
    submitPresets(targets);
  };

  const handleLoadAll = () => {
    const unloaded = presets.videos.filter((v) => !isVideoLoaded(v));
    if (unloaded.length === 0) {
      onToast("All 14 default C5 (C1_Lens1) videos are already loaded in the workspace.");
      return;
    }
    submitPresets(unloaded);
  };

  const loadedCount = presets.videos.filter(isVideoLoaded).length;

  return (
    <section
      className="rounded-2xl border-2 p-4 sm:p-5"
      style={{
        backgroundColor: "var(--ui-surface)",
        borderColor: "var(--ui-border)",
      }}
    >
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span
            className="flex h-8 w-8 items-center justify-center rounded-lg font-black text-black"
            style={{ backgroundColor: "var(--ui-accent)" }}
          >
            <MapPin className="h-4 w-4 stroke-[2.5]" />
          </span>
          <div>
            <h2 className="text-sm font-black uppercase tracking-wide">
              Colombo Survey Presets — C5 to C11 / S6 &amp; Default C5 (C1_Lens1) Videos
            </h2>
            <p className="text-xs" style={{ color: "var(--ui-muted)" }}>
              Places mapped to Camera IDs with diagram-verified{" "}
              <b style={{ color: "var(--ui-text)" }}>Inbound / Outbound / Both</b> rules &amp; pre-calibrated{" "}
              <b style={{ color: "var(--ui-accent)" }}>Yellow Boundary Line</b> for C5 ({presets.videos.length} chronological MP4s).
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span
            className="rounded-full border px-2.5 py-1 font-mono text-[11px] font-black"
            style={{
              backgroundColor: "var(--ui-surface-alt)",
              borderColor: "var(--ui-border)",
              color: "var(--ui-accent)",
            }}
          >
            {loadedCount}/{presets.videos.length} LOADED
          </span>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-bold transition hover:border-[#FFD600]"
            style={{
              backgroundColor: "var(--ui-surface-alt)",
              borderColor: "var(--ui-border)",
            }}
          >
            {collapsed ? (
              <>
                Expand <ChevronDown className="h-3.5 w-3.5" />
              </>
            ) : (
              <>
                Hide <ChevronUp className="h-3.5 w-3.5" />
              </>
            )}
          </button>
        </div>
      </div>

      {!collapsed && (
        <div className="mt-4 space-y-5">
          {/* 1. C5-C11 / S6 Place <-> Camera ID Reference Grid */}
          <div>
            <div className="mb-2 text-[11px] font-black uppercase tracking-wider" style={{ color: "var(--ui-accent)" }}>
              Place ↔ Camera ID &amp; Direction Rules (Click a place to inspect movements)
            </div>
            <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 xl:grid-cols-3">
              {presets.places.map((p) => {
                const isOpen = expandedPlace === p.place_code;
                return (
                  <div
                    key={p.place_code}
                    className="rounded-xl border transition"
                    style={{
                      backgroundColor: "var(--ui-surface-alt)",
                      borderColor: isOpen ? "var(--ui-accent)" : "var(--ui-border)",
                    }}
                  >
                    <button
                      type="button"
                      onClick={() => setExpandedPlace(isOpen ? null : p.place_code)}
                      className="flex w-full items-start justify-between gap-2 p-3 text-left"
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span
                            className="rounded px-1.5 py-0.5 font-mono text-[11px] font-black text-black"
                            style={{ backgroundColor: "var(--ui-accent)" }}
                          >
                            {p.place_code}
                          </span>
                          <span
                            className="rounded border px-1.5 py-0.5 font-mono text-[10px] font-bold"
                            style={{ borderColor: "var(--ui-border)" }}
                          >
                            {p.camera_label}
                          </span>
                          <ModeBadge mode={p.default_count_mode} />
                        </div>
                        <div className="mt-1 text-xs font-extrabold">{p.name}</div>
                        <div className="mt-0.5 text-[11px]" style={{ color: "var(--ui-muted)" }}>
                          {p.note}
                        </div>
                      </div>
                      {isOpen ? (
                        <ChevronUp className="h-4 w-4 shrink-0" style={{ color: "var(--ui-accent)" }} />
                      ) : (
                        <ChevronDown className="h-4 w-4 shrink-0" style={{ color: "var(--ui-muted)" }} />
                      )}
                    </button>

                    {isOpen && (
                      <div
                        className="space-y-2 border-t px-3 py-2.5 text-[11px]"
                        style={{ borderColor: "var(--ui-border)" }}
                      >
                        {p.inbound_movements.length > 0 && (
                          <div>
                            <div className="font-black uppercase" style={{ color: "var(--ui-accent)" }}>
                              Inbound Movements
                            </div>
                            <ul className="mt-0.5 list-disc space-y-0.5 pl-4" style={{ color: "var(--ui-text)" }}>
                              {p.inbound_movements.map((m) => (
                                <li key={m}>{m}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                        {p.outbound_movements.length > 0 && (
                          <div>
                            <div className="font-black uppercase" style={{ color: "var(--ui-accent)" }}>
                              Outbound Movements
                            </div>
                            <ul className="mt-0.5 list-disc space-y-0.5 pl-4" style={{ color: "var(--ui-text)" }}>
                              {p.outbound_movements.map((m) => (
                                <li key={m}>{m}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                        {(p.internal_movements.length > 0 || p.external_movements.length > 0) && (
                          <div style={{ color: "var(--ui-muted)" }}>
                            {p.internal_movements.length > 0 && (
                              <span>
                                <b style={{ color: "var(--ui-text)" }}>Internal:</b>{" "}
                                {p.internal_movements.join(", ")}
                              </span>
                            )}
                            {p.external_movements.length > 0 && (
                              <span className="ml-2">
                                <b style={{ color: "var(--ui-text)" }}>External:</b>{" "}
                                {p.external_movements.join(", ")}
                              </span>
                            )}
                          </div>
                        )}
                        {p.default_line && (
                          <div className="inline-flex items-center gap-1 rounded border border-[#FFD600] bg-black px-2 py-0.5 font-mono text-[10px] font-bold text-[#FFD600]">
                            <Sparkles className="h-3 w-3" />
                            Preset Line: ({p.default_line[0][0]}, {p.default_line[0][1]}) → (
                            {p.default_line[1][0]}, {p.default_line[1][1]}) · inbound: {p.default_inbound}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* 2. Default C5 (C1_Lens1) 14 Chronological Videos */}
          <div
            className="rounded-xl border p-3.5"
            style={{
              backgroundColor: "var(--ui-surface-alt)",
              borderColor: "var(--ui-border)",
            }}
          >
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="text-xs font-black uppercase tracking-wide" style={{ color: "var(--ui-accent)" }}>
                  Default C5 — Old Moor Street / Dam Street (C1_Lens1 · 14 Hourly MP4s)
                </div>
                <div className="text-[11px]" style={{ color: "var(--ui-muted)" }}>
                  Each link ships with <b style={{ color: "var(--ui-text)" }}>BOTH</b> mode &amp; kerb-to-kerb yellow line{" "}
                  <code className="font-mono text-[10px]">[[0.425, 0.585], [0.905, 0.650]]</code> (editable anytime).
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2 text-xs">
                {presets.folders.map((f) => (
                  <a
                    key={f.url}
                    href={f.url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 font-bold transition hover:border-[#FFD600]"
                    style={{
                      backgroundColor: "var(--ui-surface)",
                      borderColor: "var(--ui-border)",
                    }}
                  >
                    <FolderOpen className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} />
                    Lens 1 Folder
                    <ExternalLink className="h-3 w-3 opacity-70" />
                  </a>
                ))}
              </div>
            </div>

            {/* Selection + Window Toolbar */}
            <div
              className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border p-2.5 text-xs"
              style={{
                backgroundColor: "var(--ui-surface)",
                borderColor: "var(--ui-border)",
              }}
            >
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={selectAllUnloaded}
                  className="rounded-lg border px-2.5 py-1 font-bold transition hover:border-[#FFD600]"
                  style={{ borderColor: "var(--ui-border)" }}
                >
                  Select Unloaded
                </button>
                <button
                  type="button"
                  onClick={clearSelection}
                  className="rounded-lg border px-2.5 py-1 font-bold transition hover:border-[#FFD600]"
                  style={{ borderColor: "var(--ui-border)" }}
                >
                  Clear ({selectedIds.length})
                </button>

                <div className="ml-1 flex items-center gap-1.5 font-semibold">
                  <span style={{ color: "var(--ui-muted)" }}>Window:</span>
                  <input
                    type="number"
                    min={0}
                    step={1}
                    value={startMin}
                    onChange={(e) => setStartMin(e.target.value)}
                    className="w-12 rounded border px-1.5 py-1 font-mono text-[11px] outline-none"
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
                      className="w-14 rounded border px-1.5 py-1 font-mono text-[11px] outline-none"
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
                    <span>Full</span>
                  </label>
                </div>

                <label className="ml-1 flex cursor-pointer items-center gap-1 font-semibold">
                  <input
                    type="checkbox"
                    checked={autoStart}
                    onChange={(e) => setAutoStart(e.target.checked)}
                  />
                  <span>Auto-Start</span>
                </label>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={selectedIds.length === 0 || loadingIds.length > 0}
                  onClick={handleLoadSelected}
                  className="inline-flex items-center gap-1 rounded-lg border-2 px-3 py-1.5 font-black uppercase transition disabled:opacity-40"
                  style={{
                    backgroundColor: "#000000",
                    borderColor: "var(--ui-accent)",
                    color: "var(--ui-accent)",
                  }}
                >
                  <Play className="h-3.5 w-3.5 fill-current" />
                  Load Selected ({selectedIds.length})
                </button>
                <button
                  type="button"
                  disabled={loadingIds.length > 0 || loadedCount === presets.videos.length}
                  onClick={handleLoadAll}
                  className="inline-flex items-center gap-1 rounded-lg px-3 py-1.5 font-black uppercase text-black transition hover:opacity-90 disabled:opacity-40"
                  style={{ backgroundColor: "var(--ui-accent)" }}
                >
                  {loadingIds.length > 0 ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Sparkles className="h-3.5 w-3.5 stroke-[2.5]" />
                  )}
                  Load All {presets.videos.length - loadedCount > 0 ? presets.videos.length - loadedCount : 14}
                </button>
              </div>
            </div>

            {/* 14-Row Compact Grid */}
            <div className="grid grid-cols-1 gap-1.5 md:grid-cols-2">
              {presets.videos.map((v) => {
                const loaded = isVideoLoaded(v);
                const busy = loadingIds.includes(v.id);
                const checked = selectedIds.includes(v.id);
                return (
                  <div
                    key={v.id}
                    className="flex items-center justify-between gap-2 rounded-lg border px-2.5 py-2 text-xs transition"
                    style={{
                      backgroundColor: "var(--ui-surface)",
                      borderColor: loaded
                        ? "var(--ui-accent)"
                        : checked
                        ? "#FFD600"
                        : "var(--ui-border)",
                    }}
                  >
                    <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-2">
                      <input
                        type="checkbox"
                        checked={checked}
                        disabled={loaded || busy}
                        onChange={() => toggleSelect(v.id)}
                      />
                      <span
                        className="shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-black text-black"
                        style={{ backgroundColor: "var(--ui-accent)" }}
                      >
                        {v.time_slot}
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="truncate font-mono text-[11px] font-bold">
                          {v.name}
                        </div>
                        <div className="flex flex-wrap items-center gap-1.5 text-[10px]" style={{ color: "var(--ui-muted)" }}>
                          <span>{v.place_code} · {v.camera_id}</span>
                          <ModeBadge mode={v.count_mode} />
                          <span className="font-mono text-[#FFD600]">Yellow Line Ready</span>
                        </div>
                      </div>
                    </label>

                    <div className="flex shrink-0 items-center gap-1.5">
                      <a
                        href={v.url}
                        target="_blank"
                        rel="noreferrer"
                        className="rounded border p-1 transition hover:border-[#FFD600]"
                        style={{ borderColor: "var(--ui-border)" }}
                        title="Open Google Drive link"
                      >
                        <ExternalLink className="h-3 w-3" />
                      </a>
                      {loaded ? (
                        <span
                          className="inline-flex items-center gap-1 rounded px-2 py-1 text-[10px] font-black uppercase text-black"
                          style={{ backgroundColor: "var(--ui-accent)" }}
                        >
                          <CheckCircle2 className="h-3 w-3" /> Loaded
                        </span>
                      ) : (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => submitPresets([v])}
                          className="inline-flex items-center gap-1 rounded px-2.5 py-1 text-[10px] font-black uppercase text-black transition hover:opacity-90 disabled:opacity-50"
                          style={{ backgroundColor: "var(--ui-accent)" }}
                        >
                          {busy ? <Loader2 className="h-3 w-3 animate-spin" /> : "Load"}
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
