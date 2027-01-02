import { normalizeBackendInput } from "@/lib/defaults";
import {
  ArmGate,
  Corridor,
  CorridorSheet,
  CountMode,
  GatesInfo,
  HistoryRecord,
  Junction,
  LineInfo,
  LogsResponse,
  OdCounts,
  PipelineStatus,
  PlaceKind,
  PresetsPayload,
  TwoLines,
  UICustomizationConfig,
} from "@/types/pipeline";

export function resolveApiBase(backendUrl: string): string {
  const normalized = normalizeBackendInput(backendUrl);
  return normalized || "/backend-proxy";
}

/**
 * Resolves direct backend HTTP origin (bypassing Next.js rewrite when possible for zero-hop Range MP4 & WebSockets).
 */
export function resolveDirectBackendOrigin(backendUrl: string): string | null {
  const normalized = normalizeBackendInput(backendUrl);
  if (normalized) return normalized;
  if (typeof window === "undefined") return null;

  const { protocol, hostname, port } = window.location;
  // RunPod HTTP Proxy pattern: <podId>-3000.proxy.runpod.net -> <podId>-8000.proxy.runpod.net
  const rpMatch = hostname.match(/^([a-z0-9-]+)-\d+\.proxy\.runpod\.net$/i);
  if (rpMatch) {
    return `${protocol}//${rpMatch[1]}-8000.proxy.runpod.net`;
  }
  // Local dev pattern: localhost:3000 / 127.0.0.1:3000 -> :8000
  if ((hostname === "localhost" || hostname === "127.0.0.1") && port === "3000") {
    return `${protocol}//${hostname}:8000`;
  }
  return null;
}

export function resolveWebSocketUrl(backendUrl: string, relativePath: string): string | null {
  const direct = resolveDirectBackendOrigin(backendUrl);
  if (!direct) return null;
  const wsBase = direct.replace(/^http/i, "ws");
  const path = relativePath.startsWith("/") ? relativePath : `/${relativePath}`;
  return `${wsBase}${path}`;
}

export function buildMediaUrl(backendUrl: string, relativePath: string, preferDirect = false): string {
  const path = relativePath.startsWith("/") ? relativePath : `/${relativePath}`;
  if (preferDirect) {
    const direct = resolveDirectBackendOrigin(backendUrl);
    if (direct) return `${direct}${path}`;
  }
  return `${resolveApiBase(backendUrl)}${path}`;
}

function authHeaders(authPinOrToken: string): Record<string, string> {
  const hdrs: Record<string, string> = { "Content-Type": "application/json" };
  const val = authPinOrToken.trim();
  if (val) {
    hdrs["Authorization"] = `Bearer ${val}`;
    hdrs["X-Dashboard-Pin"] = val;
  }
  return hdrs;
}

export async function fetchPipelineStatus(backendUrl: string): Promise<PipelineStatus> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/status`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Status HTTP ${res.status}`);
  }
  return res.json();
}

export async function fetchPipelineLogs(
  backendUrl: string,
  sinceSeq: number = 0,
  limit: number = 600
): Promise<LogsResponse> {
  const res = await fetch(
    `${resolveApiBase(backendUrl)}/api/logs?since=${sinceSeq}&limit=${limit}`,
    { cache: "no-store" }
  );
  if (!res.ok) {
    throw new Error(`Logs HTTP ${res.status}`);
  }
  return res.json();
}

export async function fetchPresets(backendUrl: string): Promise<PresetsPayload> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/presets`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Presets HTTP ${res.status}`);
  }
  return res.json();
}

export async function addVideoUrls(
  backendUrl: string,
  authPinOrToken: string,
  payload: {
    urls?: string;
    items?: {
      url: string;
      count_mode: CountMode | "auto" | "";
      inbound: string;
      name?: string;
      place_code?: string;
      line?: [number, number][] | null;
      gates?: ArmGate[];
    }[];
    count_mode?: CountMode | "auto";
    inbound?: string;
    start_min: number;
    end_min: number | "full";
    auto_start: boolean;
  }
): Promise<void> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/videos/add`, {
    method: "POST",
    headers: authHeaders(authPinOrToken),
    body: JSON.stringify({
      ...payload,
      pin: authPinOrToken.trim(),
      token: authPinOrToken.trim(),
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Failed to add video URLs (${res.status})`);
  }
}

