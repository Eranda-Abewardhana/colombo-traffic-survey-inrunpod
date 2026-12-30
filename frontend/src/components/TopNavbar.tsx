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
      <div className="mx-auto flex max-w-[1760px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        {/* Branding */}
        <div className="flex items-center gap-3">
          <div
            className="flex h-10 w-10 items-center justify-center rounded-xl border-2 font-black"
            style={{
              backgroundColor: "var(--ui-accent)",
              borderColor: "#000000",
              color: "#000000",
            }}
          >
            <Activity className="h-5 w-5 stroke-[2.5]" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-base font-extrabold tracking-tight sm:text-lg">
                {config.title || status?.ui_title || "RunPod GPU Vehicle Counter"}
              </h1>
              {config.projectBadge && (
                <span
                  className="rounded px-2 py-0.5 text-[10px] font-black uppercase tracking-wider"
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
            <p className="text-xs" style={{ color: "var(--ui-muted)" }}>
              {config.subtitle || status?.ui_subtitle}
            </p>
          </div>
        </div>

        {/* Workspace / History / Logs Switcher */}
        <nav
          className="flex items-center gap-1 rounded-xl border p-1 text-xs font-bold"
          style={{
            backgroundColor: "var(--ui-surface-alt)",
            borderColor: "var(--ui-border)",
          }}
        >
          <button
            onClick={() => onSelectTab("workspace")}
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition"
            style={{
              backgroundColor: activeTab === "workspace" ? "var(--ui-accent)" : "transparent",
              color: activeTab === "workspace" ? "#000000" : "var(--ui-text)",
            }}
          >
            <Video className="h-3.5 w-3.5" />
            Live Workspace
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
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition"
            style={{
              backgroundColor: activeTab === "history" ? "var(--ui-accent)" : "transparent",
              color: activeTab === "history" ? "#000000" : "var(--ui-text)",
            }}
          >
            <History className="h-3.5 w-3.5" />
            History & Replay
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
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition"
            style={{
              backgroundColor: activeTab === "logs" ? "var(--ui-accent)" : "transparent",
              color: activeTab === "logs" ? "#000000" : "var(--ui-text)",
            }}
          >
            <Terminal className="h-3.5 w-3.5" />
            Process Logs
          </button>
        </nav>

        {/* Status & Controls */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div
            className="flex items-center gap-2 rounded-lg border px-2.5 py-1.5 font-semibold"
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
              className="inline-flex items-center gap-1.5 rounded-lg border-2 px-3 py-1.5 text-xs font-black shadow transition hover:opacity-90"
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
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-black text-black shadow transition hover:opacity-90"
            style={{ backgroundColor: "var(--ui-accent)" }}
          >
            <Play className="h-3.5 w-3.5 fill-black" /> Start All
          </button>

          <button
            onClick={() => onControl("pause_all")}
            className="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-bold transition hover:opacity-85"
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
            className="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-bold transition hover:opacity-85"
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
            className="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-bold transition hover:opacity-85"
            style={{
              backgroundColor: "var(--ui-surface)",
              borderColor: "var(--ui-border)",
            }}
          >
            <Download className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} /> ZIP
          </a>

          <button
            onClick={onFinishSession}
            className="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-bold transition hover:opacity-85"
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
            className="inline-flex items-center gap-1.5 rounded-lg border-2 px-3 py-1.5 text-xs font-black transition hover:opacity-90"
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
