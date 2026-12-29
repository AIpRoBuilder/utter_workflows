from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_COLORS = {
    "black": "#101114", "黑": "#101114", "黑色": "#101114",
    "white": "#f8f5ee", "白": "#f8f5ee", "白色": "#f8f5ee",
    "red": "#c0392b", "红": "#c0392b", "红色": "#c0392b",
    "blue": "#2563eb", "蓝": "#2563eb", "蓝色": "#2563eb",
    "green": "#2e8b57", "绿": "#2e8b57", "绿色": "#2e8b57",
    "yellow": "#f2c14e", "黄": "#f2c14e", "黄色": "#f2c14e",
    "brown": "#7a4b2a", "棕": "#7a4b2a", "棕色": "#7a4b2a",
    "gray": "#808080", "grey": "#808080", "灰": "#808080", "灰色": "#808080",
    "pink": "#e7a3b4", "粉": "#e7a3b4", "粉色": "#e7a3b4",
    "purple": "#7c4dff", "紫": "#7c4dff", "紫色": "#7c4dff",
    "orange": "#e67e22", "橙": "#e67e22", "橙色": "#e67e22",
    "teal": "#2a9d8f", "青": "#2a9d8f", "青色": "#2a9d8f", "蓝绿": "#2a9d8f", "蓝绿色": "#2a9d8f",
    "navy": "#1f2a44", "藏青": "#1f2a44", "藏青色": "#1f2a44",
    "beige": "#e8d9bd", "米色": "#e8d9bd",
    "gold": "#d4af37", "golden": "#d4af37", "金": "#d4af37", "金色": "#d4af37",
    "silver": "#c0c0c0", "银": "#c0c0c0", "银色": "#c0c0c0",
}
_ENUM_ALIASES: dict[str, dict[str, tuple[str, ...]]] = {
    "body_type": {
        "slim": ("苗条", "纤细", "瘦"),
        "average": ("匀称", "标准", "普通", "中等"),
        "athletic": ("健壮", "运动型", "肌肉", "结实"),
        "heavy": ("丰满", "偏胖", "壮硕", "肥胖"),
    },
    "hair_style": {
        "short": ("短发", "短"),
        "bob": ("波波头", "齐肩"),
        "long": ("长发", "长"),
        "ponytail": ("马尾", "高马尾", "低马尾"),
        "bun": ("丸子头", "发髻"),
        "spiky": ("刺猬头", "刺头", "爆炸头"),
        "bald": ("光头", "秃"),
        "braids": ("辫子", "双辫", "麻花辫"),
    },
    "outfit_type": {
        "jacket": ("夹克", "外套"),
        "shirt": ("衬衫", "上衣"),
        "dress": ("连衣裙", "裙子"),
        "robe": ("长袍", "袍子", "古装"),
        "armor": ("盔甲", "铠甲"),
        "hoodie": ("连帽衫", "卫衣"),
        "suit": ("西装", "正装"),
    },
    "species": {
        "human": ("人类", "人"),
        "elf": ("精灵",),
        "cat": ("猫", "猫人", "喵"),
        "rabbit": ("兔子", "兔"),
        "monkey": ("猴子", "猴", "猿"),
        "robot": ("机器人", "机械"),
    },
    "accessories": {
        "glasses": ("眼镜",),
        "hat": ("帽子",),
        "scarf": ("围巾",),
        "cape": ("披风", "斗篷"),
        "backpack": ("背包", "书包"),
        "tail": ("尾巴",),
        "headphones": ("耳机",),
        "crown": ("王冠", "皇冠"),
        "staff": ("法杖", "手杖", "棍"),
        "sword": ("剑", "剑类武器"),
        "mask": ("面具",),
    },
}
_DEFAULTS: dict[str, Any] = {
    "height_m": 1.70,
    "body_type": "average",
    "skin_color": "#f0c8a0",
    "hair_style": "short",
    "hair_color": "#1e1a17",
    "outfit_type": "jacket",
    "outfit_primary": "#2a9d8f",
    "outfit_secondary": "#f6f1e7",
    "outfit_bottom": "#263238",
    "shoe_color": "#e9e2d0",
    "accent_color": "#f2c14e",
    "accessories": [],
    "species": "human",
}
_COLOR_FIELDS = ("skin_color", "hair_color", "outfit_primary", "outfit_secondary", "outfit_bottom", "shoe_color", "accent_color")


def _normalize_name(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip()).casefold()


