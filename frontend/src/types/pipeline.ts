export type PipelinePhase =
  | "initializing"
  | "downloading_model"
  | "downloading_videos"
  | "detecting_lines"
  | "ready"
  | "running"
  | "completed"
  | "failed";

export type CountMode = "both" | "inbound" | "outbound";

export type VehicleCategory =
  | "Car"
  | "Van"
  | "Motorbike"
  | "Three-wheel"
  | "Bus"
  | "Freight";

export interface GpuStat {
  id: number;
  name: string;
  used_gb: number;
  free_gb: number;
  total_gb: number;
  util?: number;
  dec?: number;
  enc?: number;
}

export interface VideoFileLink {
  label: string;
  file: string;
  download_name?: string;
}

export interface IntervalRow {
  date: string;
  from: string;
  to: string;
  direction: string;
  Total: number;
  CO2_kg?: number;
  [category: string]: string | number | undefined;
}

export interface CrossingFlashEvent {
  cat: string;
  dir: "in" | "out" | string;
  clock: string;
  video_sec: number;
  tid: number;
}

/** One counting line per carriageway. */
export interface TwoLines {
  in: [number, number][];
  out: [number, number][];
}

export interface VideoSnapshot {
  no: number;
  name: string;
  url?: string;
  state: "waiting" | "queued" | "throttled" | "running" | "paused" | "done" | "stopped" | "failed";
  speed: number;
  rate: number;
  pct: number;
  clock: string;
  total_min: number;
  width: number;
  height: number;
  fps: number;
  count_mode: CountMode;
  line: [number, number][];
  lines?: TwoLines | null;
  line_source: string;
  inbound: string;
  place_code?: string;
  place_name?: string;
  section?: PlaceKind | ""; // of a place filmed by several cameras, for example "cordon" for C3
  gates?: ArmGate[];
  od_counts?: OdCounts;
  od_movement_counts?: Record<string, number>;
  counts_in: Record<string, number>;
  counts_out: Record<string, number>;
  intervals: IntervalRow[];
  frame_ver: number;
  live: string | null;
  last_history_id?: string | null;
  recent_event?: CrossingFlashEvent | null;
  can_resume?: boolean;
  last_error?: string | null;
  files: VideoFileLink[];
}

export interface IngestTask {
  task_id: string;
  urls: string[];
  count_mode: CountMode;
  status: "downloading" | "detecting_line" | "ready" | "failed";
  message: string;
  added_videos: number[];
  created_at: number;
}

export interface PipelineStatus {
  phase: PipelinePhase;
  deploy_sha?: string;
  model_ready?: boolean;
  error: string | null;
  finished_all: boolean;
  started_at: number;
  finished_at: number | null;
  uptime_s: number;
  fps: number;
  max_parallel: number;
  effective_parallel: number;
  auto_governor: boolean;
  governor_note: string;
  needs_pin: boolean;
  cpu_pct: number;
  vcpus: number;
  ram_used_gb: number;
  ram_total_gb: number;
  disk_free_gb?: number;
  disk_total_gb?: number;
  gpus: GpuStat[];
  ui_title: string;
  ui_subtitle: string;
  interval_min: number;
  show_co2: boolean;
  show_track_id: boolean;
  verify_van_freight: boolean;
  hud_order: string[];
  columns: string[];
  colors: Record<string, string>;
  labels: Record<string, string>;
  dir_labels: { in: string; out: string };
  dir_short: { in: string; out: string };
  totals_in: Record<string, number>;
  totals_out: Record<string, number>;
  n_running: number;
  n_queued: number;
  n_done: number;
  n_failed?: number;
  videos: VideoSnapshot[];
  ingest_tasks?: IngestTask[];
  history_count?: number;
  output_files: string[];
}

export interface LogEntry {
  seq: number;
  ts: number;
  iso: string;
  level: "INFO" | "OK" | "WARN" | "ERROR" | string;
  tag: string;
  message: string;
  formatted: string;
}

