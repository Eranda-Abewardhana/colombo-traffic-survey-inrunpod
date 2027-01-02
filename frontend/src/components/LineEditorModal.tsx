"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  GitBranch,
  Loader2,
  MousePointerClick,
  Play,
  RotateCcw,
  Save,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import MovementLinesEditor, { hasMovementLines } from "@/components/MovementLinesEditor";
import {
  buildMediaUrl,
  clearGatesConfig,
  fetchGatesConfig,
  fetchLineConfig,
  saveGatesConfig,
  saveLineConfig,
  triggerAutoDetectLine,
} from "@/lib/api";
import {
  ArmGate,
  CountMode,
  GatesInfo,
  LineInfo,
  UICustomizationConfig,
} from "@/types/pipeline";

interface LineEditorModalProps {
  videoNo: number | null;
  videoName?: string;
  inboundLabel: string;
  outboundLabel: string;
  config: UICustomizationConfig;
  onClose: () => void;
  onSaved: () => void;
}

const ARM_COLORS: Record<string, string> = {
  A: "#38BDF8", // Sky Blue
  B: "#22C55E", // Green
  C: "#FFD600", // Yellow
  D: "#F97316", // Orange
  E: "#A855F7", // Purple
};

type Way = "in" | "out";
type Pt = [number, number];
const LINE_COLORS: Record<Way, string> = { in: "#22C55E", out: "#F97316" };
const OPPOSITE = { left: "right", right: "left", up: "down", down: "up" } as const;
const AXIS = { left: [-1, 0], right: [1, 0], up: [0, -1], down: [0, 1] } as const;

const MOVEMENT_BADGE_COLORS: Record<string, string> = {
  inbound: "#22C55E",
  outbound: "#F97316",
  internal: "#3B82F6",
  external: "#A855F7",
};

