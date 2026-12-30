"use client";

import React from "react";
import {
  Activity,
  Download,
  History,
  Pause,
  Play,
  Power,
  RotateCcw,
  Sliders,
  Square,
  Terminal,
  Video,
  Wifi,
  WifiOff,
} from "lucide-react";
import { buildMediaUrl } from "@/lib/api";
import { PipelineStatus, UICustomizationConfig } from "@/types/pipeline";

export type ActiveTab = "workspace" | "history" | "logs";

interface TopNavbarProps {
  config: UICustomizationConfig;
  status: PipelineStatus | null;
  connected: boolean;
  lastError: string | null;
  activeTab: ActiveTab;
  historyCount: number;
  onSelectTab: (tab: ActiveTab) => void;
  onControl: (action: string, extra?: Record<string, unknown>) => void;
  onFinishSession: () => void;
  onOpenCustomizer: () => void;
}

export default function TopNavbar({
  config,
  status,
  connected,
  lastError,
  activeTab,
  historyCount,
  onSelectTab,
  onControl,
  onFinishSession,
  onOpenCustomizer,
}: TopNavbarProps) {
  const phaseLabel = status?.phase
    ? status.phase.replace(/_/g, " ").toUpperCase()
    : connected
    ? "READY"
    : "CONNECTING";

  const zipUrl = buildMediaUrl(config.backendUrl, "/api/download_all.zip?include_review=true");
  const failedCount =
    status?.n_failed ??
    status?.videos.filter((v) => v.state === "failed").length ??
    0;

  return (
    <header
      className="sticky top-0 z-40 border-b transition-colors"
      style={{
        backgroundColor: config.glassmorphism
          ? "color-mix(in srgb, var(--ui-bg) 90%, transparent)"
          : "var(--ui-surface)",
        backdropFilter: config.glassmorphism ? "blur(12px)" : "none",
        borderColor: "var(--ui-border)",
      }}
    >
      <div className="mx-auto flex max-w-[1760px] flex-col gap-2.5 px-3 py-2.5 sm:px-6 sm:py-3 xl:flex-row xl:flex-wrap xl:items-center xl:justify-between xl:gap-3">
        {/* Top Row on Mobile: Branding + Connection Status Pill */}
        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2.5 sm:gap-3">
            <div
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border-2 font-black sm:h-10 sm:w-10"
              style={{
                backgroundColor: "var(--ui-accent)",
                borderColor: "#000000",
                color: "#000000",
              }}
            >
              <Activity className="h-4 w-4 stroke-[2.5] sm:h-5 sm:w-5" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
                <h1 className="truncate text-sm font-extrabold tracking-tight sm:text-lg">
                  {config.title || status?.ui_title || "RunPod GPU Vehicle Counter"}
                </h1>
                {config.projectBadge && (
                  <span
                    className="hidden rounded px-2 py-0.5 text-[10px] font-black uppercase tracking-wider sm:inline-block"
                    style={{
                      backgroundColor: "var(--ui-accent)",
                      color: "#000000",
                    }}
                  >
                    {config.projectBadge}
                  </span>
                )}
                {status?.deploy_sha && (
                  <span
                    className="rounded border px-1.5 py-0.5 font-mono text-[10px] font-bold"
                    style={{
                      borderColor: "var(--ui-border)",
                      color: "var(--ui-muted)",
                    }}
                    title={`Deployed commit: ${status.deploy_sha}`}
                  >
                    {status.deploy_sha.slice(0, 7)}
                  </span>
                )}
              </div>
              <p className="hidden truncate text-xs sm:block" style={{ color: "var(--ui-muted)" }}>
                {config.subtitle || status?.ui_subtitle}
              </p>
            </div>
          </div>

          {/* Mobile Status Indicator */}
          <div
            className="flex shrink-0 items-center gap-1.5 rounded-lg border px-2 py-1 font-semibold xl:hidden"
            style={{
              backgroundColor: "var(--ui-surface-alt)",
              borderColor: connected ? "var(--ui-accent)" : "var(--ui-border)",
            }}
            title={lastError || "RunPod GPU Telemetry Status"}
          >
            {connected ? (
              <Wifi className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} />
            ) : (
              <WifiOff className="h-3.5 w-3.5 opacity-60" />
            )}
            <span className="font-mono text-[10px] font-bold">
              {connected ? phaseLabel : "OFFLINE"}
            </span>
          </div>
        </div>

        {/* Workspace / History / Logs Switcher (Full-width 3-col grid on mobile, inline pills on desktop) */}
        <nav
          className="grid w-full grid-cols-3 gap-1 rounded-xl border p-1 text-[11px] font-bold sm:flex sm:w-auto sm:items-center sm:text-xs"
          style={{
            backgroundColor: "var(--ui-surface-alt)",
            borderColor: "var(--ui-border)",
          }}
        >
          <button
            onClick={() => onSelectTab("workspace")}
            className="inline-flex items-center justify-center gap-1 rounded-lg px-2 py-2 transition sm:gap-1.5 sm:px-3 sm:py-1.5"
            style={{
              backgroundColor: activeTab === "workspace" ? "var(--ui-accent)" : "transparent",
              color: activeTab === "workspace" ? "#000000" : "var(--ui-text)",
            }}
          >
            <Video className="h-3.5 w-3.5 shrink-0" />
            <span className="truncate">
              <span className="hidden sm:inline">Live </span>Workspace
            </span>
            {status && status.videos.length > 0 && (
              <span
                className="rounded-full px-1.5 py-0.2 text-[10px] font-black"
                style={{
                  backgroundColor: activeTab === "workspace" ? "#000000" : "var(--ui-accent)",
                  color: activeTab === "workspace" ? "var(--ui-accent)" : "#000000",
                }}
              >
                {status.videos.length}
              </span>
            )}
          </button>

          <button
            onClick={() => onSelectTab("history")}
            className="inline-flex items-center justify-center gap-1 rounded-lg px-2 py-2 transition sm:gap-1.5 sm:px-3 sm:py-1.5"
            style={{
              backgroundColor: activeTab === "history" ? "var(--ui-accent)" : "transparent",
              color: activeTab === "history" ? "#000000" : "var(--ui-text)",
            }}
          >
            <History className="h-3.5 w-3.5 shrink-0" />
            <span className="truncate">
              History<span className="hidden sm:inline"> &amp; Replay</span>
            </span>
            <span
              className="rounded-full px-1.5 py-0.2 text-[10px] font-black"
              style={{
                backgroundColor: activeTab === "history" ? "#000000" : "var(--ui-accent)",
                color: activeTab === "history" ? "var(--ui-accent)" : "#000000",
              }}
            >
              {historyCount}
            </span>
          </button>

          <button
            onClick={() => onSelectTab("logs")}
            className="inline-flex items-center justify-center gap-1 rounded-lg px-2 py-2 transition sm:gap-1.5 sm:px-3 sm:py-1.5"
            style={{
              backgroundColor: activeTab === "logs" ? "var(--ui-accent)" : "transparent",
              color: activeTab === "logs" ? "#000000" : "var(--ui-text)",
            }}
          >
            <Terminal className="h-3.5 w-3.5 shrink-0" />
            <span className="truncate">
              <span className="hidden sm:inline">Process </span>Logs
            </span>
          </button>
        </nav>

        {/* Status & Controls (Swipeable horizontal bar on narrow phones, wrapped row on desktop) */}
        <div className="no-scrollbar flex w-full items-center gap-1.5 overflow-x-auto pb-0.5 text-xs sm:flex-wrap sm:gap-2 sm:overflow-visible sm:pb-0 xl:w-auto">
          <div
            className="hidden items-center gap-2 rounded-lg border px-2.5 py-1.5 font-semibold xl:flex"
            style={{
              backgroundColor: "var(--ui-surface-alt)",
              borderColor: connected ? "var(--ui-accent)" : "var(--ui-border)",
            }}
            title={lastError || "RunPod GPU Telemetry Status"}
          >
            {connected ? (
              <Wifi className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} />
            ) : (
              <WifiOff className="h-3.5 w-3.5 opacity-60" />
            )}
            <span className="font-mono text-[11px] font-bold">
              {connected ? phaseLabel : "OFFLINE"}
            </span>
          </div>

          {failedCount > 0 && (
            <button
              onClick={() => onControl("resume_failed")}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border-2 px-3 py-2 text-xs font-black shadow transition hover:opacity-90 sm:py-1.5"
              style={{
                backgroundColor: "#000000",
                borderColor: "var(--ui-accent)",
                color: "var(--ui-accent)",
              }}
              title="Resume all failed videos from their exact interrupted timestamp"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Resume Failed ({failedCount})
            </button>
          )}

          <button
            onClick={() => onControl("start_all")}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-black text-black shadow transition hover:opacity-90 sm:py-1.5"
            style={{ backgroundColor: "var(--ui-accent)" }}
          >
            <Play className="h-3.5 w-3.5 fill-black" /> Start All
          </button>

          <button
            onClick={() => onControl("pause_all")}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border px-2.5 py-2 text-xs font-bold transition hover:opacity-85 sm:py-1.5"
            style={{
              backgroundColor: "var(--ui-surface)",
              borderColor: "var(--ui-border)",
            }}
          >
            <Pause className="h-3.5 w-3.5" /> Pause
          </button>

          <button
            onClick={() => {
              if (window.confirm("Stop active videos and archive their counts & videos to History?")) {
                onControl("stop_all");
              }
            }}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border px-2.5 py-2 text-xs font-bold transition hover:opacity-85 sm:py-1.5"
            style={{
              backgroundColor: "var(--ui-surface)",
              borderColor: "var(--ui-border)",
            }}
            title="Stop active runs and save to History"
          >
            <Square className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} /> Save All
          </button>

          <a
            href={zipUrl}
            target="_blank"
            rel="noreferrer"
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border px-2.5 py-2 text-xs font-bold transition hover:opacity-85 sm:py-1.5"
            style={{
              backgroundColor: "var(--ui-surface)",
              borderColor: "var(--ui-border)",
            }}
          >
            <Download className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} /> ZIP
          </a>

          <button
            onClick={onFinishSession}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border px-2.5 py-2 text-xs font-bold transition hover:opacity-85 sm:py-1.5"
            style={{
              backgroundColor: "var(--ui-surface-alt)",
              borderColor: "var(--ui-border)",
            }}
            title="Finish CI/CD session, upload artifacts to GitHub, and stop/terminate RunPod GPU"
          >
            <Power className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} /> Finish CI
          </button>

          <button
            onClick={onOpenCustomizer}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border-2 px-3 py-2 text-xs font-black transition hover:opacity-90 sm:py-1.5"
            style={{
              backgroundColor: "#000000",
              borderColor: "var(--ui-accent)",
              color: "#FFFFFF",
            }}
          >
            <Sliders className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} /> Customize
          </button>
        </div>
      </div>
    </header>
  );
}