export interface LogsResponse {
  entries: LogEntry[];
  next_seq: number;
  latest_seq: number;
  phase: PipelinePhase;
  finished_all: boolean;
  error: string | null;
}

export interface CorridorSheet {
  place_code: string;
  date: string;
  weekday: string;
  day_type: "Weekday" | "Weekend";
  hours: { video_no: number; hour: string; state: string; pct: number }[];
  bins: number;
  bins_counted: number;
  notes: string[];
  files: { direction: 1 | 2; label: string; name: string; total: number }[];
}

/** The weekday and the weekend file of one corridor, both directions in each. */
export interface Corridor {
  place_code: string;
  files: { day_type: "Weekday" | "Weekend"; date: string; name: string }[];
}

/** What a place filmed by several cameras is: a junction (J2) or a cordon point (C3). */
export type PlaceKind = "junction" | "cordon";

export interface JunctionSheet {
  day_type: "Weekday" | "Weekend";
  date: string; // empty when there is no video of this kind of day yet
  weekday: string;
  name: string;
  notes: string[]; // what the videos do not show of their hour
  bins: number;
  bins_counted: number;
  // all movements of a junction; the inbound or outbound movements of a cordon point
  totals: { label: string; made_of: string[]; counts: Record<string, number>; total: number; bins_counted: number }[];
  movements: {
    id: string;
    type: "inbound" | "outbound" | "internal" | "external";
    origin: string;
    dest: string;
    counts: Record<string, number>;
    total: number;
    bins_counted: number;
    views: number[];
    overlap: { views: [number, number]; totals: [number, number]; bins: number } | null;
  }[];
  // counts: the movements in words, or the lines of a cordon point (an older backend does not send it)
  views: { view: number; camera: string; movements: string[]; count_mode: string; counts?: string; hours: CorridorSheet["hours"] }[];
}

export interface Junction {
  place_code: string;
  name: string;
  arms: Record<string, string>;
  sheets: JunctionSheet[];
}

export interface LineInfo {
  line: [number, number][];
  lines?: TwoLines | null;
  default_lines?: TwoLines | null;
  inbound: "left" | "right" | "up" | "down";
  count_mode: CountMode;
  source: string;
  auto: [number, number][] | null;
  auto_inbound: "left" | "right" | "up" | "down" | null;
}

export interface HistoryTimelineEvent {
  id: number;
  p_s: number; // Exact playback timestamp in video.mp4 (seconds)
  t_s: number; // Timestamp in original source video (seconds)
  clock: string;
  dir: "in" | "out" | "internal" | "external" | string;
  cat: string;
  tid: number;
  mv?: string; // junctions: the movement, for example "M5"
}

export interface HistoryRecord {
  id: string;
  created_at: number;
  created_iso: string;
  video_no: number;
  name: string;
  footage?: string;
  camera_id?: string;
  place_code?: string;
  place_name?: string;
  source_url: string;
  count_mode: CountMode;
  line: [number, number][];
  inbound: string;
  line_source: string;
  duration_s: number;
  source_minutes: number;
  width: number;
  height: number;
  fps: number;
  dir_labels: { in: string; out: string };
  dir_short: { in: string; out: string };
  colors: Record<string, string>;
  labels: Record<string, string>;
  hud_order: string[];
  event_count: number;
  final_counts: {
    in: Record<string, number>;
    out: Record<string, number>;
    internal?: Record<string, number>;
    external?: Record<string, number>;
    both: Record<string, number>;
  };
  intervals: IntervalRow[];
  summary_text: string;
  has_video: boolean;
  has_thumb: boolean;
  files: string[];
  events?: HistoryTimelineEvent[];
}

export type ThemePresetId = "carbon_yellow" | "oled_yellow" | "white_yellow";
export type StreamMode = "live_sync" | "snapshot" | "metrics";
export type CardDensity = "compact" | "comfortable" | "spacious";