def _normalize_enum(field: str, value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError(f"外观字段 {field} 必须是字符串。")
    text = value.strip().casefold()
    if not text:
        raise ValueError(f"外观字段 {field} 不能为空；留空时请省略该字段。")
    allowed = _ENUM_ALIASES[field]
    if text in allowed:
        return text
    for canonical, aliases in allowed.items():
        if text in {alias.casefold() for alias in aliases}:
            return canonical
    permitted = ", ".join(allowed)
    raise ValueError(f"外观字段 {field} 的值 {value!r} 不受支持；允许值：{permitted}。")


def _normalize_color(value: Any, field: str = "color") -> str:
    if not isinstance(value, str):
        raise ValueError(f"颜色字段 {field} 必须是十六进制颜色或颜色名，例如 #1f2937 或 蓝色。")
    text = value.strip().casefold()
    if not text:
        raise ValueError(f"颜色字段 {field} 不能为空；留空时请省略该字段。")
    match = _HEX_RE.match(text)
    if match:
        digits = match.group(1).lower()
        if len(digits) == 3:
            digits = "".join(ch * 2 for ch in digits)
        return f"#{digits}"
    if text in _COLORS:
        return _COLORS[text]
    raise ValueError(f"颜色字段 {field} 的值 {value!r} 不受支持；请使用 #RRGGBB 或支持的颜色名。")


def _height(value: Any) -> float:
    if isinstance(value, bool) or value is None:
        raise ValueError("外观字段 height_m 必须是 1.00–2.20 的数字。")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("外观字段 height_m 必须是 1.00–2.20 的数字。") from exc
    if not 1.0 <= number <= 2.2:
        raise ValueError(f"外观字段 height_m 必须在 1.00–2.20 之间，收到 {value!r}。")
    return round(number, 2)


def _normalize_appearance(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("appearance 必须是一个 JSON 对象，包含人物外观字段。")
    profile: dict[str, Any] = dict(_DEFAULTS)
    if "height_m" in raw:
        profile["height_m"] = _height(raw["height_m"])
    if "body_type" in raw:
        profile["body_type"] = _normalize_enum("body_type", raw["body_type"])
    for field in ("skin_color", "hair_color", "outfit_primary", "outfit_secondary", "outfit_bottom", "shoe_color", "accent_color"):
        if field in raw:
            profile[field] = _normalize_color(raw[field], field)
    if "hair_style" in raw:
        profile["hair_style"] = _normalize_enum("hair_style", raw["hair_style"])
    if "outfit_type" in raw:
        profile["outfit_type"] = _normalize_enum("outfit_type", raw["outfit_type"])
    if "species" in raw:
        profile["species"] = _normalize_enum("species", raw["species"])
    if "accessories" in raw:
        raw_accessories = raw["accessories"]
        if not isinstance(raw_accessories, list):
            raise ValueError("appearance.accessories 必须是数组。")
        accessories: list[str] = []
        for item in raw_accessories:
            normalized = _normalize_enum("accessories", item)
            if normalized not in accessories:
                accessories.append(normalized)
        profile["accessories"] = accessories
    if "source_description" in raw:
        if not isinstance(raw["source_description"], str):
            raise ValueError("appearance.source_description 必须是字符串。")
        profile["source_description"] = raw["source_description"].strip()
    return profile


def _suggest_id(name: str, entries: list[dict[str, Any]]) -> str:
    digest = hashlib.sha1(_normalize_name(name).encode("utf-8")).hexdigest()[:10]
    base = f"char_{digest}"
    existing = {str(entry.get("library_id") or "").strip() for entry in entries}
    candidate = base
    suffix = 1
    while candidate in existing:
        suffix += 1
        candidate = f"{base}_{suffix}"
    return candidate


def _read_index(root: Path) -> list[dict[str, Any]]:
    index_path = root / "index.json"
    if not index_path.exists():
        return []
    try:
        data = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"角色库索引无法读取或不是有效 JSON：{index_path}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("characters"), list):
        raise ValueError("角色库索引必须是包含 characters 数组的 JSON 对象。")
    version = data.get("schema_version", 1)
    if version != 1:
        raise ValueError(f"角色库索引 schema_version 必须为 1，收到 {version!r}。")
    entries = data["characters"]
    ids: set[str] = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ValueError(f"角色库索引 characters[{index}] 不是对象。")
        library_id = str(entry.get("library_id") or "").strip()
        name = str(entry.get("name") or "").strip()
        if not library_id or not name:
            raise ValueError(f"角色库索引 characters[{index}] 缺少 library_id 或 name。")
        if library_id in ids:
            raise ValueError(f"角色库索引存在重复 library_id：{library_id}。")
        ids.add(library_id)
        aliases = entry.get("aliases", [])
        if not isinstance(aliases, list) or any(not isinstance(alias, str) for alias in aliases):
            raise ValueError(f"角色库索引 {library_id} 的 aliases 必须是字符串数组。")
    return entries


def _resolve_asset(root: Path, value: Any, label: str) -> Path:
    raw = str(value or "").strip()
    if not raw:
        raise ValueError(f"角色库条目缺少 {label}。")
    candidate = Path(raw)
    if candidate.is_absolute():
        raise ValueError(f"角色库条目的 {label} 必须是相对 library_root 的路径。")
    resolved = (root / candidate).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"角色库条目的 {label} 越出了 library_root：{raw}")
    if not resolved.is_file():
        raise ValueError(f"角色库条目指向的 {label} 不存在：{resolved}")
    return resolved


_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def _validate_image_file(path: Path, label: str) -> None:
    if not path.is_file():
        raise ValueError(f"{label} 不存在：{path}")
    if path.suffix.lower() not in _IMAGE_SUFFIXES:
        raise ValueError(f"{label} 必须是 PNG/JPEG/WebP 图片，收到：{path.name}")
    try:
        header = path.read_bytes()[:16]
    except OSError as exc:
        raise ValueError(f"{label} 无法读取：{path}") from exc
    if len(header) < 12:
        raise ValueError(f"{label} 文件太小，不是有效图片：{path}")
    if header.startswith(b"\x89PNG\r\n\x1a\n") or header.startswith(b"\xff\xd8\xff") or (header.startswith(b"RIFF") and header[8:12] == b"WEBP"):
        return
    raise ValueError(f"{label} 文件内容不是 PNG/JPEG/WebP：{path}")


def _find_match(entries: list[dict[str, Any]], requested: str) -> tuple[dict[str, Any] | None, str]:
    target = _normalize_name(requested)
    exact = [entry for entry in entries if _normalize_name(entry.get("name")) == target]
    if len(exact) > 1:
        ids = ", ".join(str(entry.get("library_id")) for entry in exact)
        raise ValueError(f"角色名 {requested!r} 在角色库中对应多个条目，请消除歧义：{ids}。")
    if exact:
        return exact[0], "name"
    alias_matches = [
        entry for entry in entries
        if any(_normalize_name(alias) == target for alias in entry.get("aliases", []))
    ]
    if len(alias_matches) > 1:
        ids = ", ".join(str(entry.get("library_id")) for entry in alias_matches)
        raise ValueError(f"角色别名 {requested!r} 在角色库中对应多个条目，请消除歧义：{ids}。")
    if alias_matches:
        return alias_matches[0], "alias"
    return None, ""


class CharacterLookup(WorkflowStepNode):
    STEP_ID = "CharacterLookup"
    TITLE = "查找本地角色库"
    PROMPT = (
        "请提交角色库查找输入：{\"lookup\":{\"name\":\"角色名\","
        "\"library_root\":\"/绝对路径/characters\",\"appearance\":{...},"
        "\"initial_image_path\":\"/绝对路径/角色初始图.png\",\"lookup_note\":\"可选备注\"}}。"
        "未命中时必须提供结构化 appearance 和 initial_image_path；命中时使用库内 .blend、外观和 initial_image_path。"
        "角色库中的每个角色都必须有初始图。"
        "外观字段：height_m、body_type、skin_color、hair_style、hair_color、outfit_type、"
        "outfit_primary、outfit_secondary、outfit_bottom、shoe_color、accent_color、accessories、species。"
    )
    DEPENDENCIES = ["CharacterRequest"]
    INPUT_REQUIRED = True

    def __init__(self) -> None:
        super().__init__()
        self.setWaitFunc(self.wait_function)

    def wait_function(self) -> bool:
        param = self.get_workflow_param()
        with param.condition:
            if not param.can_run(self.STEP_ID, self.DEPENDENCIES):
                return True
            ready = self.STEP_ID in param.inputs
            param.set_state(self.STEP_ID, "running" if ready else "awaiting_input")
            return ready

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del session_state
        upstream = dependency_results.get("CharacterRequest")
        if upstream is None:
            raise ValueError("CharacterLookup requires the CharacterRequest output.")
        upstream_name = str(upstream.derived.get("name") or "").strip()
        appearance_text = str(upstream.derived.get("appearance_text") or "").strip()
        if not upstream_name:
            raise ValueError("CharacterRequest output is missing name.")
        if not isinstance(user_input, str) or not user_input.strip():
            raise ValueError("CharacterLookup needs a JSON lookup input.")
        try:
            payload = json.loads(user_input)
        except json.JSONDecodeError as exc:
            raise ValueError("CharacterLookup input must be valid JSON with a lookup object.") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("lookup"), dict):
            raise ValueError("CharacterLookup input must be {\"lookup\": {...}}.")
        lookup = payload["lookup"]
        requested_name = str(lookup.get("name") or "").strip()
        if not requested_name:
            raise ValueError("lookup.name 不能为空。")
        if _normalize_name(requested_name) != _normalize_name(upstream_name):
            raise ValueError(
                f"lookup.name（{requested_name!r}）与 CharacterRequest 的名字（{upstream_name!r}）不一致。"
            )
        library_root_raw = str(lookup.get("library_root") or "").strip()
        library_root = Path(library_root_raw).expanduser()
        if not library_root_raw or not library_root.is_absolute():
            raise ValueError("lookup.library_root 必须是角色库的绝对路径。")
        library_root = library_root.resolve()
        if not library_root.is_dir():
            raise ValueError(f"角色库目录不存在：{library_root}")
        note = str(lookup.get("lookup_note") or "").strip()
        entries = _read_index(library_root)
        match, matched_by = _find_match(entries, requested_name)
        if match is not None:
            library_id = str(match.get("library_id") or "").strip()
            blend = _resolve_asset(library_root, match.get("blend_path"), "blend_path")
            if blend.suffix.lower() != ".blend":
                raise ValueError(f"角色库条目 {library_id} 的 blend_path 必须以 .blend 结尾。")
            preview_text = str(match.get("preview_path") or "").strip()
            preview = ""
            if preview_text:
                resolved_preview = _resolve_asset(library_root, preview_text, "preview_path")
                preview = str(resolved_preview)
            profile = _normalize_appearance(match.get("appearance"))
            initial_text = str(match.get("initial_image_path") or "").strip()
            if not initial_text:
                raise ValueError(
                    f"角色库条目 {library_id} 缺少 initial_image_path；请先把角色初始图归档到角色目录并更新 index.json。"
                )
            initial_image = _resolve_asset(library_root, initial_text, "initial_image_path")
            _validate_image_file(initial_image, "角色初始图")
            initial_image_relpath = initial_text
            initial_image_source = "library"
            initial_image_archive_required = False
            display_name = str(match.get("name") or requested_name).strip()
            source = "library"
            archive_required = False
            summary = f"角色库命中：{display_name}（{matched_by}，{library_id}），使用已有 .blend。"
            label = "角色库命中，复用已有角色"
        else:
            raw_profile = lookup.get("appearance")
            if not isinstance(raw_profile, dict) or not raw_profile:
                raise ValueError(
                    "角色库未找到该名字，lookup.appearance 必须提供结构化外观描述。"
                )
            profile = _normalize_appearance(raw_profile)
            if not profile.get("source_description"):
                profile["source_description"] = appearance_text
            library_id = _suggest_id(requested_name, entries)
            supplied_initial = str(lookup.get("initial_image_path") or "").strip()
            if not supplied_initial:
                raise ValueError(
                    "角色库未找到该名字，lookup.initial_image_path 必须提供人物初始图片的本地路径。"
                )
            initial_candidate = Path(supplied_initial).expanduser()
            if not initial_candidate.is_absolute():
                raise ValueError("lookup.initial_image_path 必须使用绝对路径。")
            initial_candidate = initial_candidate.resolve()
            _validate_image_file(initial_candidate, "人物初始图")
            initial_image = initial_candidate
            initial_image_relpath = f"{library_id}/initial{initial_candidate.suffix.lower()}"
            initial_image_source = "supplied"
            initial_image_archive_required = True
            blend = None
            preview = ""
            display_name = requested_name
            source = "generated"
            archive_required = True
            summary = f"角色库未命中，将按描述新建角色（建议 ID：{library_id}）。"
            label = "角色库未命中，新建角色"

        rows = [
            {"name": "需求名字", "value": requested_name},
            {"name": "角色来源", "value": "本地角色库" if match is not None else "按描述新建"},
            {"name": "库 ID", "value": library_id},
            {"name": "发型/发色", "value": f"{profile.get('hair_style')} / {profile.get('hair_color')}"},
            {"name": "服装", "value": f"{profile.get('outfit_type')} / {profile.get('outfit_primary')}"},
            {"name": "物种", "value": str(profile.get("species"))},
            {"name": "配件", "value": ", ".join(profile.get("accessories") or []) or "无"},
            {"name": "初始图", "value": str(initial_image)},
            {"name": ".blend", "value": str(blend) if blend else "将在本次运行生成"},
        ]
        if note:
            rows.append({"name": "备注", "value": note})
        card = {
            "kind": "text",
            "label": label,
            "summary": summary,
            "rows": rows,
        }
        derived = {
            "found": match is not None,
            "character_source": source,
            "name": display_name,
            "requested_name": requested_name,
            "matched_by": matched_by,
            "library_id": library_id,
            "library_root": str(library_root),
            "library_entry_count": len(entries),
            "blend_path": str(blend) if blend else "",
            "blend_relpath": str(match.get("blend_path") or "") if match else "",
            "preview_path": preview,
            "preview_relpath": str(match.get("preview_path") or "") if match else "",
            "initial_image_path": str(initial_image),
            "initial_image_relpath": initial_image_relpath,
            "initial_image_source": initial_image_source,
            "initial_image_archive_required": initial_image_archive_required,
            "appearance": profile,
            "lookup_note": note,
            "archive_required": archive_required,
        }
        return StepRunOutput(card=card, derived=derived)
