import { SyntheticEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { fetchHistoryDetail } from "@/lib/api";
import { clockAt, countEventsUpTo, momentTable } from "@/lib/replay";
import { HistoryRecord } from "@/types/pipeline";

/** Plays the saved recording of a finished video inside its card, with the counts of the shown moment. */
export function useRecording(backendUrl: string, historyId: string | null | undefined, onError: (msg: string) => void) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [record, setRecord] = useState<HistoryRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [sec, setSec] = useState(0);
  const [duration, setDuration] = useState(0);
  const [speed, setSpeedState] = useState(1);
  const startAt = useRef<"start" | "end">("start");

  const close = useCallback(() => {
    setRecord(null);
    setPlaying(false);
    setSec(0);
    setDuration(0);
  }, []);

  // another run of this video has its own recording
  useEffect(() => close, [historyId, backendUrl, close]);

  const open = useCallback(
    async (from: "start" | "end") => {
      if (!historyId) return;
      startAt.current = from;
      setLoading(true);
      try {
        const detail = await fetchHistoryDetail(backendUrl, historyId);
        if (!detail.has_video) throw new Error("This run has counts only, its recording was not kept.");
        setRecord(detail);
      } catch (err: unknown) {
        onError(err instanceof Error ? err.message : "Could not open the recording");
      } finally {
        setLoading(false);
      }
    },
    [backendUrl, historyId, onError]
  );

  // The player itself reports its position only a few times per second
  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => videoRef.current && setSec(videoRef.current.currentTime), 80);
    return () => window.clearInterval(timer);
  }, [playing]);

  const table = useMemo(() => momentTable(record?.events || []), [record]);
  // All movements of the video from the beginning, with 0 until the first vehicle
  const noMovements = useMemo(() => Object.fromEntries(Object.keys(table.movements[table.movements.length - 1]).map((id) => [id, 0])), [table]);
  const idx = record ? countEventsUpTo(record.events || [], sec) : 0;

  const seek = (to: number) => {
    const vid = videoRef.current;
    if (!vid) return;
    vid.currentTime = Math.max(0, Math.min(duration || record?.duration_s || 0, to));
    setSec(vid.currentTime);
  };

  const setSpeed = (next: number) => {
    setSpeedState(next);
    if (videoRef.current) videoRef.current.playbackRate = next;
  };

  const togglePlay = () => {
    const vid = videoRef.current;
    if (!vid) return;
    if (vid.paused) vid.play().catch(() => {});
    else vid.pause();
  };

  const videoProps = {
    ref: videoRef,
    playsInline: true,
    muted: true,
    preload: "auto" as const,
    onPlay: () => setPlaying(true),
    onPause: () => setPlaying(false),
    onTimeUpdate: (e: SyntheticEvent<HTMLVideoElement>) => setSec(e.currentTarget.currentTime),
    onLoadedMetadata: (e: SyntheticEvent<HTMLVideoElement>) => {
      const vid = e.currentTarget;
      const length = Number.isFinite(vid.duration) ? vid.duration : 0;
      setDuration(length);
      vid.playbackRate = speed;
      if (startAt.current === "end" && length > 5) vid.currentTime = length - 5;
      vid.play().catch(() => {});
    },
  };

  return {
    record,
    loading,
    playing,
    sec,
    duration: duration || record?.duration_s || 0,
    speed,
    countsIn: table.in[idx],
    countsOut: table.out[idx],
    odCounts: { inbound: table.in[idx], outbound: table.out[idx], internal: table.internal[idx], external: table.external[idx] },
    movementCounts: { ...noMovements, ...table.movements[idx] },
    clock: record ? clockAt(record.events || [], sec) : null,
    open,
    close,
    seek,
    setSpeed,
    togglePlay,
    videoProps,
  };
}