export interface UICustomizationConfig {
  backendUrl: string;
  authPinOrToken: string;

  title: string;
  subtitle: string;
  projectBadge: string;
  overrideDirections: boolean;
  inboundLabel: string;
  outboundLabel: string;
  inboundShort: string;
  outboundShort: string;

  theme: ThemePresetId;
  accentColor: string;
  gridColumns: "auto" | 1 | 2 | 3;
  density: CardDensity;
  glassmorphism: boolean;
  pollIntervalMs: number;
  streamMode: StreamMode;

  categoryOrder: string[];
  categoryColors: Record<string, string>;
  categoryLabels: Record<string, string>;
  hiddenCategories: string[];
  showCo2: boolean;
  showTrackId: boolean;

  widgets: {
    pipelineStepper: boolean;
    gpuTelemetry: boolean;
    fleetKpis: boolean;
    analyticsCharts: boolean;
    cameraGrid: boolean;
    processLogs: boolean;
  };
}

export interface ArmGate {
  arm: string;
  line: [number, number][];
  label: string;
  movement?: string; // junctions: this is one of the two lines of a movement, for example "M2"
  end?: "entry" | "exit"; // line 1 or line 2 of that movement
  color?: string;
}

export interface OdMovementSpec {
  id: string;
  type: "inbound" | "outbound" | "internal" | "external";
}

export interface OdCounts {
  inbound: Record<string, number>;
  outbound: Record<string, number>;
  internal: Record<string, number>;
  external: Record<string, number>;
}

export interface PlaceOdSpecSummary {
  place_code: string;
  place_name: string;
  arms: string[];
  arm_labels: Record<string, string>;
  arm_zones?: Record<string, "inside" | "outside" | string>;
  entry_only_arms?: string[];
  exit_only_arms?: string[];
  od_movements: Record<string, OdMovementSpec>;
}

export interface GatesInfo {
  place_code: string;
  place_name: string;
  arms: string[];
  arm_labels: Record<string, string>;
  arm_zones?: Record<string, "inside" | "outside" | string>;
  entry_only_arms?: string[];
  exit_only_arms?: string[];
  od_movements: Record<string, OdMovementSpec>;
  movement_colors: Record<string, string>;
  gates: ArmGate[];
  default_gates?: ArmGate[];
  available_places?: PlaceOdSpecSummary[];
}

export interface SurveyPlacePreset {
  place_code: string;
  name: string;
  camera_ids: string[];
  camera_label: string;
  default_count_mode: CountMode;
  inbound_movements: string[];
  outbound_movements: string[];
  internal_movements: string[];
  external_movements: string[];
  note: string;
  default_line: [number, number][] | null;
  default_inbound: "left" | "right" | "up" | "down";
  default_line_source: string;
  default_gates?: ArmGate[];
  arms?: string[];
  arm_labels?: Record<string, string>;
  arm_zones?: Record<string, "inside" | "outside" | string>;
  entry_only_arms?: string[];
  exit_only_arms?: string[];
  od_movements?: Record<string, OdMovementSpec>;
}

export interface DefaultFolderPreset {
  place_code: string;
  camera_id: string;
  label: string;
  url: string;
  count_mode: CountMode;
}

export interface DefaultVideoPreset {
  id: string;
  dataset?: "day1_3" | "day4" | string;
  gpu_shard?: "day4_a40" | "day4_rtx4090" | string;
  place_code: string;
  place_name: string;
  camera_id: string;
  lens?: string;
  date?: string;
  name: string;
  time_slot: string;
  url: string;
  count_mode: CountMode;
  line: [number, number][] | null;
  inbound: "left" | "right" | "up" | "down";
  line_source?: string;
  gates?: ArmGate[];
}

export interface PresetsPayload {
  active_dataset?: "day1_3" | "day4" | string;
  places: SurveyPlacePreset[];
  folders: DefaultFolderPreset[];
  videos: DefaultVideoPreset[];
}
