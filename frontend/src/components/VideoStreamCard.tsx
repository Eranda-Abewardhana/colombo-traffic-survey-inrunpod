"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  Download,
  Edit3,
  FastForward,
  History,
  Maximize2,
  Pause,
  Play,
  Rewind,
  RotateCcw,
  Square,
  Trash2,
  Zap,
} from "lucide-react";
import {
  buildMediaUrl,
  fetchAtomicLivePacket,
  placeSheetUrl,
  removeWorkspaceVideo,
  resolveWebSocketUrl,
  updateVideoConfig,
} from "@/lib/api";
import {
  CountMode,
  CrossingFlashEvent,
  OdCounts,
  PipelineStatus,
  UICustomizationConfig,
  VideoSnapshot,
} from "@/types/pipeline";
import { DELAY_S, Playout, playoutPosition } from "@/lib/playout";
import { BufferedFrame, RewindBuffer } from "@/lib/rewind";
import { useRecording } from "@/lib/useRecording";

interface VideoStreamCardProps {
  video: VideoSnapshot;
  status: PipelineStatus;
  config: UICustomizationConfig;
  onControl: (action: string, extra?: Record<string, unknown>) => void;
  onEditLine: (videoNo: number) => void;
  onOpenHistoryReplay: (historyId: string) => void;
  onRefresh: () => void;
  onToast: (msg: string) => void;
}

interface SyncedFrameMeta {
  ver: number;
  state: string;
  speed: number;
  rate: number;
  pct: number;
  clock: string;
  count_mode: CountMode;
  can_resume?: boolean;
  last_error?: string | null;
  counts_in: Record<string, number>;
  counts_out: Record<string, number>;
  od_counts?: OdCounts;
  od_movement_counts?: Record<string, number>;
  gates_count?: number;
  recent_event?: CrossingFlashEvent | null;
}

const SKIP_S = 5;

const SPEED_OPTIONS = [
  { val: 0.5, label: "0.5×" },
  { val: 0.75, label: "0.75×" },
  { val: 1, label: "1×" },
  { val: 2, label: "2×" },
  { val: 4, label: "4×" },
  { val: 0, label: "MAX" },
] as const;

/** Clock and counts of the picture on the card, with the state and speed of a newer message. */
function withState(shown: SyncedFrameMeta | null, now: SyncedFrameMeta | null): SyncedFrameMeta | null {
  if (!shown || !now) return shown || now;
  const { state, speed, rate, can_resume, last_error } = now;
  return { ...shown, state, speed, rate, can_resume, last_error };
}

