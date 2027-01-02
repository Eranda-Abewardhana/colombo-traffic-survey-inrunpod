"use client";

import React, { useEffect, useMemo, useState } from "react";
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
  DefaultFolderPreset,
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

interface GroupDef {
  id: string;
  label: string;
  sublabel: string;
  match: (v: DefaultVideoPreset) => boolean;
}

const isS4S5 = (v: DefaultVideoPreset) => v.dataset === "s4_s5";
const isJunction = (v: DefaultVideoPreset) => /^j\d+$/.test(v.dataset ?? "");
const isCordonPoint = (v: DefaultVideoPreset) => /^c\d+$/.test(v.dataset ?? "");
const isFolderSet = (v: DefaultVideoPreset) => isS4S5(v) || isJunction(v) || isCordonPoint(v);

const isDay4 = (v: DefaultVideoPreset) =>
  !isFolderSet(v) && (v.dataset === "day4" || v.date === "2026-12-19");

const VIDEO_GROUPS: GroupDef[] = [
  {
    id: "S4_S5_ALL",
    label: "S4 & S5 · All 24",
    sublabel: "Isolated Screenline Folders · S5 (C20) & S4 (C25) · inbound + outbound line",
    match: (v) => isS4S5(v),
  },
  {
    id: "S5_C20",
    label: "S5 Folder · C20 (12)",
    sublabel: "Direction 1 & 2 · Lens 1",
    match: (v) => isS4S5(v) && v.camera_id === "C20",
  },
  {
    id: "S4_C25",
    label: "S4 Folder · C25 (12)",
    sublabel: "Direction 1 & 2 · Lens 2",
    match: (v) => isS4S5(v) && v.camera_id === "C25",
  },
  {
    id: "J1",
    label: "J1 Junction · 2 cameras",
    sublabel: "York Street / Chatham Street · Dec 15 · movements M1, M2, M3, M5",
    match: (v) => v.dataset === "j1",
  },
  {
    id: "J2_1215",
    label: "J2 Weekday · 3 cameras",
    sublabel: "York Street / Sir Baron Jayathilake Mw · Dec 15 · movements M1 to M8",
    match: (v) => v.dataset === "j2" && v.date === "2026-12-15",
  },
  {
    id: "J2_1212",
    label: "J2 Weekend · 3 cameras",
    sublabel: "York Street / Sir Baron Jayathilake Mw · Dec 12 · movements M1 to M8",
    match: (v) => v.dataset === "j2" && v.date === "2026-12-12",
  },
  {
    id: "J5_1215",
    label: "J5 Weekday · 4 cameras",
    sublabel: "York Street / D. R. Wijewardena Mw · Dec 15 · movements M1 to M6",
    match: (v) => v.dataset === "j5" && v.date === "2026-12-15",
  },
  {
    id: "J5_1212",
    label: "J5 Weekend · 2 cameras",
    sublabel: "York Street / D. R. Wijewardena Mw · Dec 12 · movements M1 to M6",
    match: (v) => v.dataset === "j5" && v.date === "2026-12-12",
  },
  {
    id: "J12",
    label: "J12 Junction · 2 cameras",
    sublabel: "Sea Beach Road / Beach Street · Dec 19 · movements M1 to M4",
    match: (v) => v.dataset === "j12",
  },
  {
    id: "C3",
    label: "C3 Weekend · C16",
    sublabel: "Bastian Mw / Olcott Mw · Dec 19 · one inbound line (M2 + M3 + M7)",
    match: (v) => v.dataset === "c3" && v.date === "2026-12-19",
  },
  {
    id: "C3_1215",
    label: "C3 Weekday · C12",
    sublabel: "Bastian Mw / Olcott Mw · Dec 15 · one inbound line (M2 + M3 + M7)",
    match: (v) => v.dataset === "c3" && v.date === "2026-12-15",
  },
  {
    id: "C5",
    label: "C5 Weekday · C1, 2 lenses",
    sublabel: "Old Moor St / Dam St · Dec 17 · inbound + outbound line, and an inbound line out of Saunders Pl north",
    match: (v) => v.dataset === "c5",
  },
  {
    id: "C6",
    label: "C6 Cordon · C21",
    sublabel: "New Moor St / Saunders Pl · Dec 17 · one outbound line (M1 + M3 + M6)",
    match: (v) => v.dataset === "c6",
  },
  {
    id: "C7",
    label: "C7 Cordon · C18",
    sublabel: "Central Rd / Saunders Pl · Dec 17 · one inbound line (M1 + M2)",
    match: (v) => v.dataset === "c7",
  },
  {
    id: "C9",
    label: "C9/S6 Cordon · C36",
    sublabel: "Sir Ratnajothi Mw / St Paul's Mw · Dec 17 · one outbound line (M1 + M3)",
    match: (v) => v.dataset === "c9",
  },
  {
    id: "DAY4_RTX4090",
    label: "Day 4 · RTX 4090 (40)",
    sublabel: "56% Capacity · C4(14–18) · C14 · C18 · C16",
    match: (v) => v.gpu_shard === "day4_rtx4090",
  },
  {
    id: "DAY4_A40",
    label: "Day 4 · A40 (31)",
    sublabel: "44% Capacity · C12 · C15 · C4(07–14)",
    match: (v) => v.gpu_shard === "day4_a40",
  },
  {
    id: "DAY4_ALL",
    label: "Day 4 · All 71",
    sublabel: "Dec 19 · C12/C15/C4/C14/C18/C16",
    match: (v) => isDay4(v),
  },
  {
    id: "D4_C12",
    label: "Day 4 · C5 · C12",
    sublabel: "Lens 1 · Dec 19 · 4-WAY O–D (In/Out/Int/Ext)",
    match: (v) => isDay4(v) && v.camera_id === "C12",
  },
  {
    id: "D4_C15",
    label: "Day 4 · C6 · C15",
    sublabel: "Lens 1 · Dec 19 · New Moor St Corridor Boundary",
    match: (v) => isDay4(v) && v.camera_id === "C15",
  },
  {
    id: "D4_C4",
    label: "Day 4 · C7 · C4",
    sublabel: "Lens 1 · Dec 19 · 3-Arm O–D (Inbound/Internal)",
    match: (v) => isDay4(v) && v.camera_id === "C4",
  },
  {
    id: "D4_C14",
    label: "Day 4 · C9 · C14",
    sublabel: "Lens 2 · Dec 19 · 3-Arm O–D (Outbound/Internal)",
    match: (v) => isDay4(v) && v.camera_id === "C14",
  },
  {
    id: "D4_C18",
    label: "Day 4 · C11 · C18",
    sublabel: "Lens 2 · Dec 19 · 3-Arm O–D (Outbound/Internal)",
    match: (v) => isDay4(v) && v.camera_id === "C18",
  },
  {
    id: "D4_C16",
    label: "Day 4 · C3 · C16",
    sublabel: "Lens 1 · Dec 19 (12 files)",
    match: (v) => isDay4(v) && v.camera_id === "C16",
  },
  {
    id: "ALL",
    label: "Day 1–3 · All 78",
    sublabel: "C5–C11 / S6 Cordon Dataset",
    match: (v) => !isDay4(v) && !isFolderSet(v),
  },
  {
    id: "C5_C1",
    label: "C5 · C1",
    sublabel: "Lens 1 · Dec 17 · inbound + outbound line",
    match: (v) => !isDay4(v) && !isFolderSet(v) && v.camera_id === "C1",
  },
  {
    id: "C5_C11",
    label: "C5 · C11",
    sublabel: "Lens 1 · Dec 17 · BOTH",
    match: (v) => !isDay4(v) && !isFolderSet(v) && v.camera_id === "C11",
  },
  {
    id: "C7_C18",
    label: "C7 · C18",
    sublabel: "Lens 2 · Dec 17 · O–D GATES (Inbound/Internal)",
    match: (v) => !isDay4(v) && !isFolderSet(v) && v.camera_id === "C18",
  },
  {
    id: "C9_C36",
    label: "C9/S6 · C36",
    sublabel: "Lens 2 · Dec 17 · O–D GATES (Outbound/Internal)",
    match: (v) => !isDay4(v) && !isFolderSet(v) && v.camera_id === "C36",
  },
  {
    id: "C11_C2_1212",
    label: "C11 · C2 (Dec 12)",
    sublabel: "Lens 2 · Dec 12 · O–D GATES (Outbound/Internal)",
    match: (v) => !isDay4(v) && !isFolderSet(v) && v.camera_id === "C2" && v.date === "2026-12-12",
  },
  {
    id: "C11_C2_1217",
    label: "C11 · C2 (Dec 17)",
    sublabel: "Lens 2 · Dec 17 · O–D GATES (Outbound/Internal)",
    match: (v) => !isDay4(v) && !isFolderSet(v) && v.camera_id === "C2" && v.date === "2026-12-17",
  },
];

