from __future__ import annotations

import hashlib
import json
import math
import random
import shutil
import time
from pathlib import Path
from typing import Any

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except Exception:  # pragma: no cover
    Image = None
    ImageDraw = None
    ImageFilter = None
    ImageFont = None


ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
VISUALS = ASSETS / "visuals"
CARDS = VISUALS / "neuron_cards"
SNAPSHOTS = ASSETS / "snapshots"
SOURCE_SNAPSHOT = ASSETS / "source_snapshot"
CEVITA_RUNTIME = Path("D:/Cevita/runtime")
PACKAGE_VERSION = "0.5.0"

PRODUCT = "Cevita / \u80fd\u529b\u8fdb\u5316\u4f53"
SYSTEM = "Cevita Neuron Evolution System / \u80fd\u529b\u8fdb\u5316\u4f53\u795e\u7ecf\u5143\u517b\u6210\u7cfb\u7edf"

NEURONS = [
    ("memory_continuity", "\u8bb0\u5fc6\u8fde\u7eed\u795e\u7ecf\u5143", "Memory Continuity"),
    ("chairman_habits", "\u4e3b\u5e2d\u4e60\u60ef\u795e\u7ecf\u5143", "Chairman Habits"),
    ("knowledge_vault", "\u77e5\u8bc6\u5e93\u5b58\u795e\u7ecf\u5143", "Knowledge Vault"),
    ("deep_learning_loop", "\u6df1\u5ea6\u5b66\u4e60\u5faa\u73af\u795e\u7ecf\u5143", "Deep Learning Loop"),
    ("file_quality", "\u6587\u4ef6\u8d28\u91cf\u795e\u7ecf\u5143", "File Quality"),
    ("visual_aesthetic", "\u89c6\u89c9\u5ba1\u7f8e\u795e\u7ecf\u5143", "Visual Aesthetic"),
    ("business_strategy", "\u4e1a\u52a1\u6218\u7565\u795e\u7ecf\u5143", "Business Strategy"),
    ("local_execution", "\u672c\u5730\u6267\u884c\u795e\u7ecf\u5143", "Local Execution"),
    ("permission_safety", "\u6743\u9650\u5b89\u5168\u795e\u7ecf\u5143", "Permission Safety"),
    ("self_evolution", "\u81ea\u6211\u8fdb\u5316\u51c0\u5316\u795e\u7ecf\u5143", "Self Evolution"),
]

SNAPSHOT_SOURCES = {
    "memory_tree": CEVITA_RUNTIME / "index" / "memory_tree.json",
    "mini_model": CEVITA_RUNTIME / "index" / "mini_model.json",
    "mini_model_rules": CEVITA_RUNTIME / "index" / "mini_model_rules.json",
    "software_assets": CEVITA_RUNTIME / "index" / "software_assets.json",
    "learning_vault_manifest": CEVITA_RUNTIME / "learning_vault" / "manifest.json",
    "life_state": CEVITA_RUNTIME / "core" / "life_state.json",
    "self_evolution_latest": CEVITA_RUNTIME / "reports" / "self_evolution" / "self_evolution_latest.json",
    "problem_loop_latest": CEVITA_RUNTIME / "reports" / "problem_loop" / "problem_loop_latest.json",
    "life_kernel_latest": CEVITA_RUNTIME / "reports" / "life_kernel" / "life_kernel_latest.json",
    "four_layer_enforcement_latest": CEVITA_RUNTIME / "reports" / "four_layer_enforcement_latest.json",
    "self_check_latest": CEVITA_RUNTIME / "reports" / "self_check_latest.json",
}

VISUAL_REFERENCE_SOURCES = [
    Path.home() / "cevita_marketplace" / "plugins" / "cevita" / "assets" / "screenshot-cevita-visualizer.png",
    Path(
        "D:/Cevita/runtime/upgrade_backups/"
        "codex_plugin_cache_0.3.2+cevita.20260615_20260617-114639/"
        "assets/screenshot-cevita-visualizer.png"
    ),
    Path("D:/Cevita/backups/marketplace_plugin_before_0.3.3_20260617-111847/assets/screenshot-cevita-visualizer.png"),
]

SOURCE_ROOTS = [
    ("cevita_core", Path("D:/Cevita/core/cevita")),
    ("cevita_core_tests", Path("D:/Cevita/core/tests")),
    ("cevita_plugin", Path.home() / "cevita_marketplace" / "plugins" / "cevita"),
]

