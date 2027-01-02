"use client";

import React, { useRef, useState } from "react";
import { Play, RotateCcw, Save, X } from "lucide-react";
import { buildMediaUrl, saveGatesConfig } from "@/lib/api";
import { ArmGate, GatesInfo, UICustomizationConfig } from "@/types/pipeline";

type Pt = [number, number];

interface MovementLinesEditorProps {
  videoNo: number;
  videoName?: string;
  info: GatesInfo;
  config: UICustomizationConfig;
  onClose: () => void;
  onSaved: () => void;
}

const HELP = "Drag the round handles. To draw a line again, press its button and click its two ends on the picture.";

const idOf = (g: ArmGate) => `${g.movement} line ${g.end === "entry" ? 1 : 2}`;
const copyOf = (gates: ArmGate[]) => gates.map((g) => ({ ...g, line: g.line.map((p): Pt => [p[0], p[1]]) }));

/** True for a camera view of a junction: it has two lines per movement instead of one gate per road. */
export const hasMovementLines = (gates?: ArmGate[]) => Boolean(gates?.some((g) => g.movement));

/** The lines of the movements that the survey marks in this camera view, and no others. A vehicle is counted for a movement
 * when it drives over line 1 and then over line 2 of it. */
export default function MovementLinesEditor({
  videoNo,
  videoName,
  info,
  config,
  onClose,
  onSaved,
}: MovementLinesEditorProps) {
  const preset = info.default_gates || [];
  const [lines, setLines] = useState(() => copyOf(hasMovementLines(info.gates) ? info.gates : preset));
  const [redraw, setRedraw] = useState<{ id: string; first: Pt | null } | null>(null); // the next clicks draw this line
  const [drag, setDrag] = useState<{ id: string; idx: number } | null>(null);
  const [size, setSize] = useState({ w: 1280, h: 720 });
  const [msg, setMsg] = useState(HELP);
  const [saving, setSaving] = useState(false);
  const svgRef = useRef<SVGSVGElement | null>(null);

  const { w: W, h: H } = size;
  const movements = [...new Set(lines.map((g) => g.movement))].map((id) => {
    const two = lines.filter((g) => g.movement === id);
    return { id, two, color: two[0].color || "#FFD600", road: two.map((g) => g.arm).join(" → "), title: two.map((g) => g.label).join(" → ") };
  });

  const setLine = (id: string, change: (old: Pt[]) => Pt[]) =>
    setLines((old) => old.map((g) => (idOf(g) === id ? { ...g, line: change(g.line) } : g)));

  const pointOf = (e: React.PointerEvent): Pt | null => {
    const box = svgRef.current?.getBoundingClientRect();
    if (!box?.width || !box.height) return null;
    const share = (v: number) => Math.max(0, Math.min(1, v)); // a line may reach the edge of the picture
    return [share((e.clientX - box.left) / box.width), share((e.clientY - box.top) / box.height)];
  };

  const handleDown = (e: React.PointerEvent) => {
    const p = pointOf(e);
    if (!p) return;
    if (!redraw) {
      setMsg(HELP);
    } else if (!redraw.first) {
      setRedraw({ ...redraw, first: p });
      setMsg(`${redraw.id}: now click its other end.`);
    } else {
      const first = redraw.first;
      setLine(redraw.id, () => [first, p]);
      setRedraw(null);
      setMsg(`${redraw.id} is drawn. Save when all lines are right.`);
    }
  };

  const handleMove = (e: React.PointerEvent) => {
    const p = drag && pointOf(e);
    if (drag && p) setLine(drag.id, (old) => old.map((q, i) => (i === drag.idx ? p : q)));
  };

  const handleSave = async (autoStart: boolean) => {
    setSaving(true);
    try {
      await saveGatesConfig(config.backendUrl, config.authPinOrToken, videoNo, lines, info.place_code, autoStart);
      onSaved();
      onClose();
    } catch (err: unknown) {
      setMsg(err instanceof Error ? err.message : "The lines were not saved");
    } finally {
      setSaving(false);
    }
  };

  const px = ([x, y]: Pt): Pt => [x * W, y * H];
  const middle = (line: Pt[]): Pt => px([
    line.reduce((n, p) => n + p[0], 0) / line.length,
    line.reduce((n, p) => n + p[1], 0) / line.length,
  ]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-1.5 backdrop-blur-sm sm:p-5">
      <div
        className="flex max-h-[98dvh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl border-2 border-[#FFD600] bg-[#0A0A0A] text-white shadow-2xl sm:max-h-[95vh]"
        role="dialog"
        aria-label="Boundary editor"
      >
        <div className="flex items-start justify-between gap-2.5 border-b border-neutral-800 px-3 py-2.5 sm:px-5 sm:py-3">
          <div className="min-w-0">
            <h3 className="break-all text-xs font-black uppercase tracking-wide text-[#FFD600] sm:text-sm">
              Boundary Editor — Video {videoNo} {videoName ? `(${videoName})` : ""} · {info.place_code}
            </h3>
            <p className="text-[11px] text-neutral-300 sm:text-xs" role="status">
              {msg}
            </p>
          </div>
          <button
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg border border-neutral-700 p-1.5 text-white transition hover:border-[#FFD600] hover:text-[#FFD600]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="max-h-[36dvh] space-y-2 overflow-y-auto border-b border-neutral-800 bg-[#121212] px-3 py-2 text-xs sm:max-h-none sm:px-5 sm:py-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              {movements.map((m) => (
                <div
                  key={m.id}
                  title={m.title}
                  className="inline-flex items-center gap-1 rounded-lg border-2 bg-black p-0.5 pl-2 font-black"
                  style={{ borderColor: m.color }}
                >
                  <span style={{ color: m.color }}>{m.id}</span>
                  <span className="pr-1 font-mono text-[10px] text-neutral-300">{m.road}</span>
                  {m.two.map((g) => {
                    const active = redraw?.id === idOf(g);
                    return (
                      <button
                        key={g.end}
                        type="button"
                        aria-pressed={active}
                        onClick={() => {
                          setRedraw(active ? null : { id: idOf(g), first: null });
                          setMsg(active ? HELP : `${idOf(g)}: click its first end on the picture.`);
                        }}
                        className="rounded-md px-2 py-1 transition"
                        style={{ backgroundColor: active ? m.color : "#1F1F1F", color: active ? "#000000" : "#FFFFFF" }}
                      >
                        Line {g.end === "entry" ? 1 : 2}
                      </button>
                    );
                  })}
                </div>
              ))}
              <button
                type="button"
                onClick={() => {
                  setLines(copyOf(preset));
                  setRedraw(null);
                  setMsg(`The lines set for this camera view are back: ${movements.map((m) => m.id).join(", ")}.`);
                }}
                className="inline-flex items-center gap-1 rounded-lg border border-[#FFD600] bg-black px-2.5 py-1.5 font-bold text-[#FFD600] hover:bg-[#FFD600] hover:text-black"
              >
                <RotateCcw className="h-3 w-3" /> Camera preset
              </button>
            </div>

            <div className="flex w-full items-center gap-2 sm:w-auto">
              <button
                disabled={saving}
                onClick={() => handleSave(false)}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border-2 border-[#FFD600] bg-black px-3 py-2 font-black text-[#FFD600] hover:bg-neutral-900 disabled:opacity-50 sm:flex-initial sm:py-1.5"
              >
                <Save className="h-3.5 w-3.5" /> Save lines
              </button>
              <button
                disabled={saving}
                onClick={() => handleSave(true)}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-[#FFD600] px-3.5 py-2 font-black text-black hover:opacity-90 disabled:opacity-50 sm:flex-initial sm:py-1.5"
              >
                <Play className="h-3.5 w-3.5 fill-black" /> {saving ? "Saving..." : "Save & Start"}
              </button>
            </div>
          </div>
          <p className="text-[11px] text-neutral-300">
            A vehicle is counted for a movement when the same vehicle drives over both lines of its colour, line 1 first.
            Saving counts this video again from its start.
          </p>
        </div>

        <div className="flex-1 overflow-auto bg-black p-2 text-center sm:p-4">
          <div className="relative inline-block select-none">
            <img
              src={buildMediaUrl(config.backendUrl, `/api/clean/${videoNo}.jpg?t=${videoNo}`)}
              alt={`Picture of video ${videoNo}`}
              className="pointer-events-none block max-h-[56dvh] max-w-full sm:max-h-[65vh]"
              onLoad={({ currentTarget: img }) => {
                if (img.naturalWidth && img.naturalHeight) setSize({ w: img.naturalWidth, h: img.naturalHeight });
              }}
            />
            <svg
              ref={svgRef}
              viewBox={`0 0 ${W} ${H}`}
              onPointerDown={handleDown}
              onPointerMove={handleMove}
              onPointerUp={() => setDrag(null)}
              onPointerLeave={() => setDrag(null)}
              className={`absolute inset-0 h-full w-full touch-none ${redraw ? "cursor-crosshair" : ""}`}
            >
              {movements.map((m) => {
                const [a, b] = m.two.map((g) => middle(g.line));
                return (
                  <g key={m.id} opacity={redraw && !redraw.id.startsWith(`${m.id} `) ? 0.3 : 1}>
                    <defs>
                      <marker id={`head-${m.id}`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto">
                        <path d="M0,0 L10,5 L0,10 z" fill={m.color} />
                      </marker>
                    </defs>
                    {/* from line 1 to line 2, the way the vehicles drive */}
                    <line
                      x1={a[0]}
                      y1={a[1]}
                      x2={b[0]}
                      y2={b[1]}
                      stroke={m.color}
                      strokeWidth={W / 480}
                      strokeDasharray={`${W / 120} ${W / 160}`}
                      markerEnd={`url(#head-${m.id})`}
                      opacity={0.8}
                    />
                    {m.two.map((g) => {
                      const points = g.line.map(px);
                      const top = points.reduce((best, p) => (p[1] < best[1] ? p : best));
                      return (
                        <g key={g.end}>
                          {[
                            ["#000000", W / 155],
                            [m.color, W / 250],
                          ].map(([color, width]) => (
                            <polyline
                              key={color}
                              points={points.map((p) => p.join(",")).join(" ")}
                              fill="none"
                              stroke={color as string}
                              strokeWidth={width}
                              strokeLinecap="round"
                              strokeLinejoin="round"
                            />
                          ))}
                          <text
                            x={Math.max(W / 24, Math.min(W - W / 24, top[0]))}
                            y={Math.max(W / 50, top[1] - W / 75)}
                            textAnchor="middle"
                            fill={m.color}
                            stroke="#000000"
                            strokeWidth={W / 260}
                            paintOrder="stroke"
                            fontSize={W / 62}
                            fontWeight="900"
                          >
                            {m.id} · {g.end === "entry" ? 1 : 2}
                          </text>
                          {points.map((p, idx) => (
                            <circle
                              key={idx}
                              cx={p[0]}
                              cy={p[1]}
                              r={W / 105}
                              fill={m.color}
                              stroke="#000000"
                              strokeWidth={W / 500}
                              className="cursor-grab active:cursor-grabbing"
                              pointerEvents={redraw ? "none" : undefined}
                              onPointerDown={(e) => {
                                e.stopPropagation();
                                e.currentTarget.setPointerCapture(e.pointerId);
                                setDrag({ id: idOf(g), idx });
                              }}
                            />
                          ))}
                        </g>
                      );
                    })}
                  </g>
                );
              })}
              {redraw?.first && <circle cx={redraw.first[0] * W} cy={redraw.first[1] * H} r={W / 105} fill="#FFFFFF" stroke="#000000" />}
            </svg>
          </div>
        </div>
      </div>
    </div>
  );
}