function getArmVisualRole(
  arm: string,
  gatesInfo: GatesInfo | null
): { roleTag: string; color: string; arrowDir: "inward" | "outward" | "both" } {
  const aUp = arm.toUpperCase();
  if (!gatesInfo) {
    return { roleTag: "", color: ARM_COLORS[aUp] || "#FFD600", arrowDir: "inward" };
  }
  const entryOnly = (gatesInfo.entry_only_arms || []).includes(aUp);
  const exitOnly = (gatesInfo.exit_only_arms || []).includes(aUp);
  const odMvs = gatesInfo.od_movements || {};
  const exitsHere: { id: string; type: string }[] = [];
  const entersHere: { id: string; type: string }[] = [];
  Object.entries(odMvs).forEach(([pair, mv]) => {
    const [oArm, dArm] = pair.split("->");
    if (dArm?.trim().toUpperCase() === aUp) exitsHere.push(mv);
    if (oArm?.trim().toUpperCase() === aUp) entersHere.push(mv);
  });
  const shortMap: Record<string, string> = {
    inbound: "IN",
    outbound: "OUT",
    internal: "INT",
    external: "EXT",
  };
  if (exitOnly || (exitsHere.length > 0 && entersHere.length === 0 && !entryOnly)) {
    const types = Array.from(new Set(exitsHere.map((m) => m.type)));
    const ids = exitsHere
      .slice(0, 3)
      .map((m) => m.id)
      .join("/");
    if (types.length === 1) {
      const mtype = types[0];
      return {
        roleTag: `${mtype.toUpperCase()} ${ids}`.trim(),
        color: MOVEMENT_BADGE_COLORS[mtype] || "#FFD600",
        arrowDir: "outward",
      };
    }
    const primary = types[0] || "inbound";
    const combo = exitsHere
      .slice(0, 3)
      .map((m) => `${m.id}(${shortMap[m.type] || m.type.toUpperCase()})`)
      .join("/");
    return {
      roleTag: `EXIT ${combo}`,
      color: MOVEMENT_BADGE_COLORS[primary] || "#FFD600",
      arrowDir: "outward",
    };
  }
  if (entryOnly || (entersHere.length > 0 && exitsHere.length === 0)) {
    const enterTypes = Array.from(new Set(entersHere.map((m) => m.type)));
    const idsStr = entersHere
      .slice(0, 3)
      .map((m) => m.id)
      .join("/");
    if (enterTypes.length === 1 && enterTypes[0] === "inbound") {
      return {
        roleTag: `INBOUND ENTRY ${idsStr}`.trim(),
        color: MOVEMENT_BADGE_COLORS.inbound,
        arrowDir: "inward",
      };
    }
    const zoneHere = gatesInfo.arm_zones?.[aUp] || "";
    if (zoneHere === "outside") {
      return {
        roleTag: `CORDON ENTRY ${idsStr}`.trim(),
        color: MOVEMENT_BADGE_COLORS.inbound,
        arrowDir: "inward",
      };
    }
    return {
      roleTag: `ENTRY ${idsStr}`.trim(),
      color: "#FFD600",
      arrowDir: "inward",
    };
  }
  if (exitsHere.length === 1 && entersHere.length === 1) {
    const exM = exitsHere[0];
    const enM = entersHere[0];
    return {
      roleTag: `${shortMap[exM.type] || "EX"} ${exM.id} / ${shortMap[enM.type] || "EN"} ${enM.id}`,
      color: MOVEMENT_BADGE_COLORS[exM.type] || "#3B82F6",
      arrowDir: "both",
    };
  }
  const zone = gatesInfo.arm_zones?.[aUp] || "";
  if (zone === "outside") {
    return {
      roleTag: "IN/OUT CORDON",
      color: MOVEMENT_BADGE_COLORS.outbound,
      arrowDir: "both",
    };
  }
  return {
    roleTag: "2-WAY",
    color: ARM_COLORS[aUp] || "#FFD600",
    arrowDir: "both",
  };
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
  const [editorMode, setEditorMode] = useState<"line" | "gates">("line");

  // Counting line state: one line for both directions, or one line per carriageway
  const [twoLines, setTwoLines] = useState(false);
  const [activeLine, setActiveLine] = useState<Way>("in");
  const [outPoints, setOutPoints] = useState<Pt[]>([]);
  // `points` is the single line, or the inbound line when there are two
  const [info, setInfo] = useState<LineInfo | null>(null);
  const [points, setPoints] = useState<[number, number][]>([]);
  const [inbound, setInbound] = useState<"left" | "right" | "up" | "down">("left");
  const [countMode, setCountMode] = useState<CountMode>("both");
  const [redrawMode, setRedrawMode] = useState(false);
  const [drag, setDrag] = useState<{ way: Way; idx: number } | null>(null);

  // Multi-Arm Gates (A/B/C/D/E -> Inbound / Outbound / Internal / External O-D) state
  const [gatesInfo, setGatesInfo] = useState<GatesInfo | null>(null);
  const [gates, setGates] = useState<ArmGate[]>([]);
  const [activeArm, setActiveArm] = useState<string>("A");
  const [gateDrag, setGateDrag] = useState<{ arm: string; ptIdx: number } | null>(null);

  const [imgDim, setImgDim] = useState<{ w: number; h: number }>({ w: 1280, h: 720 });
  const [msg, setMsg] = useState("Loading reference camera frame...");
  const [detecting, setDetecting] = useState(false);
  const [saving, setSaving] = useState(false);
  const svgRef = useRef<SVGSVGElement | null>(null);

  useEffect(() => {
    if (videoNo === null) return;
    let cancelled = false;
    setMsg(`Loading Video ${videoNo} boundaries...`);
    setGatesInfo(null);
    Promise.all([
      fetchLineConfig(config.backendUrl, videoNo),
      fetchGatesConfig(config.backendUrl, videoNo).catch(() => null),
    ])
      .then(([lineData, gData]) => {
        if (cancelled) return;
        setInfo(lineData);
        const two = lineData.lines;
        setTwoLines(Boolean(two));
        setActiveLine("in");
        setPoints((two ? two.in : lineData.line).map((p) => [p[0], p[1]]));
        setOutPoints((two?.out || []).map((p) => [p[0], p[1]]));
        setInbound(lineData.inbound);
        setCountMode(lineData.count_mode || "both");
        setRedrawMode(false);
        if (gData) {
          setGatesInfo(gData);
          setGates(gData.gates || []);
          setActiveArm(gData.arms?.[0] || "A");
          if ((gData.gates || []).length > 0) {
            setEditorMode("gates");
            setMsg(
              `Loaded ${gData.gates.length} Arm Gate(s) for ${gData.place_code}. Drag endpoints or select an Arm to redraw.`
            );
            return;
          }
        }
        setEditorMode("line");
        setMsg(
          two
            ? "Green counts inbound, orange counts outbound. Drag the handles: each line should cross its own carriageway completely, kerb included."
            : `Source: ${lineData.source || "auto-detected"}. Drag yellow handles, or switch to 'Arm Gates (O–D)' for Inbound / Outbound / Internal / External.`
        );
      })
      .catch((err) => {
        if (!cancelled) setMsg(`Failed to load boundaries: ${err.message}`);
      });
    return () => {
      cancelled = true;
    };
  }, [videoNo, config.backendUrl]);

  if (videoNo === null) return null;
  if (gatesInfo && hasMovementLines(gatesInfo.default_gates)) {
    return (
      <MovementLinesEditor
        videoNo={videoNo}
        videoName={videoName}
        info={gatesInfo}
        config={config}
        onClose={onClose}
        onSaved={onSaved}
      />
    );
  }

  const cleanFrameUrl = buildMediaUrl(
    config.backendUrl,
    `/api/clean/${videoNo}.jpg?t=${videoNo}`
  );

  const getNormCoords = (clientX: number, clientY: number): [number, number] | null => {
    const svg = svgRef.current;
    if (!svg) return null;
    const rect = svg.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    const edge = editorMode === "line" ? 0 : 0.005; // a counting line may reach the edge of the picture
    return [
      Math.max(edge, Math.min(1 - edge, (clientX - rect.left) / rect.width)),
      Math.max(edge, Math.min(1 - edge, (clientY - rect.top) / rect.height)),
    ];
  };

  const editWay: Way = twoLines ? activeLine : "in";
  const setLine = (way: Way, change: (old: Pt[]) => Pt[]) => (way === "out" ? setOutPoints : setPoints)(change);

  const switchLines = (on: boolean) => {
    if (on === twoLines) return;
    setTwoLines(on);
    setRedrawMode(false);
    setActiveLine("in");
    if (!on) {
      if (info) setPoints(info.line.map((p) => [p[0], p[1]]));
      setMsg("One yellow line counts both directions.");
      return;
    }
    const preset = info?.lines || info?.default_lines;
    if (preset) {
      setPoints(preset.in.map((p) => [p[0], p[1]]));
      setOutPoints(preset.out.map((p) => [p[0], p[1]]));
    } else if (points.length >= 2) {
      // start from the two halves of the single line: with left-hand traffic the coming vehicles are on the right
      const [a, b] = [points[0], points[points.length - 1]];
      const mid: Pt = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
      setOutPoints([a, mid]);
      setPoints([mid, b]);
    }
    setMsg("Green counts inbound, orange counts outbound. Drag each line across its own carriageway, past the kerb.");
  };

  const handleSvgPointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    const pt = getNormCoords(e.clientX, e.clientY);
    if (!pt) return;

    if (editorMode === "gates") {
      if (gateDrag !== null) return;
      const armLabel = gatesInfo?.arm_labels?.[activeArm] || "";
      setGates((prev) => {
        const existing = prev.find((g) => g.arm === activeArm);
        if (!existing) {
          return [...prev, { arm: activeArm, line: [pt], label: armLabel }];
        }
        if (existing.line.length < 2) {
          return prev.map((g) =>
            g.arm === activeArm ? { ...g, line: [...g.line, pt] } : g
          );
        }
        // Start fresh 2-point gate for this arm when clicking canvas
        return prev.map((g) =>
          g.arm === activeArm ? { ...g, line: [pt], label: armLabel } : g
        );
      });
      setMsg(
        `Gate ${activeArm}: click a second point to finish the gate line (or drag endpoints to adjust).`
      );
      return;
    }

    if (drag !== null) return;
    if (redrawMode) {
      setLine(editWay, () => [pt]);
      setRedrawMode(false);
    } else {
      setLine(editWay, (prev) => [...prev, pt]);
    }
  };

  const handleSvgPointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const pt = getNormCoords(e.clientX, e.clientY);
    if (!pt) return;

    if (editorMode === "gates" && gateDrag !== null) {
      setGates((prev) =>
        prev.map((g) =>
          g.arm === gateDrag.arm
            ? {
                ...g,
                line: g.line.map((old, idx) => (idx === gateDrag.ptIdx ? pt : old)),
              }
            : g
        )
      );
      return;
    }

    if (editorMode === "line" && drag !== null) {
      setLine(drag.way, (prev) => prev.map((old, idx) => (idx === drag.idx ? pt : old)));
    }
  };

  const handleSvgPointerUp = () => {
    if (drag !== null) setDrag(null);
    if (gateDrag !== null) setGateDrag(null);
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
    if (Math.abs(ny) >= Math.abs(nx)) {
      return want === "left" || want === "up" ? "up" : "down";
    }
    return want === "up" || want === "left" ? "left" : "right";
  };

  const handleSave = async (autoStart: boolean) => {
    if (editorMode === "gates") {
      const complete = gates.filter((g) => g.line.length >= 2);
      if (complete.length > 0 && complete.length < 2) {
        setMsg("Place at least 2 complete Arm Gates (e.g. C and D, or A/B/C/D/E) for O–D tracking.");
        return;
      }
      setSaving(true);
      try {
        if (complete.length === 0) {
          await clearGatesConfig(config.backendUrl, config.authPinOrToken, videoNo);
        } else {
          await saveGatesConfig(
            config.backendUrl,
            config.authPinOrToken,
            videoNo,
            complete,
            gatesInfo?.place_code || "C5",
            autoStart
          );
        }
        onSaved();
        onClose();
      } catch (err: unknown) {
        setMsg(err instanceof Error ? err.message : "Failed to save arm gates");
      } finally {
        setSaving(false);
      }
      return;
    }

    if (points.length < 2 || (twoLines && outPoints.length < 2)) {
      setMsg(
        twoLines
          ? "Place at least 2 points for both the inbound and the outbound line."
          : "Place at least 2 yellow anchor points across the road."
      );
      return;
    }
    const safeInbound = fitAxisToLine(points, inbound);
    if (safeInbound !== inbound) setInbound(safeInbound);
    setSaving(true);
    try {
      await saveLineConfig(
        config.backendUrl,
        config.authPinOrToken,
        videoNo,
        points,
        safeInbound,
        countMode,
        autoStart,
        twoLines ? { in: points, out: outPoints } : null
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
  const drawnLines = (twoLines ? (["in", "out"] as Way[]) : (["in"] as Way[])).map((way) => ({
    way,
    color: twoLines ? LINE_COLORS[way] : "#FFD600",
    pts: (way === "out" ? outPoints : points).map(([x, y]) => [x * W, y * H] as Pt),
  }));

  const arrows: { mx: number; my: number; tx: number; ty: number; label: string; color: string }[] = [];
  for (const { way, color, pts } of editorMode === "line" ? drawnLines : []) {
    if (pts.length < 2) continue;
    const a = pts[0];
    const b = pts[pts.length - 1];
    const want = AXIS[way === "out" ? OPPOSITE[inbound] : inbound];
    const nx = a[1] - b[1];
    const ny = b[0] - a[0];
    const norm = Math.hypot(nx, ny) || 1;
    const baseSign = nx * want[0] + ny * want[1] < 0 ? -1 : 1;
    const mx = (a[0] + b[0]) / 2;
    const my = (a[1] + b[1]) / 2;

    if (twoLines) {
      const scale = (baseSign * H * 0.1) / norm;
      if (countMode === "both" || countMode === (way === "in" ? "inbound" : "outbound")) {
        arrows.push({ mx, my, tx: mx + nx * scale, ty: my + ny * scale, label: way === "in" ? inboundLabel : outboundLabel, color });
      }
      continue;
    }
    if (countMode === "both" || countMode === "inbound") {
      const scale = (baseSign * H * 0.1) / norm;
      arrows.push({ mx, my, tx: mx + nx * scale, ty: my + ny * scale, label: inboundLabel, color });
    }
    if (countMode === "both" || countMode === "outbound") {
      const scale = (-baseSign * H * 0.1) / norm;
      arrows.push({ mx, my, tx: mx + nx * scale, ty: my + ny * scale, label: outboundLabel, color });
    }
  }

  const armList = gatesInfo?.arms || ["A", "B", "C", "D", "E"];
  const odMoves = gatesInfo?.od_movements || {};
  const movesByType: Record<string, string[]> = {
    inbound: [],
    outbound: [],
    internal: [],
    external: [],
  };
  Object.entries(odMoves).forEach(([pair, spec]) => {
    movesByType[spec.type]?.push(`${spec.id}(${pair})`);
  });

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-1.5 backdrop-blur-sm sm:p-5">
      <div
        className="flex max-h-[98dvh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl border-2 shadow-2xl sm:max-h-[95vh]"
        style={{ backgroundColor: "#0A0A0A", borderColor: "#FFD600", color: "#FFFFFF" }}
      >
        {/* Header + Mode Switcher */}
        <div className="flex flex-wrap items-center justify-between gap-2.5 border-b border-neutral-800 px-3 py-2.5 sm:gap-3 sm:px-5 sm:py-3">
          <div className="min-w-0 flex-1">
            <h3 className="break-all text-xs font-black uppercase tracking-wide text-[#FFD600] sm:truncate sm:text-sm">
              Boundary Editor — Video {videoNo} {videoName ? `(${videoName})` : ""}
              {gatesInfo?.place_code ? ` · ${gatesInfo.place_code}` : ""}
            </h3>
            <p className="text-[11px] text-neutral-300 sm:text-xs">{msg}</p>
          </div>

          <div className="flex w-full items-center justify-between gap-2 sm:w-auto">
            <div className="flex flex-1 rounded-lg border border-neutral-700 bg-black p-0.5 text-[11px] sm:flex-initial sm:text-xs">
              <button
                type="button"
                onClick={() => {
                  setEditorMode("line");
                  setMsg("Counting lines (IN/OUT crossing). Drag handles or click to redraw.");
                }}
                className="rounded-md px-2.5 py-1 font-black transition"
                style={{
                  backgroundColor: editorMode === "line" ? "#FFD600" : "transparent",
                  color: editorMode === "line" ? "#000000" : "#D4D4D4",
                }}
              >
                Lines (IN/OUT)
              </button>
              <button
                type="button"
                onClick={() => {
                  setEditorMode("gates");
                  setMsg(
                    `Arm Gates (O–D) for ${gatesInfo?.place_code || "C5"}: pick an arm (A/B/C/D/E) and click 2 points across that road mouth.`
                  );
                }}
                className="inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-black transition"
                style={{
                  backgroundColor: editorMode === "gates" ? "#FFD600" : "transparent",
                  color: editorMode === "gates" ? "#000000" : "#D4D4D4",
                }}
              >
                <GitBranch className="h-3.5 w-3.5" /> Arm Gates (O–D)
              </button>
            </div>
            <button
              onClick={onClose}
              className="rounded-lg border border-neutral-700 p-1.5 text-white transition hover:border-[#FFD600] hover:text-[#FFD600]"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Controls Bar */}
        {editorMode === "line" ? (
          <div className="flex max-h-[34dvh] flex-wrap items-center justify-between gap-2 overflow-y-auto border-b border-neutral-800 bg-[#121212] px-3 py-2 text-xs sm:max-h-none sm:gap-2.5 sm:px-5 sm:py-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <div className="flex rounded-lg border border-neutral-700 bg-black p-0.5">
                {[false, true].map((on) => (
                  <button
                    key={String(on)}
                    type="button"
                    onClick={() => switchLines(on)}
                    className="rounded-md px-2.5 py-1 font-black transition"
                    style={{
                      backgroundColor: twoLines === on ? "#FFFFFF" : "transparent",
                      color: twoLines === on ? "#000000" : "#D4D4D4",
                    }}
                  >
                    {on ? "Two lines" : "One line"}
                  </button>
                ))}
              </div>
              {twoLines &&
                (["in", "out"] as Way[]).map((way) => (
                  <button
                    key={way}
                    type="button"
                    onClick={() => setActiveLine(way)}
                    className="rounded-lg border-2 px-2.5 py-1 font-black transition"
                    style={{
                      borderColor: LINE_COLORS[way],
                      backgroundColor: activeLine === way ? LINE_COLORS[way] : "#0A0A0A",
                      color: activeLine === way ? "#000000" : LINE_COLORS[way],
                    }}
                    title="Redraw, Undo and Clear work on this line"
                  >
                    {way === "in" ? "Inbound line" : "Outbound line"}
                  </button>
                ))}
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
                onClick={() => setLine(editWay, (p) => p.slice(0, -1))}
                className="inline-flex items-center gap-1 rounded-lg border border-neutral-700 bg-[#1A1A1A] px-2.5 py-1.5 font-bold text-white hover:border-white"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Undo
              </button>

              <button
                type="button"
                onClick={() => setLine(editWay, () => [])}
                className="inline-flex items-center gap-1 rounded-lg border border-neutral-700 bg-[#1A1A1A] px-2.5 py-1.5 font-bold text-white hover:border-white"
              >
                <Trash2 className="h-3.5 w-3.5" /> Clear
              </button>

              {twoLines && info?.default_lines && (
                <button
                  type="button"
                  onClick={() => {
                    setPoints(info.default_lines!.in.map((p) => [p[0], p[1]]));
                    setOutPoints(info.default_lines!.out.map((p) => [p[0], p[1]]));
                    setMsg("Restored the two lines set for this camera.");
                  }}
                  className="inline-flex items-center gap-1 rounded-lg border border-neutral-700 bg-[#1A1A1A] px-2.5 py-1.5 font-bold text-white hover:border-white"
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Camera preset
                </button>
              )}

              <button
                type="button"
                style={{ display: twoLines ? "none" : undefined }} // it finds one line across the whole road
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

            <div className="flex w-full items-center gap-2 sm:w-auto">
              <button
                disabled={saving}
                onClick={() => handleSave(false)}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border-2 border-[#FFD600] bg-black px-3 py-2 font-black text-[#FFD600] transition hover:bg-neutral-900 disabled:opacity-50 sm:flex-initial sm:px-3.5 sm:py-1.5"
              >
                <Save className="h-3.5 w-3.5" /> Save Position
              </button>
              <button
                disabled={saving}
                onClick={() => handleSave(true)}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-[#FFD600] px-3 py-2 font-black text-black shadow transition hover:opacity-90 disabled:opacity-50 sm:flex-initial sm:px-4 sm:py-1.5"
              >
                <Play className="h-3.5 w-3.5 fill-black" />
                {saving ? "Saving..." : "Save & Start"}
              </button>
            </div>
          </div>
        ) : (
          <div className="max-h-[36dvh] space-y-2 overflow-y-auto border-b border-neutral-800 bg-[#121212] px-3 py-2 text-xs sm:max-h-none sm:px-5 sm:py-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5">
                {gatesInfo?.available_places && gatesInfo.available_places.length > 0 && (
                  <label className="mr-1 flex items-center gap-1.5 font-bold">
                    <span className="text-neutral-400">Place:</span>
                    <select
                      value={gatesInfo.place_code}
                      onChange={(e) => {
                        const target = gatesInfo.available_places?.find(
                          (p) => p.place_code === e.target.value
                        );
                        if (!target) return;
                        setGatesInfo((prev) =>
                          prev
                            ? {
                                ...prev,
                                place_code: target.place_code,
                                place_name: target.place_name,
                                arms: target.arms,
                                arm_labels: target.arm_labels,
                                arm_zones: target.arm_zones,
                                entry_only_arms: target.entry_only_arms,
                                exit_only_arms: target.exit_only_arms,
                                od_movements: target.od_movements,
                              }
                            : prev
                        );
                        setGates((prev) =>
                          prev
                            .filter((g) => target.arms.includes(g.arm))
                            .map((g) => ({
                              ...g,
                              label: target.arm_labels[g.arm] || g.label,
                            }))
                        );
                        if (!target.arms.includes(activeArm)) {
                          setActiveArm(target.arms[0] || "A");
                        }
                        setMsg(
                          `Switched O–D rules to ${target.place_code} (${target.place_name}) — click Save Gates to apply.`
                        );
                      }}
                      className="rounded-lg border border-[#FFD600] bg-black px-2 py-1 font-mono font-black text-[#FFD600] outline-none"
                    >
                      {gatesInfo.available_places.map((p) => (
                        <option key={p.place_code} value={p.place_code}>
                          {p.place_code} — {p.place_name.split("/")[0].trim()}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
                {armList.map((arm) => {
                  const g = gates.find((x) => x.arm === arm);
                  const active = activeArm === arm;
                  const role = getArmVisualRole(arm, gatesInfo);
                  const col = role.color;
                  const street = gatesInfo?.arm_labels?.[arm] || "";
                  return (
                    <button
                      key={arm}
                      type="button"
                      onClick={() => {
                        setActiveArm(arm);
                        setMsg(
                          `Selected Arm ${arm}${street ? ` (${street})` : ""}${role.roleTag ? ` [${role.roleTag}]` : ""} — click 2 points across that road mouth.`
                        );
                      }}
                      className="inline-flex items-center gap-1.5 rounded-lg border-2 px-2.5 py-1 font-black transition"
                      style={{
                        backgroundColor: active ? col : "#0A0A0A",
                        borderColor: col,
                        color: active ? "#000000" : col,
                      }}
                      title={`${street}${role.roleTag ? ` (${role.roleTag})` : ""}`}
                    >
                      <span>Gate {arm}</span>
                      {role.roleTag && (
                        <span className="rounded bg-black/30 px-1 font-mono text-[9px] uppercase">
                          {role.roleTag}
                        </span>
                      )}
                      {g && g.line.length >= 2 && (
                        <span className="rounded bg-black/30 px-1 text-[10px]">✓</span>
                      )}
                    </button>
                  );
                })}
                <button
                  type="button"
                  onClick={() => setGates((prev) => prev.filter((g) => g.arm !== activeArm))}
                  className="rounded-lg border border-neutral-700 bg-[#1A1A1A] px-2 py-1 font-bold text-white hover:border-white"
                >
                  Clear Gate {activeArm}
                </button>
                <button
                  type="button"
                  onClick={() => setGates([])}
                  className="inline-flex items-center gap-1 rounded-lg border border-neutral-700 bg-[#1A1A1A] px-2 py-1 font-bold text-white hover:border-white"
                >
                  <Trash2 className="h-3 w-3" /> Clear All
                </button>
                {gatesInfo?.default_gates && gatesInfo.default_gates.length > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      setGates(
                        gatesInfo.default_gates!.map((g) => ({
                          ...g,
                          line: g.line.map((p) => [p[0], p[1]] as [number, number]),
                        }))
                      );
                      setMsg(
                        `Restored default ${gatesInfo.place_code} ${gatesInfo.default_gates!.length}-Arm Gates (${armList[0]}–${armList[armList.length - 1]})!`
                      );
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-[#FFD600] bg-black px-2.5 py-1 font-bold text-[#FFD600] hover:bg-[#FFD600] hover:text-black"
                  >
                    <Sparkles className="h-3 w-3" /> Reset {gatesInfo.place_code} Preset Gates ({armList[0]}–{armList[armList.length - 1]})
                  </button>
                )}
              </div>

              <div className="flex w-full items-center gap-2 sm:w-auto">
                <button
                  disabled={saving}
                  onClick={() => handleSave(false)}
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border-2 border-[#FFD600] bg-black px-3 py-2 font-black text-[#FFD600] hover:bg-neutral-900 disabled:opacity-50 sm:flex-initial sm:py-1.5"
                >
                  <Save className="h-3.5 w-3.5" /> Save Gates
                </button>
                <button
                  disabled={saving}
                  onClick={() => handleSave(true)}
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-[#FFD600] px-3.5 py-2 font-black text-black hover:opacity-90 disabled:opacity-50 sm:flex-initial sm:py-1.5"
                >
                  <Play className="h-3.5 w-3.5 fill-black" />
                  {saving ? "Saving..." : "Save Gates & Start"}
                </button>
              </div>
            </div>

            {/* Live 4-Class Movement Legend from Satellite Diagram */}
            <div className="flex flex-wrap items-center gap-2 text-[10px]">
              {(["inbound", "outbound", "internal", "external"] as const).map((t) => (
                <span
                  key={t}
                  className="inline-flex items-center gap-1.5 rounded border px-2 py-0.5 font-bold"
                  style={{
                    borderColor: MOVEMENT_BADGE_COLORS[t],
                    backgroundColor: "#000000",
                    color: MOVEMENT_BADGE_COLORS[t],
                  }}
                >
                  <span
                    className="h-2 w-2 rounded-full"
                    style={{ backgroundColor: MOVEMENT_BADGE_COLORS[t] }}
                  />
                  <b className="uppercase">{t}:</b>
                  <span className="font-mono text-white">
                    {movesByType[t].length ? movesByType[t].join(" ") : "None"}
                  </span>
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Interactive Drag & Click SVG Canvas */}
        <div className="flex-1 overflow-auto bg-black p-2 text-center sm:p-4">
          <div className="relative inline-block select-none">
            <img
              src={cleanFrameUrl}
              alt={`Video ${videoNo} frame`}
              className="block max-h-[56dvh] max-w-full pointer-events-none sm:max-h-[65vh]"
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
              {editorMode === "line" ? (
                <>
                  {drawnLines.filter((l) => l.pts.length >= 2).map((l) => (
                    <g key={l.way}>
                      <polyline
                        points={l.pts.map((p) => p.join(",")).join(" ")}
                        fill="none"
                        stroke="#000000"
                        strokeWidth={Math.max(6, W / 160)}
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                      <polyline
                        points={l.pts.map((p) => p.join(",")).join(" ")}
                        fill="none"
                        stroke={l.color}
                        strokeWidth={Math.max(3.5, W / 250)}
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </g>
                  ))}
                  {arrows.map((ar, idx) => (
                    <g key={idx} onPointerDown={(e) => e.stopPropagation()}>
                      <line x1={ar.mx} y1={ar.my} x2={ar.tx} y2={ar.ty} stroke="#000000" strokeWidth={Math.max(6, W / 170)} />
                      <line x1={ar.mx} y1={ar.my} x2={ar.tx} y2={ar.ty} stroke={ar.color} strokeWidth={Math.max(3.2, W / 260)} />
                      <circle cx={ar.tx} cy={ar.ty} r={Math.max(5, W / 180)} fill={ar.color} stroke="#000000" strokeWidth={2} />
                      <text x={ar.tx + 12} y={ar.ty + 6} fill={ar.color} stroke="#000000" strokeWidth={5} paintOrder="stroke" fontSize={Math.max(20, W / 46)} fontWeight="900">
                        {ar.label}
                      </text>
                    </g>
                  ))}
                  {drawnLines.flatMap((l) => l.pts.map((p, idx) => (
                    <circle
                      key={`${l.way}${idx}`}
                      cx={p[0]}
                      cy={p[1]}
                      r={Math.max(13, W / 78)}
                      fill={l.color}
                      stroke="#000000"
                      strokeWidth={3.5}
                      className="cursor-grab active:cursor-grabbing"
                      onPointerDown={(e) => {
                        e.stopPropagation();
                        (e.currentTarget as SVGCircleElement).setPointerCapture(e.pointerId);
                        setActiveLine(l.way);
                        setDrag({ way: l.way, idx });
                      }}
                    />
                  )))}
                </>
              ) : (
                (() => {
                  const validGateMids = gates
                    .filter((x) => x.line.length >= 2)
                    .map((x) => {
                      const xs = x.line.reduce((a, p) => a + p[0] * W, 0) / x.line.length;
                      const ys = x.line.reduce((a, p) => a + p[1] * H, 0) / x.line.length;
                      return [xs, ys] as [number, number];
                    });
                  const cxCenter =
                    validGateMids.length > 0
                      ? validGateMids.reduce((a, p) => a + p[0], 0) / validGateMids.length
                      : W / 2;
                  const cyCenter =
                    validGateMids.length > 0
                      ? validGateMids.reduce((a, p) => a + p[1], 0) / validGateMids.length
                      : H / 2;

                  return gates.map((g) => {
                    const role = getArmVisualRole(g.arm, gatesInfo);
                    const col = role.color;
                    const pts = g.line.map(([x, y]) => [x * W, y * H] as [number, number]);
                    let mx = pts.reduce((a, p) => a + p[0], 0) / Math.max(1, pts.length);
                    let my = pts.reduce((a, p) => a + p[1], 0) / Math.max(1, pts.length);
                    if (pts.length >= 2) {
                      let bestLen = -1;
                      for (let i = 0; i < pts.length - 1; i++) {
                        const l = Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
                        if (l > bestLen) {
                          bestLen = l;
                          mx = 0.5 * (pts[i][0] + pts[i + 1][0]);
                          my = 0.5 * (pts[i][1] + pts[i + 1][1]);
                        }
                      }
                    }
                    const vx = cxCenter - mx;
                    const vy = cyCenter - my;
                    const vNorm = Math.hypot(vx, vy) || 1;
                    const arrowSigns =
                      role.arrowDir === "both"
                        ? [1, -1]
                        : role.arrowDir === "outward"
                          ? [-1]
                          : [1];
                    const arrowLen = H * 0.05;
                    const shortStreet = (g.label || "").split("(")[0].trim().slice(0, 16);
                    const svgTag = `GATE ${g.arm}${role.roleTag ? `: ${role.roleTag}` : ""}${shortStreet ? ` (${shortStreet})` : ""}`;

                    return (
                      <g key={g.arm}>
                        {pts.length >= 2 && (
                          <>
                            <polyline
                              points={pts.map((p) => p.join(",")).join(" ")}
                              fill="none"
                              stroke="#000000"
                              strokeWidth={Math.max(6.5, W / 155)}
                              strokeLinecap="round"
                            />
                            <polyline
                              points={pts.map((p) => p.join(",")).join(" ")}
                              fill="none"
                              stroke={col}
                              strokeWidth={Math.max(3.8, W / 240)}
                              strokeLinecap="round"
                            />
                            {vNorm > 4 &&
                              arrowSigns.map((sgn, aIdx) => {
                                const tx = Math.max(8, Math.min(W - 8, mx + (sgn * vx * arrowLen) / vNorm));
                                const ty = Math.max(8, Math.min(H - 8, my + (sgn * vy * arrowLen) / vNorm));
                                return (
                                  <g key={aIdx}>
                                    <line
                                      x1={mx}
                                      y1={my}
                                      x2={tx}
                                      y2={ty}
                                      stroke="#000000"
                                      strokeWidth={Math.max(5.5, W / 185)}
                                      strokeLinecap="round"
                                    />
                                    <line
                                      x1={mx}
                                      y1={my}
                                      x2={tx}
                                      y2={ty}
                                      stroke={col}
                                      strokeWidth={Math.max(3.0, W / 280)}
                                      strokeLinecap="round"
                                    />
                                    <circle
                                      cx={tx}
                                      cy={ty}
                                      r={Math.max(5, W / 195)}
                                      fill={col}
                                      stroke="#000000"
                                      strokeWidth={2}
                                    />
                                  </g>
                                );
                              })}
                            <text
                              x={mx}
                              y={my - 14}
                              textAnchor="middle"
                              fill={col}
                              stroke="#000000"
                              strokeWidth={6}
                              paintOrder="stroke"
                              fontSize={Math.max(18, W / 56)}
                              fontWeight="900"
                            >
                              {svgTag}
                            </text>
                          </>
                        )}
                        {pts.map((p, idx) => (
                          <circle
                            key={idx}
                            cx={p[0]}
                            cy={p[1]}
                            r={Math.max(13.5, W / 75)}
                            fill={col}
                            stroke="#000000"
                            strokeWidth={3.5}
                            className="cursor-grab active:cursor-grabbing"
                            onPointerDown={(e) => {
                              e.stopPropagation();
                              (e.currentTarget as SVGCircleElement).setPointerCapture(e.pointerId);
                              setActiveArm(g.arm);
                              setGateDrag({ arm: g.arm, ptIdx: idx });
                            }}
                          />
                        ))}
                      </g>
                    );
                  });
                })()
              )}
            </svg>
          </div>
        </div>
      </div>
    </div>
  );
}