/** The first corridor, junction or cordon point of a pod that has such folders. */
const cordonPlace = (ds?: string) => ds?.match(/^c\d+(?=_|$)/)?.[0].toUpperCase();
const firstFolderPlace = (presets: PresetsPayload | null) =>
  cordonPlace(presets?.active_dataset) ?? presets?.places.find((p) => /^[SJ]\d+$/.test(p.place_code))?.place_code;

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
  const defaultTabForDataset = (ds?: string) =>
    ds?.startsWith("s4_s5")
      ? "S4_S5_ALL"
      : ds && /^j1(_|$)/.test(ds)
      ? "J1"
      : ds?.startsWith("j2")
      ? "J2_1215"
      : ds?.startsWith("j5")
      ? "J5_1215"
      : ds === "j12"
      ? "J12"
      : ds === "c3_weekday"
      ? "C3_1215"
      : cordonPlace(ds)
      ? cordonPlace(ds)!
      : ds === "s5"
      ? "S5_C20"
      : ds === "s4"
      ? "S4_C25"
      : ds === "day4_rtx4090"
      ? "DAY4_RTX4090"
      : ds === "day4_a40"
      ? "DAY4_A40"
      : ds === "day4"
      ? "DAY4_ALL"
      : "C5_C1";

  const [collapsed, setCollapsed] = useState(false);
  const [activeGroup, setActiveGroup] = useState<string>(
    defaultTabForDataset(presets?.active_dataset)
  );
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [expandedPlace, setExpandedPlace] = useState<string | null>(
    firstFolderPlace(presets) ?? "C5"
  );
  useEffect(() => {
    const ds = presets?.active_dataset;
    const want = defaultTabForDataset(ds);
    if (want !== "C5_C1") {
      setActiveGroup(want);
    }
    const place = firstFolderPlace(presets);
    if (place) setExpandedPlace(place);
  }, [presets?.active_dataset]);
  const [startMin, setStartMin] = useState<string>("0");
  const [endMin, setEndMin] = useState<string>("60");
  const [fullDuration, setFullDuration] = useState<boolean>(true);
  const [autoStart, setAutoStart] = useState<boolean>(false);
  const [loadingIds, setLoadingIds] = useState<string[]>([]);
  const [loadingFolderUrl, setLoadingFolderUrl] = useState<string | null>(null);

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

  const isFolderDataset = Boolean(firstFolderPlace(presets));
  const availableGroups = VIDEO_GROUPS.filter((g) => presets.videos.some(g.match));
  const groupsToRender = availableGroups.length > 0 ? availableGroups : VIDEO_GROUPS;
  const currentGroupDef =
    groupsToRender.find((g) => g.id === activeGroup) || groupsToRender[0];
  const visibleVideos = presets.videos.filter(currentGroupDef.match);
  const visibleUnloaded = visibleVideos.filter((v) => !isVideoLoaded(v));
  const totalLoadedCount = presets.videos.filter(isVideoLoaded).length;

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const selectAllVisibleUnloaded = () => {
    const add = visibleUnloaded.map((v) => v.id);
    setSelectedIds((prev) => Array.from(new Set([...prev, ...add])));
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
          inbound: v.line ? v.inbound : "",
          line: v.line,
          gates: v.gates,
        })),
        start_min: Number(startMin) || 0,
        end_min: fullDuration ? "full" : Number(endMin) || 60,
        auto_start: autoStart,
      });
      onToast(
        `Queued ${targets.length} preset video(s) with mapped place direction & yellow boundary!`
      );
      setSelectedIds((prev) => prev.filter((id) => !ids.includes(id)));
      onAdded();
    } catch (err: unknown) {
      onToast(err instanceof Error ? err.message : "Failed to load preset videos");
    } finally {
      setLoadingIds((prev) => prev.filter((id) => !ids.includes(id)));
    }
  };

  const submitFolderPreset = async (folder: DefaultFolderPreset) => {
    setLoadingFolderUrl(folder.url);
    try {
      await addVideoUrls(config.backendUrl, config.authPinOrToken, {
        items: [
          {
            url: folder.url,
            place_code: folder.place_code,
            count_mode: folder.count_mode,
            inbound: "",
          },
        ],
        start_min: Number(startMin) || 0,
        end_min: fullDuration ? "full" : Number(endMin) || 60,
        auto_start: autoStart,
      });
      onToast(
        `Expanded & queued Google Drive folder (${folder.place_code} · ${folder.camera_id}) via rolling disk cache!`
      );
      onAdded();
    } catch (err: unknown) {
      onToast(err instanceof Error ? err.message : "Failed to load Google Drive folder");
    } finally {
      setLoadingFolderUrl(null);
    }
  };

  const handleLoadSelected = () => {
    const targets = presets.videos.filter((v) => selectedIds.includes(v.id));
    submitPresets(targets);
  };

  const handleLoadGroup = () => {
    if (visibleUnloaded.length === 0) {
      onToast(`All ${visibleVideos.length} video(s) in ${currentGroupDef.label} are already loaded.`);
      return;
    }
    submitPresets(visibleUnloaded);
  };

  return (
    <section
      className="rounded-2xl border-2 p-3 sm:p-5"
      style={{
        backgroundColor: "var(--ui-surface)",
        borderColor: "var(--ui-accent)",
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
              {isFolderDataset
                ? `Colombo Survey Presets — ${presets.places.map((p) => p.place_code).join(", ")} Folders (${presets.videos.length} Videos)`
                : `Colombo Survey Presets — All ${presets.videos.length} Videos (C5–C11 / S6)`}
            </h2>
            <p className="text-xs" style={{ color: "var(--ui-muted)" }}>
              {cordonPlace(presets.active_dataset) ? (
                <>
                  Google Drive folders of this pod.{" "}
                  <b style={{ color: "var(--ui-accent)" }}>
                    {presets.places.map((p) => p.place_code).filter((code) => code.startsWith("C")).join(" & ")}
                  </b>
                  : cordon points, with lines across the road for the traffic that enters or leaves the study area.
                  {presets.places.some((p) => p.place_code.startsWith("J")) && (
                    <>
                      {" "}
                      <b style={{ color: "var(--ui-accent)" }}>J1 &amp; J12</b> are junctions: every camera view counts the turning
                      movements that the survey marks in it, with two lines per movement.
                    </>
                  )}
                </>
              ) : isFolderDataset ? (
                <>
                  Google Drive folders of this pod. <b style={{ color: "var(--ui-accent)" }}>S5 (C20_Lens1)</b> &amp;{" "}
                  <b style={{ color: "var(--ui-accent)" }}>S4 (C25_Lens2)</b> have one{" "}
                  <b style={{ color: "var(--ui-text)" }}>inbound</b> and one{" "}
                  <b style={{ color: "var(--ui-text)" }}>outbound</b> line per camera.{" "}
                  <b style={{ color: "var(--ui-accent)" }}>J1, J2, J5 &amp; J12</b> are junctions: every camera view counts the
                  turning movements that the survey marks in it, with two lines per movement.
                  {presets.places.some((p) => p.place_code.startsWith("C")) && (
                    <>
                      {" "}
                      <b style={{ color: "var(--ui-accent)" }}>
                        {presets.places.map((p) => p.place_code).filter((code) => code.startsWith("C")).join(" & ")}
                      </b>{" "}
                      are cordon points, with lines across the road for the traffic that enters or leaves the study area.
                    </>
                  )}
                </>
              ) : (
                <>
                  Mapped by Place &amp; Camera ID with diagram-verified{" "}
                  <b style={{ color: "var(--ui-text)" }}>Inbound / Outbound / Internal / External</b> cordon rules.{" "}
                  <b style={{ color: "var(--ui-accent)" }}>C2 (C11)</b> ships with multi-arm O–D Gates enabled by default;{" "}
                  other cameras auto-detect their yellow boundary (editable in UI).
                </>
              )}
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
            {totalLoadedCount}/{presets.videos.length} LOADED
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
                const placeVideoCount = presets.videos.filter(
                  (v) => v.place_code === p.place_code
                ).length;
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
                          <span
                            className="rounded px-1.5 py-0.5 font-mono text-[10px] font-bold"
                            style={{ color: "var(--ui-muted)" }}
                          >
                            {placeVideoCount} URL{placeVideoCount === 1 ? "" : "s"}
                          </span>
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
                            {p.camera_ids[0] || p.place_code} Preset Line: ({p.default_line[0][0]}, {p.default_line[0][1]}) → (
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

          {/* 2. All 78 Preloaded Videos Organized by Camera, Lens & Date */}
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
                  Preloaded Survey Dataset — {currentGroupDef.label} ({visibleVideos.length} MP4s)
                </div>
                <div className="text-[11px]" style={{ color: "var(--ui-muted)" }}>
                  {currentGroupDef.sublabel} · Pick a camera/date tab below to browse or load any batch.
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                {presets.folders.map((f) => {
                  const busyFolder = loadingFolderUrl === f.url;
                  return (
                    <div
                      key={f.url}
                      className="inline-flex items-center gap-1 rounded-lg border px-2 py-1 font-bold"
                      style={{
                        backgroundColor: "var(--ui-surface)",
                        borderColor: "var(--ui-border)",
                      }}
                    >
                      <a
                        href={f.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 transition hover:text-[#FFD600]"
                        title={`Open Google Drive folder: ${f.label}`}
                      >
                        <FolderOpen className="h-3 w-3" style={{ color: "var(--ui-accent)" }} />
                        <span>{f.label}</span>
                        <ExternalLink className="h-2.5 w-2.5 opacity-70" />
                      </a>
                      <button
                        type="button"
                        disabled={busyFolder}
                        onClick={() => submitFolderPreset(f)}
                        className="ml-1 inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-black uppercase text-black transition hover:opacity-90 disabled:opacity-50"
                        style={{ backgroundColor: "var(--ui-accent)" }}
                        title={`Expand & queue folder ${f.label}`}
                      >
                        {busyFolder ? <Loader2 className="h-2.5 w-2.5 animate-spin" /> : "Load Folder"}
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Camera / Lens / Date Tabs */}
            <div className="no-scrollbar mb-3 flex items-center gap-1.5 overflow-x-auto pb-1 sm:flex-wrap sm:overflow-visible sm:pb-0">
              {groupsToRender.map((g) => {
                const count = presets.videos.filter(g.match).length;
                const active = activeGroup === g.id;
                return (
                  <button
                    key={g.id}
                    type="button"
                    onClick={() => setActiveGroup(g.id)}
                    className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border px-2.5 py-2 text-[11px] font-black transition sm:py-1.5"
                    style={{
                      backgroundColor: active ? "var(--ui-accent)" : "var(--ui-surface)",
                      borderColor: active ? "var(--ui-accent)" : "var(--ui-border)",
                      color: active ? "#000000" : "var(--ui-text)",
                    }}
                  >
                    <span>{g.label}</span>
                    <span
                      className="rounded px-1 py-0.2 font-mono text-[10px]"
                      style={{
                        backgroundColor: active ? "#000000" : "var(--ui-surface-alt)",
                        color: active ? "#FFD600" : "var(--ui-muted)",
                      }}
                    >
                      {count}
                    </span>
                  </button>
                );
              })}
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
                  onClick={selectAllVisibleUnloaded}
                  className="rounded-lg border px-2.5 py-1 font-bold transition hover:border-[#FFD600]"
                  style={{ borderColor: "var(--ui-border)" }}
                >
                  Select Group ({visibleUnloaded.length})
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

              <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto">
                <button
                  type="button"
                  disabled={selectedIds.length === 0 || loadingIds.length > 0}
                  onClick={handleLoadSelected}
                  className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg border-2 px-3 py-2 font-black uppercase transition disabled:opacity-40 sm:flex-initial sm:py-1.5"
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
                  disabled={loadingIds.length > 0 || visibleUnloaded.length === 0}
                  onClick={handleLoadGroup}
                  className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg px-3 py-2 font-black uppercase text-black transition hover:opacity-90 disabled:opacity-40 sm:flex-initial sm:py-1.5"
                  style={{ backgroundColor: "var(--ui-accent)" }}
                >
                  {loadingIds.length > 0 ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Sparkles className="h-3.5 w-3.5 stroke-[2.5]" />
                  )}
                  {activeGroup === "ALL"
                    ? `Load All ${visibleUnloaded.length}`
                    : `Load ${currentGroupDef.label} (${visibleUnloaded.length})`}
                </button>
              </div>
            </div>

            {/* Filtered Videos Grid */}
            <div className="grid max-h-[420px] grid-cols-1 gap-1.5 overflow-y-auto pr-1 md:grid-cols-2">
              {visibleVideos.map((v) => {
                const loaded = isVideoLoaded(v);
                const busy = loadingIds.includes(v.id);
                const checked = selectedIds.includes(v.id);
                const hasPresetGates = Boolean(v.gates && v.gates.length >= 2);
                const hasPresetLine = Boolean(v.line && v.line.length >= 2);
                const movements = [...new Set((v.gates || []).flatMap((g) => g.movement || []))]; // two lines each
                return (
                  <div
                    key={v.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border px-2.5 py-2 text-xs transition sm:flex-nowrap"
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
                          <span>
                            {v.place_code} · {v.camera_id}
                            {v.date ? ` · ${v.date.slice(5)}` : ""}
                          </span>
                          {movements.length > 0 ? null : hasPresetGates ? (
                            <span className="rounded bg-[#FFD600] px-1.5 py-0.5 font-mono text-[9px] font-black uppercase text-black">
                              4-WAY O–D (IN · OUT · INT · EXT)
                            </span>
                          ) : (
                            <ModeBadge mode={v.count_mode} />
                          )}
                          <span
                            className="font-mono"
                            style={{ color: hasPresetGates || hasPresetLine ? "#FFD600" : "var(--ui-muted)" }}
                          >
                            {movements.length > 0
                              ? `${movements.join(", ")} · two lines each`
                              : hasPresetGates
                              ? `${v.gates!.length} Arm Gates ${v.gates![0].arm}–${v.gates![v.gates!.length - 1].arm} Preset`
                              : hasPresetLine
                              ? "Yellow Line Preset"
                              : "Auto-Detect Line"}
                          </span>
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
