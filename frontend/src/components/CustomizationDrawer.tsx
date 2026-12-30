"use client";

import React, { useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Check,
  Download,
  Eye,
  EyeOff,
  LayoutGrid,
  Link2,
  Palette,
  RefreshCw,
  RotateCcw,
  Upload,
  X,
} from "lucide-react";
import {
  DEFAULT_UI_CONFIG,
  THEME_PRESETS,
  normalizeBackendInput,
} from "@/lib/defaults";
import { syncCustomizationToBackend } from "@/lib/api";
import {
  CardDensity,
  StreamMode,
  ThemePresetId,
  UICustomizationConfig,
} from "@/types/pipeline";

interface CustomizationDrawerProps {
  open: boolean;
  config: UICustomizationConfig;
  onChange: (next: UICustomizationConfig) => void;
  onClose: () => void;
  onToast: (msg: string) => void;
}

const ACCENT_SWATCHES = ["#FFD600", "#FACC15", "#EAB308", "#FFFFFF"];

export default function CustomizationDrawer({
  open,
  config,
  onChange,
  onClose,
  onToast,
}: CustomizationDrawerProps) {
  const [tab, setTab] = useState<"connect" | "theme" | "vehicles" | "widgets">("connect");
  const [syncing, setSyncing] = useState(false);

  if (!open) return null;

  const update = (patch: Partial<UICustomizationConfig>) => {
    onChange({ ...config, ...patch });
  };

  const moveCategory = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= config.categoryOrder.length) return;
    const next = [...config.categoryOrder];
    const [item] = next.splice(idx, 1);
    next.splice(target, 0, item);
    update({ categoryOrder: next });
  };

  const toggleCategoryHidden = (cat: string) => {
    const exists = config.hiddenCategories.includes(cat);
    update({
      hiddenCategories: exists
        ? config.hiddenCategories.filter((c) => c !== cat)
        : [...config.hiddenCategories, cat],
    });
  };

  const handlePushToBackend = async () => {
    setSyncing(true);
    try {
      await syncCustomizationToBackend(config);
      onToast("Synced colors, labels, and HUD settings to RunPod GPU backend!");
    } catch (err: unknown) {
      onToast(err instanceof Error ? err.message : "Failed to sync to backend");
    } finally {
      setSyncing(false);
    }
  };

  const handleExportJson = () => {
    const blob = new Blob([JSON.stringify(config, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "vehicle_counter_ui_preset.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleImportJson = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(String(reader.result));
        onChange({ ...DEFAULT_UI_CONFIG, ...parsed });
        onToast("Imported UI customization preset!");
      } catch {
        onToast("Invalid JSON preset file");
      }
    };
    reader.readAsText(file);
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/80 backdrop-blur-sm">
      <div
        className="flex h-[100dvh] w-full max-w-xl flex-col border-l-2 shadow-2xl"
        style={{
          backgroundColor: "var(--ui-surface)",
          borderColor: "var(--ui-accent)",
        }}
      >
        <div
          className="flex items-center justify-between border-b px-5 py-4"
          style={{ borderColor: "var(--ui-border)" }}
        >
          <div>
            <h2 className="text-base font-black uppercase tracking-wide">
              Yellow / Black / White UI Studio
            </h2>
            <p className="text-xs" style={{ color: "var(--ui-muted)" }}>
              Customize RunPod connection, theme contrast, 6 vehicle classes, and layout widgets.
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg border p-1.5 transition hover:border-[#FFD600]"
            style={{ borderColor: "var(--ui-border)" }}
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div
          className="grid grid-cols-4 border-b text-xs font-black"
          style={{
            backgroundColor: "var(--ui-surface-alt)",
            borderColor: "var(--ui-border)",
          }}
        >
          {[
            { id: "connect", label: "Pod & Brand", icon: Link2 },
            { id: "theme", label: "Theme & Grid", icon: Palette },
            { id: "vehicles", label: "6 Classes", icon: RefreshCw },
            { id: "widgets", label: "Widgets", icon: LayoutGrid },
          ].map((t) => {
            const Icon = t.icon;
            const active = tab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id as typeof tab)}
                className="flex items-center justify-center gap-1.5 border-b-2 py-3 transition"
                style={{
                  borderColor: active ? "var(--ui-accent)" : "transparent",
                  color: active ? "var(--ui-accent)" : "var(--ui-muted)",
                }}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5 text-xs">
          {tab === "connect" && (
            <>
              <div className="space-y-2">
                <label className="block font-bold">RunPod Pod ID or Backend API URL</label>
                <input
                  type="text"
                  value={config.backendUrl}
                  onChange={(e) => update({ backendUrl: e.target.value })}
                  onBlur={(e) =>
                    update({ backendUrl: normalizeBackendInput(e.target.value) })
                  }
                  placeholder="Leave blank on RunPod port 3000, or paste Pod ID / https://<pod>-8000.proxy.runpod.net"
                  className="w-full rounded-lg border px-3 py-2 font-mono text-xs outline-none"
                  style={{
                    backgroundColor: "var(--ui-surface-alt)",
                    borderColor: "var(--ui-border)",
                  }}
                />
              </div>

              <div className="space-y-2">
                <label className="block font-bold">Dashboard PIN / API Auth Token (optional)</label>
                <input
                  type="password"
                  value={config.authPinOrToken}
                  onChange={(e) => update({ authPinOrToken: e.target.value })}
                  placeholder="Matches DASHBOARD_PIN in GitHub Secrets"
                  className="w-full rounded-lg border px-3 py-2 font-mono text-xs outline-none"
                  style={{
                    backgroundColor: "var(--ui-surface-alt)",
                    borderColor: "var(--ui-border)",
                  }}
                />
              </div>

              <hr style={{ borderColor: "var(--ui-border)" }} />

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="space-y-1.5 sm:col-span-2">
                  <label className="block font-bold">Dashboard Title</label>
                  <input
                    type="text"
                    value={config.title}
                    onChange={(e) => update({ title: e.target.value })}
                    className="w-full rounded-lg border px-3 py-2 outline-none"
                    style={{
                      backgroundColor: "var(--ui-surface-alt)",
                      borderColor: "var(--ui-border)",
                    }}
                  />
                </div>

                <div className="space-y-1.5">
                  <label className="block font-bold">Subtitle</label>
                  <input
                    type="text"
                    value={config.subtitle}
                    onChange={(e) => update({ subtitle: e.target.value })}
                    className="w-full rounded-lg border px-3 py-2 outline-none"
                    style={{
                      backgroundColor: "var(--ui-surface-alt)",
                      borderColor: "var(--ui-border)",
                    }}
                  />
                </div>

                <div className="space-y-1.5">
                  <label className="block font-bold">Header Badge</label>
                  <input
                    type="text"
                    value={config.projectBadge}
                    onChange={(e) => update({ projectBadge: e.target.value })}
                    className="w-full rounded-lg border px-3 py-2 outline-none"
                    style={{
                      backgroundColor: "var(--ui-surface-alt)",
                      borderColor: "var(--ui-border)",
                    }}
                  />
                </div>
              </div>

              <hr style={{ borderColor: "var(--ui-border)" }} />

              <div className="space-y-3">
                <label className="flex items-center gap-2 font-bold">
                  <input
                    type="checkbox"
                    checked={config.overrideDirections}
                    onChange={(e) =>
                      update({ overrideDirections: e.target.checked })
                    }
                  />
                  <span>Custom Road / Survey Direction Names</span>
                </label>

                {config.overrideDirections && (
                  <div className="grid grid-cols-2 gap-3">
                    <input
                      type="text"
                      value={config.inboundLabel}
                      onChange={(e) => update({ inboundLabel: e.target.value })}
                      placeholder="Inbound Name"
                      className="w-full rounded-lg border px-2.5 py-1.5 outline-none"
                      style={{
                        backgroundColor: "var(--ui-surface-alt)",
                        borderColor: "var(--ui-border)",
                      }}
                    />
                    <input
                      type="text"
                      value={config.inboundShort}
                      onChange={(e) => update({ inboundShort: e.target.value })}
                      placeholder="Inbound Short (IN)"
                      className="w-full rounded-lg border px-2.5 py-1.5 outline-none"
                      style={{
                        backgroundColor: "var(--ui-surface-alt)",
                        borderColor: "var(--ui-border)",
                      }}
                    />
                    <input
                      type="text"
                      value={config.outboundLabel}
                      onChange={(e) => update({ outboundLabel: e.target.value })}
                      placeholder="Outbound Name"
                      className="w-full rounded-lg border px-2.5 py-1.5 outline-none"
                      style={{
                        backgroundColor: "var(--ui-surface-alt)",
                        borderColor: "var(--ui-border)",
                      }}
                    />
                    <input
                      type="text"
                      value={config.outboundShort}
                      onChange={(e) => update({ outboundShort: e.target.value })}
                      placeholder="Outbound Short (OUT)"
                      className="w-full rounded-lg border px-2.5 py-1.5 outline-none"
                      style={{
                        backgroundColor: "var(--ui-surface-alt)",
                        borderColor: "var(--ui-border)",
                      }}
                    />
                  </div>
                )}
              </div>
            </>
          )}

          {tab === "theme" && (
            <>
              <div className="space-y-2">
                <label className="block font-bold">Yellow / Black / White Contrast Mode</label>
                <div className="grid grid-cols-1 gap-2.5">
                  {(Object.keys(THEME_PRESETS) as ThemePresetId[]).map((id) => {
                    const preset = THEME_PRESETS[id];
                    const active = config.theme === id;
                    return (
                      <button
                        key={id}
                        onClick={() => update({ theme: id })}
                        className="flex items-center justify-between rounded-xl border-2 p-3 text-left font-black transition"
                        style={{
                          backgroundColor: preset.surface,
                          color: preset.text,
                          borderColor: active ? "#FFD600" : preset.border,
                        }}
                      >
                        <span>{preset.name}</span>
                        {active && <Check className="h-4 w-4 text-[#FFD600]" />}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="space-y-2">
                <label className="block font-bold">Yellow Accent Shade</label>
                <div className="flex flex-wrap items-center gap-2">
                  {ACCENT_SWATCHES.map((col) => (
                    <button
                      key={col}
                      onClick={() => update({ accentColor: col })}
                      className="h-8 w-8 rounded-full border-2 transition"
                      style={{
                        backgroundColor: col,
                        borderColor: config.accentColor === col ? "#FFFFFF" : "#000000",
                      }}
                    />
                  ))}
                  <input
                    type="color"
                    value={config.accentColor}
                    onChange={(e) => update({ accentColor: e.target.value })}
                    className="h-8 w-12 cursor-pointer rounded bg-transparent"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <label className="block font-bold">Camera Grid Columns</label>
                  <select
                    value={String(config.gridColumns)}
                    onChange={(e) => {
                      const val = e.target.value;
                      update({
                        gridColumns:
                          val === "auto" ? "auto" : (Number(val) as 1 | 2 | 3),
                      });
                    }}
                    className="w-full rounded-lg border px-3 py-2 outline-none"
                    style={{
                      backgroundColor: "var(--ui-surface-alt)",
                      borderColor: "var(--ui-border)",
                    }}
                  >
                    <option value="auto">Auto Responsive</option>
                    <option value="1">1 Column (Theater)</option>
                    <option value="2">2 Columns</option>
                    <option value="3">3 Columns</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label className="block font-bold">Card Spacing</label>
                  <select
                    value={config.density}
                    onChange={(e) =>
                      update({ density: e.target.value as CardDensity })
                    }
                    className="w-full rounded-lg border px-3 py-2 outline-none"
                    style={{
                      backgroundColor: "var(--ui-surface-alt)",
                      borderColor: "var(--ui-border)",
                    }}
                  >
                    <option value="compact">Compact</option>
                    <option value="comfortable">Comfortable</option>
                    <option value="spacious">Spacious</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label className="block font-bold">Live Video Mode</label>
                  <select
                    value={config.streamMode}
                    onChange={(e) =>
                      update({ streamMode: e.target.value as StreamMode })
                    }
                    className="w-full rounded-lg border px-3 py-2 outline-none"
                    style={{
                      backgroundColor: "var(--ui-surface-alt)",
                      borderColor: "var(--ui-border)",
                    }}
                  >
                    <option value="live_sync">Zero-Delay Synced Stream (0ms)</option>
                    <option value="snapshot">Low-Bandwidth Snapshots</option>
                    <option value="metrics">Metrics Only</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label className="block font-bold">Status Poll Rate</label>
                  <select
                    value={config.pollIntervalMs}
                    onChange={(e) =>
                      update({ pollIntervalMs: Number(e.target.value) })
                    }
                    className="w-full rounded-lg border px-3 py-2 outline-none"
                    style={{
                      backgroundColor: "var(--ui-surface-alt)",
                      borderColor: "var(--ui-border)",
                    }}
                  >
                    <option value={750}>Fast (0.75s)</option>
                    <option value={1200}>Balanced (1.2s)</option>
                    <option value={2500}>Eco (2.5s)</option>
                  </select>
                </div>
              </div>
            </>
          )}

          {tab === "vehicles" && (
            <>
              <div className="space-y-2">
                {config.categoryOrder.map((cat, idx) => {
                  const hidden = config.hiddenCategories.includes(cat);
                  const col = config.categoryColors[cat] || "#FFD600";
                  const lbl = config.categoryLabels[cat] || cat;
                  return (
                    <div
                      key={cat}
                      className="flex items-center gap-2 rounded-xl border p-2.5"
                      style={{
                        backgroundColor: "var(--ui-surface-alt)",
                        borderColor: "var(--ui-border)",
                        opacity: hidden ? 0.5 : 1,
                      }}
                    >
                      <input
                        type="color"
                        value={col}
                        onChange={(e) =>
                          update({
                            categoryColors: {
                              ...config.categoryColors,
                              [cat]: e.target.value,
                            },
                          })
                        }
                        className="h-7 w-8 shrink-0 cursor-pointer rounded bg-transparent"
                      />
                      <div className="w-24 shrink-0 font-mono text-[11px]" style={{ color: "var(--ui-muted)" }}>
                        {cat}
                      </div>
                      <input
                        type="text"
                        value={lbl}
                        onChange={(e) =>
                          update({
                            categoryLabels: {
                              ...config.categoryLabels,
                              [cat]: e.target.value,
                            },
                          })
                        }
                        className="min-w-0 flex-1 rounded-lg border px-2.5 py-1 font-bold outline-none"
                        style={{
                          backgroundColor: "var(--ui-surface)",
                          borderColor: "var(--ui-border)",
                        }}
                      />
                      <button
                        onClick={() => moveCategory(idx, -1)}
                        disabled={idx === 0}
                        className="rounded p-1 hover:opacity-80 disabled:opacity-30"
                      >
                        <ArrowUp className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={() => moveCategory(idx, 1)}
                        disabled={idx === config.categoryOrder.length - 1}
                        className="rounded p-1 hover:opacity-80 disabled:opacity-30"
                      >
                        <ArrowDown className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={() => toggleCategoryHidden(cat)}
                        className="rounded p-1 hover:opacity-80"
                      >
                        {hidden ? (
                          <EyeOff className="h-3.5 w-3.5" />
                        ) : (
                          <Eye className="h-3.5 w-3.5" style={{ color: "var(--ui-accent)" }} />
                        )}
                      </button>
                    </div>
                  );
                })}
              </div>

              <div className="space-y-2 pt-2">
                <label className="flex items-center gap-2 font-bold">
                  <input
                    type="checkbox"
                    checked={config.showTrackId}
                    onChange={(e) => update({ showTrackId: e.target.checked })}
                  />
                  <span>Show ByteTrack #ID on Video Bounding Boxes</span>
                </label>

                <label className="flex items-center gap-2 font-bold">
                  <input
                    type="checkbox"
                    checked={config.showCo2}
                    onChange={(e) => update({ showCo2: e.target.checked })}
                  />
                  <span>Enable CO2 Emissions Column on Video HUD & CSVs</span>
                </label>
              </div>
            </>
          )}

          {tab === "widgets" && (
            <>
              <div className="space-y-2.5">
                {(
                  [
                    ["pipelineStepper", "RunPod GPU Engine Stage Stepper"],
                    ["gpuTelemetry", "GPU VRAM / NVDEC / NVENC & Governor Bar"],
                    ["fleetKpis", "6-Category Fleet Summary KPI Cards"],
                    ["analyticsCharts", "Directional Flow Distribution Bars"],
                    ["cameraGrid", "Live Zero-Delay Camera Grid"],
                    ["processLogs", "Live RunPod & CI/CD Process Log Stream"],
                  ] as const
                ).map(([key, label]) => (
                  <label
                    key={key}
                    className="flex items-center justify-between rounded-xl border p-3 font-bold"
                    style={{
                      backgroundColor: "var(--ui-surface-alt)",
                      borderColor: "var(--ui-border)",
                    }}
                  >
                    <span>{label}</span>
                    <input
                      type="checkbox"
                      checked={config.widgets[key]}
                      onChange={(e) =>
                        update({
                          widgets: {
                            ...config.widgets,
                            [key]: e.target.checked,
                          },
                        })
                      }
                    />
                  </label>
                ))}
              </div>

              <hr style={{ borderColor: "var(--ui-border)" }} />

              <div className="flex flex-wrap gap-2">
                <button
                  onClick={handleExportJson}
                  className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 font-bold"
                  style={{
                    backgroundColor: "var(--ui-surface-alt)",
                    borderColor: "var(--ui-border)",
                  }}
                >
                  <Download className="h-3.5 w-3.5" /> Export JSON
                </button>

                <label
                  className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border px-3 py-2 font-bold"
                  style={{
                    backgroundColor: "var(--ui-surface-alt)",
                    borderColor: "var(--ui-border)",
                  }}
                >
                  <Upload className="h-3.5 w-3.5" /> Import JSON
                  <input
                    type="file"
                    accept="application/json"
                    onChange={handleImportJson}
                    className="hidden"
                  />
                </label>

                <button
                  onClick={() => {
                    onChange({ ...DEFAULT_UI_CONFIG });
                    onToast("Reset UI theme & options to Yellow/Black/White defaults.");
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 font-bold"
                  style={{
                    borderColor: "var(--ui-accent)",
                    color: "var(--ui-accent)",
                  }}
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Reset Defaults
                </button>
              </div>
            </>
          )}
        </div>

        <div
          className="flex items-center justify-between gap-2 border-t px-5 py-3.5 text-xs"
          style={{
            backgroundColor: "var(--ui-surface-alt)",
            borderColor: "var(--ui-border)",
          }}
        >
          <button
            disabled={syncing}
            onClick={handlePushToBackend}
            className="inline-flex items-center gap-1.5 rounded-lg px-4 py-2 font-black text-black shadow transition hover:opacity-90 disabled:opacity-50"
            style={{ backgroundColor: "var(--ui-accent)" }}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
            {syncing ? "Syncing..." : "Sync HUD to RunPod Backend"}
          </button>

          <button
            onClick={onClose}
            className="rounded-lg border px-4 py-2 font-bold"
            style={{
              backgroundColor: "var(--ui-surface)",
              borderColor: "var(--ui-border)",
            }}
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