function minSec(sec: number): string {
  const s = Math.max(0, Math.floor(sec || 0));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

export default function VideoStreamCard({
  video,
  status,
  config,
  onControl,
  onEditLine,
  onOpenHistoryReplay,
  onRefresh,
  onToast,
}: VideoStreamCardProps) {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const [wsConnected, setWsConnected] = useState(false);
  const [hasCanvasFrame, setHasCanvasFrame] = useState(false);
  const [syncMeta, setSyncMeta] = useState<SyncedFrameMeta | null>(null);
  const [showIntervals, setShowIntervals] = useState(false);

  // Stepping back on a live card: the picture is played again from a buffer, counting goes on
  const bufferRef = useRef(new RewindBuffer<SyncedFrameMeta>());
  const rewindPosRef = useRef<number | null>(null); // moment on screen while stepped back, null = live
  const drawRef = useRef<((frame: BufferedFrame<SyncedFrameMeta>) => Promise<void>) | null>(null);
  const [behindS, setBehindS] = useState<number | null>(null);
  const newestMetaRef = useRef<SyncedFrameMeta | null>(null); // the last message: state and speed of the card now
  const shownSecRef = useRef<number | null>(null); // moment of the picture on the card
  // Stepping forward past the newest picture: the seconds in between are counted first
  const waitForRef = useRef<{ sec: number; until: number; since: number } | null>(null);
  const [countingAhead, setCountingAhead] = useState(false);
  const playedEvenlyRef = useRef(false); // a chosen speed: pictures are shown by the clock, not when they arrive

  // Pictures are only sent for cards on the screen
  const cardRef = useRef<HTMLElement | null>(null);
  const onScreenRef = useRef(true);
  useEffect(() => {
    const card = cardRef.current;
    if (!card) return;
    let near = true;
    const tell = () => {
      const on = near && document.visibilityState === "visible";
      if (on === onScreenRef.current) return;
      onScreenRef.current = on;
      const ws = wsRef.current;
      if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ action: "show", on }));
    };
    const observer = new IntersectionObserver(
      (entries) => {
        near = entries[entries.length - 1].isIntersecting;
        tell();
      },
      { rootMargin: "150px" }
    );
    observer.observe(card);
    document.addEventListener("visibilitychange", tell);
    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", tell);
    };
  }, []);

  // A finished video plays its saved recording here
  const recording = useRecording(config.backendUrl, video.last_history_id, onToast);

  // Zero-delay binary WebSocket stream (or atomic JSON+Base64 fallback)
  useEffect(() => {
    if (config.streamMode !== "live_sync") {
      setWsConnected(false);
      return;
    }

    let cancelled = false;
    let fallbackTimer: number | null = null;
    const wsUrl = resolveWebSocketUrl(config.backendUrl, `/api/ws/video/${video.no}`);

    let asked = 0;
    let drawn = 0;
    const drawFrame = async (frame: BufferedFrame<SyncedFrameMeta>) => {
      const turn = ++asked;
      shownSecRef.current = frame.sec;
      // Clock and counts belong to the picture, state and speed to the card
      const commit = () => setSyncMeta(withState(frame.meta, newestMetaRef.current));
      try {
        const bmp = await createImageBitmap(frame.blob);
        if (cancelled || turn < drawn) {
          bmp.close();
          return;
        }
        drawn = turn;
        const canvas = canvasRef.current;
        if (canvas) {
          if (canvas.width !== bmp.width || canvas.height !== bmp.height) {
            canvas.width = bmp.width;
            canvas.height = bmp.height;
          }
          const ctx = canvas.getContext("2d");
          if (ctx) {
            ctx.drawImage(bmp, 0, 0);
            setHasCanvasFrame(true);
          }
        }
        bmp.close();
        // Update displayed counts in the EXACT same paint frame as the image!
        commit();
      } catch {
        commit();
      }
    };

    const buffer = bufferRef.current;
    drawRef.current = drawFrame;

    /** New frame from the counter: kept for stepping back, and shown unless the viewer has stepped back. */
    const receiveFrame = (blob: Blob, meta: SyncedFrameMeta, sec: number) => {
      const rewound = rewindPosRef.current !== null;
      const before = buffer.latest;
      newestMetaRef.current = meta;
      if (before && sec < before.sec - 0.5) leaveRewind(); // the video was started again
      buffer.push({ sec, blob, meta }, rewound);
      playedEvenlyRef.current = meta.speed > 0 && meta.state === "running";
      if (rewindPosRef.current === null && !playedEvenlyRef.current) void drawFrame({ sec, blob, meta });
      // The picture waits for its turn, but a new speed must be known now: it starts the even playback
      else setSyncMeta((shown) => (shown?.speed === meta.speed && shown.state === meta.state ? shown : withState(shown, meta)));
    };

    /** Only the state changed, no new picture. */
    const receiveMeta = (meta: SyncedFrameMeta) => {
      newestMetaRef.current = meta;
      if (meta.state !== "running") {
        playedEvenlyRef.current = false;
        stopWaiting();
      }
      const newest = buffer.latest;
      if (rewindPosRef.current !== null || playedEvenlyRef.current) setSyncMeta((shown) => withState(shown, meta));
      else if (newest && newest.sec > (shownSecRef.current ?? 0) && ["paused", "stopped", "done"].includes(meta.state)) {
        void drawFrame({ ...newest, meta }); // the last moment was still waiting for its turn: picture and counts together
      } else setSyncMeta(meta);
    };

    const startHttpAtomicFallback = () => {
      if (cancelled || fallbackTimer !== null) return;
      let busy = false;
      let lastVer = -1;
      const tick = async () => {
        if (cancelled || busy) return;
        busy = true;
        try {
          const pkt = await fetchAtomicLivePacket(config.backendUrl, video.no);
          if (cancelled) return;
          if (pkt.frame_b64 && pkt.ver !== lastVer) {
            lastVer = pkt.ver;
            const bin = atob(pkt.frame_b64);
            const bytes = new Uint8Array(bin.length);
            for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
            receiveFrame(new Blob([bytes], { type: "image/jpeg" }), {
              ver: pkt.ver,
              state: pkt.state,
              speed: pkt.speed,
              rate: pkt.rate,
              pct: pkt.pct,
              clock: pkt.clock,
              count_mode: pkt.count_mode,
              can_resume: pkt.can_resume,
              last_error: pkt.last_error,
              counts_in: pkt.counts_in,
              counts_out: pkt.counts_out,
              od_counts: pkt.od_counts,
              od_movement_counts: pkt.od_movement_counts,
              gates_count: pkt.gates_count,
              recent_event: pkt.recent_event,
            }, pkt.video_sec);
          } else {
            receiveMeta({
              ver: pkt.ver,
              state: pkt.state,
              speed: pkt.speed,
              rate: pkt.rate,
              pct: pkt.pct,
              clock: pkt.clock,
              count_mode: pkt.count_mode,
              can_resume: pkt.can_resume,
              last_error: pkt.last_error,
              counts_in: pkt.counts_in,
              counts_out: pkt.counts_out,
              od_counts: pkt.od_counts,
              od_movement_counts: pkt.od_movement_counts,
              gates_count: pkt.gates_count,
              recent_event: pkt.recent_event,
            });
          }
        } catch {
          // ignore transient poll errors
        } finally {
          busy = false;
        }
      };
      tick();
      fallbackTimer = window.setInterval(tick, 140);
    };

    if (wsUrl) {
      try {
        const ws = new WebSocket(wsUrl);
        ws.binaryType = "arraybuffer";
        wsRef.current = ws;

        ws.onopen = () => {
          if (cancelled) return;
          setWsConnected(true);
          ws.send(JSON.stringify({ action: "show", on: onScreenRef.current }));
        };

        ws.onmessage = (ev) => {
          if (cancelled || !(ev.data instanceof ArrayBuffer)) return;
          const buf = ev.data;
          if (buf.byteLength < 4) return;
          const view = new DataView(buf);
          const hdrLen = view.getUint32(0, false);
          if (buf.byteLength < 4 + hdrLen) return;

          const hdrText = new TextDecoder().decode(new Uint8Array(buf, 4, hdrLen));
          const hdr = JSON.parse(hdrText);
          // the counter measures the connection with this and sends pictures of a fitting size
          if (!hdr.heartbeat && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ action: "ack", ver: hdr.ver }));
          const meta: SyncedFrameMeta = {
            ver: hdr.ver,
            state: hdr.state,
            speed: hdr.speed,
            rate: hdr.rate,
            pct: hdr.pct,
            clock: hdr.clock,
            count_mode: hdr.count_mode || video.count_mode,
            can_resume: hdr.can_resume,
            last_error: hdr.last_error ?? null,
            counts_in: hdr.counts_in || {},
            counts_out: hdr.counts_out || {},
            od_counts: hdr.od_counts,
            od_movement_counts: hdr.od_movement_counts,
            gates_count: hdr.gates_count,
            recent_event: hdr.recent_event || null,
          };

          if (!hdr.heartbeat && buf.byteLength > 4 + hdrLen) {
            const jpgBytes = new Uint8Array(buf, 4 + hdrLen);
            receiveFrame(new Blob([jpgBytes], { type: "image/jpeg" }), meta, hdr.video_sec);
          } else {
            receiveMeta(meta);
          }
        };

        ws.onerror = () => {
          setWsConnected(false);
          startHttpAtomicFallback();
        };

        ws.onclose = () => {
          setWsConnected(false);
          if (!cancelled) startHttpAtomicFallback();
        };
      } catch {
        startHttpAtomicFallback();
      }
    } else {
      startHttpAtomicFallback();
    }

    return () => {
      cancelled = true;
      buffer.clear();
      newestMetaRef.current = null;
      shownSecRef.current = null;
      leaveRewind();
      if (fallbackTimer !== null) window.clearInterval(fallbackTimer);
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [video.no, config.backendUrl, config.streamMode, video.count_mode]);

  function stopWaiting() {
    waitForRef.current = null;
    setCountingAhead(false);
  }

  function leaveRewind() {
    rewindPosRef.current = null;
    setBehindS(null);
    stopWaiting();
  }

  const showLive = () => {
    leaveRewind();
    const newest = bufferRef.current.latest;
    if (newest) void drawRef.current?.(newest);
  };

  /**
   * -5 s / +5 s from the picture on the card. Clock and counts always go with the picture.
   * The results are not touched by stepping back. Stepping past the newest picture counts the seconds in between at once.
   */
  const skip = (delta: number) => {
    if (recording.record) {
      recording.seek(recording.sec + delta);
      return;
    }
    if (isOver) {
      if (!video.last_history_id) onToast("This run has no saved recording.");
      else void recording.open(delta < 0 ? "end" : "start");
      return;
    }
    const buffer = bufferRef.current;
    const newest = buffer.latest;
    const first = buffer.first;
    if (!newest || first === null) return;
    const waiting = waitForRef.current;
    const from = waiting?.sec ?? rewindPosRef.current ?? shownSecRef.current ?? newest.sec;
    const to = from + delta;
    const speed = newestMetaRef.current?.speed || 0;
    const store = playedEvenlyRef.current ? DELAY_S * speed : 0; // pictures that are here already and wait for their turn
    if (delta > 0 && to >= newest.sec - store) {
      if (!playedEvenlyRef.current) {
        if (rewindPosRef.current === null) {
          const atMax = newestMetaRef.current?.state === "running" && !speed;
          onToast(atMax ? "MAX counts as fast as possible already. Choose a speed to step forward." : "This is the newest counted moment.");
        }
        showLive();
        return;
      }
      const until = to + store;
      const missing = until - Math.max(newest.sec, waiting?.until ?? 0);
      leaveRewind();
      waitForRef.current = { sec: to, until, since: performance.now() };
      setCountingAhead(true);
      if (missing > 0) sendFastControl("video_skip", { to, seconds: missing });
      return;
    }
    stopWaiting();
    if (to < first) onToast(`While counting runs you can step back ${Math.round(newest.sec - first)} s.`);
    rewindPosRef.current = Math.max(first, to);
    setBehindS(newest.sec - rewindPosRef.current);
    const frame = buffer.at(rewindPosRef.current);
    if (frame) void drawRef.current?.(frame);
  };

  const isRewound = behindS !== null;
  const rewindRate = (syncMeta?.speed ?? video.speed) || 1;
  useEffect(() => {
    if (!isRewound) return;
    let shownAt = performance.now();
    let shown: Blob | null = null;
    const timer = window.setInterval(() => {
      const now = performance.now();
      const newest = bufferRef.current.latest;
      if (rewindPosRef.current === null || !newest) return;
      const first = bufferRef.current.first ?? 0;
      rewindPosRef.current = Math.max(first, rewindPosRef.current + ((now - shownAt) / 1000) * rewindRate);
      shownAt = now;
      if (rewindPosRef.current >= newest.sec) {
        showLive();
        return;
      }
      setBehindS(newest.sec - rewindPosRef.current);
      const frame = bufferRef.current.at(rewindPosRef.current);
      if (frame && frame.blob !== shown) {
        shown = frame.blob;
        void drawRef.current?.(frame);
      }
    }, 60);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isRewound, rewindRate]);

  // A chosen speed (0.5x - 4x): every picture at its own moment
  const playsEvenly = !isRewound && (syncMeta?.speed ?? 0) > 0 && syncMeta?.state === "running";
  useEffect(() => {
    if (!playsEvenly) return;
    const from = shownSecRef.current; // goes on from the picture on the card, for example after a pause
    let position: Playout | null = from === null ? null : { sec: from, holding: false };
    let at = performance.now();
    let shown: Blob | null = null;
    const timer = window.setInterval(() => {
      const now = performance.now();
      const elapsed = (now - at) / 1000;
      at = now;
      const { first, latest } = bufferRef.current;
      if (rewindPosRef.current !== null || !playedEvenlyRef.current || first === null || !latest) return;
      const speed = latest.meta.speed || 1;
      const waiting = waitForRef.current;
      const asked = waiting && bufferRef.current.from(waiting.sec - 0.02);
      if (asked || (waiting && now - waiting.since > 15000)) stopWaiting();
      if (asked) position = { sec: asked.sec, holding: false };
      else if (waiting) position = { sec: Math.min((position?.sec ?? latest.sec) + elapsed * speed, waiting.sec), holding: false };
      else position = playoutPosition(position, elapsed, first, latest.sec, speed);
      const frame = bufferRef.current.at(position.sec);
      if (frame && frame.blob !== shown) {
        shown = frame.blob;
        void drawRef.current?.(frame);
      }
    }, 20);
    return () => window.clearInterval(timer);
  }, [playsEvenly]);

  const sendFastControl = (action: string, extra: Record<string, unknown> = {}) => {
    if (
      wsRef.current &&
      wsRef.current.readyState === WebSocket.OPEN &&
      !status.needs_pin
    ) {
      wsRef.current.send(JSON.stringify({ action, ...extra }));
    } else {
      onControl(action, { no: video.no, ...extra });
    }
  };

  // The button answers at once; the card's own state follows with the next message
  const [clickedSpeed, setClickedSpeed] = useState<number | null>(null);
  const liveSpeed = syncMeta?.speed ?? video.speed;
  useEffect(() => {
    if (clickedSpeed === null) return;
    const timer = window.setTimeout(() => setClickedSpeed(null), clickedSpeed === liveSpeed ? 0 : 6000);
    return () => window.clearTimeout(timer);
  }, [clickedSpeed, liveSpeed]);
  const chooseSpeed = (speed: number) => {
    setClickedSpeed(speed);
    sendFastControl("video_speed", { speed });
  };

  const handleModeSwitch = async (nextMode: CountMode) => {
    if (nextMode === activeMode) return;
    const isRunningOrDone = activeState !== "waiting";
    try {
      await updateVideoConfig(config.backendUrl, config.authPinOrToken, video.no, {
        count_mode: nextMode,
        restart: isRunningOrDone,
        auto_start: activeState === "running",
      });
      onToast(
        `Video ${video.no} set to ${nextMode.toUpperCase()}${
          isRunningOrDone ? " (restarting count with new direction mode)" : ""
        }`
      );
      onRefresh();
    } catch (err: unknown) {
      onToast(err instanceof Error ? err.message : "Failed to switch direction mode");
    }
  };

  const handleRemove = async () => {
    if (!window.confirm(`Remove Video ${video.no} (${video.name}) from workspace?`)) return;
    try {
      await removeWorkspaceVideo(config.backendUrl, config.authPinOrToken, video.no);
      onToast(`Removed Video ${video.no}`);
      onRefresh();
    } catch (err: unknown) {
      onToast(err instanceof Error ? err.message : "Failed to remove video");
    }
  };

  const toggleFullscreen = () => {
    const el = wrapRef.current;
    if (!el) return;
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(() => {});
    } else if (el.requestFullscreen) {
      el.requestFullscreen().catch(() => {});
    }
  };

  // Use zero-delay frame-synced metadata when available!
  const activeState = syncMeta?.state || video.state;
  const isOver = activeState === "done" || activeState === "stopped";
  const activeSpeed = recording.record ? recording.speed : clickedSpeed ?? liveSpeed;
  const activeRate = syncMeta?.rate ?? video.rate;
  const shownPct = syncMeta?.pct ?? video.pct;
  const activePct = recording.record && recording.duration ? (100 * recording.sec) / recording.duration : shownPct;
  const activeClock = recording.clock || syncMeta?.clock || video.clock;
  const activeMode: CountMode = syncMeta?.count_mode || video.count_mode || "both";
  const countsIn = recording.record ? recording.countsIn : syncMeta?.counts_in || video.counts_in;
  const countsOut = recording.record ? recording.countsOut : syncMeta?.counts_out || video.counts_out;
  const odCounts = recording.record ? recording.odCounts : syncMeta?.od_counts || video.od_counts;
  const movementCounts = (recording.record ? recording.movementCounts : syncMeta?.od_movement_counts || video.od_movement_counts) || {};
  const recentEvt = syncMeta?.recent_event || video.recent_event;
  const canResume = Boolean(
    syncMeta?.can_resume ??
      video.can_resume ??
      (activeState === "failed" && activePct > 0 && activePct < 100)
  );
  const lastError = syncMeta?.last_error ?? video.last_error ?? null;

  const visibleCats = config.categoryOrder.filter(
    (c) => !config.hiddenCategories.includes(c)
  );

  const inLabel = config.overrideDirections
    ? config.inboundLabel || "INBOUND"
    : status.dir_labels?.in || "INBOUND";
  const outLabel = config.overrideDirections
    ? config.outboundLabel || "OUTBOUND"
    : status.dir_labels?.out || "OUTBOUND";

  // A junction counts turning movements (M1, M2, ...), no inbound and outbound
  const isJunction = /^J\d+$/.test(video.place_code || "");
  const isCordon = video.section === "cordon";
  const hasDaySheet = isJunction || isCordon || /^S\d+$/.test(video.place_code || "");
  // the movements that this camera view counts, each with the colour of its two lines in the picture
  const lineColors = Object.fromEntries((video.gates || []).flatMap((g) => (g.movement ? [[g.movement, g.color]] : [])));
  const lineMovements = Object.keys(lineColors).sort();
  const movements = Object.entries({
    ...Object.fromEntries(lineMovements.map((id) => [id, 0])),
    ...movementCounts,
  }).sort((a, b) => a[0].localeCompare(b[0]));

  const fallbackImgUrl = buildMediaUrl(
    config.backendUrl,
    `/api/frame/${video.no}.jpg?v=${video.frame_ver}`
  );

  return (
    <article
      ref={cardRef}
      className="flex flex-col overflow-hidden rounded-2xl border-2 shadow-lg transition"
      style={{
        backgroundColor: "var(--ui-surface)",
        borderColor: activeState === "running" ? "var(--ui-accent)" : "var(--ui-border)",
      }}
    >
      {/* Card Top Header */}
      <div
        className="flex flex-wrap items-start justify-between gap-2 border-b px-3 py-2.5 sm:items-center sm:px-4 sm:py-3"
        style={{ borderColor: "var(--ui-border)" }}
      >
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
            <span
              className="rounded px-2 py-0.5 font-mono text-[11px] font-black text-black"
              style={{ backgroundColor: "var(--ui-accent)" }}
            >
              V{video.no}
            </span>
            {video.place_code && (
              <span
                className="rounded border border-[#FFD600] bg-black px-2 py-0.5 font-mono text-[10px] font-black text-[#FFD600]"
                title={video.place_name || video.place_code}
              >
                {video.place_code}
                {video.place_name ? ` · ${video.place_name}` : ""}
              </span>
            )}
            <span className="break-all text-xs font-extrabold sm:truncate sm:text-sm">
              {video.name}
            </span>
          </div>
          <div className="mt-0.5 text-[11px]" style={{ color: "var(--ui-muted)" }}>
            {video.total_min} min · {video.width}×{video.height} @ {video.fps} fps ·{" "}
            {lineMovements.length > 0 ? (
              <>
                Counting lines:{" "}
                <b style={{ color: "var(--ui-accent)" }}>two per movement ({lineMovements.join(", ")})</b>
              </>
            ) : (syncMeta?.gates_count ?? video.gates?.length ?? 0) > 0 ? (
              <>
                Boundaries:{" "}
                <b style={{ color: "var(--ui-accent)" }}>
                  {syncMeta?.gates_count ?? video.gates?.length} Arm O–D Gates (Inbound · Outbound · Internal · External)
                </b>
              </>
            ) : (
              <>
                {video.lines ? "Counting lines" : "Yellow Line"}:{" "}
                <b style={{ color: "var(--ui-accent)" }}>{video.line_source || "auto-detected"}</b>
              </>
            )}
          </div>
        </div>

        <div className="flex items-center gap-1.5">
          {wsConnected && activeState === "running" && (
            <span className="inline-flex items-center gap-1 rounded bg-[#FFD600] px-2 py-0.5 text-[10px] font-black uppercase text-black">
              <Zap className="h-3 w-3 fill-black" /> 0ms Sync
            </span>
          )}
          <span
            className="rounded-full border px-2.5 py-0.5 text-[11px] font-black uppercase"
            style={{
              backgroundColor:
                activeState === "running"
                  ? "var(--ui-accent)"
                  : activeState === "failed"
                  ? "#000000"
                  : "var(--ui-surface-alt)",
              borderColor:
                activeState === "running" || activeState === "done" || activeState === "failed"
                  ? "var(--ui-accent)"
                  : "var(--ui-border)",
              color:
                activeState === "running"
                  ? "#000000"
                  : activeState === "failed"
                  ? "var(--ui-accent)"
                  : "var(--ui-text)",
            }}
          >
            {activeState === "throttled" ? "QUEUED" : activeState}
          </span>
          <button
            onClick={handleRemove}
            className="rounded-lg border p-1.5 transition hover:border-[#FFD600]"
            style={{ borderColor: "var(--ui-border)" }}
            title="Remove video from workspace"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Zero-Delay Video Canvas Viewport */}
      {config.streamMode !== "metrics" && (
        <div ref={wrapRef} className="group relative aspect-video w-full bg-black">
          {(!hasCanvasFrame || config.streamMode === "snapshot") && (
            <img
              src={fallbackImgUrl}
              loading="lazy"
              alt={`Video ${video.no} annotated frame`}
              className="absolute inset-0 h-full w-full object-contain"
            />
          )}
          {recording.record && (
            <video
              {...recording.videoProps}
              src={buildMediaUrl(config.backendUrl, `/api/history/${recording.record.id}/video.mp4`, true)}
              onClick={recording.togglePlay}
              className="absolute inset-0 z-10 h-full w-full cursor-pointer bg-black object-contain"
            />
          )}
          {behindS !== null && !recording.record && (
            <button
              onClick={showLive}
              className="absolute left-2.5 top-2.5 z-10 rounded-lg border border-[#FFD600] bg-black/85 px-2.5 py-1 text-[11px] font-black text-[#FFD600]"
              title="Back to the newest counted moment"
            >
              {behindS.toFixed(0)} s back · counts of this moment · Go to live
            </button>
          )}
          {countingAhead && !recording.record && (
            <span className="absolute left-2.5 top-2.5 z-10 rounded-lg border border-[#FFD600] bg-black/85 px-2.5 py-1 text-[11px] font-black text-[#FFD600]">
              Counting the next {SKIP_S} s…
            </span>
          )}
          <canvas
            ref={canvasRef}
            className={`absolute inset-0 h-full w-full object-contain ${
              hasCanvasFrame && config.streamMode === "live_sync"
                ? "opacity-100"
                : "opacity-0 pointer-events-none"
            }`}
          />

          {/* Queued Slot Notice so users immediately see why queued streams wait while active GPU slots run */}
          {(activeState === "queued" || activeState === "throttled") && (
            <div className="pointer-events-none absolute bottom-2.5 left-2.5 right-12 flex items-center gap-2 rounded-lg border border-[#FFD600] bg-black/85 px-2.5 py-1 text-[11px] font-bold text-white backdrop-blur sm:right-auto">
              <span className="h-2 w-2 shrink-0 animate-pulse rounded-full bg-[#FFD600]" />
              <span className="truncate">
                Queued for free GPU slot · Tap <b className="text-[#FFD600]">Play</b> to run immediately
              </span>
            </div>
          )}

          {/* Latest Vehicle Crossing Live Flash */}
          {recentEvt && activeState === "running" && (
            <div className="pointer-events-none absolute bottom-2.5 left-2.5 right-12 flex items-center gap-2 rounded-lg border border-[#FFD600] bg-black/85 px-2.5 py-1 text-[11px] font-bold text-white backdrop-blur sm:bottom-3 sm:left-3 sm:right-auto">
              <span className="h-2 w-2 shrink-0 rounded-full bg-[#FFD600]" />
              <span className="truncate">
                Counted <b className="text-[#FFD600]">{recentEvt.cat}</b> (
                {recentEvt.dir.toUpperCase()}) @ {recentEvt.clock}
              </span>
            </div>
          )}

          <button
            onClick={toggleFullscreen}
            className="absolute right-2.5 top-2.5 z-20 rounded-lg border border-[#FFD600] bg-black/80 p-1.5 text-[#FFD600] opacity-90 transition sm:right-3 sm:top-3 sm:opacity-0 sm:group-hover:opacity-100"
            title="Toggle fullscreen"
          >
            <Maximize2 className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Yellow Progress Bar */}
      <div className="h-2 w-full bg-black">
        <div
          className="h-full transition-all duration-150"
          style={{
            width: `${Math.min(100, Math.max(0, activePct))}%`,
            backgroundColor: "var(--ui-accent)",
          }}
        />
      </div>

      {/* Player Controls + Direction Mode + Counts */}
      <div className="flex flex-col gap-2.5 p-3 sm:gap-3 sm:p-4">
        {/* Resumable Interruption Notice when FAILED (or restored from mid-run checkpoint) */}
        {(activeState === "failed" || (activeState === "waiting" && canResume)) && (
          <div
            className="flex flex-wrap items-center justify-between gap-2 rounded-xl border-2 px-3 py-2 text-xs"
            style={{
              backgroundColor: "#000000",
              borderColor: "var(--ui-accent)",
              color: "#FFFFFF",
            }}
          >
            <div className="flex min-w-0 flex-1 items-center gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0 text-[#FFD600]" />
              <div className="min-w-0">
                <div className="font-extrabold text-[#FFD600]">
                  {canResume
                    ? `Paused / Interrupted at ${activeClock} (${activePct.toFixed(1)}%) — all counted vehicles preserved`
                    : "Stream stopped before first frame — ready to retry"}
                </div>
                {lastError && (
                  <div className="truncate font-mono text-[11px] text-white/75" title={lastError}>
                    {lastError}
                  </div>
                )}
              </div>
            </div>
            <button
              onClick={() => {
                sendFastControl("video_resume");
                onToast(
                  canResume
                    ? `Resuming Video ${video.no} from ${activeClock} (${activePct.toFixed(1)}%)`
                    : `Retrying Video ${video.no}`
                );
              }}
              className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-[#FFD600] px-3 py-1 font-black text-black transition hover:opacity-90"
            >
              <Play className="h-3.5 w-3.5 fill-black" />
              {canResume ? `Resume from ${activePct.toFixed(1)}%` : "Retry Now"}
            </button>
          </div>
        )}

        {/* Position in the saved recording */}
        {recording.record && (
          <div className="flex items-center gap-2 text-xs">
            <input
              type="range"
              min={0}
              max={recording.duration || 1}
              step={0.1}
              value={recording.sec}
              onChange={(e) => recording.seek(Number(e.target.value))}
              className="h-2 flex-1 cursor-pointer accent-[#FFD600]"
              aria-label="Position in the recording"
            />
            <span className="font-mono font-bold">
              {minSec(recording.sec)} / {minSec(recording.duration)}
            </span>
            <button
              onClick={recording.close}
              className="rounded-lg border px-2 py-1 font-bold transition hover:border-[#FFD600]"
              style={{ borderColor: "var(--ui-border)" }}
            >
              Close recording
            </button>
          </div>
        )}

        {/* Player Transport Bar: Play/Resume, Restart 0%, Pause, Stop, Speed 1x/2x/4x/Max, Yellow Line */}
        <div
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border p-2 text-xs"
          style={{
            backgroundColor: "var(--ui-surface-alt)",
            borderColor: "var(--ui-border)",
          }}
        >
          <div className="flex flex-wrap items-center gap-1.5">
            {isOver && video.last_history_id && (
              <button
                onClick={() => (recording.record ? recording.togglePlay() : void recording.open("start"))}
                disabled={recording.loading}
                className="inline-flex items-center gap-1 rounded-lg px-3 py-1.5 font-black text-black transition hover:opacity-90 disabled:opacity-50"
                style={{ backgroundColor: "var(--ui-accent)" }}
                title="Play the counted recording here"
              >
                {recording.playing ? <Pause className="h-3.5 w-3.5 fill-black" /> : <Play className="h-3.5 w-3.5 fill-black" />}
                {recording.loading ? "Opening..." : recording.playing ? "Pause video" : "Play video"}
              </button>
            )}

            <button
              onClick={() => {
                recording.close();
                sendFastControl(
                  activeState === "failed" || canResume ? "video_resume" : "video_start"
                );
              }}
              className="inline-flex items-center gap-1 rounded-lg border-2 px-3 py-1 font-black transition hover:opacity-90"
              style={
                isOver && video.last_history_id
                  ? { backgroundColor: "var(--ui-surface)", borderColor: "var(--ui-border)", color: "var(--ui-text)" }
                  : { backgroundColor: "var(--ui-accent)", borderColor: "var(--ui-accent)", color: "#000000" }
              }
              title={isOver ? "Count this video again from the beginning" : undefined}
            >
              {isOver ? <RotateCcw className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5 fill-black" />}
              {activeState === "failed"
                ? canResume
                  ? `Resume (${activePct.toFixed(1)}%)`
                  : "Retry"
                : canResume && (activeState === "waiting" || activeState === "paused")
                ? `Resume (${activePct.toFixed(1)}%)`
                : activeState === "done" || activeState === "stopped"
                ? "Count again"
                : "Play"}
            </button>

            {(activeState === "failed" || activeState === "paused" || activeState === "waiting") &&
              canResume && (
                <button
                  onClick={() => {
                    if (
                      window.confirm(
                        `Reset Video ${video.no} to 0.0% and re-count from the beginning instead of resuming at ${activePct.toFixed(1)}%?`
                      )
                    ) {
                      sendFastControl("video_reset", { auto_start: true });
                    }
                  }}
                  className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 font-bold transition hover:border-[#FFD600]"
                  style={{
                    backgroundColor: "var(--ui-surface)",
                    borderColor: "var(--ui-border)",
                  }}
                  title="Discard saved checkpoint and restart counting from 0.0%"
                >
                  <RotateCcw className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} />{" "}
                  Restart 0%
                </button>
              )}

            <button
              onClick={() => sendFastControl("video_pause")}
              disabled={activeState !== "running" && activeState !== "queued"}
              className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 font-bold transition hover:opacity-85 disabled:opacity-40"
              style={{
                backgroundColor: "var(--ui-surface)",
                borderColor: "var(--ui-border)",
              }}
            >
              <Pause className="h-3.5 w-3.5" /> Pause
            </button>

            <button
              onClick={() => sendFastControl("video_stop")}
              disabled={activeState === "waiting" || activeState === "done" || activeState === "stopped"}
              className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 font-bold transition hover:opacity-85 disabled:opacity-40"
              style={{
                backgroundColor: "var(--ui-surface)",
                borderColor: "var(--ui-border)",
              }}
              title="Stop counting & archive video + counts to History"
            >
              <Square className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} /> Stop
            </button>

            {/* Step 5 seconds back or forward */}
            <div className="inline-flex items-center gap-1">
              {[-SKIP_S, SKIP_S].map((delta) => (
                <button
                  key={delta}
                  onClick={() => skip(delta)}
                  disabled={activeState === "waiting" || activeState === "queued" || activeState === "failed"}
                  className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 font-bold transition hover:border-[#FFD600] disabled:opacity-40"
                  style={{ backgroundColor: "var(--ui-surface)", borderColor: "var(--ui-border)" }}
                  title={
                    delta < 0
                      ? `Back ${SKIP_S} seconds: picture and counts of that moment`
                      : `Forward ${SKIP_S} seconds: all vehicles in between are counted`
                  }
                >
                  {delta < 0 && <Rewind className="h-3.5 w-3.5" />}
                  {delta < 0 ? "−" : "+"}
                  {SKIP_S}s
                  {delta > 0 && <FastForward className="h-3.5 w-3.5" />}
                </button>
              ))}
            </div>

            {/* Direct Speed Selector Buttons */}
            <div
              className="ml-1 flex items-center rounded-lg border p-0.5"
              style={{
                backgroundColor: "var(--ui-surface)",
                borderColor: "var(--ui-border)",
              }}
            >
              {SPEED_OPTIONS.filter((sp) => !recording.record || sp.val > 0).map((sp) => {
                const isSel = activeSpeed === sp.val;
                return (
                  <button
                    key={sp.label}
                    onClick={() =>
                      recording.record ? recording.setSpeed(sp.val) : chooseSpeed(sp.val)
                    }
                    className="rounded-md px-2 py-1 font-mono text-[11px] font-black transition"
                    style={{
                      backgroundColor: isSel ? "var(--ui-accent)" : "transparent",
                      color: isSel ? "#000000" : "var(--ui-text)",
                    }}
                    title={`${recording.record ? "Play" : "Play and count"} at ${sp.label === "MAX" ? "full speed" : sp.label}`}
                  >
                    {sp.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex w-full flex-wrap items-center gap-1.5 sm:w-auto">
            <button
              onClick={() => onEditLine(video.no)}
              className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg border-2 px-2.5 py-2 font-black transition hover:opacity-90 sm:flex-initial sm:py-1.5"
              style={{
                backgroundColor: "#000000",
                borderColor: "var(--ui-accent)",
                color: "var(--ui-accent)",
              }}
            >
              <Edit3 className="h-3.5 w-3.5" /> {lineMovements.length > 0 ? "Movement lines" : "Line / Gates (O–D)"}
            </button>

            {video.last_history_id && (
              <button
                onClick={() => onOpenHistoryReplay(video.last_history_id!)}
                className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg px-2.5 py-2 font-black text-black transition hover:opacity-90 sm:flex-initial sm:py-1.5"
                style={{ backgroundColor: "var(--ui-accent)" }}
              >
                <History className="h-3.5 w-3.5" /> Watch History Replay
              </button>
            )}
          </div>
        </div>

        {/* Per-Video Direction Mode Quick Selector + Clock / Speed Rate */}
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          {isJunction ? (
            <span className="font-black uppercase" style={{ color: "var(--ui-accent)" }}>
              Turning movements of this camera
            </span>
          ) : (syncMeta?.gates_count ?? video.gates?.length ?? 0) > 0 ? (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-black uppercase" style={{ color: "var(--ui-accent)" }}>
                4-Way O–D Active:
              </span>
              {(
                [
                  { label: "INBOUND", color: "#22C55E" },
                  { label: "OUTBOUND", color: "#F97316" },
                  { label: "INTERNAL", color: "#3B82F6" },
                  { label: "EXTERNAL", color: "#A855F7" },
                ] as const
              ).map((b) => (
                <span
                  key={b.label}
                  className="inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[10px] font-black"
                  style={{
                    borderColor: b.color,
                    color: b.color,
                    backgroundColor: "#0A0A0A",
                  }}
                >
                  <span className="h-2 w-2 rounded-full" style={{ backgroundColor: b.color }} />
                  {b.label}
                </span>
              ))}
            </div>
          ) : (
            <div className="flex items-center gap-1.5">
              <span className="font-bold" style={{ color: "var(--ui-muted)" }}>
                Direction:
              </span>
              {(
                [
                  { id: "both", label: "BOTH" },
                  { id: "inbound", label: "INBOUND ONLY" },
                  { id: "outbound", label: "OUTBOUND ONLY" },
                ] as const
              ).map((m) => {
                const active = activeMode === m.id;
                return (
                  <button
                    key={m.id}
                    onClick={() => handleModeSwitch(m.id)}
                    className="rounded-md border px-2 py-0.5 text-[11px] font-black transition"
                    style={{
                      backgroundColor: active ? "var(--ui-accent)" : "var(--ui-surface-alt)",
                      borderColor: active ? "var(--ui-accent)" : "var(--ui-border)",
                      color: active ? "#000000" : "var(--ui-text)",
                    }}
                  >
                    {m.label}
                  </button>
                );
              })}
            </div>
          )}

          <div className="font-mono text-xs" style={{ color: "var(--ui-muted)" }}>
            Clock <b style={{ color: "var(--ui-text)" }}>{activeClock}</b> ·{" "}
            <b style={{ color: "var(--ui-accent)" }}>{activePct.toFixed(1)}%</b>
            {activeState === "running" &&
              (activeSpeed > 0 && (activeRate === activeSpeed || clickedSpeed !== null)
                ? ` · ${activeSpeed}× speed`
                : ` · ${activeRate.toFixed(2)}× RT${activeSpeed > 0 ? ` (${activeSpeed}× not reached, GPU busy)` : ""}`)}
          </div>
        </div>

        {/* Frame-Synchronized Zero-Delay Counts: All 4 O-D Rows (when Arm Gates active) OR 2-Way Rows */}
        {(syncMeta?.gates_count ?? video.gates?.length ?? 0) > 0 ? (
          (() => {
            const od = odCounts;
            const rowTotal = (bucket?: Record<string, number>) => {
              if (!bucket) return 0;
              if (typeof bucket.Total === "number") return bucket.Total;
              return visibleCats.reduce((acc, c) => acc + (bucket[c] || 0), 0);
            };
            const sumOf = (buckets: (Record<string, number> | undefined)[]) =>
              Object.fromEntries(visibleCats.map((c) => [c, buckets.reduce((n, b) => n + (b?.[c] || 0), 0)]));
            const allRows = [
              { key: "inbound", label: "INBOUND", color: "#22C55E", data: od?.inbound || countsIn },
              { key: "outbound", label: "OUTBOUND", color: "#F97316", data: od?.outbound || countsOut },
              { key: "internal", label: "INTERNAL", color: "#3B82F6", data: od?.internal },
              { key: "external", label: "EXTERNAL", color: "#A855F7", data: od?.external },
            ] as const;
            const odRows = isJunction
              ? [{ key: "all", label: "VEHICLES", color: "var(--ui-accent)", data: sumOf(allRows.map((r) => r.data)) }]
              : allRows;

            return (
              <div className="space-y-1.5">
                {isJunction && movements.length > 0 && (
                  <div className="flex flex-wrap gap-1.5" aria-label="Vehicles per movement">
                    {movements.map(([id, count]) => (
                      <span
                        key={id}
                        className="rounded-lg border-2 px-3 py-1 text-sm font-black"
                        style={{ backgroundColor: "var(--ui-surface-alt)", borderColor: lineColors[id] || "var(--ui-accent)" }}
                      >
                        <span style={{ color: lineColors[id] || "var(--ui-accent)" }}>{id}</span>{" "}
                        <span className="font-mono tabular-nums">{count}</span>
                      </span>
                    ))}
                  </div>
                )}
                {odRows.map((row) => (
                  <div
                    key={row.key}
                    className="flex flex-wrap items-center gap-1.5 rounded-lg border p-2 text-[11px] sm:rounded-none sm:border-0 sm:p-0 sm:text-xs"
                    style={{ borderColor: "var(--ui-border)" }}
                  >
                    <span
                      className="min-w-[78px] rounded px-2 py-0.5 text-center text-[10px] font-black text-black sm:min-w-[84px] sm:text-[11px]"
                      style={{ backgroundColor: row.color }}
                    >
                      {row.label}
                    </span>
                    {visibleCats.map((cat) => {
                      const lbl = config.categoryLabels[cat] || status.labels?.[cat] || cat;
                      return (
                        <span
                          key={cat}
                          className="rounded-md border px-2 py-0.5 font-bold"
                          style={{
                            backgroundColor: "var(--ui-surface-alt)",
                            borderColor: "var(--ui-border)",
                          }}
                        >
                          {lbl}: <b style={{ color: row.color }}>{row.data?.[cat] || 0}</b>
                        </span>
                      );
                    })}
                    <span
                      className="rounded-md border-2 px-2.5 py-0.5 font-black"
                      style={{
                        borderColor: row.color,
                        backgroundColor: "var(--ui-surface-alt)",
                      }}
                    >
                      Total: {rowTotal(row.data)}
                    </span>
                  </div>
                ))}

                {!isJunction && movements.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 pt-0.5 font-mono text-[10px] text-neutral-300">
                    <span className="font-bold uppercase text-[#FFD600]">Movements:</span>
                    {movements.map(([mid, cnt]) => (
                      <span key={mid} className="rounded border border-neutral-700 bg-black/50 px-1.5 py-0.5">
                        {mid}: <b className="text-[#FFD600]">{cnt}</b>
                      </span>
                    ))}
                  </div>
                )}
              </div>
            );
          })()
        ) : (
          <div className="space-y-1.5">
            {(activeMode === "both" || activeMode === "inbound") && (
              <div className="flex flex-wrap items-center gap-1.5 text-xs">
                <span
                  className="rounded px-2 py-0.5 text-[11px] font-black text-black"
                  style={{ backgroundColor: "var(--ui-accent)" }}
                >
                  {inLabel}
                </span>
                {visibleCats.map((cat) => {
                  const lbl = config.categoryLabels[cat] || status.labels?.[cat] || cat;
                  return (
                    <span
                      key={cat}
                      className="rounded-md border px-2 py-0.5 font-bold"
                      style={{
                        backgroundColor: "var(--ui-surface-alt)",
                        borderColor: "var(--ui-border)",
                      }}
                    >
                      {lbl}: <b style={{ color: "var(--ui-accent)" }}>{countsIn?.[cat] || 0}</b>
                    </span>
                  );
                })}
                <span
                  className="rounded-md border-2 px-2.5 py-0.5 font-black"
                  style={{
                    borderColor: "var(--ui-accent)",
                    backgroundColor: "var(--ui-surface-alt)",
                  }}
                >
                  Total: {countsIn?.Total || 0}
                </span>
              </div>
            )}

            {(activeMode === "both" || activeMode === "outbound") && (
              <div className="flex flex-wrap items-center gap-1.5 text-xs">
                <span
                  className="rounded border px-2 py-0.5 text-[11px] font-black"
                  style={{
                    backgroundColor: "var(--ui-surface-alt)",
                    borderColor: "var(--ui-text)",
                  }}
                >
                  {outLabel}
                </span>
                {visibleCats.map((cat) => {
                  const lbl = config.categoryLabels[cat] || status.labels?.[cat] || cat;
                  return (
                    <span
                      key={cat}
                      className="rounded-md border px-2 py-0.5 font-bold"
                      style={{
                        backgroundColor: "var(--ui-surface-alt)",
                        borderColor: "var(--ui-border)",
                      }}
                    >
                      {lbl}: <b>{countsOut?.[cat] || 0}</b>
                    </span>
                  );
                })}
                <span
                  className="rounded-md border px-2.5 py-0.5 font-black"
                  style={{
                    borderColor: "var(--ui-text)",
                    backgroundColor: "var(--ui-surface-alt)",
                  }}
                >
                  Total: {countsOut?.Total || 0}
                </span>
              </div>
            )}
          </div>
        )}

        {/* File Downloads & Collapsible 15-Min Interval Matrix */}
        {(video.files.length > 0 || hasDaySheet) && (
          <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
            {video.files.map((f) => {
              const stem = (video.name || `video_${video.no}`).replace(/\.(mp4|mkv|avi|mov|webm|m4v)$/i, "");
              const dlName =
                f.download_name ||
                (f.label === "CSV"
                  ? `${stem}.csv`
                  : f.label === "TXT"
                  ? `${stem}.txt`
                  : f.label === "Events"
                  ? `${stem}_events.csv`
                  : f.label === "O-D CSV"
                  ? `${stem}_od_counts.csv`
                  : f.label === "MP4 Video"
                  ? `${stem}.mp4`
                  : f.file);
              return (
                <a
                  key={f.file}
                  href={buildMediaUrl(
                    config.backendUrl,
                    `/api/download/${encodeURIComponent(f.file)}`
                  )}
                  download={dlName}
                  title={`Download ${dlName}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-bold transition hover:border-[#FFD600]"
                  style={{
                    backgroundColor: "var(--ui-surface-alt)",
                    borderColor: "var(--ui-border)",
                  }}
                >
                  <Download className="h-3 w-3" style={{ color: "var(--ui-accent)" }} />
                  {f.label}
                </a>
              );
            })}
            {hasDaySheet &&
              (["Weekday", "Weekend"] as const).map((kind) => (
                <a
                  key={kind}
                  href={placeSheetUrl(
                    config.backendUrl,
                    video.place_code!,
                    kind,
                    video.name.match(/\d{4}-\d\d-\d\d/)?.[0]
                  )}
                  title={`${video.place_code} data entry sheet (${kind.toLowerCase()} format): the whole day, ${
                    isJunction || isCordon ? "all cameras" : "both directions"
                  }. Empty form when there are no ${kind.toLowerCase()} videos.`}
                  className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-black text-black"
                  style={{ backgroundColor: "var(--ui-accent)" }}
                >
                  <Download className="h-3 w-3" /> {video.place_code} {kind} CSV
                </a>
              ))}
          </div>
        )}

        <div
          className="rounded-xl border"
          style={{
            backgroundColor: "var(--ui-surface-alt)",
            borderColor: "var(--ui-border)",
          }}
        >
          <button
            onClick={() => setShowIntervals((s) => !s)}
            className="flex w-full items-center justify-between px-3 py-2 text-xs font-bold"
          >
            <span>
              {status.interval_min || 15}-Minute Interval Summary ({video.intervals.length} rows)
            </span>
            {showIntervals ? (
              <ChevronUp className="h-4 w-4" style={{ color: "var(--ui-accent)" }} />
            ) : (
              <ChevronDown className="h-4 w-4" style={{ color: "var(--ui-accent)" }} />
            )}
          </button>

          {showIntervals && (
            <div
              className="overflow-x-auto border-t px-3 pb-3 pt-2"
              style={{ borderColor: "var(--ui-border)" }}
            >
              {video.intervals.length === 0 ? (
                <div className="py-2 text-xs" style={{ color: "var(--ui-muted)" }}>
                  Waiting for counted vehicle crossings...
                </div>
              ) : (
                <table className="w-full min-w-[560px] border-collapse whitespace-nowrap text-xs">
                  <thead>
                    <tr
                      className="border-b font-black"
                      style={{
                        borderColor: "var(--ui-border)",
                        color: "var(--ui-accent)",
                      }}
                    >
                      <th className="py-1.5 pr-2 text-left">From</th>
                      <th className="py-1.5 pr-2 text-left">To</th>
                      <th className="py-1.5 pr-2 text-left">Direction</th>
                      {visibleCats.map((c) => (
                        <th key={c} className="px-1.5 py-1.5 text-right">
                          {config.categoryLabels[c] || status.labels?.[c] || c}
                        </th>
                      ))}
                      <th className="py-1.5 pl-2 text-right">Total</th>
                    </tr>
                  </thead>
                  <tbody>
                    {video.intervals.map((row, idx) => (
                      <tr
                        key={idx}
                        className="border-b last:border-b-0"
                        style={{ borderColor: "var(--ui-border)" }}
                      >
                        <td className="py-1.5 pr-2 font-mono">{row.from}</td>
                        <td className="py-1.5 pr-2 font-mono">{row.to}</td>
                        <td className="py-1.5 pr-2 font-semibold">{row.direction}</td>
                        {visibleCats.map((c) => (
                          <td key={c} className="px-1.5 py-1.5 text-right font-mono">
                            {row[c] ?? 0}
                          </td>
                        ))}
                        <td
                          className="py-1.5 pl-2 text-right font-mono font-black"
                          style={{ color: "var(--ui-accent)" }}
                        >
                          {row.Total ?? 0}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}
        </div>
      </div>
    </article>
  );
}
