"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import AddVideoUrlPanel from "@/components/AddVideoUrlPanel";
import AnalyticsCharts from "@/components/AnalyticsCharts";
import CorridorPanel from "@/components/CorridorPanel";
import CustomizationDrawer from "@/components/CustomizationDrawer";
import FleetSummaryCards from "@/components/FleetSummaryCards";
import HistoryPanel from "@/components/HistoryPanel";
import JunctionPanel from "@/components/JunctionPanel";
import LineEditorModal from "@/components/LineEditorModal";
import LiveProcessLogPanel from "@/components/LiveProcessLogPanel";
import SurveyPresetsPanel from "@/components/SurveyPresetsPanel";
import SurveySection, { Progress } from "@/components/SurveySection";
import TelemetryStrip from "@/components/TelemetryStrip";
import TopNavbar, { ActiveTab } from "@/components/TopNavbar";
import VideoStreamCard from "@/components/VideoStreamCard";
import { Route } from "lucide-react";
import {
  fetchHistoryList,
  fetchPipelineLogs,
  fetchPipelineStatus,
  fetchPresets,
  finishCiSession,
  sendControlAction,
} from "@/lib/api";
import { DEFAULT_UI_CONFIG, STORAGE_KEY, THEME_PRESETS } from "@/lib/defaults";
import { DEFAULT_PRESETS } from "@/lib/surveyPresets";
import {
  HistoryRecord,
  LogEntry,
  PipelineStatus,
  PresetsPayload,
  UICustomizationConfig,
  VideoSnapshot,
} from "@/types/pipeline";

