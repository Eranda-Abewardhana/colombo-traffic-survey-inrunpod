"""Environment & GitHub Secrets configuration loader + customizable HUD/UI metadata."""

from __future__ import annotations

import base64
import functools
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass


COLUMNS: List[str] = ["Van", "Car", "Bus", "Motorbike", "Freight", "Three-wheel"]

DEFAULT_HUD_ORDER: List[str] = ["Car", "Van", "Motorbike", "Three-wheel", "Bus", "Freight"]

DEFAULT_DISPLAY_LABEL: Dict[str, str] = {
    "Van": "Van",
    "Car": "Car",
    "Bus": "Bus",
    "Motorbike": "Motorbike",
    "Freight": "Freight",
    "Three-wheel": "Three wheel",
}

DEFAULT_VEHICLE_HEX: Dict[str, str] = {
    "Car": "#38B2FF",
    "Van": "#E06EDC",
    "Motorbike": "#3EDC4E",
    "Three-wheel": "#FFB822",
    "Bus": "#F54848",
    "Freight": "#2DDED4",
}

DIRECTIONS: Tuple[str, str] = ("in", "out")

# kg CO2 per vehicle-km (used when SHOW_CO2 = True)
EF_CO2: Dict[str, float] = {
    "Motorbike": 0.0356,
    "Three-wheel": 0.1135,
    "Car": 0.1650,
    "Van": 0.2160,
    "Freight": 0.4800,
    "Bus": 0.6800,
}


@functools.lru_cache(maxsize=256)
def hex_to_bgr(hex_color: str) -> Tuple[int, int, int]:
    s = hex_color.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        return (255, 178, 56)
    r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    return (b, g, r)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on", "y")


def _env_int(name: str, default: Optional[int]) -> Optional[int]:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    if raw.strip().lower() in ("none", "null", "full", "auto"):
        return None
    return int(float(raw.strip()))


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return float(raw.strip())


def parse_video_links(raw: str) -> List[str]:
    """Parses VIDEO_LINKS from JSON array, newline-separated list, comma-separated list, or single URL."""
    text = (raw or "").strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            arr = json.loads(text)
            if isinstance(arr, list):
                return [str(u).strip() for u in arr if str(u).strip()]
        except json.JSONDecodeError:
            pass
    links: List[str] = []
    for line in text.splitlines():
        cleaned = line.strip()
        if not cleaned or cleaned.startswith("#"):
            continue
        # Split by comma only if multiple URLs/paths appear on the same line
        if "," in cleaned and ("http://" in cleaned or "https://" in cleaned):
            parts = [p.strip().strip('"').strip("'") for p in re.split(r",\s*(?=https?://|/)", cleaned)]
            links.extend(p for p in parts if p)
        else:
            links.append(cleaned.strip(",").strip('"').strip("'"))
    return links