BANNED_MARKERS = [
    "w" + "uji",
    "W" + "uji",
    "\u65e0\u6781",
    "\u8bed\u97f3",
    "\u9ea6\u514b\u98ce",
    "\u5524\u9192",
    "v" + "osk",
    "sound" + "device",
    "vo" + "ice",
    "wa" + "ke",
    "micro" + "phone",
]

SKIP_PARTS = {"__pycache__", ".git", ".venv", "node_modules", "runtime", "release"}
SKIP_SUFFIXES = {".pyc", ".pyo", ".pyd", ".dll", ".exe", ".sqlite", ".db", ".zip", ".whl", ".log"}

SAFE_METRIC_KEYS = {
    "version",
    "product",
    "system_name",
    "status",
    "ok",
    "valid",
    "health",
    "health_score",
    "learning_debt",
    "processed",
    "pending",
    "total",
    "count",
    "counts",
    "score",
    "stage",
    "risk_level",
    "blocking_type",
    "enforcement",
    "package_version",
}


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def has_banned_marker_text(path: Path) -> bool:
    rel = str(path).replace("\\", "/")
    if any(marker.lower() in rel.lower() for marker in BANNED_MARKERS):
        return True
    if path.suffix.lower() not in {".py", ".md", ".txt", ".json", ".jsonl", ".ps1", ".bat", ".toml", ".yml", ".yaml", ".html", ".css", ".js"}:
        return False
    try:
        body = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return True
    return any(marker.lower() in body.lower() for marker in BANNED_MARKERS)


def count_json_nodes(value: Any) -> dict[str, int]:
    counts = {"dicts": 0, "lists": 0, "strings": 0, "numbers": 0, "booleans": 0, "nulls": 0}

    def walk(item: Any) -> None:
        if isinstance(item, dict):
            counts["dicts"] += 1
            for child in item.values():
                walk(child)
        elif isinstance(item, list):
            counts["lists"] += 1
            for child in item:
                walk(child)
        elif isinstance(item, str):
            counts["strings"] += 1
        elif isinstance(item, bool):
            counts["booleans"] += 1
        elif item is None:
            counts["nulls"] += 1
        elif isinstance(item, (int, float)):
            counts["numbers"] += 1

    walk(value)
    return counts


def json_shape(value: Any, depth: int = 0) -> Any:
    if depth >= 3:
        if isinstance(value, dict):
            return {"type": "object", "keys": sorted(str(key) for key in value.keys())[:30]}
        if isinstance(value, list):
            return {"type": "array", "length": len(value)}
        return {"type": type(value).__name__}
    if isinstance(value, dict):
        return {
            "type": "object",
            "keys": sorted(str(key) for key in value.keys())[:40],
            "children": {str(key): json_shape(child, depth + 1) for key, child in list(value.items())[:8]},
        }
    if isinstance(value, list):
        return {"type": "array", "length": len(value), "sample_shape": [json_shape(item, depth + 1) for item in value[:3]]}
    return {"type": type(value).__name__}


def safe_metrics(value: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}

    def walk(item: Any, prefix: str = "") -> None:
        if isinstance(item, dict):
            for key, child in item.items():
                key_text = str(key)
                metric_key = f"{prefix}.{key_text}" if prefix else key_text
                if key_text in SAFE_METRIC_KEYS and isinstance(child, (str, int, float, bool, type(None))):
                    if not isinstance(child, str) or len(child) <= 120:
                        out[metric_key] = child
                walk(child, metric_key)
        elif isinstance(item, list):
            for index, child in enumerate(item[:5]):
                walk(child, f"{prefix}[{index}]")

    walk(value)
    return out


