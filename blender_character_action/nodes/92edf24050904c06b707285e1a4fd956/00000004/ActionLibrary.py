from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_DEFAULT_LIBRARY_ROOT = Path("/Users/xiechuxi/Documents/deepseek-harness/default-workspace/blender-actions")
_ROTATION_CONTROLS = (
    "CTRL_root", "CTRL_pelvis", "CTRL_spine", "CTRL_head",
    "CTRL_upper_arm_R", "CTRL_forearm_R", "CTRL_hand_R",
    "CTRL_upper_arm_L", "CTRL_forearm_L", "CTRL_hand_L",
    "CTRL_thigh_R", "CTRL_shin_R", "CTRL_foot_R",
    "CTRL_thigh_L", "CTRL_shin_L", "CTRL_foot_L",
)
_LOCATION_CONTROLS = ("CTRL_root", "CTRL_pelvis")
_EMPTY_ROTATIONS = {name: [0.0, 0.0, 0.0] for name in _ROTATION_CONTROLS}
_EMPTY_LOCATIONS = {name: [0.0, 0.0, 0.0] for name in _LOCATION_CONTROLS}


def _norm(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return re.sub(r"[\s\-_・·,，。、:：;；!！?？/\\|()（）【】\[\]「」『』\"'“”‘’的]", "", text)


def _library_root() -> Path:
    root = os.environ.get("BLENDER_ACTION_LIBRARY_ROOT") or str(_DEFAULT_LIBRARY_ROOT)
    return Path(root).expanduser().resolve()


def _load_library(root: Path) -> dict[str, Any]:
    path = root / "action-library.json"
    if not path.is_file():
        raise FileNotFoundError(f"Action library not found: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Action library is not valid JSON: {path}") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("poses"), list):
        raise ValueError(f"Action library must contain poses: {path}")
    if not isinstance(payload.get("daily_actions"), list):
        raise ValueError(f"Action library must contain daily_actions: {path}")
    return payload


def _full_controls(controls: Any) -> tuple[dict[str, list[float]], dict[str, list[float]]]:
    if not isinstance(controls, dict):
        raise ValueError("A library pose is missing controls.")
    rotations = {name: list(_EMPTY_ROTATIONS[name]) for name in _ROTATION_CONTROLS}
    locations = {name: list(_EMPTY_LOCATIONS[name]) for name in _LOCATION_CONTROLS}
    raw_rots = controls.get("rotations") or {}
    raw_locs = controls.get("locations") or {}
    if not isinstance(raw_rots, dict) or not isinstance(raw_locs, dict):
        raise ValueError("A library pose has invalid rotations/locations.")
    for name, value in raw_rots.items():
        if name not in rotations:
            raise ValueError(f"Unknown pose rotation control: {name}")
        rotations[name] = [float(value[0]), float(value[1]), float(value[2])]
    for name, value in raw_locs.items():
        if name not in locations:
            raise ValueError(f"Unknown pose location control: {name}")
        locations[name] = [float(value[0]), float(value[1]), float(value[2])]
    return rotations, locations


def _pose_keyframes(pose_ids: list[str], poses_by_id: dict[str, dict[str, Any]], duration: float) -> list[dict[str, Any]]:
    usable = [pose_id for pose_id in pose_ids if pose_id in poses_by_id]
    if not usable:
        raise ValueError("No valid pose was found for this action.")
    if len(usable) == 1:
        # A held pose uses the same controls at t=0 and t=duration.
        usable = [usable[0], usable[0]]
    span = max(1, len(usable) - 1)
    frames: list[dict[str, Any]] = []
    for index, pose_id in enumerate(usable):
        rotations, locations = _full_controls(poses_by_id[pose_id].get("controls"))
        at = duration * index / span
        frames.append({"at_seconds": round(at, 6), "rotations": rotations, "locations": locations})
    return frames


def _try_transition_parts(query: str) -> list[str] | None:
    raw = query.strip()
    if not raw:
        return None
    parts = [p.strip() for p in re.split(r"\s*(?:→|->|=>|➡)\s*", raw) if p.strip()]
    if len(parts) >= 2:
        return parts
    match = re.match(r"^从?\s*(.+?)\s*(?:到|至)\s*(.+)$", raw)
    if match:
        return [match.group(1).strip(), match.group(2).strip()]
    match = re.match(r"^(.+?)\s*(?:转成|转|变成)\s*(.+)$", raw)
    if match:
        return [match.group(1).strip(), match.group(2).strip()]
    return None