export default function DashboardPage() {
  const [config, setConfig] = useState<UICustomizationConfig>(DEFAULT_UI_CONFIG);
  const [hydrated, setHydrated] = useState(false);
  const [activeTab, setActiveTab] = useState<ActiveTab>("workspace");

  const [status, setStatus] = useState<PipelineStatus | null>(null);
  const [presets, setPresets] = useState<PresetsPayload | null>(DEFAULT_PRESETS);
  const [historyItems, setHistoryItems] = useState<HistoryRecord[]>([]);
  const [connected, setConnected] = useState(false);
  const [lastError, setLastError] = useState<string | null>(null);
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const logSeqRef = useRef<number>(0);
  const pollInFlightRef = useRef<boolean>(false);
  const prevHistoryCountRef = useRef<number>(-1);

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editLineVideoNo, setEditLineVideoNo] = useState<number | null>(null);
  const [replayHistoryId, setReplayHistoryId] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => {
      setToast((cur) => (cur === msg ? null : cur));
    }, 3600);
  }, []);

  // Hydrate Yellow/Black/White UI configuration
  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : {};
      const params = new URLSearchParams(window.location.search);
      const queryBackend = params.get("backend") || params.get("pod");
      const merged: UICustomizationConfig = {
        ...DEFAULT_UI_CONFIG,
        ...parsed,
        theme: THEME_PRESETS[parsed.theme as keyof typeof THEME_PRESETS]
          ? parsed.theme
          : DEFAULT_UI_CONFIG.theme,
        widgets: {
          ...DEFAULT_UI_CONFIG.widgets,
          ...(parsed.widgets || {}),
        },
        categoryColors: {
          ...DEFAULT_UI_CONFIG.categoryColors,
          ...(parsed.categoryColors || {}),
        },
        categoryLabels: {
          ...DEFAULT_UI_CONFIG.categoryLabels,
          ...(parsed.categoryLabels || {}),
        },
      };
      if (queryBackend) {
        merged.backendUrl = queryBackend;
      }
      setConfig(merged);
    } catch {
      // keep defaults
    } finally {
      setHydrated(true);
    }
  }, []);

  // Apply Yellow/Black/White CSS custom properties
  useEffect(() => {
    if (!hydrated) return;
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(config));
    } catch {
      // ignore storage quota
    }
    const preset = THEME_PRESETS[config.theme] || THEME_PRESETS.carbon_yellow;
    const root = document.documentElement;
    root.style.setProperty("--ui-bg", preset.bg);
    root.style.setProperty("--ui-surface", preset.surface);
    root.style.setProperty("--ui-surface-alt", preset.surfaceAlt);
    root.style.setProperty("--ui-border", preset.border);
    root.style.setProperty("--ui-text", preset.text);
    root.style.setProperty("--ui-muted", preset.muted);
    root.style.setProperty("--ui-accent", config.accentColor);
  }, [config, hydrated]);

  const loadHistory = useCallback(async () => {
    try {
      const list = await fetchHistoryList(config.backendUrl);
      setHistoryItems(list);
    } catch {
      // ignore while offline
    }
  }, [config.backendUrl]);

  const loadPresets = useCallback(async () => {
    try {
      const data = await fetchPresets(config.backendUrl);
      if (data && Array.isArray(data.places) && data.places.length > 0) {
        setPresets(data);
      }
    } catch {
      // keep bundled DEFAULT_PRESETS when backend is still updating or offline
      setPresets((cur) => cur || DEFAULT_PRESETS);
    }
  }, [config.backendUrl]);

  useEffect(() => {
    if (connected) {
      loadPresets();
    }
  }, [connected, loadPresets]);

  useEffect(() => {
    logSeqRef.current = 0;
    prevHistoryCountRef.current = -1;
    setLogs([]);
    loadHistory();
    loadPresets();
  }, [config.backendUrl, loadHistory, loadPresets]);

  const pollNow = useCallback(async () => {
    if (pollInFlightRef.current) return;
    pollInFlightRef.current = true;
    try {
      const [st, lg] = await Promise.all([
        fetchPipelineStatus(config.backendUrl),
        fetchPipelineLogs(config.backendUrl, logSeqRef.current, 600),
      ]);
      setStatus(st);
      setConnected(true);
      setLastError(null);

      const hCount = st.history_count ?? 0;
      if (hCount !== prevHistoryCountRef.current) {
        prevHistoryCountRef.current = hCount;
        loadHistory();
      }

      if (lg.entries.length > 0) {
        logSeqRef.current = Math.max(logSeqRef.current, lg.next_seq);
        setLogs((prev) => {
          const seen = new Set(prev.map((e) => e.seq));
          const fresh = lg.entries.filter((e) => !seen.has(e.seq));
          if (fresh.length === 0) return prev;
          const combined = [...prev, ...fresh];
          return combined.length > 4000 ? combined.slice(-4000) : combined;
        });
      }
    } catch (err: unknown) {
      setConnected(false);
      setLastError(err instanceof Error ? err.message : "Backend unreachable");
    } finally {
      pollInFlightRef.current = false;
    }
  }, [config.backendUrl, loadHistory]);

  useEffect(() => {
    if (!hydrated) return;
    pollNow();
    const timer = window.setInterval(pollNow, Math.max(500, config.pollIntervalMs));
    return () => window.clearInterval(timer);
  }, [hydrated, pollNow, config.pollIntervalMs]);

  const handleControl = async (
    action: string,
    extra: Record<string, unknown> = {}
  ) => {
    try {
      await sendControlAction(
        config.backendUrl,
        config.authPinOrToken,
        action,
        extra
      );
      window.setTimeout(pollNow, 180);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Control request failed";
      showToast(msg);
      if (msg.toLowerCase().includes("pin") || msg.toLowerCase().includes("token")) {
        setDrawerOpen(true);
      }
    }
  };

  const handleFinishSession = async () => {
    if (
      !window.confirm(
        "Finish this RunPod CI/CD session? All active videos will be saved to History, exported to GitHub Actions Artifacts, and the GPU Pod will shut down."
      )
    ) {
      return;
    }
    try {
      await finishCiSession(config.backendUrl, config.authPinOrToken);
      showToast("Session finish signaled — exporting artifacts to CI/CD & cleaning up RunPod!");
      window.setTimeout(pollNow, 400);
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : "Failed to finish session");
    }
  };

  const gridColsClass =
    config.gridColumns === 1
      ? "grid-cols-1"
      : config.gridColumns === 2
      ? "grid-cols-1 lg:grid-cols-2"
      : config.gridColumns === 3
      ? "grid-cols-1 lg:grid-cols-2 2xl:grid-cols-3"
      : "grid-cols-1 xl:grid-cols-2";

  const editingVideo = status?.videos.find((v) => v.no === editLineVideoNo);
  const inboundLabel = config.overrideDirections
    ? config.inboundLabel || "INBOUND"
    : status?.dir_labels?.in || "INBOUND";
  const outboundLabel = config.overrideDirections
    ? config.outboundLabel || "OUTBOUND"
    : status?.dir_labels?.out || "OUTBOUND";

  // S4, S5, ... are corridors, J2, ... junctions and C3, ... cordon points: each kind has its own section
  const videos = status?.videos || [];
  const corridorVideos = videos.filter((v) => /^S\d+$/.test(v.place_code || ""));
  const junctionVideos = videos.filter((v) => /^J\d+$/.test(v.place_code || ""));
  const cordonVideos = videos.filter((v) => v.section === "cordon");
  const otherVideos = videos.filter((v) => !/^[SJ]\d+$/.test(v.place_code || "") && v.section !== "cordon");
  const sections = (
    [
      ["corridors", "Corridors", corridorVideos],
      ["junctions", "Junctions", junctionVideos],
      ["cordons", "Cordon", cordonVideos],
    ] as const
  )
    .filter(([, , found]) => found.length > 0)
    .map(([id, title, found]) => ({
      id,
      title,
      codes: [...new Set(found.map((v) => v.place_code))].sort().join(", "),
      count: found.length,
    }));
  const corridorCodes = sections.find((s) => s.id === "corridors")?.codes;

  const renderCards = (shown: VideoSnapshot[]) =>
    config.widgets.cameraGrid && status && shown.length > 0 ? (
      <div className={`grid gap-3.5 sm:gap-5 ${gridColsClass}`}>
        {shown.map((v) => (
          <VideoStreamCard
            key={v.no}
            video={v}
            status={status}
            config={config}
            onControl={handleControl}
            onEditLine={(no) => setEditLineVideoNo(no)}
            onOpenHistoryReplay={(hid) => {
              setReplayHistoryId(hid);
              setActiveTab("history");
              loadHistory();
            }}
            onRefresh={pollNow}
            onToast={showToast}
          />
        ))}
      </div>
    ) : null;

  const inAndOut = (
    <>
      {/* 6-Category Fleet Summary KPIs */}
      {status && videos.length > 0 && <FleetSummaryCards config={config} status={status} />}

      {/* Directional Flow Bars */}
      <AnalyticsCharts config={config} status={status} />
    </>
  );

  return (
    <div className="min-h-screen overflow-x-hidden pb-20 sm:pb-14">
      <TopNavbar
        config={config}
        status={status}
        connected={connected}
        lastError={lastError}
        activeTab={activeTab}
        historyCount={historyItems.length}
        onSelectTab={(t) => {
          setActiveTab(t);
          if (t === "history") loadHistory();
        }}
        onControl={handleControl}
        onFinishSession={handleFinishSession}
        onOpenCustomizer={() => setDrawerOpen(true)}
      />

      <main className="mx-auto flex max-w-[1760px] flex-col gap-3.5 px-2.5 pt-3.5 sm:gap-5 sm:px-6 sm:pt-5">
        {/* Offline Connection Helper Banner */}
        {!connected && hydrated && (
          <div
            className="flex flex-col items-stretch justify-between gap-3 rounded-2xl border-2 p-3.5 text-xs sm:flex-row sm:flex-wrap sm:items-center sm:p-4"
            style={{
              backgroundColor: "var(--ui-surface)",
              borderColor: "var(--ui-accent)",
            }}
          >
            <div className="min-w-0">
              <div className="text-sm font-black uppercase" style={{ color: "var(--ui-accent)" }}>
                Waiting for RunPod GPU Backend Connection...
              </div>
              <p className="mt-0.5 break-words" style={{ color: "var(--ui-muted)" }}>
                {config.backendUrl
                  ? `Polling remote RunPod API: ${config.backendUrl} (${lastError || "connecting..."})`
                  : "Polling RunPod proxy (/backend-proxy -> :8000). If hosting externally (e.g. Vercel), click Connect RunPod Pod to paste your Pod ID."}
              </p>
            </div>
            <button
              onClick={() => setDrawerOpen(true)}
              className="w-full rounded-xl px-4 py-2.5 text-center font-black text-black transition hover:opacity-90 sm:w-auto sm:py-2"
              style={{ backgroundColor: "var(--ui-accent)" }}
            >
              Connect RunPod Pod
            </button>
          </div>
        )}

        {activeTab === "workspace" && (
          <>
            {sections.length > 1 && (
              <nav aria-label="Sections" className="flex flex-wrap gap-2 text-xs font-black">
                {sections.map((s) => (
                  <a
                    key={s.id}
                    href={`#${s.id}`}
                    className="rounded-lg border-2 px-3 py-2 transition hover:opacity-90"
                    style={{ backgroundColor: "#000000", borderColor: "var(--ui-accent)", color: "var(--ui-accent)" }}
                  >
                    {s.title}: {s.codes} ({s.count} videos) ↓
                  </a>
                ))}
              </nav>
            )}

            {/* Colombo Survey C5-C11 / S6 Place Mappings & Default C5 (C1_Lens1) 14 Videos */}
            <SurveyPresetsPanel
              config={config}
              presets={presets}
              activeVideos={status?.videos || []}
              onAdded={pollNow}
              onToast={showToast}
            />

            {/* Frontend Video URL Ingestion & Direction Selector */}
            <AddVideoUrlPanel
              config={config}
              ingestTasks={status?.ingest_tasks || []}
              modelReady={Boolean(status?.model_ready)}
              onAdded={pollNow}
              onToast={showToast}
            />

            {/* Stage Stepper + GPU & Governor Strip */}
            <TelemetryStrip
              config={config}
              status={status}
              onControl={handleControl}
            />

            {otherVideos.length > 0 && renderCards(otherVideos)}

            {/* Corridors (S4, S5): inbound and outbound counts, sheets and video cards */}
            {corridorVideos.length > 0 ? (
              <SurveySection
                id="corridors"
                title="Corridors"
                note={`${corridorCodes}: inbound and outbound counts`}
                icon={<Route className="h-5 w-5" />}
              >
                <CorridorPanel config={config} />
                <div
                  className="rounded-2xl border-2 p-3.5 sm:p-4"
                  style={{ backgroundColor: "var(--ui-surface)", borderColor: "var(--ui-border)" }}
                >
                  <h3 className="mb-2 text-sm font-black uppercase tracking-wide">Corridor live monitoring</h3>
                  <Progress videos={corridorVideos} label={(v) => `V${v.no}`} />
                </div>
                {inAndOut}
                {renderCards(corridorVideos)}
              </SurveySection>
            ) : (
              inAndOut
            )}

            {/* Junctions (J1, J2, J5, J12): turning movements from several cameras, sheets, monitoring and video cards */}
            <JunctionPanel kind="junction" config={config} videos={junctionVideos} renderCards={renderCards} />

            {/* Cordon points (C3): inbound total and turning movements from several cameras, sheets, monitoring, video cards */}
            <JunctionPanel kind="cordon" config={config} videos={cordonVideos} renderCards={renderCards} />

            {/* Compact Live Process Console Log Stream */}
            <LiveProcessLogPanel logs={logs} config={config} />
          </>
        )}

        {activeTab === "history" && (
          <HistoryPanel
            items={historyItems}
            config={config}
            initialOpenId={replayHistoryId}
            onClearInitialOpenId={() => setReplayHistoryId(null)}
            onRefreshHistory={loadHistory}
            onToast={showToast}
          />
        )}

        {activeTab === "logs" && (
          <LiveProcessLogPanel
            logs={logs}
            config={{
              ...config,
              widgets: { ...config.widgets, processLogs: true },
            }}
          />
        )}
      </main>

      {/* Draggable Yellow Counting-Line Boundary Editor */}
      <LineEditorModal
        videoNo={editLineVideoNo}
        videoName={editingVideo?.name}
        inboundLabel={inboundLabel}
        outboundLabel={outboundLabel}
        config={config}
        onClose={() => setEditLineVideoNo(null)}
        onSaved={() => {
          showToast("Yellow counting boundary & direction saved!");
          window.setTimeout(pollNow, 250);
        }}
      />

      {/* Yellow / Black / White Customization Studio */}
      <CustomizationDrawer
        open={drawerOpen}
        config={config}
        onChange={setConfig}
        onClose={() => setDrawerOpen(false)}
        onToast={showToast}
      />

      {/* High-Contrast Yellow/Black Toast */}
      {toast && (
        <div
          className="fixed bottom-3 left-3 right-3 z-50 rounded-xl border-2 px-4 py-2.5 text-center text-xs font-black shadow-2xl sm:bottom-5 sm:left-auto sm:right-5 sm:max-w-md sm:text-left"
          style={{
            backgroundColor: "#000000",
            borderColor: "#FFD600",
            color: "#FFD600",
          }}
        >
          {toast}
        </div>
      )}
    </div>
  );
}
