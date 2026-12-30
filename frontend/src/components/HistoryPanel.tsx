"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Clock,
  Download,
  FastForward,
  History,
  Loader2,
  Maximize2,
  Pause,
  Play,
  Rewind,
  Square,
  Trash2,
  Upload,
  X,
  Zap,
} from "lucide-react";
import {
  buildMediaUrl,
  deleteHistoryRecord,
  fetchHistoryDetail,
  uploadHistoryBackupZip,
} from "@/lib/api";
import { CANONICAL_CATEGORIES } from "@/lib/defaults";
import {
  HistoryRecord,
  HistoryTimelineEvent,
  UICustomizationConfig,
} from "@/types/pipeline";

interface HistoryPanelProps {
  items: HistoryRecord[];
  config: UICustomizationConfig;
  initialOpenId?: string | null;
  onClearInitialOpenId?: () => void;
  onRefreshHistory: () => void;
  onToast: (msg: string) => void;
}

const PLAYBACK_SPEEDS = [0.5, 1, 1.5, 2, 3, 4] as const;

function formatSec(sec: number): string {
  const s = Math.max(0, sec || 0);
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${String(m).padStart(2, "0")}:${r.toFixed(1).padStart(4, "0")}`;
}

/**
 * Binary search upper_bound: returns number of sorted events with p_s <= currentTime.
 */
function countEventsUpTo(events: HistoryTimelineEvent[], currentTime: number): number {
  let lo = 0;
  let hi = events.length;
  const target = currentTime + 0.02; // slight 20ms frame tolerance
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (events[mid].p_s <= target) {
      lo = mid + 1;
    } else {
      hi = mid;
    }
  }
  return lo;
}

export default function HistoryPanel({
  items,
  config,
  initialOpenId,
  onClearInitialOpenId,
  onRefreshHistory,
  onToast,
}: HistoryPanelProps) {
  const [activeReplay, setActiveReplay] = useState<HistoryRecord | null>(null);
  const [loadingReplay, setLoadingReplay] = useState(false);
  const [restoringZip, setRestoringZip] = useState(false);
  const restoreInputRef = useRef<HTMLInputElement | null>(null);

  // Replay Video State
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const playerContainerRef = useRef<HTMLDivElement | null>(null);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<number>(1);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [activeEventIdx, setActiveEventIdx] = useState(0);

  const openReplay = useCallback(
    async (historyId: string) => {
      setLoadingReplay(true);
      try {
        const detail = await fetchHistoryDetail(config.backendUrl, historyId);
        setActiveReplay(detail);
        setCurrentTime(0);
        setActiveEventIdx(0);
        setSpeed(1);
        setPlaying(false);
      } catch (err: unknown) {
        onToast(err instanceof Error ? err.message : "Failed to load history replay");
      } finally {
        setLoadingReplay(false);
      }
    },
    [config.backendUrl, onToast]
  );

  useEffect(() => {
    if (initialOpenId) {
      openReplay(initialOpenId);
      onClearInitialOpenId?.();
    }
  }, [initialOpenId, openReplay, onClearInitialOpenId]);

  // 60fps requestAnimationFrame loop for zero-delay moment-by-moment count sync during video playback!
  useEffect(() => {
    if (!activeReplay) return;
    const events = activeReplay.events || [];
    let rafId = 0;

    const syncTick = () => {
      const vid = videoRef.current;
      if (vid) {
        const t = vid.currentTime || 0;
        setCurrentTime(t);
        if (vid.duration && !Number.isNaN(vid.duration)) {
          setDuration(vid.duration);
        }
        setActiveEventIdx(countEventsUpTo(events, t));
      }
      rafId = window.requestAnimationFrame(syncTick);
    };

    rafId = window.requestAnimationFrame(syncTick);
    return () => window.cancelAnimationFrame(rafId);
  }, [activeReplay]);

  // Precompute prefix sums so any playback moment computes exact 6-category IN/OUT/INT/EXT counts in O(1)!
  const prefixSums = useMemo(() => {
    const events = activeReplay?.events || [];
    const zero = () => ({ Car: 0, Van: 0, Motorbike: 0, "Three-wheel": 0, Bus: 0, Freight: 0, Total: 0 });
    const inSnaps: Record<string, number>[] = [zero()];
    const outSnaps: Record<string, number>[] = [zero()];
    const intSnaps: Record<string, number>[] = [zero()];
    const extSnaps: Record<string, number>[] = [zero()];
    for (let i = 0; i < events.length; i++) {
      const ev = events[i];
      const nextIn = { ...inSnaps[i] };
      const nextOut = { ...outSnaps[i] };
      const nextInt = { ...intSnaps[i] };
      const nextExt = { ...extSnaps[i] };
      if (ev.dir === "in") {
        nextIn[ev.cat] = (nextIn[ev.cat] || 0) + 1;
        nextIn.Total += 1;
      } else if (ev.dir === "internal") {
        nextInt[ev.cat] = (nextInt[ev.cat] || 0) + 1;
        nextInt.Total += 1;
      } else if (ev.dir === "external") {
        nextExt[ev.cat] = (nextExt[ev.cat] || 0) + 1;
        nextExt.Total += 1;
      } else {
        nextOut[ev.cat] = (nextOut[ev.cat] || 0) + 1;
        nextOut.Total += 1;
      }
      inSnaps.push(nextIn);
      outSnaps.push(nextOut);
      intSnaps.push(nextInt);
      extSnaps.push(nextExt);
    }
    return { inSnaps, outSnaps, intSnaps, extSnaps };
  }, [activeReplay]);

  const momentIn = prefixSums.inSnaps[activeEventIdx] || prefixSums.inSnaps[0];
  const momentOut = prefixSums.outSnaps[activeEventIdx] || prefixSums.outSnaps[0];
  const momentInt = prefixSums.intSnaps[activeEventIdx] || prefixSums.intSnaps[0];
  const momentExt = prefixSums.extSnaps[activeEventIdx] || prefixSums.extSnaps[0];
  const hasOdHistory = Boolean(
    activeReplay &&
      ((activeReplay.final_counts?.internal?.Total || 0) > 0 ||
        (activeReplay.final_counts?.external?.Total || 0) > 0 ||
        (activeReplay.intervals || []).some(
          (r) => r.direction === "INTERNAL" || r.direction === "EXTERNAL"
        ))
  );
  const justCrossedEvent = useMemo(() => {
    if (!activeReplay?.events || activeEventIdx <= 0) return null;
    const candidate = activeReplay.events[activeEventIdx - 1];
    if (candidate && Math.abs(currentTime - candidate.p_s) <= 0.75) {
      return candidate;
    }
    return null;
  }, [activeReplay, activeEventIdx, currentTime]);

  const handleTogglePlay = () => {
    const vid = videoRef.current;
    if (!vid) return;
    if (vid.paused) {
      vid.playbackRate = speed;
      vid.play().catch(() => {});
    } else {
      vid.pause();
    }
  };

  const handleStop = () => {
    const vid = videoRef.current;
    if (!vid) return;
    vid.pause();
    vid.currentTime = 0;
    setCurrentTime(0);
    setActiveEventIdx(0);
    setPlaying(false);
  };

  const handleSpeedChange = (nextSpd: number) => {
    setSpeed(nextSpd);
    if (videoRef.current) {
      videoRef.current.playbackRate = nextSpd;
    }
  };

  const handleSeek = (nextTime: number) => {
    const vid = videoRef.current;
    if (!vid) return;
    const clamped = Math.max(0, Math.min(duration || activeReplay?.duration_s || 0, nextTime));
    vid.currentTime = clamped;
    setCurrentTime(clamped);
    if (activeReplay?.events) {
      setActiveEventIdx(countEventsUpTo(activeReplay.events, clamped));
    }
  };

  const handleDelete = async (item: HistoryRecord) => {
    if (
      !window.confirm(
        `Delete history record "${item.name}" (${item.final_counts?.both?.Total || 0} counted vehicles) permanently?`
      )
    ) {
      return;
    }
    try {
      await deleteHistoryRecord(config.backendUrl, config.authPinOrToken, item.id);
      if (activeReplay?.id === item.id) {
        setActiveReplay(null);
      }
      onToast(`Deleted history item: ${item.name}`);
      onRefreshHistory();
    } catch (err: unknown) {
      onToast(err instanceof Error ? err.message : "Failed to delete history item");
    }
  };

  const handleRestoreZip = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setRestoringZip(true);
    try {
      const res = await uploadHistoryBackupZip(config.backendUrl, config.authPinOrToken, file);
      onToast(
        `Restored ${res.restored_files} backup file(s) — ${res.history_count} History run(s) active!`
      );
      onRefreshHistory();
    } catch (err: unknown) {
      onToast(err instanceof Error ? err.message : "Failed to restore History backup ZIP");
    } finally {
      setRestoringZip(false);
    }
  };

  const visibleCats = config.categoryOrder.filter(
    (c) => !config.hiddenCategories.includes(c)
  );
  const backupZipUrl = buildMediaUrl(config.backendUrl, "/api/download_all.zip?include_previews=false");

  return (
    <div className="space-y-4 sm:space-y-5">
      {/* Header Banner */}
      <div
        className="flex flex-col justify-between gap-3 rounded-2xl border-2 p-3.5 sm:flex-row sm:flex-wrap sm:items-center sm:p-4"
        style={{
          backgroundColor: "var(--ui-surface)",
          borderColor: "var(--ui-accent)",
        }}
      >
        <div className="flex items-start gap-3 sm:items-center">
          <div
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl font-black text-black sm:h-10 sm:w-10"
            style={{ backgroundColor: "var(--ui-accent)" }}
          >
            <History className="h-4 w-4 stroke-[2.5] sm:h-5 sm:w-5" />
          </div>
          <div className="min-w-0">
            <h2 className="text-sm font-black uppercase tracking-wide sm:text-base">
              Processed Video History &amp; Zero-Delay Replay
            </h2>
            <p className="text-xs" style={{ color: "var(--ui-muted)" }}>
              Preserved automatically across CI/CD runs — plus 1-click Backup &amp; Restore ZIP for archiving across Pods.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <a
            href={backupZipUrl}
            target="_blank"
            rel="noreferrer"
            className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border px-2.5 py-2 font-bold transition hover:border-[#FFD600] sm:flex-initial sm:py-1.5"
            style={{
              backgroundColor: "var(--ui-surface-alt)",
              borderColor: "var(--ui-border)",
            }}
            title="Download portable History & O-D CSV backup ZIP"
          >
            <Download className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} />
            Backup ZIP
          </a>

          <input
            ref={restoreInputRef}
            type="file"
            accept=".zip,application/zip"
            className="hidden"
            onChange={handleRestoreZip}
          />
          <button
            type="button"
            disabled={restoringZip}
            onClick={() => restoreInputRef.current?.click()}
            className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border-2 px-2.5 py-2 font-black transition hover:opacity-90 disabled:opacity-50 sm:flex-initial sm:py-1.5"
            style={{
              backgroundColor: "#000000",
              borderColor: "var(--ui-accent)",
              color: "var(--ui-accent)",
            }}
            title="Restore previously downloaded History Backup ZIP onto this Pod"
          >
            {restoringZip ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Upload className="h-3.5 w-3.5" />
            )}
            {restoringZip ? "Restoring..." : "Restore ZIP"}
          </button>

          <span
            className="rounded-lg px-3 py-2 font-mono text-xs font-black text-black sm:py-1.5"
            style={{ backgroundColor: "var(--ui-accent)" }}
          >
            {items.length} Saved Run{items.length === 1 ? "" : "s"}
          </span>
        </div>
      </div>

      {/* Empty State */}
      {items.length === 0 ? (
        <div
          className="rounded-2xl border p-10 text-center"
          style={{
            backgroundColor: "var(--ui-surface)",
            borderColor: "var(--ui-border)",
          }}
        >
          <History className="mx-auto mb-3 h-10 w-10 opacity-50" style={{ color: "var(--ui-accent)" }} />
          <h3 className="text-sm font-black uppercase">No Processed Video History Yet</h3>
          <p className="mt-1 text-xs" style={{ color: "var(--ui-muted)" }}>
            Add a video URL in the Live Workspace and run counting — completed runs will automatically appear here with replay & final summaries.
          </p>
        </div>
      ) : (
        /* History Archive Cards Grid */
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
          {items.map((item) => {
            const thumbUrl = item.has_thumb
              ? buildMediaUrl(config.backendUrl, `/api/history/${item.id}/thumb.jpg`)
              : null;
            const fcIn = item.final_counts?.in || {};
            const fcOut = item.final_counts?.out || {};
            const fcBoth = item.final_counts?.both || {};

            return (
              <div
                key={item.id}
                className="flex flex-col overflow-hidden rounded-2xl border-2 transition hover:border-[#FFD600]"
                style={{
                  backgroundColor: "var(--ui-surface)",
                  borderColor: "var(--ui-border)",
                }}
              >
                <div className="grid grid-cols-1 sm:grid-cols-12">
                  {/* Thumbnail Preview */}
                  <div className="relative aspect-video bg-black sm:col-span-5 sm:aspect-auto">
                    {thumbUrl ? (
                      <img
                        src={thumbUrl}
                        alt={item.name}
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <div className="flex h-full items-center justify-center text-xs text-neutral-500">
                        No Thumbnail
                      </div>
                    )}
                    <span className="absolute left-2.5 top-2.5 rounded bg-[#FFD600] px-2 py-0.5 text-[10px] font-black uppercase text-black">
                      {item.count_mode.toUpperCase()}
                    </span>
                    <span className="absolute bottom-2.5 right-2.5 rounded bg-black/85 px-2 py-0.5 font-mono text-[11px] font-bold text-white">
                      {formatSec(item.duration_s)}
                    </span>
                  </div>

                  {/* Final Count Summary & Actions */}
                  <div className="flex flex-col justify-between gap-3 p-4 sm:col-span-7">
                    <div>
                      {(item.place_code || item.camera_id) && (
                        <div className="mb-1 flex flex-wrap items-center gap-1.5">
                          {item.camera_id && (
                            <span className="rounded bg-[#FFD600] px-1.5 py-0.5 font-mono text-[10px] font-black text-black">
                              {item.camera_id}
                            </span>
                          )}
                          {item.place_code && (
                            <span className="rounded border border-[#FFD600] bg-black px-1.5 py-0.5 font-mono text-[10px] font-black text-[#FFD600]">
                              {item.place_code}
                              {item.place_name ? ` · ${item.place_name}` : ""}
                            </span>
                          )}
                        </div>
                      )}
                      <div className="flex items-start justify-between gap-2">
                        <h3 className="break-all text-xs font-black sm:truncate sm:text-sm" title={item.name}>
                          {item.name}
                        </h3>
                        <button
                          onClick={() => handleDelete(item)}
                          className="shrink-0 rounded-lg border p-1.5 transition hover:border-[#FFD600] hover:text-[#FFD600]"
                          style={{ borderColor: "var(--ui-border)" }}
                          title="Delete history record"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>

                      <div className="mt-0.5 flex items-center gap-2 text-[11px]" style={{ color: "var(--ui-muted)" }}>
                        <Clock className="h-3 w-3" />
                        <span>{item.created_iso.replace("T", " ").replace("Z", " UTC")}</span>
                        <span>·</span>
                        <span>{item.fps} fps</span>
                      </div>

                      {/* Final Count Summary KPI Strip */}
                      <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
                        {(item.count_mode === "both" || item.count_mode === "inbound") && (
                          <div
                            className="rounded-lg border p-2"
                            style={{
                              backgroundColor: "var(--ui-surface-alt)",
                              borderColor: "var(--ui-border)",
                            }}
                          >
                            <div className="text-[10px] font-bold uppercase" style={{ color: "var(--ui-muted)" }}>
                              {item.dir_short?.in || "IN"} FINAL
                            </div>
                            <div className="mt-0.5 font-mono text-base font-black" style={{ color: "var(--ui-accent)" }}>
                              {fcIn.Total || 0}
                            </div>
                          </div>
                        )}

                        {(item.count_mode === "both" || item.count_mode === "outbound") && (
                          <div
                            className="rounded-lg border p-2"
                            style={{
                              backgroundColor: "var(--ui-surface-alt)",
                              borderColor: "var(--ui-border)",
                            }}
                          >
                            <div className="text-[10px] font-bold uppercase" style={{ color: "var(--ui-muted)" }}>
                              {item.dir_short?.out || "OUT"} FINAL
                            </div>
                            <div className="mt-0.5 font-mono text-base font-black">
                              {fcOut.Total || 0}
                            </div>
                          </div>
                        )}

                        <div
                          className="rounded-lg p-2 text-black"
                          style={{ backgroundColor: "var(--ui-accent)" }}
                        >
                          <div className="text-[10px] font-black uppercase">FINAL TOTAL</div>
                          <div className="mt-0.5 font-mono text-base font-black">
                            {fcBoth.Total || 0}
                          </div>
                        </div>
                      </div>

                      {/* Per-Category Final Breakdown Pills */}
                      <div className="mt-2.5 flex flex-wrap gap-1 text-[11px]">
                        {CANONICAL_CATEGORIES.map((cat) => (
                          <span
                            key={cat}
                            className="rounded border px-2 py-0.5 font-semibold"
                            style={{
                              backgroundColor: "var(--ui-surface-alt)",
                              borderColor: "var(--ui-border)",
                            }}
                          >
                            {config.categoryLabels[cat] || item.labels?.[cat] || cat}:{" "}
                            <b style={{ color: "var(--ui-accent)" }}>{fcBoth[cat] || 0}</b>
                          </span>
                        ))}
                      </div>
                    </div>

                    {/* Play & Download Toolbar */}
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
                      <button
                        disabled={!item.has_video || loadingReplay}
                        onClick={() => openReplay(item.id)}
                        className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl px-3.5 py-2 font-black text-black shadow transition hover:opacity-90 disabled:opacity-40 sm:w-auto"
                        style={{ backgroundColor: "var(--ui-accent)" }}
                      >
                        <Play className="h-3.5 w-3.5 fill-black" />
                        Play &amp; Watch Moment Count
                      </button>

                      <div className="flex flex-wrap items-center gap-1">
                        {item.files.map((fname) => {
                          const stem = (
                            item.footage ||
                            (item.name || item.id).replace(/\.(mp4|mkv|avi|mov|webm|m4v)$/i, "")
                          );
                          const dlName =
                            fname === "counts.csv"
                              ? `${stem}.csv`
                              : fname === "counts.txt"
                              ? `${stem}.txt`
                              : fname === "events.csv"
                              ? `${stem}_events.csv`
                              : fname === "od_counts.csv"
                              ? `${stem}_od_counts.csv`
                              : fname === "video.mp4"
                              ? `${stem}.mp4`
                              : `${stem}_${fname}`;
                          return (
                            <a
                              key={fname}
                              href={buildMediaUrl(
                                config.backendUrl,
                                `/api/history/${item.id}/download/${encodeURIComponent(fname)}`,
                                true
                              )}
                              download={dlName}
                              title={`Download ${dlName}`}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-bold hover:border-[#FFD600]"
                              style={{
                                backgroundColor: "var(--ui-surface-alt)",
                                borderColor: "var(--ui-border)",
                              }}
                            >
                              <Download className="h-3 w-3" style={{ color: "var(--ui-accent)" }} />
                              {fname.replace("video.mp4", "MP4").replace("counts.", "").toUpperCase()}
                            </a>
                          );
                        })}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* ==================== Interactive Synchronized Replay Studio Modal ==================== */}
      {activeReplay && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/92 p-1.5 backdrop-blur-sm sm:p-5">
          <div className="flex max-h-[98dvh] w-full max-w-[1560px] flex-col overflow-hidden rounded-2xl border-2 border-[#FFD600] bg-[#080808] text-white shadow-2xl sm:max-h-[96vh]">
            {/* Modal Header */}
            <div className="flex flex-wrap items-center justify-between gap-2.5 border-b border-neutral-800 px-3 py-2.5 sm:gap-3 sm:px-5 sm:py-3.5">
              <div className="flex min-w-0 flex-1 items-start gap-2 sm:items-center sm:gap-2.5">
                <span className="inline-flex shrink-0 items-center gap-1 rounded bg-[#FFD600] px-2 py-0.5 text-[10px] font-black uppercase text-black sm:px-2.5 sm:py-1 sm:text-[11px]">
                  <Zap className="h-3 w-3 fill-black sm:h-3.5 sm:w-3.5" /> 0ms Sync
                </span>
                <div className="min-w-0">
                  <h3 className="break-all text-xs font-black sm:truncate sm:text-base">{activeReplay.name}</h3>
                  <p className="hidden text-[11px] text-neutral-400 sm:block">
                    Mode: <b className="text-[#FFD600]">{activeReplay.count_mode.toUpperCase()}</b> ·{" "}
                    {activeReplay.event_count} vehicle crossings indexed · Scrub or change speed up to 4× with zero counting delay
                  </p>
                </div>
              </div>

              <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
                <button
                  onClick={() => handleDelete(activeReplay)}
                  className="inline-flex items-center gap-1 rounded-lg border border-neutral-700 px-2.5 py-1.5 text-xs font-bold text-white hover:border-[#FFD600] hover:text-[#FFD600] sm:px-3"
                >
                  <Trash2 className="h-3.5 w-3.5" /> <span className="hidden sm:inline">Delete History</span>
                </button>
                <button
                  onClick={() => setActiveReplay(null)}
                  className="rounded-lg border border-neutral-700 p-1.5 text-white hover:border-[#FFD600] hover:text-[#FFD600]"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            {/* Main Replay Body: Left = Video Player & Transport Controls, Right = Moment Counter + Final Count Summary */}
            <div className="grid flex-1 grid-cols-1 gap-3 overflow-y-auto p-2.5 sm:gap-4 sm:p-4 lg:grid-cols-12">
              {/* Left 7 cols: Smooth HTML5 Range Video Player */}
              <div className="flex flex-col gap-3 lg:col-span-7">
                <div
                  ref={playerContainerRef}
                  className="relative aspect-video w-full overflow-hidden rounded-xl border border-neutral-800 bg-black"
                >
                  <video
                    ref={videoRef}
                    src={buildMediaUrl(
                      config.backendUrl,
                      `/api/history/${activeReplay.id}/video.mp4`,
                      true
                    )}
                    playsInline
                    preload="auto"
                    onClick={handleTogglePlay}
                    onPlay={() => setPlaying(true)}
                    onPause={() => setPlaying(false)}
                    onLoadedMetadata={(e) => {
                      const d = e.currentTarget.duration;
                      if (d && !Number.isNaN(d)) setDuration(d);
                    }}
                    className="h-full w-full cursor-pointer object-contain"
                  />

                  {/* Live Crossing Moment Overlay Flash */}
                  {justCrossedEvent && (
                    <div className="pointer-events-none absolute bottom-3 left-3 flex items-center gap-2 rounded-lg border-2 border-[#FFD600] bg-black/90 px-3 py-1.5 text-xs font-black text-white shadow-lg">
                      <span className="h-2.5 w-2.5 animate-ping rounded-full bg-[#FFD600]" />
                      <span>
                        CROSSING NOW:{" "}
                        <span className="text-[#FFD600]">
                          {config.categoryLabels[justCrossedEvent.cat] || justCrossedEvent.cat}
                        </span>{" "}
                        ({justCrossedEvent.dir.toUpperCase()}) · #{justCrossedEvent.id}
                      </span>
                    </div>
                  )}
                </div>

                {/* Scrubber Timeline with Yellow Crossing Event Markers */}
                <div className="rounded-xl border border-neutral-800 bg-[#111111] p-3">
                  <div className="relative mb-2 h-3 w-full rounded bg-neutral-900">
                    {/* Yellow crossing event ticks */}
                    {(duration || activeReplay.duration_s) > 0 &&
                      (activeReplay.events || []).slice(0, 600).map((ev) => {
                        const totalDur = duration || activeReplay.duration_s || 1;
                        const leftPct = Math.min(100, Math.max(0, (ev.p_s / totalDur) * 100));
                        return (
                          <span
                            key={ev.id}
                            style={{ left: `${leftPct}%` }}
                            className="pointer-events-none absolute top-0 h-full w-[2px] bg-[#FFD600]/45"
                          />
                        );
                      })}
                    <input
                      type="range"
                      min={0}
                      max={duration || activeReplay.duration_s || 1}
                      step={0.05}
                      value={currentTime}
                      onChange={(e) => handleSeek(Number(e.target.value))}
                      className="absolute inset-0 h-full w-full cursor-pointer accent-[#FFD600]"
                    />
                  </div>

                  {/* Full Transport Controls: Play, Pause, Stop, -5s, +5s, Speed 0.5x..4x, Fullscreen */}
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        onClick={handleTogglePlay}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-[#FFD600] px-3.5 py-2 font-black text-black transition hover:opacity-90"
                      >
                        {playing ? (
                          <>
                            <Pause className="h-4 w-4 fill-black" /> Pause
                          </>
                        ) : (
                          <>
                            <Play className="h-4 w-4 fill-black" /> Play
                          </>
                        )}
                      </button>

                      <button
                        onClick={handleStop}
                        className="inline-flex items-center gap-1 rounded-lg border border-neutral-700 bg-black px-3 py-2 font-bold text-white hover:border-[#FFD600]"
                        title="Stop video & reset playback counter to 00:00"
                      >
                        <Square className="h-3.5 w-3.5 text-[#FFD600]" /> Stop
                      </button>

                      <button
                        onClick={() => handleSeek(currentTime - 5)}
                        className="inline-flex items-center gap-1 rounded-lg border border-neutral-700 bg-black px-2.5 py-2 font-bold text-white hover:border-[#FFD600]"
                      >
                        <Rewind className="h-3.5 w-3.5" /> -5s
                      </button>

                      <button
                        onClick={() => handleSeek(currentTime + 5)}
                        className="inline-flex items-center gap-1 rounded-lg border border-neutral-700 bg-black px-2.5 py-2 font-bold text-white hover:border-[#FFD600]"
                      >
                        <FastForward className="h-3.5 w-3.5" /> +5s
                      </button>

                      <span className="ml-2 font-mono text-xs font-bold text-neutral-300">
                        <b className="text-[#FFD600]">{formatSec(currentTime)}</b> /{" "}
                        {formatSec(duration || activeReplay.duration_s)}
                      </span>
                    </div>

                    {/* Speed Selector + Fullscreen */}
                    <div className="flex flex-wrap items-center gap-1.5">
                      <div className="flex items-center rounded-lg border border-neutral-700 bg-black p-0.5">
                        {PLAYBACK_SPEEDS.map((sp) => (
                          <button
                            key={sp}
                            onClick={() => handleSpeedChange(sp)}
                            className="rounded-md px-2 py-1 font-mono text-[11px] font-black transition"
                            style={{
                              backgroundColor: speed === sp ? "#FFD600" : "transparent",
                              color: speed === sp ? "#000000" : "#FFFFFF",
                            }}
                          >
                            {sp}×
                          </button>
                        ))}
                      </div>

                      <button
                        onClick={() => {
                          const el = playerContainerRef.current;
                          if (!el) return;
                          if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
                          else el.requestFullscreen?.().catch(() => {});
                        }}
                        className="rounded-lg border border-neutral-700 bg-black p-2 text-[#FFD600] hover:border-[#FFD600]"
                        title="Fullscreen"
                      >
                        <Maximize2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              {/* Right 5 cols: (1) Live Count At Current Playback Moment + (2) Video Final Count Summary */}
              <div className="flex flex-col gap-3.5 lg:col-span-5">
                {/* 1. LIVE COUNT AT PLAYBACK MOMENT */}
                <div className="rounded-2xl border-2 border-[#FFD600] bg-[#111111] p-4">
                  <div className="mb-3 flex items-center justify-between">
                    <div>
                      <div className="text-xs font-black uppercase tracking-wider text-[#FFD600]">
                        Count At Current Moment ({formatSec(currentTime)})
                      </div>
                      <div className="text-[11px] text-neutral-400">
                        Updates instantaneously at the exact millisecond each vehicle crosses the yellow line
                      </div>
                    </div>
                    <div className="rounded-xl bg-[#FFD600] px-3 py-1.5 text-center text-black">
                      <div className="text-[9px] font-black uppercase">NOW</div>
                      <div className="font-mono text-lg font-black leading-none">
                        {(momentIn.Total || 0) +
                          (momentOut.Total || 0) +
                          (momentInt.Total || 0) +
                          (momentExt.Total || 0)}
                      </div>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                    {visibleCats.map((cat) => {
                      const lbl = config.categoryLabels[cat] || activeReplay.labels?.[cat] || cat;
                      const cIn = momentIn[cat] || 0;
                      const cOut = momentOut[cat] || 0;
                      const cInt = momentInt[cat] || 0;
                      const cExt = momentExt[cat] || 0;
                      return (
                        <div
                          key={cat}
                          className="rounded-xl border border-neutral-800 bg-black p-2.5"
                        >
                          <div className="text-[11px] font-black uppercase text-[#FFD600]">
                            {lbl}
                          </div>
                          <div className="mt-1 font-mono text-xl font-black text-white">
                            {cIn + cOut + cInt + cExt}
                          </div>
                          <div className="mt-0.5 flex flex-wrap justify-between gap-1 font-mono text-[10px] text-neutral-400">
                            {(hasOdHistory ||
                              activeReplay.count_mode === "both" ||
                              activeReplay.count_mode === "inbound") && (
                              <span className="text-[#22C55E]">IN:{cIn}</span>
                            )}
                            {(hasOdHistory ||
                              activeReplay.count_mode === "both" ||
                              activeReplay.count_mode === "outbound") && (
                              <span className="text-[#F97316]">OUT:{cOut}</span>
                            )}
                            {hasOdHistory && <span className="text-[#3B82F6]">INT:{cInt}</span>}
                            {hasOdHistory && <span className="text-[#A855F7]">EXT:{cExt}</span>}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* 2. VIDEO FINAL COUNT SUMMARY */}
                <div className="flex-1 rounded-2xl border border-neutral-800 bg-[#111111] p-4">
                  <div className="mb-2.5 flex items-center justify-between">
                    <h4 className="text-xs font-black uppercase tracking-wider text-white">
                      Video Final Count Summary
                    </h4>
                    <span className="rounded border border-[#FFD600] px-2 py-0.5 font-mono text-[11px] font-black text-[#FFD600]">
                      Final Total: {activeReplay.final_counts?.both?.Total || 0}
                    </span>
                  </div>

                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[420px] border-collapse whitespace-nowrap text-xs">
                      <thead>
                        <tr className="border-b border-neutral-800 text-[#FFD600]">
                          <th className="py-1.5 text-left">Category</th>
                          {(hasOdHistory ||
                            activeReplay.count_mode === "both" ||
                            activeReplay.count_mode === "inbound") && (
                            <th className="py-1.5 text-right">
                              {activeReplay.dir_labels?.in || "INBOUND"}
                            </th>
                          )}
                          {(hasOdHistory ||
                            activeReplay.count_mode === "both" ||
                            activeReplay.count_mode === "outbound") && (
                            <th className="py-1.5 text-right">
                              {activeReplay.dir_labels?.out || "OUTBOUND"}
                            </th>
                          )}
                          {hasOdHistory && <th className="py-1.5 text-right">INTERNAL</th>}
                          {hasOdHistory && <th className="py-1.5 text-right">EXTERNAL</th>}
                          <th className="py-1.5 text-right">Final Total</th>
                        </tr>
                      </thead>
                      <tbody>
                        {visibleCats.map((cat) => {
                          const lbl =
                            config.categoryLabels[cat] || activeReplay.labels?.[cat] || cat;
                          const fIn = activeReplay.final_counts?.in?.[cat] || 0;
                          const fOut = activeReplay.final_counts?.out?.[cat] || 0;
                          const fInt = activeReplay.final_counts?.internal?.[cat] || 0;
                          const fExt = activeReplay.final_counts?.external?.[cat] || 0;
                          const fBoth = activeReplay.final_counts?.both?.[cat] || 0;
                          return (
                            <tr key={cat} className="border-b border-neutral-800/70">
                              <td className="py-1.5 font-bold">{lbl}</td>
                              {(hasOdHistory ||
                                activeReplay.count_mode === "both" ||
                                activeReplay.count_mode === "inbound") && (
                                <td className="py-1.5 text-right font-mono">{fIn}</td>
                              )}
                              {(hasOdHistory ||
                                activeReplay.count_mode === "both" ||
                                activeReplay.count_mode === "outbound") && (
                                <td className="py-1.5 text-right font-mono">{fOut}</td>
                              )}
                              {hasOdHistory && (
                                <td className="py-1.5 text-right font-mono">{fInt}</td>
                              )}
                              {hasOdHistory && (
                                <td className="py-1.5 text-right font-mono">{fExt}</td>
                              )}
                              <td className="py-1.5 text-right font-mono font-black text-[#FFD600]">
                                {fBoth}
                              </td>
                            </tr>
                          );
                        })}
                        <tr className="border-t-2 border-[#FFD600] font-black">
                          <td className="pt-2 text-[#FFD600]">GRAND TOTAL</td>
                          {(hasOdHistory ||
                            activeReplay.count_mode === "both" ||
                            activeReplay.count_mode === "inbound") && (
                            <td className="pt-2 text-right font-mono">
                              {activeReplay.final_counts?.in?.Total || 0}
                            </td>
                          )}
                          {(hasOdHistory ||
                            activeReplay.count_mode === "both" ||
                            activeReplay.count_mode === "outbound") && (
                            <td className="pt-2 text-right font-mono">
                              {activeReplay.final_counts?.out?.Total || 0}
                            </td>
                          )}
                          {hasOdHistory && (
                            <td className="pt-2 text-right font-mono">
                              {activeReplay.final_counts?.internal?.Total || 0}
                            </td>
                          )}
                          {hasOdHistory && (
                            <td className="pt-2 text-right font-mono">
                              {activeReplay.final_counts?.external?.Total || 0}
                            </td>
                          )}
                          <td className="pt-2 text-right font-mono text-base text-[#FFD600]">
                            {activeReplay.final_counts?.both?.Total || 0}
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