class ActionLibrary(WorkflowStepNode):
    STEP_ID = "ActionLibrary"
    TITLE = "按解释的基础动作查找动作库"
    PROMPT = "no need for ext data"
    DEPENDENCIES = ["CharacterRequest", "ActionInterpreter"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input, session_state
        request = dependency_results.get("CharacterRequest")
        interpreter = dependency_results.get("ActionInterpreter")
        if request is None or interpreter is None:
            raise ValueError("ActionLibrary requires CharacterRequest and ActionInterpreter outputs.")
        request_data = request.derived
        query = str(interpreter.derived.get("base_action") or "").strip()
        if not query:
            raise ValueError("ActionInterpreter base_action is empty; ActionLibrary needs a resolved base action.")
        try:
            duration = float(request_data["duration_seconds"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("CharacterRequest output is missing a valid duration_seconds.") from exc
        root = _library_root()
        library = _load_library(root)
        poses = [item for item in library["poses"] if isinstance(item, dict)]
        poses_by_id = {str(item.get("id") or ""): item for item in poses}
        daily_actions = [item for item in library["daily_actions"] if isinstance(item, dict)]
        category_defaults = library.get("category_defaults") or {}
        category_aliases = library.get("category_aliases") or {}
        transition_aliases = library.get("transition_aliases") or {}

        normalized_query = _norm(query)
        matched: dict[str, Any] | None = None
        action_type = ""
        action_id = ""
        action_label = ""
        plan: dict[str, Any] | None = None
        pose_ids: list[str] = []
        pose_names: list[str] = []
        matched_by = ""
        candidates: list[str] = []
        category = ""

        def daily_match() -> dict[str, Any] | None:
            nonlocal candidates
            exact: list[dict[str, Any]] = []
            for action in daily_actions:
                names = [str(action.get("label") or ""), *[str(item) for item in action.get("aliases", [])]]
                if any(_norm(name) == normalized_query for name in names):
                    exact.append(action)
            if exact:
                return exact[0]
            contained: list[tuple[int, dict[str, Any]]] = []
            for action in daily_actions:
                aliases = [str(action.get("label") or ""), *[str(item) for item in action.get("aliases", [])]]
                best = max((len(_norm(alias)) for alias in aliases if len(_norm(alias)) >= 2 and _norm(alias) in normalized_query), default=0)
                if best:
                    contained.append((best, action))
            if contained:
                contained.sort(key=lambda item: item[0], reverse=True)
                top = contained[0][0]
                winners = [action for length, action in contained if length == top]
                candidates = [str(action.get("label") or action.get("id") or "") for action in winners]
                if len(winners) == 1:
                    return winners[0]
            return None

        def pose_ref(token: str) -> dict[str, Any] | None:
            nonlocal candidates
            key = _norm(token)
            if not key:
                return None
            exact = [pose for pose in poses if key in {_norm(pose.get("id")), _norm(pose.get("name"))}]
            if len(exact) == 1:
                return exact[0]
            if len(exact) > 1:
                candidates = [str(pose.get("name")) for pose in exact]
                return exact[0]
            for category_name, aliases in category_aliases.items():
                if key in {_norm(alias) for alias in aliases}:
                    default_id = str(category_defaults.get(category_name) or "")
                    if default_id in poses_by_id:
                        return poses_by_id[default_id]
            substring = [
                pose for pose in poses
                if key and (key in _norm(pose.get("name")) or _norm(pose.get("name")) in key)
            ]
            if len(substring) == 1:
                return substring[0]
            if len(substring) > 1:
                candidates = [str(pose.get("name")) for pose in substring]
                return substring[0]
            return None

        # 1) Explicit transition syntax: 从A到B / A→B / A转B / multiple arrows.
        parts = _try_transition_parts(query)
        if parts and len(parts) >= 2:
            refs = [pose_ref(part) for part in parts]
            if all(ref is not None for ref in refs):
                chosen = [ref for ref in refs if ref is not None]
                pose_ids = [str(ref.get("id")) for ref in chosen]
                pose_names = [str(ref.get("name")) for ref in chosen]
                action_type = "transition"
                action_id = "→".join(pose_ids)
                action_label = " → ".join(pose_names)
                plan = {
                    "keyframes": _pose_keyframes(pose_ids, poses_by_id, duration),
                    "needs_seat": False,
                    "label": action_label,
                    "description": f"Blender 姿势过渡：{action_label}",
                }
                matched_by = "transition"
                category = " / ".join(str(ref.get("category") or "") for ref in chosen)

        # 2) Explicit named daily transition aliases such as 站起/躺下.
        if matched is None and plan is None:
            for alias, pair in transition_aliases.items():
                if _norm(alias) == normalized_query:
                    if isinstance(pair, list) and len(pair) >= 2:
                        use_ids = [str(item) for item in pair]
                        if all(pid in poses_by_id for pid in use_ids):
                            pose_ids = use_ids
                            pose_names = [str(poses_by_id[pid].get("name")) for pid in use_ids]
                            action_type = "transition"
                            action_id = "→".join(use_ids)
                            action_label = " → ".join(pose_names)
                            plan = {
                                "keyframes": _pose_keyframes(use_ids, poses_by_id, duration),
                                "needs_seat": False,
                                "label": action_label,
                                "description": f"Blender 姿势过渡：{action_label}",
                            }
                            matched_by = f"transition alias {alias}"
                            category = " / ".join(str(poses_by_id[pid].get("category") or "") for pid in use_ids)
                    break

        # 3) Daily actions: exact or a unique contained phrase.
        if matched is None and plan is None:
            action = daily_match()
            if action is not None:
                matched = action
                action_type = "daily_action"
                action_id = str(action.get("id") or "")
                action_label = str(action.get("label") or action_id)
                plan = {"preset": action_id}
                matched_by = "alias"
                category = "日常动作"

        # 4) Static book pose.
        if matched is None and plan is None:
            pose = pose_ref(query)
            if pose is not None:
                pose_id = str(pose.get("id") or "")
                pose_name = str(pose.get("name") or pose_id)
                pose_ids = [pose_id]
                pose_names = [pose_name]
                action_type = "pose"
                action_id = pose_id
                action_label = pose_name
                plan = {
                    "keyframes": _pose_keyframes([pose_id], poses_by_id, duration),
                    "needs_seat": False,
                    "label": action_label,
                    "description": f"来自安全标准全身姿势库的静态姿势：{pose_name}",
                }
                matched_by = "pose"
                category = str(pose.get("category") or "")

        if plan is None:
            if candidates:
                raise ValueError(
                    f"动作 {query!r} 匹配到多个姿势，请加上姿势编号或更完整的名称：{', '.join(candidates[:12])}"
                )
            raise ValueError(
                f"动作库中没有找到 {query!r}。可使用日常动作（如 挥手、走路、跑步），"
                "姿势编号/名称（如 P015、站立・双手撩腰），或姿势转换（如 从站姿到坐姿、P015→P002）。"
            )

        card_rows = [
            {"name": "用户动作", "value": str(request_data.get("action") or "")},
            {"name": "基础动作", "value": query},
            {"name": "命中类型", "value": action_type},
            {"name": "动作", "value": action_label},
        ]
        if pose_names:
            card_rows.append({"name": "姿势", "value": " → ".join(pose_names)})
        if category:
            card_rows.append({"name": "分类", "value": category})
        card_rows.append({"name": "动作库", "value": str(root)})
        if candidates:
            card_rows.append({"name": "候选", "value": ", ".join(candidates[:8])})
        card = {
            "kind": "text",
            "label": "动作库命中",
            "summary": f"动作库命中：{action_label}（{action_type}）",
            "rows": card_rows,
        }
        derived = {
            "query": query,
            "user_query": str(request_data.get("action") or ""),
            "library_root": str(root),
            "action_type": action_type,
            "action_id": action_id,
            "action_label": action_label,
            "plan": plan,
            "pose_ids": pose_ids,
            "pose_names": pose_names,
            "category": category,
            "matched_by": matched_by,
            "candidates": candidates,
            "pose_count": len(poses),
            "daily_action_count": len(daily_actions),
            "transition_count": int(library.get("transition_count") or 0),
            "source": library.get("source") if isinstance(library.get("source"), dict) else {},
        }
        return StepRunOutput(card=card, derived=derived)