export async function updateVideoConfig(
  backendUrl: string,
  authPinOrToken: string,
  videoNo: number,
  payload: {
    count_mode?: CountMode;
    restart?: boolean;
    auto_start?: boolean;
  }
): Promise<void> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/videos/${videoNo}/config`, {
    method: "POST",
    headers: authHeaders(authPinOrToken),
    body: JSON.stringify({
      ...payload,
      pin: authPinOrToken.trim(),
      token: authPinOrToken.trim(),
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Failed to update video config (${res.status})`);
  }
}

export async function removeWorkspaceVideo(
  backendUrl: string,
  authPinOrToken: string,
  videoNo: number
): Promise<void> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/videos/${videoNo}`, {
    method: "DELETE",
    headers: authHeaders(authPinOrToken),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Failed to remove video (${res.status})`);
  }
}

export async function sendControlAction(
  backendUrl: string,
  authPinOrToken: string,
  action: string,
  extra: Record<string, unknown> = {}
): Promise<void> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/control`, {
    method: "POST",
    headers: authHeaders(authPinOrToken),
    body: JSON.stringify({
      action,
      pin: authPinOrToken.trim(),
      token: authPinOrToken.trim(),
      ...extra,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Control failed (${res.status})`);
  }
}

export async function finishCiSession(
  backendUrl: string,
  authPinOrToken: string
): Promise<void> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/session/finish`, {
    method: "POST",
    headers: authHeaders(authPinOrToken),
    body: JSON.stringify({
      pin: authPinOrToken.trim(),
      token: authPinOrToken.trim(),
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Finish session failed (${res.status})`);
  }
}

export async function fetchLineConfig(backendUrl: string, videoNo: number): Promise<LineInfo> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/line/${videoNo}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Failed to fetch line config (${res.status})`);
  }
  return res.json();
}

export async function triggerAutoDetectLine(
  backendUrl: string,
  authPinOrToken: string,
  videoNo: number
): Promise<{ line: [number, number][]; inbound: "left" | "right" | "up" | "down" }> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/line/${videoNo}/autodetect`, {
    method: "POST",
    headers: authHeaders(authPinOrToken),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Auto-detect failed (${res.status})`);
  }
  return res.json();
}

export async function saveLineConfig(
  backendUrl: string,
  authPinOrToken: string,
  videoNo: number,
  line: [number, number][],
  inbound: string,
  countMode: CountMode,
  autoStart: boolean = false,
  lines: TwoLines | null = null
): Promise<void> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/line/${videoNo}`, {
    method: "POST",
    headers: authHeaders(authPinOrToken),
    body: JSON.stringify({
      line,
      lines,
      inbound,
      count_mode: countMode,
      auto_start: autoStart,
      pin: authPinOrToken.trim(),
      token: authPinOrToken.trim(),
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Failed to save line (${res.status})`);
  }
}

export async function fetchGatesConfig(
  backendUrl: string,
  videoNo: number
): Promise<GatesInfo> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/gates/${videoNo}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Failed to fetch arm gates (${res.status})`);
  }
  return res.json();
}

export async function saveGatesConfig(
  backendUrl: string,
  authPinOrToken: string,
  videoNo: number,
  gates: ArmGate[],
  placeCode: string,
  autoStart: boolean = false
): Promise<void> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/gates/${videoNo}`, {
    method: "POST",
    headers: authHeaders(authPinOrToken),
    body: JSON.stringify({
      gates,
      place_code: placeCode,
      auto_start: autoStart,
      pin: authPinOrToken.trim(),
      token: authPinOrToken.trim(),
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Failed to save arm gates (${res.status})`);
  }
}

export async function clearGatesConfig(
  backendUrl: string,
  authPinOrToken: string,
  videoNo: number
): Promise<void> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/gates/${videoNo}`, {
    method: "DELETE",
    headers: authHeaders(authPinOrToken),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Failed to clear arm gates (${res.status})`);
  }
}