def parse_json_dict(raw: Optional[str], default: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if not raw or not raw.strip():
        return dict(default or {})
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    return dict(default or {})


def parse_int_list(raw: Optional[str]) -> Optional[List[int]]:
    if not raw or not raw.strip() or raw.strip().lower() in ("none", "all", "null"):
        return None
    text = raw.strip()
    if text.startswith("["):
        try:
            return [int(x) for x in json.loads(text)]
        except Exception:
            pass
    nums = [int(p.strip()) for p in text.split(",") if p.strip().isdigit()]
    return nums or None


@dataclass
class Settings:
    # Model configuration (injected from GitHub Secrets)
    model_link: str = ""
    model_file: str = "best_yolo26n_camera.pt"
    class_override: Dict[Any, str] = field(default_factory=dict)

    # Video sources & counting line defaults (can be added dynamically from Next.js frontend)
    survey_dataset: str = ""  # "" | "day1_3" | "day4"
    video_links: List[str] = field(default_factory=list)
    default_line: Optional[List[List[float]]] = None
    default_inbound: str = "left"
    default_count_mode: str = "both"  # "both" | "inbound" | "outbound"
    per_video: Dict[int, Dict[str, Any]] = field(default_factory=dict)

    # Survey directions & custom naming
    arrow_goes_to: str = ""  # "", "WTC", "Kingsbury"
    custom_inbound_label: str = ""
    custom_outbound_label: str = ""
    custom_inbound_short: str = ""
    custom_outbound_short: str = ""

    # Time window & preview configuration
    interval_min: int = 15
    run_videos: Optional[List[int]] = None
    start_min: float = 0.0
    end_min: Optional[float] = None  # None = process full video in interval_min (15-min) blocks
    preview_min: Optional[float] = None  # None = encode full processed duration for History replay

    # Live streaming & HUD options
    live_fps: int = 20
    live_width: int = 960
    live_kbps: int = 1200
    live_quality: int = 85
    smooth_live: bool = False
    show_co2: bool = False
    road_km: float = 1.0
    show_track_id: bool = False

    # Detection & NMS thresholds
    frame_stride: int = 2  # every 2nd frame: twice as fast, and still 10+ frames per second of video
    img_size: int = 640
    conf_thres: float = 0.28
    det_conf_floor: float = 0.10
    nms_iou: float = 0.60

    # GPU decode/encode
    gpu_video: bool = True
    work_width: int = 960

    # CLIP Van vs Freight verification
    verify_van_freight: bool = True
    clip_model: str = "openai/clip-vit-base-patch16"
    save_review: bool = True
    hf_token: str = ""

    # Parallel Resource Manager
    max_parallel: Optional[int] = None
    auto_governor: bool = True
    min_realtime: float = 1.0
    auto_start: bool = True
    batch_exit_on_finish: bool = False
    keep_alive_min: float = 0.0

    # Server & security
    host: str = "0.0.0.0"
    port: int = 8000
    dashboard_pin: str = ""
    api_auth_token: str = ""

    # Directories
    work_dir: Path = field(default_factory=lambda: Path("outputs").resolve())
    model_dir: Path = field(default_factory=lambda: Path("/tmp/models") if os.name != "nt" else Path("tmp/models").resolve())
    video_dir: Path = field(default_factory=lambda: Path("/tmp/videos") if os.name != "nt" else Path("tmp/videos").resolve())
    live_dir: Path = field(default_factory=lambda: Path("/tmp/live") if os.name != "nt" else Path("tmp/live").resolve())

    # Runtime customizable visual metadata
    hud_order: List[str] = field(default_factory=lambda: list(DEFAULT_HUD_ORDER))
    display_label: Dict[str, str] = field(default_factory=lambda: dict(DEFAULT_DISPLAY_LABEL))
    vehicle_hex: Dict[str, str] = field(default_factory=lambda: dict(DEFAULT_VEHICLE_HEX))
    ui_title: str = "RunPod GPU 6-Category Vehicle Counter"
    ui_subtitle: str = "Real-time YOLO26n + CLIP Traffic Survey Telemetry"

    @property
    def vehicle_bgr(self) -> Dict[str, Tuple[int, int, int]]:
        return {cat: hex_to_bgr(col) for cat, col in self.vehicle_hex.items()}

    def direction_Info(self) -> Tuple[str, str, Tuple[str, str], Dict[str, str], Dict[str, str]]:
        """Returns (to_wtc_or_in, to_kings_or_out, txt_heads, dir_label, dir_short)."""
        if self.custom_inbound_label or self.custom_outbound_label:
            in_lbl = self.custom_inbound_label or "INBOUND"
            out_lbl = self.custom_outbound_label or "OUTBOUND"
            in_short = self.custom_inbound_short or in_lbl[:8]
            out_short = self.custom_outbound_short or out_lbl[:8]
            return (
                in_lbl,
                out_lbl,
                (in_lbl[:15], out_lbl[:15]),
                {"in": in_lbl, "out": out_lbl},
                {"in": in_short, "out": out_short},
            )
        if self.arrow_goes_to in ("WTC", "Kingsbury"):
            to_wtc, to_kings = "Kingsbury Hotel to WTC", "WTC to Kingsbury Hotel"
            txt_heads = ("Kingsbury>WTC", "WTC>Kingsbury")
            dir_label = (
                {"in": to_wtc, "out": to_kings}
                if self.arrow_goes_to == "WTC"
                else {"in": to_kings, "out": to_wtc}
            )
            dir_short = {d: ("to WTC" if v == to_wtc else "to KGB") for d, v in dir_label.items()}
            return to_wtc, to_kings, txt_heads, dir_label, dir_short

        return (
            "INBOUND",
            "OUTBOUND",
            ("INBOUND", "OUTBOUND"),
            {"in": "INBOUND", "out": "OUTBOUND"},
            {"in": "IN", "out": "OUT"},
        )

    def build_videos_spec(self) -> List[Dict[str, Any]]:
        specs: List[Dict[str, Any]] = []
        for idx, url in enumerate(self.video_links, start=1):
            override = self.per_video.get(idx, {})
            specs.append(
                {
                    "url": url,
                    "line": self.default_line,
                    "inbound": self.default_inbound,
                    "count_mode": self.default_count_mode,
                    "start_time": None,
                    **override,
                }
            )
        return specs


def setup_optional_credentials() -> None:
    """Materializes optional HF_TOKEN and Google Drive cookies from GitHub Secrets."""
    hf = os.environ.get("HF_TOKEN", "").strip()
    if hf:
        os.environ["HF_TOKEN"] = hf
        os.environ["HUGGING_FACE_HUB_TOKEN"] = hf

    cookies_b64 = os.environ.get("GDRIVE_COOKIES_B64", "").strip()
    if cookies_b64:
        try:
            decoded = base64.b64decode(cookies_b64)
            gdown_dir = Path.home() / ".cache" / "gdown"
            gdown_dir.mkdir(parents=True, exist_ok=True)
            (gdown_dir / "cookies.txt").write_bytes(decoded)
        except Exception:
            pass


def load_settings() -> Settings:
    setup_optional_credentials()

    raw_per_video = parse_json_dict(os.environ.get("PER_VIDEO_CONFIG"))
    per_video: Dict[int, Dict[str, Any]] = {}
    for k, v in raw_per_video.items():
        if str(k).isdigit() and isinstance(v, dict):
            per_video[int(k)] = v

    # Default line fallback (supports JSON like [[0.53, 0.49], [0.885, 0.745]])
    default_line = None
    raw_line = os.environ.get("DEFAULT_LINE", "").strip()
    if raw_line:
        try:
            parsed_line = json.loads(raw_line)
            if isinstance(parsed_line, list) and len(parsed_line) >= 2:
                default_line = parsed_line
        except Exception:
            pass

    end_min_raw = os.environ.get("END_MIN", "full").strip()
    if end_min_raw.lower() in ("", "none", "null", "full"):
        end_min: Optional[float] = None
    else:
        end_min = float(end_min_raw)

    preview_raw = os.environ.get("PREVIEW_MIN", "full").strip()
    if preview_raw.lower() in ("", "none", "null", "full"):
        preview_min: Optional[float] = None
    else:
        preview_min = float(preview_raw)

    work_dir = Path(os.environ.get("WORK_DIR", "outputs")).resolve()
    base_tmp = Path(os.environ.get("CACHE_DIR", "/workspace/cache" if Path("/workspace").exists() else ("/tmp" if os.name != "nt" else "tmp"))).resolve()

    s = Settings(
        model_link=os.environ.get("MODEL_LINK", "").strip(),
        model_file=os.environ.get("MODEL_FILE", "best_yolo26n_camera.pt").strip(),
        class_override=parse_json_dict(os.environ.get("CLASS_OVERRIDE")),
        survey_dataset=os.environ.get("SURVEY_DATASET", "").strip().lower(),
        video_links=parse_video_links(os.environ.get("VIDEO_LINKS", "")),
        default_line=default_line,
        default_inbound=os.environ.get("DEFAULT_INBOUND", "left").strip() or "left",
        default_count_mode=os.environ.get("DEFAULT_COUNT_MODE", "both").strip().lower() or "both",
        per_video=per_video,
        arrow_goes_to=os.environ.get("ARROW_GOES_TO", "").strip(),
        custom_inbound_label=os.environ.get("CUSTOM_INBOUND_LABEL", "").strip(),
        custom_outbound_label=os.environ.get("CUSTOM_OUTBOUND_LABEL", "").strip(),
        custom_inbound_short=os.environ.get("CUSTOM_INBOUND_SHORT", "").strip(),
        custom_outbound_short=os.environ.get("CUSTOM_OUTBOUND_SHORT", "").strip(),
        interval_min=int(_env_float("INTERVAL_MIN", 15)),
        run_videos=parse_int_list(os.environ.get("RUN_VIDEOS")),
        start_min=_env_float("START_MIN", 0.0),
        end_min=end_min,
        preview_min=preview_min,
        live_fps=int(_env_float("LIVE_FPS", 20)),
        live_width=int(_env_float("LIVE_WIDTH", 960)),
        live_kbps=int(_env_float("LIVE_KBPS", 1200)),
        live_quality=int(_env_float("LIVE_QUALITY", 85)),
        smooth_live=_env_bool("SMOOTH_LIVE", False),
        show_co2=_env_bool("SHOW_CO2", False),
        road_km=_env_float("ROAD_KM", 1.0),
        show_track_id=_env_bool("SHOW_TRACK_ID", False),
        frame_stride=max(1, int(_env_float("FRAME_STRIDE", 2))),
        img_size=int(_env_float("IMG_SIZE", 640)),
        conf_thres=_env_float("CONF_THRES", 0.28),
        det_conf_floor=_env_float("DET_CONF_FLOOR", 0.10),
        nms_iou=_env_float("NMS_IOU", 0.60),
        gpu_video=_env_bool("GPU_VIDEO", True),
        work_width=int(_env_float("WORK_WIDTH", 960)),
        verify_van_freight=_env_bool("VERIFY_VAN_FREIGHT", True),
        clip_model=os.environ.get("CLIP_MODEL", "openai/clip-vit-base-patch16").strip(),
        save_review=_env_bool("SAVE_REVIEW", False),
        hf_token=os.environ.get("HF_TOKEN", "").strip(),
        max_parallel=_env_int("MAX_PARALLEL", None),
        auto_governor=_env_bool("AUTO_GOVERNOR", True),
        min_realtime=_env_float("MIN_REALTIME", 1.0),
        auto_start=_env_bool("AUTO_START", True),
        batch_exit_on_finish=_env_bool("BATCH_EXIT_ON_FINISH", False),
        keep_alive_min=_env_float("KEEP_ALIVE_MIN", 0.0),
        host=os.environ.get("BACKEND_HOST", "0.0.0.0").strip(),
        port=int(_env_float("BACKEND_PORT", 8000)),
        dashboard_pin=os.environ.get("DASHBOARD_PIN", "").strip(),
        api_auth_token=os.environ.get("API_AUTH_TOKEN", "").strip(),
        work_dir=work_dir,
        model_dir=base_tmp / "models",
        video_dir=base_tmp / "videos",
        live_dir=base_tmp / "live",
        ui_title=os.environ.get("UI_TITLE", "RunPod GPU 6-Category Vehicle Counter").strip(),
        ui_subtitle=os.environ.get("UI_SUBTITLE", "Real-time YOLO26n + CLIP Traffic Survey Telemetry").strip(),
    )

    for d in (s.work_dir, s.model_dir, s.video_dir, s.live_dir):
        d.mkdir(parents=True, exist_ok=True)

    ui_cfg_file = s.work_dir / "ui_config.json"
    if ui_cfg_file.is_file():
        try:
            saved_ui = json.loads(ui_cfg_file.read_text(encoding="utf-8"))
            apply_ui_overrides(s, saved_ui)
        except Exception:
            pass

    return s


def apply_ui_overrides(settings: Settings, payload: Dict[str, Any]) -> None:
    """Applies runtime visual/HUD customization sent from the Next.js UI."""
    if isinstance(payload.get("ui_title"), str) and payload["ui_title"].strip():
        settings.ui_title = payload["ui_title"].strip()
    if isinstance(payload.get("ui_subtitle"), str):
        settings.ui_subtitle = payload["ui_subtitle"].strip()
    if isinstance(payload.get("colors"), dict):
        for k, col in payload["colors"].items():
            if k in COLUMNS and isinstance(col, str) and col.startswith("#"):
                settings.vehicle_hex[k] = col
    if isinstance(payload.get("labels"), dict):
        for k, lbl in payload["labels"].items():
            if k in COLUMNS and isinstance(lbl, str) and lbl.strip():
                settings.display_label[k] = lbl.strip()
    if isinstance(payload.get("hud_order"), list):
        valid = [c for c in payload["hud_order"] if c in COLUMNS]
        for c in COLUMNS:
            if c not in valid:
                valid.append(c)
        settings.hud_order = valid
    if "show_co2" in payload:
        settings.show_co2 = bool(payload["show_co2"])
    if "show_track_id" in payload:
        settings.show_track_id = bool(payload["show_track_id"])
    if isinstance(payload.get("custom_inbound_label"), str):
        settings.custom_inbound_label = payload["custom_inbound_label"].strip()
    if isinstance(payload.get("custom_outbound_label"), str):
        settings.custom_outbound_label = payload["custom_outbound_label"].strip()
    if isinstance(payload.get("custom_inbound_short"), str):
        settings.custom_inbound_short = payload["custom_inbound_short"].strip()
    if isinstance(payload.get("custom_outbound_short"), str):
        settings.custom_outbound_short = payload["custom_outbound_short"].strip()
