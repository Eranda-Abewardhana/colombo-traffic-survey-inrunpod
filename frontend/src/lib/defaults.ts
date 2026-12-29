import { ThemePresetId, UICustomizationConfig } from "@/types/pipeline";

export const CANONICAL_CATEGORIES = [
  "Car",
  "Van",
  "Motorbike",
  "Three-wheel",
  "Bus",
  "Freight",
] as const;

export const DEFAULT_CATEGORY_COLORS: Record<string, string> = {
  Car: "#FFD600",
  Van: "#FFFFFF",
  Motorbike: "#FACC15",
  "Three-wheel": "#F59E0B",
  Bus: "#EAB308",
  Freight: "#D4D4D8",
};

export const DEFAULT_CATEGORY_LABELS: Record<string, string> = {
  Car: "Car",
  Van: "Van",
  Motorbike: "Motorbike",
  "Three-wheel": "Three wheel",
  Bus: "Bus",
  Freight: "Freight",
};

export const THEME_PRESETS: Record<
  ThemePresetId,
  {
    name: string;
    bg: string;
    surface: string;
    surfaceAlt: string;
    border: string;
    text: string;
    muted: string;
    isLight?: boolean;
  }
> = {
  carbon_yellow: {
    name: "Black, Yellow & White",
    bg: "#070707",
    surface: "#111111",
    surfaceAlt: "#191919",
    border: "#2B2B2B",
    text: "#FFFFFF",
    muted: "#A3A3A3",
  },
  oled_yellow: {
    name: "Pure OLED Black & Yellow",
    bg: "#000000",
    surface: "#0A0A0A",
    surfaceAlt: "#121212",
    border: "#242424",
    text: "#FFFFFF",
    muted: "#9CA3AF",
  },
  white_yellow: {
    name: "Crisp White, Black & Yellow",
    bg: "#FFFFFF",
    surface: "#F8F8F8",
    surfaceAlt: "#EFEFEF",
    border: "#171717",
    text: "#0A0A0A",
    muted: "#525252",
    isLight: true,
  },
};

export const DEFAULT_UI_CONFIG: UICustomizationConfig = {
  backendUrl: process.env.NEXT_PUBLIC_BACKEND_URL || "",
  authPinOrToken: "",

  title: "RunPod GPU 6-Category Vehicle Counter",
  subtitle: "Zero-Delay Live Video · Auto Yellow Boundary · Replay History",
  projectBadge: "RUNPOD GPU",
  overrideDirections: false,
  inboundLabel: "INBOUND",
  outboundLabel: "OUTBOUND",
  inboundShort: "IN",
  outboundShort: "OUT",

  theme: "carbon_yellow",
  accentColor: "#FFD600",
  gridColumns: "auto",
  density: "comfortable",
  glassmorphism: true,
  pollIntervalMs: 1200,
  streamMode: "live_sync",

  categoryOrder: [...CANONICAL_CATEGORIES],
  categoryColors: { ...DEFAULT_CATEGORY_COLORS },
  categoryLabels: { ...DEFAULT_CATEGORY_LABELS },
  hiddenCategories: [],
  showCo2: false,
  showTrackId: false,

  widgets: {
    pipelineStepper: true,
    gpuTelemetry: true,
    fleetKpis: true,
    analyticsCharts: true,
    cameraGrid: true,
    processLogs: true,
  },
};

export const STORAGE_KEY = "runpod_vehicle_counter_ui_v3";

export function normalizeBackendInput(input: string): string {
  const trimmed = input.trim().replace(/\/+$/, "");
  if (!trimmed) return "";
  if (/^[a-z0-9]{10,24}$/i.test(trimmed)) {
    return `https://${trimmed}-8000.proxy.runpod.net`;
  }
  if (!/^https?:\/\//i.test(trimmed)) {
    return `https://${trimmed}`;
  }
  return trimmed;
}