export async function fetchHistoryList(backendUrl: string): Promise<HistoryRecord[]> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/history`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`History HTTP ${res.status}`);
  }
  const data = await res.json();
  return data.items || [];
}

export async function fetchCorridorSheets(
  backendUrl: string
): Promise<{ sheets: CorridorSheet[]; corridors: Corridor[] }> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/corridor`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Corridor sheets HTTP ${res.status}`);
  return res.json();
}

/** The weekday or weekend file of a corridor (S4), junction (J2) or cordon point (C3) in the THRIVE layout, for the day of
 * this video. */
export function placeSheetUrl(backendUrl: string, place: string, kind: "Weekday" | "Weekend", day = ""): string {
  const query = day ? `?day=${day}` : "";
  return buildMediaUrl(backendUrl, `/api/sheets/${encodeURIComponent(place)}/${kind.toLowerCase()}.csv${query}`);
}

export async function fetchJunctions(backendUrl: string, kind: PlaceKind): Promise<Junction[]> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/${kind}s`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Movements HTTP ${res.status}`);
  return (await res.json())[`${kind}s`];
}

export async function fetchHistoryDetail(
  backendUrl: string,
  historyId: string
): Promise<HistoryRecord> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/history/${encodeURIComponent(historyId)}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`History detail HTTP ${res.status}`);
  }
  return res.json();
}

export async function deleteHistoryRecord(
  backendUrl: string,
  authPinOrToken: string,
  historyId: string
): Promise<void> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/history/${encodeURIComponent(historyId)}`, {
    method: "DELETE",
    headers: authHeaders(authPinOrToken),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Delete failed (${res.status})`);
  }
}

export async function uploadHistoryBackupZip(
  backendUrl: string,
  authPinOrToken: string,
  zipFile: File
): Promise<{ restored_files: number; history_count: number }> {
  const hdrs: Record<string, string> = { "Content-Type": "application/zip" };
  const val = authPinOrToken.trim();
  if (val) {
    hdrs["Authorization"] = `Bearer ${val}`;
    hdrs["X-Dashboard-Pin"] = val;
  }
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/backup/restore-zip`, {
    method: "POST",
    headers: hdrs,
    body: zipFile,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Restore failed (${res.status})`);
  }
  return res.json();
}

export async function fetchAtomicLivePacket(
  backendUrl: string,
  videoNo: number
): Promise<{
  ver: number;
  state: string;
  speed: number;
  video_sec: number;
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
  recent_event?: { cat: string; dir: string; clock: string; video_sec: number; tid: number } | null;
  frame_b64: string | null;
}> {
  const res = await fetch(`${resolveApiBase(backendUrl)}/api/live-packet/${videoNo}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Live packet HTTP ${res.status}`);
  }
  return res.json();
}

export async function syncCustomizationToBackend(
  cfg: UICustomizationConfig
): Promise<void> {
  const payload: Record<string, unknown> = {
    ui_title: cfg.title,
    ui_subtitle: cfg.subtitle,
    colors: cfg.categoryColors,
    labels: cfg.categoryLabels,
    hud_order: cfg.categoryOrder,
    show_co2: cfg.showCo2,
    show_track_id: cfg.showTrackId,
    pin: cfg.authPinOrToken.trim(),
    token: cfg.authPinOrToken.trim(),
  };
  if (cfg.overrideDirections) {
    payload.custom_inbound_label = cfg.inboundLabel;
    payload.custom_outbound_label = cfg.outboundLabel;
    payload.custom_inbound_short = cfg.inboundShort;
    payload.custom_outbound_short = cfg.outboundShort;
  } else {
    payload.custom_inbound_label = "";
    payload.custom_outbound_label = "";
    payload.custom_inbound_short = "";
    payload.custom_outbound_short = "";
  }
  const res = await fetch(`${resolveApiBase(cfg.backendUrl)}/api/ui-config`, {
    method: "POST",
    headers: authHeaders(cfg.authPinOrToken),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Failed to sync HUD config (${res.status})`);
  }
}