def summarize_json_source(name: str, source: Path) -> dict[str, Any] | None:
    if not source.exists():
        return None
    summary: dict[str, Any] = {
        "name": name,
        "source_path": str(source),
        "bytes": source.stat().st_size,
        "sha256": sha256(source),
        "last_modified": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(source.stat().st_mtime)),
        "redaction": "Content is summarized for tester delivery. Private text values are not copied into this release snapshot.",
    }
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except Exception as exc:
        summary["parse_error"] = str(exc)
        data = None
    if data is not None:
        summary["json_counts"] = count_json_nodes(data)
        summary["json_shape"] = json_shape(data)
        summary["safe_metrics"] = safe_metrics(data)
    out = SNAPSHOTS / f"{name}_summary.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def build_snapshots() -> list[dict[str, Any]]:
    SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    summaries: list[dict[str, Any]] = []
    for name, source in SNAPSHOT_SOURCES.items():
        summary = summarize_json_source(name, source)
        if summary is not None:
            summaries.append(summary)
    manifest = {
        "product": PRODUCT,
        "system": SYSTEM,
        "package_version": PACKAGE_VERSION,
        "created_at": now(),
        "snapshot_policy": "sanitized runtime evidence only; raw private memory bodies are not shipped",
        "sources_found": len(summaries),
        "sources": [
            {
                "name": item["name"],
                "bytes": item["bytes"],
                "sha256": item["sha256"],
                "last_modified": item["last_modified"],
            }
            for item in summaries
        ],
    }
    (SNAPSHOTS / "cevita_runtime_snapshot_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return summaries


def font(path: str, size: int):
    if ImageFont is None:
        return None
    font_path = Path(path)
    if font_path.exists():
        return ImageFont.truetype(str(font_path), size=size)
    return ImageFont.load_default()


def draw_nebula(width: int, height: int, seed: int) -> Any:
    rng = random.Random(seed)
    image = Image.new("RGB", (width, height), "#06162d")
    pixels = image.load()
    for y in range(height):
        t = y / max(1, height - 1)
        for x in range(width):
            s = x / max(1, width - 1)
            blue = int(44 + 75 * (1 - t) + 36 * math.sin((s + t) * math.pi))
            green = int(24 + 55 * (1 - abs(s - 0.5)) + 24 * t)
            red = int(8 + 30 * s + 18 * (1 - t))
            pixels[x, y] = (red, green, blue)
    noise = Image.effect_noise((width, height), 38).convert("L")
    haze = Image.new("RGB", (width, height), "#143765")
    image = Image.composite(haze, image, noise.point(lambda p: 72 if p > 136 else 0))
    draw = ImageDraw.Draw(image, "RGBA")
    for _ in range(max(800, width * height // 2500)):
        x = rng.randrange(width)
        y = rng.randrange(height)
        r = rng.choice([1, 1, 2, 2, 3])
        alpha = rng.randrange(45, 155)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(190, 226, 255, alpha))
    return image


def generate_png() -> Path | None:
    if Image is None or ImageDraw is None or ImageFilter is None:
        return None
    VISUALS.mkdir(parents=True, exist_ok=True)
    width, height = 2560, 1440
    image = draw_nebula(width, height, 20260630)
    draw = ImageDraw.Draw(image, "RGBA")
    core = (width // 2, height // 2)
    for radius, alpha in [(280, 30), (210, 45), (145, 75), (90, 135)]:
        draw.ellipse((core[0] - radius, core[1] - radius, core[0] + radius, core[1] + radius), fill=(71, 178, 255, alpha))
    cn_font = font("C:/Windows/Fonts/simsun.ttc", 40)
    cn_small = font("C:/Windows/Fonts/simsun.ttc", 30)
    en_font = font("C:/Windows/Fonts/times.ttf", 32)
    en_small = font("C:/Windows/Fonts/times.ttf", 24)
    title_font = font("C:/Windows/Fonts/simsun.ttc", 58)
    label_font = font("C:/Windows/Fonts/times.ttf", 34)
    draw.text((90, 70), "\u80fd\u529b\u8fdb\u5316\u4f53\u795e\u7ecf\u5143\u517b\u6210\u7cfb\u7edf", font=title_font, fill=(232, 246, 255, 255))
    draw.text((92, 140), "Cevita Neuron Evolution System", font=label_font, fill=(198, 221, 245, 230))
    draw.text((core[0] - 160, core[1] - 28), "\u667a\u6167\u6811\u6838\u5fc3", font=cn_font, fill=(255, 255, 255, 255))
    draw.text((core[0] - 172, core[1] + 24), "Wisdom Tree Core", font=en_font, fill=(220, 240, 255, 230))
    rx, ry = 900, 470
    for index, (_, cn, en) in enumerate(NEURONS):
        angle = -math.pi / 2 + index * (2 * math.pi / len(NEURONS))
        x = int(core[0] + rx * math.cos(angle))
        y = int(core[1] + ry * math.sin(angle))
        draw.line((core[0], core[1], x, y), fill=(82, 207, 255, 125), width=5)
        for rr, alpha in [(94, 38), (66, 70), (39, 185)]:
            draw.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(35, 170, 255, alpha))
        box_w, box_h = 390, 106
        left = max(40, min(width - box_w - 40, x - box_w // 2))
        top = max(230, min(height - box_h - 50, y + (58 if y < core[1] else -152)))
        draw.rounded_rectangle((left, top, left + box_w, top + box_h), radius=18, fill=(7, 25, 48, 205), outline=(104, 220, 255, 190), width=2)
        draw.text((left + 18, top + 16), f"{index + 1}. {cn}", font=cn_small, fill=(246, 252, 255, 255))
        draw.text((left + 18, top + 58), en, font=en_small, fill=(198, 224, 248, 235))
    badge_text = "10 neurons | local evidence | source snapshot | quality gates | self evolution"
    draw.rounded_rectangle((90, height - 140, 1160, height - 70), radius=20, fill=(6, 18, 35, 205), outline=(123, 224, 255, 150), width=2)
    draw.text((122, height - 120), badge_text, font=en_font, fill=(225, 241, 255, 245))
    image = image.filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=4))
    out = VISUALS / "cevita_wisdom_tree_10_neurons.png"
    image.save(out, "PNG", compress_level=1, optimize=False)
    return out


def generate_rotating_effect_tree() -> Path | None:
    official_reference = VISUALS / "cevita_reference_tree.png"
    out = VISUALS / "cevita_rotating_effect_tree.png"
    if official_reference.exists() and official_reference.stat().st_size >= 1_000_000:
        shutil.copy2(official_reference, out)
        return out
    if Image is None or ImageDraw is None or ImageFilter is None:
        return None
    VISUALS.mkdir(parents=True, exist_ok=True)
    width, height = 980, 1500
    image = draw_nebula(width, height, 20260701)
    overlay = Image.new("RGBA", (width, height), (4, 18, 26, 78))
    image = Image.alpha_composite(image.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(image, "RGBA")
    cn_title = font("C:/Windows/Fonts/simsun.ttc", 58)
    cn_mid = font("C:/Windows/Fonts/simsun.ttc", 40)
    cn_small = font("C:/Windows/Fonts/simsun.ttc", 26)
    en_title = font("C:/Windows/Fonts/times.ttf", 44)
    en_mid = font("C:/Windows/Fonts/times.ttf", 30)
    en_small = font("C:/Windows/Fonts/times.ttf", 22)
    cx = width // 2
    base_y = height - 250
    top_y = 160
    draw.text((cx - 210, 28), "Cevita 能力进化体", font=cn_title, fill=(242, 248, 232, 255), stroke_width=2, stroke_fill=(42, 75, 65, 210))
    draw.text((cx - 222, 104), "本地常驻记忆树 /", font=cn_small, fill=(225, 241, 226, 238), stroke_width=1, stroke_fill=(20, 40, 45, 180))
    draw.text((cx + 38, 108), "Resident Memory Tree", font=en_small, fill=(225, 241, 226, 238))
    for i in range(86):
        y = base_y - i * ((base_y - top_y) / 85)
        sway = math.sin(i * 0.27) * 34
        half = 22 + math.sin(i * 0.12) * 8
        color = (214, 255, 255, 80 + int(80 * (i / 85)))
        draw.line((cx - half + sway, y, cx + half - sway * 0.25, y - 18), fill=color, width=3)
        draw.line((cx + half + sway * 0.15, y, cx - half - sway * 0.2, y - 18), fill=color, width=3)
    branch_specs = [
        (-300, 250, "主项目\nProject Trunk"),
        (310, 260, "工作任务\nTask Branches"),
        (-335, 455, "长期记忆\nMemory Leaves"),
        (330, 455, "文件与交付\nFiles"),
        (-330, 670, "问题闭环\nProblem Loop"),
        (330, 670, "用户习惯\nUser Habits"),
        (-330, 880, "启动加载\nStartup"),
        (335, 880, "纠错学习\nCorrection"),
        (-320, 1100, "质量门\nQuality Gate"),
        (325, 1100, "软件资产\nSoftware Assets"),
    ]
    colors = [(116, 252, 255, 190), (255, 245, 125, 190), (255, 142, 242, 185), (121, 255, 144, 185)]
    for index, (dx, y, label) in enumerate(branch_specs):
        side = -1 if dx < 0 else 1
        start = (cx + side * 24, y + 35)
        end = (cx + dx, y)
        control = (cx + side * (120 + index % 3 * 36), y - 70)
        for k in range(5):
            offset = (k - 2) * 9
            draw.line((start[0] + offset, start[1], control[0] + offset, control[1], end[0], end[1]), fill=(170, 248, 255, 58), width=2)
        draw.line((start[0], start[1], control[0], control[1], end[0], end[1]), fill=colors[index % len(colors)], width=4)
        for r, alpha in [(52, 38), (34, 70), (18, 220)]:
            draw.ellipse((end[0] - r, end[1] - r, end[0] + r, end[1] + r), fill=(*colors[index % len(colors)][:3], alpha))
        text_x = end[0] + (18 if side > 0 else -158)
        for line_no, line in enumerate(label.split("\n")):
            active_font = cn_small if line_no == 0 else en_small
            draw.text((text_x, end[1] - 18 + line_no * 28), line, font=active_font, fill=(242, 250, 225, 248), stroke_width=1, stroke_fill=(16, 40, 35, 180))
    for r, alpha in [(230, 32), (168, 48), (104, 72), (72, 130)]:
        draw.ellipse((cx - r, base_y - r, cx + r, base_y + r), fill=(220, 255, 252, alpha))
    draw.ellipse((cx - 154, base_y - 154, cx + 154, base_y + 154), fill=(255, 255, 255, 255))
    vertical_cn = "深度学习自我进化成长的智能体"
    x_cn = cx + 172
    y_cn = 380
    for char in vertical_cn:
        draw.text((x_cn, y_cn), char, font=cn_mid, fill=(255, 223, 63, 255), stroke_width=3, stroke_fill=(234, 38, 28, 255))
        y_cn += 49
    vertical_en = "Deep-Learning Self-Evolving Growth Agent"
    x_en = cx - 230
    y_en = 360
    for char in vertical_en:
        if char == " ":
            y_en += 15
            continue
        draw.text((x_en, y_en), char, font=en_mid, fill=(255, 223, 63, 255), stroke_width=2, stroke_fill=(234, 75, 32, 255))
        y_en += 28
    draw.text((cx - 210, height - 120), "时时记忆，本地持续生长", font=cn_small, fill=(242, 250, 225, 248), stroke_width=1, stroke_fill=(20, 40, 45, 180))
    image = image.filter(ImageFilter.UnsharpMask(radius=1.2, percent=125, threshold=4)).convert("RGB")
    image.save(out, "PNG", compress_level=1, optimize=False)
    return out


def generate_neuron_cards() -> list[Path]:
    if Image is None or ImageDraw is None or ImageFilter is None:
        return []
    if CARDS.exists():
        shutil.rmtree(CARDS)
    CARDS.mkdir(parents=True, exist_ok=True)
    cn_title = font("C:/Windows/Fonts/simsun.ttc", 62)
    cn_body = font("C:/Windows/Fonts/simsun.ttc", 34)
    en_title = font("C:/Windows/Fonts/times.ttf", 42)
    en_body = font("C:/Windows/Fonts/times.ttf", 30)
    outputs: list[Path] = []
    for index, (neuron_id, cn, en) in enumerate(NEURONS, start=1):
        image = draw_nebula(1920, 1080, 20260630 + index)
        draw = ImageDraw.Draw(image, "RGBA")
        draw.rounded_rectangle((86, 86, 1834, 994), radius=32, fill=(6, 18, 35, 118), outline=(111, 225, 255, 190), width=3)
        x, y = 150, 155
        draw.text((x, y), f"{index:02d}  {cn}", font=cn_title, fill=(246, 252, 255, 255))
        draw.text((x, y + 78), en, font=en_title, fill=(205, 231, 255, 245))
        core_x, core_y = 1460, 505
        for radius, alpha in [(270, 28), (205, 48), (135, 90), (82, 160)]:
            draw.ellipse((core_x - radius, core_y - radius, core_x + radius, core_y + radius), fill=(44, 178, 255, alpha))
        for arm in range(16):
            angle = arm * math.pi * 2 / 16 + index * 0.08
            x2 = core_x + int(360 * math.cos(angle))
            y2 = core_y + int(250 * math.sin(angle))
            draw.line((core_x, core_y, x2, y2), fill=(103, 221, 255, 90), width=4)
            draw.ellipse((x2 - 10, y2 - 10, x2 + 10, y2 + 10), fill=(190, 240, 255, 145))
        bullets = [
            "Evidence-driven local growth",
            "Rules promoted into quality gates",
            "Self-check evidence before delivery",
        ]
        cn_bullets = [
            "\u8bc1\u636e\u9a71\u52a8\u7684\u672c\u5730\u6210\u957f",
            "\u89c4\u5219\u63d0\u5347\u5230\u8d28\u91cf\u95e8",
            "\u4ea4\u4ed8\u524d\u7559\u4e0b\u81ea\u68c0\u8bc1\u636e",
        ]
        yy = 395
        for cn_line, en_line in zip(cn_bullets, bullets):
            draw.ellipse((x, yy + 8, x + 18, yy + 26), fill=(112, 226, 255, 220))
            draw.text((x + 38, yy), cn_line, font=cn_body, fill=(238, 248, 255, 250))
            draw.text((x + 40, yy + 45), en_line, font=en_body, fill=(194, 220, 246, 235))
            yy += 126
        draw.rounded_rectangle((x, 870, x + 780, 930), radius=18, fill=(8, 30, 58, 195), outline=(105, 218, 255, 130), width=2)
        draw.text((x + 28, 884), f"Cevita wisdom tree node: {neuron_id}", font=en_body, fill=(222, 241, 255, 245))
        image = image.filter(ImageFilter.UnsharpMask(radius=1.0, percent=105, threshold=5))
        out = CARDS / f"neuron_{index:02d}_{neuron_id}.jpg"
        image.save(out, "JPEG", quality=98, optimize=False, progressive=False)
        outputs.append(out)
    return outputs


def generate_svg() -> Path:
    VISUALS.mkdir(parents=True, exist_ok=True)
    width, height = 1600, 900
    cx, cy = width // 2, height // 2
    rx, ry = 560, 290
    node_lines = []
    for index, (_, cn, en) in enumerate(NEURONS, start=1):
        angle = -math.pi / 2 + (index - 1) * (2 * math.pi / len(NEURONS))
        x = int(cx + rx * math.cos(angle))
        y = int(cy + ry * math.sin(angle))
        node_lines.append(f'<line x1="{cx}" y1="{cy}" x2="{x}" y2="{y}" stroke="#59d9ff" stroke-width="3" opacity="0.55"/>')
        node_lines.append(f'<circle cx="{x}" cy="{y}" r="42" fill="#1ba8ff" opacity="0.72"/>')
        box_x = max(20, min(width - 320, x - 160))
        box_y = max(160, min(height - 90, y + (38 if y < cy else -118)))
        node_lines.append(f'<rect x="{box_x}" y="{box_y}" width="320" height="76" rx="10" fill="#071a31" opacity="0.9" stroke="#77e4ff"/>')
        node_lines.append(f'<text x="{box_x + 14}" y="{box_y + 30}" class="cn">{index}. {cn}</text>')
        node_lines.append(f'<text x="{box_x + 14}" y="{box_y + 57}" class="en">{en}</text>')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<defs>
<radialGradient id="core" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#dbf7ff"/><stop offset="45%" stop-color="#35b8ff"/><stop offset="100%" stop-color="#0b2a55"/></radialGradient>
<linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#07172f"/><stop offset="55%" stop-color="#123b69"/><stop offset="100%" stop-color="#0a1b35"/></linearGradient>
<style>
text {{ font-family: "Times New Roman", SimSun, "Songti SC", serif; }}
.cn {{ fill: #f5fbff; font-size: 20px; }}
.en {{ fill: #bdddf7; font-size: 16px; }}
.title {{ fill: #f4fbff; font-size: 40px; }}
.subtitle {{ fill: #bdddf7; font-size: 24px; }}
</style>
</defs>
<rect width="{width}" height="{height}" fill="url(#bg)"/>
<text x="64" y="70" class="title">\u80fd\u529b\u8fdb\u5316\u4f53\u795e\u7ecf\u5143\u517b\u6210\u7cfb\u7edf</text>
<text x="66" y="112" class="subtitle">Cevita Neuron Evolution System</text>
{''.join(node_lines)}
<circle cx="{cx}" cy="{cy}" r="122" fill="url(#core)" opacity="0.88"/>
<text x="{cx - 94}" y="{cy - 6}" class="cn">\u667a\u6167\u6811\u6838\u5fc3</text>
<text x="{cx - 104}" y="{cy + 28}" class="en">Wisdom Tree Core</text>
</svg>'''
    out = VISUALS / "cevita_wisdom_tree_10_neurons.svg"
    out.write_text(svg, encoding="utf-8")
    return out


def copy_visual_reference() -> Path | None:
    VISUALS.mkdir(parents=True, exist_ok=True)
    for source in VISUAL_REFERENCE_SOURCES:
        if source.exists():
            out = VISUALS / "cevita_visualizer_reference.png"
            shutil.copy2(source, out)
            return out
    return None


def build_source_snapshot() -> dict[str, Any]:
    if SOURCE_SNAPSHOT.exists():
        shutil.rmtree(SOURCE_SNAPSHOT)
    SOURCE_SNAPSHOT.mkdir(parents=True, exist_ok=True)
    copied: list[dict[str, Any]] = []
    skipped = 0
    for label, root in SOURCE_ROOTS:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if any(part in SKIP_PARTS for part in path.parts):
                skipped += 1
                continue
            if path.suffix.lower() in SKIP_SUFFIXES:
                skipped += 1
                continue
            if has_banned_marker_text(path):
                skipped += 1
                continue
            rel = path.relative_to(root)
            dest = SOURCE_SNAPSHOT / label / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
            if dest.suffix.lower() in {".py", ".md", ".txt", ".json", ".jsonl", ".ps1", ".bat", ".toml", ".yml", ".yaml", ".html", ".css", ".js"}:
                data = dest.read_bytes()
                if data.startswith(b"\xef\xbb\xbf"):
                    dest.write_bytes(data[3:])
            copied.append({"path": dest.relative_to(ROOT).as_posix(), "bytes": dest.stat().st_size, "sha256": sha256(dest)})
    manifest = {
        "product": PRODUCT,
        "system": SYSTEM,
        "package_version": PACKAGE_VERSION,
        "created_at": now(),
        "policy": "selected Cevita core and plugin source snapshot; generated caches, dependencies and blocked experiment markers are excluded",
        "copied_count": len(copied),
        "skipped_count": skipped,
        "files": copied,
    }
    (SOURCE_SNAPSHOT / "source_snapshot_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def build_manifest(snapshot_summaries: list[dict[str, Any]], visual_files: list[Path], source_manifest: dict[str, Any]) -> dict[str, Any]:
    files = []
    for path in sorted(ASSETS.rglob("*")):
        if path.is_file():
            files.append({"path": path.relative_to(ROOT).as_posix(), "bytes": path.stat().st_size, "sha256": sha256(path)})
    card_files = list(CARDS.glob("*.jpg")) if CARDS.exists() else []
    manifest = {
        "product": PRODUCT,
        "system": SYSTEM,
        "package_version": PACKAGE_VERSION,
        "created_at": now(),
        "asset_policy": "release assets include sanitized evidence summaries, source snapshots and visual references",
        "snapshot_count": len(snapshot_summaries),
        "source_snapshot_count": int(source_manifest.get("copied_count", 0)),
        "visual_count": len(visual_files),
        "neuron_card_count": len(card_files),
        "neuron_card_bytes": sum(path.stat().st_size for path in card_files),
        "files": files,
    }
    (ASSETS / "asset_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    VISUALS.mkdir(parents=True, exist_ok=True)
    SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    snapshots = build_snapshots()
    source_manifest = build_source_snapshot()
    visual_files: list[Path] = []
    official_reference = VISUALS / "cevita_reference_tree.png"
    if official_reference.exists():
        visual_files.append(official_reference)
    reference = copy_visual_reference()
    if reference:
        visual_files.append(reference)
    png = generate_png()
    if png:
        visual_files.append(png)
    effect_tree = generate_rotating_effect_tree()
    if effect_tree:
        visual_files.append(effect_tree)
    visual_files.extend(generate_neuron_cards())
    visual_files.append(generate_svg())
    manifest = build_manifest(snapshots, visual_files, source_manifest)
    print(json.dumps({"ok": True, "manifest": "assets/asset_manifest.json", "files": len(manifest["files"])}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
