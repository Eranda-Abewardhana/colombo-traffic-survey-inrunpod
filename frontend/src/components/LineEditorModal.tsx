"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Loader2,
  MousePointerClick,
  Play,
  RotateCcw,
  Save,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import {
  buildMediaUrl,
  fetchLineConfig,
  saveLineConfig,
  triggerAutoDetectLine,
} from "@/lib/api";
import { CountMode, LineInfo, UICustomizationConfig } from "@/types/pipeline";

interface LineEditorModalProps {
  videoNo: number | null;
  videoName?: string;
  inboundLabel: string;
  outboundLabel: string;
  config: UICustomizationConfig;
  onClose: () => void;
  onSaved: () => void;
}

export default function LineEditorModal({
  videoNo,
  videoName,
  inboundLabel,
  outboundLabel,
  config,
  onClose,
  onSaved,
}: LineEditorModalProps) {
  const [info, setInfo] = useState<LineInfo | null>(null);
  const [points, setPoints] = useState<[number, number][]>([]);
  const [inbound, setInbound] = useState<"left" | "right" | "up" | "down">("left");
  const [countMode, setCountMode] = useState<CountMode>("both");
  const [redrawMode, setRedrawMode] = useState(false);
  const [dragIdx, setDragIdx] = useState<number | null>(null);
  const [imgDim, setImgDim] = useState<{ w: number; h: number }>({ w: 1280, h: 720 });
  const [msg, setMsg] = useState("Loading reference camera frame...");
  const [detecting, setDetecting] = useState(false);
  const [saving, setSaving] = useState(false);
  const svgRef = useRef<SVGSVGElement | null>(null);

  useEffect(() => {
    if (videoNo === null) return;
    let cancelled = false;
    setMsg(`Loading Video ${videoNo} yellow counting line boundary...`);
    fetchLineConfig(config.backendUrl, videoNo)
      .then((data) => {
        if (cancelled) return;
        setInfo(data);
        setPoints(data.line.map((p) => [p[0], p[1]]));
        setInbound(data.inbound);
        setCountMode(data.count_mode || "both");
        setRedrawMode(false);
        setMsg(
          `Source: ${data.source || "auto-detected"}. Drag yellow handles to reposition, or click 'Redraw New Line' to place new points.`
        );
      })
      .catch((err) => {
        if (!cancelled) setMsg(`Failed to load line: ${err.message}`);
      });
    return () => {
      cancelled = true;
    };
  }, [videoNo, config.backendUrl]);

  if (videoNo === null) return null;

  const cleanFrameUrl = buildMediaUrl(
    config.backendUrl,
    `/api/clean/${videoNo}.jpg?t=${videoNo}`
  );

  const getNormCoords = (clientX: number, clientY: number): [number, number] | null => {
    const svg = svgRef.current;
    if (!svg) return null;
    const rect = svg.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    return [
      Math.max(0.005, Math.min(0.995, (clientX - rect.left) / rect.width)),
      Math.max(0.005, Math.min(0.995, (clientY - rect.top) / rect.height)),
    ];
  };

  const handleSvgPointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    if (dragIdx !== null) return;
    const pt = getNormCoords(e.clientX, e.clientY);
    if (!pt) return;
    if (redrawMode) {
      setPoints([pt]);
      setRedrawMode(false);
    } else {
      setPoints((prev) => [...prev, pt]);
    }
  };

  const handleSvgPointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    if (dragIdx === null) return;
    const pt = getNormCoords(e.clientX, e.clientY);
    if (!pt) return;
    setPoints((prev) => prev.map((old, idx) => (idx === dragIdx ? pt : old)));
  };

  const handleSvgPointerUp = () => {
    if (dragIdx !== null) {
      setDragIdx(null);
    }
  };

  const handleAutoDetect = async () => {
    if (info?.auto && !detecting) {
      setPoints(info.auto.map((p) => [p[0], p[1]]));
      if (info.auto_inbound) setInbound(info.auto_inbound);
      setRedrawMode(false);
      setMsg("Restored auto-detected yellow counting boundary.");
      return;
    }
    setDetecting(true);
    setMsg("Analyzing road vehicle motion tracks on GPU to detect optimal yellow line...");
    try {
      const res = await triggerAutoDetectLine(
        config.backendUrl,
        config.authPinOrToken,
        videoNo
      );
      setPoints(res.line.map((p) => [p[0], p[1]]));
      setInbound(res.inbound);
      setMsg("Auto-detected yellow counting boundary from vehicle tracks!");
    } catch (err: unknown) {
      setMsg(err instanceof Error ? err.message : "Auto-detect failed");
    } finally {
      setDetecting(false);
    }
  };

  const fitAxisToLine = (
    pts: [number, number][],
    want: "left" | "right" | "up" | "down"
  ): "left" | "right" | "up" | "down" => {
    if (pts.length < 2) return want;
    const dx = (pts[pts.length - 1][0] - pts[0][0]) * imgDim.w;
    const dy = (pts[pts.length - 1][1] - pts[0][1]) * imgDim.h;
    const len = Math.hypot(dx, dy);
    if (len < 1) return want;
    // Normal vector to line chord
    const nx = -dy / len;
    const ny = dx / len;
    const vecs: Record<"left" | "right" | "up" | "down", [number, number]> = {
      left: [-1, 0],
      right: [1, 0],
      up: [0, -1],
      down: [0, 1],
    };
    const [wx, wy] = vecs[want];
    if (Math.abs(nx * wx + ny * wy) >= 0.25) return want;
    // Pick the axis closest to the perpendicular normal (preserving general side)
    if (Math.abs(ny) >= Math.abs(nx)) {
      return want === "left" || want === "up" ? "up" : "down";
    }
    return want === "up" || want === "left" ? "left" : "right";
  };

  const handleSave = async (autoStart: boolean) => {
    if (points.length < 2) {
      setMsg("Place at least 2 yellow anchor points across the road.");
      return;
    }
    const safeInbound = fitAxisToLine(points, inbound);
    if (safeInbound !== inbound) {
      setInbound(safeInbound);
    }
    setSaving(true);
    try {
      await saveLineConfig(
        config.backendUrl,
        config.authPinOrToken,
        videoNo,
        points,
        safeInbound,
        countMode,
        autoStart
      );
      onSaved();
      onClose();
    } catch (err: unknown) {
      setMsg(err instanceof Error ? err.message : "Failed to save yellow line");
    } finally {
      setSaving(false);
    }
  };

  const W = imgDim.w;
  const H = imgDim.h;
  const pxPoints = points.map(([x, y]) => [x * W, y * H] as [number, number]);

  const arrows: { mx: number; my: number; tx: number; ty: number; label: string }[] = [];
  if (pxPoints.length >= 2) {
    const a = pxPoints[0];
    const b = pxPoints[pxPoints.length - 1];
    const want = {
      left: [-1, 0],
      right: [1, 0],
      up: [0, -1],
      down: [0, 1],
    }[inbound];
    const nx = a[1] - b[1];
    const ny = b[0] - a[0];
    const norm = Math.hypot(nx, ny) || 1;
    const baseSign = nx * want[0] + ny * want[1] < 0 ? -1 : 1;
    const mx = (a[0] + b[0]) / 2;
    const my = (a[1] + b[1]) / 2;

    if (countMode === "both" || countMode === "inbound") {
      const scale = (baseSign * H * 0.1) / norm;
      arrows.push({
        mx,
        my,
        tx: mx + nx * scale,
        ty: my + ny * scale,
        label: inboundLabel,
      });
    }
    if (countMode === "both" || countMode === "outbound") {
      const scale = (-baseSign * H * 0.1) / norm;
      arrows.push({
        mx,
        my,
        tx: mx + nx * scale,
        ty: my + ny * scale,
        label: outboundLabel,
      });
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-3 backdrop-blur-sm sm:p-5">
      <div
        className="flex max-h-[95vh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl border-2 shadow-2xl"
        style={{
          backgroundColor: "#0A0A0A",
          borderColor: "#FFD600",
          color: "#FFFFFF",
        }}
      >
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-800 px-5 py-3.5">
          <div>
            <h3 className="text-sm font-black uppercase tracking-wide text-[#FFD600]">
              Yellow Counting Line Boundary & Direction — Video {videoNo}{" "}
              {videoName ? `(${videoName})` : ""}
            </h3>
            <p className="text-xs text-neutral-300">{msg}</p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg border border-neutral-700 p-1.5 text-white transition hover:border-[#FFD600] hover:text-[#FFD600]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Controls Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2.5 border-b border-neutral-800 bg-[#121212] px-5 py-3 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            {/* Direction Mode Pills */}
            {(
              [
                { id: "both", label: "Both Directions" },
                { id: "inbound", label: "Inbound Only" },
                { id: "outbound", label: "Outbound Only" },
              ] as const
            ).map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setCountMode(m.id)}
                className="rounded-lg border px-2.5 py-1.5 font-black transition"
                style={{
                  backgroundColor: countMode === m.id ? "#FFD600" : "#1A1A1A",
                  borderColor: countMode === m.id ? "#FFD600" : "#333333",
                  color: countMode === m.id ? "#000000" : "#FFFFFF",
                }}
              >
                {m.label}
              </button>
            ))}

            <label className="ml-1 flex items-center gap-1.5 font-bold">
              <span className="text-neutral-400">Inbound Axis:</span>
              <select
                value={inbound}
                onChange={(e) =>
                  setInbound(e.target.value as "left" | "right" | "up" | "down")
                }
                className="rounded-lg border border-neutral-700 bg-black px-2 py-1.5 font-bold text-[#FFD600] outline-none"
              >
                <option value="left">Left</option>
                <option value="right">Right</option>
                <option value="up">Up</option>
                <option value="down">Down</option>
              </select>
            </label>

            <button
              type="button"
              onClick={() => setRedrawMode(true)}
              className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 font-bold transition"
              style={{
                backgroundColor: redrawMode ? "#FFD600" : "#1A1A1A",
                borderColor: "#FFD600",
                color: redrawMode ? "#000000" : "#FFD600",
              }}
            >
              <MousePointerClick className="h-3.5 w-3.5" /> Redraw Line
            </button>

            <button
              type="button"
              onClick={() => setPoints((p) => p.slice(0, -1))}
              className="inline-flex items-center gap-1 rounded-lg border border-neutral-700 bg-[#1A1A1A] px-2.5 py-1.5 font-bold text-white hover:border-white"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Undo
            </button>

            <button
              type="button"
              onClick={() => setPoints([])}
              className="inline-flex items-center gap-1 rounded-lg border border-neutral-700 bg-[#1A1A1A] px-2.5 py-1.5 font-bold text-white hover:border-white"
            >
              <Trash2 className="h-3.5 w-3.5" /> Clear
            </button>

            <button
              type="button"
              disabled={detecting}
              onClick={handleAutoDetect}
              className="inline-flex items-center gap-1 rounded-lg border border-[#FFD600] bg-black px-2.5 py-1.5 font-bold text-[#FFD600] hover:bg-[#FFD600] hover:text-black"
            >
              {detecting ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="h-3.5 w-3.5" />
              )}
              Auto-Detect Yellow Line
            </button>
          </div>

          <div className="flex items-center gap-2">
            <button
              disabled={saving}
              onClick={() => handleSave(false)}
              className="inline-flex items-center gap-1.5 rounded-lg border-2 border-[#FFD600] bg-black px-3.5 py-1.5 font-black text-[#FFD600] transition hover:bg-neutral-900 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" /> Save Position
            </button>

            <button
              disabled={saving}
              onClick={() => handleSave(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#FFD600] px-4 py-1.5 font-black text-black shadow transition hover:opacity-90 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5 fill-black" />
              {saving ? "Saving..." : "Save & Start Counting"}
            </button>
          </div>
        </div>

        {/* Interactive Drag & Click SVG Canvas */}
        <div className="overflow-auto bg-black p-4 text-center">
          <div className="relative inline-block select-none">
            <img
              src={cleanFrameUrl}
              alt={`Video ${videoNo} frame`}
              className="block max-h-[68vh] max-w-full pointer-events-none"
              onLoad={(e) => {
                const el = e.currentTarget;
                if (el.naturalWidth && el.naturalHeight) {
                  setImgDim({ w: el.naturalWidth, h: el.naturalHeight });
                }
              }}
            />
            <svg
              ref={svgRef}
              viewBox={`0 0 ${W} ${H}`}
              onPointerDown={handleSvgPointerDown}
              onPointerMove={handleSvgPointerMove}
              onPointerUp={handleSvgPointerUp}
              onPointerLeave={handleSvgPointerUp}
              className="absolute inset-0 h-full w-full cursor-crosshair touch-none"
            >
              {pxPoints.length >= 2 && (
                <>
                  <polyline
                    points={pxPoints.map((p) => p.join(",")).join(" ")}
                    fill="none"
                    stroke="#000000"
                    strokeWidth={Math.max(6, W / 160)}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                  <polyline
                    points={pxPoints.map((p) => p.join(",")).join(" ")}
                    fill="none"
                    stroke="#FFD600"
                    strokeWidth={Math.max(3.5, W / 250)}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </>
              )}

              {arrows.map((ar, idx) => (
                <g key={idx}>
                  <line
                    x1={ar.mx}
                    y1={ar.my}
                    x2={ar.tx}
                    y2={ar.ty}
                    stroke="#000000"
                    strokeWidth={Math.max(6, W / 170)}
                  />
                  <line
                    x1={ar.mx}
                    y1={ar.my}
                    x2={ar.tx}
                    y2={ar.ty}
                    stroke="#FFD600"
                    strokeWidth={Math.max(3.2, W / 260)}
                  />
                  <circle
                    cx={ar.tx}
                    cy={ar.ty}
                    r={Math.max(5, W / 180)}
                    fill="#FFD600"
                    stroke="#000000"
                    strokeWidth={2}
                  />
                  <text
                    x={ar.tx + 12}
                    y={ar.ty + 6}
                    fill="#FFD600"
                    stroke="#000000"
                    strokeWidth={5}
                    paintOrder="stroke"
                    fontSize={Math.max(20, W / 46)}
                    fontWeight="900"
                  >
                    {ar.label}
                  </text>
                </g>
              ))}

              {/* Draggable Yellow Anchor Handles */}
              {pxPoints.map((p, idx) => (
                <circle
                  key={idx}
                  cx={p[0]}
                  cy={p[1]}
                  r={Math.max(8, W / 105)}
                  fill="#FFD600"
                  stroke="#000000"
                  strokeWidth={3}
                  className="cursor-grab active:cursor-grabbing"
                  onPointerDown={(e) => {
                    e.stopPropagation();
                    (e.currentTarget as SVGCircleElement).setPointerCapture(e.pointerId);
                    setDragIdx(idx);
                  }}
                />
              ))}
            </svg>
          </div>
        </div>
      </div>
    </div>
  );
}
