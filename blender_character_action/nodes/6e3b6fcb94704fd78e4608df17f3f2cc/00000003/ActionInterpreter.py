from __future__ import annotations

import json
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_LIMB_CONTROLS = (
    "CTRL_upper_arm_R", "CTRL_forearm_R", "CTRL_hand_R",
    "CTRL_upper_arm_L", "CTRL_forearm_L", "CTRL_hand_L",
    "CTRL_thigh_R", "CTRL_shin_R", "CTRL_foot_R",
    "CTRL_thigh_L", "CTRL_shin_L", "CTRL_foot_L",
)
_TORSO_HEAD_CONTROLS = ("CTRL_root", "CTRL_pelvis", "CTRL_spine", "CTRL_head")
_LIMB_GROUPS = {"arms", "legs"}
_TORSO_GROUPS = {"torso", "head"}


def _payload(user_input: Any) -> dict[str, Any]:
    if isinstance(user_input, dict):
        raw: Any = user_input
    elif isinstance(user_input, str):
        text = user_input.strip()
        if not text:
            raise ValueError("ActionInterpreter needs a JSON interpretation.")
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError("ActionInterpreter input must be valid JSON.") from exc
    else:
        raise ValueError("ActionInterpreter input must be JSON text or an object.")
    if not isinstance(raw, dict):
        raise ValueError("ActionInterpreter input must be a JSON object.")
    interpretation = raw.get("interpretation")
    if isinstance(interpretation, dict):
        return interpretation
    if "base_action" in raw:
        return raw
    raise ValueError("ActionInterpreter input must contain an 'interpretation' object.")


def _scale(value: Any, groups: set[str], label: str) -> dict[str, float]:
    if value is None:
        return {group: 1.0 for group in sorted(groups)}
    if isinstance(value, bool):
        raise ValueError(f"{label}.amplitude_scale must be a number or an object.")
    if isinstance(value, (int, float)):
        number = float(value)
        if not 0.0 <= number <= 2.0:
            raise ValueError(f"{label}.amplitude_scale must be between 0 and 2.")
        return {group: number for group in sorted(groups)}
    if not isinstance(value, dict):
        raise ValueError(f"{label}.amplitude_scale must be a number or an object.")
    unknown = sorted(set(value) - groups)
    if unknown:
        raise ValueError(f"{label}.amplitude_scale has unknown groups: {', '.join(unknown)}")
    result: dict[str, float] = {group: 1.0 for group in sorted(groups)}
    for group, raw in value.items():
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ValueError(f"{label}.amplitude_scale.{group} must be a number.")
        number = float(raw)
        if not 0.0 <= number <= 2.0:
            raise ValueError(f"{label}.amplitude_scale.{group} must be between 0 and 2.")
        result[group] = number
    return result


def _overrides(value: Any, allowed: tuple[str, ...], location_allowed: bool, label: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"{label}.overrides must be an object.")
    result: dict[str, Any] = {}
    for control, spec in value.items():
        if control not in allowed:
            raise ValueError(f"{label}.overrides contains an unknown control: {control}")
        if not isinstance(spec, dict):
            raise ValueError(f"{label}.overrides[{control}] must be an object.")
        unknown = sorted(set(spec) - {"rotations", "locations"})
        if unknown:
            raise ValueError(f"{label}.overrides[{control}] has unknown fields: {', '.join(unknown)}")
        normalized: dict[str, Any] = {}
        for kind in ("rotations", "locations"):
            if kind not in spec:
                continue
            if kind == "locations" and not location_allowed:
                raise ValueError(f"{label}.overrides[{control}] cannot override locations.")
            points_raw = spec[kind]
            if not isinstance(points_raw, list) or not points_raw:
                raise ValueError(f"{label}.overrides[{control}].{kind} must be a non-empty array.")
            points: list[dict[str, Any]] = []
            seen: set[float] = set()
            for index, point in enumerate(points_raw):
                if not isinstance(point, dict) or set(point) != {"at", "value"}:
                    raise ValueError(f"{label}.overrides[{control}].{kind}[{index}] must contain at and value.")
                at = point["at"]
                if isinstance(at, bool) or not isinstance(at, (int, float)) or not 0.0 <= float(at) <= 1.0:
                    raise ValueError(f"{label}.overrides[{control}].{kind}[{index}].at must be between 0 and 1.")
                value_raw = point["value"]
                if not isinstance(value_raw, list) or len(value_raw) != 3 or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in value_raw):
                    raise ValueError(f"{label}.overrides[{control}].{kind}[{index}].value must be three numbers.")
                at_value = float(at)
                if at_value in seen:
                    raise ValueError(f"{label}.overrides[{control}].{kind} has duplicate at={at_value}.")
                seen.add(at_value)
                points.append({"at": at_value, "value": [float(x) for x in value_raw]})
            normalized[kind] = sorted(points, key=lambda item: item["at"])
        if not normalized:
            raise ValueError(f"{label}.overrides[{control}] must contain rotations or locations.")
        result[control] = normalized
    return result


def _comfort(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("ActionInterpreter interpretation.comfort is required (support, balance, notes).")
    unknown = sorted(set(value) - {"support", "balance", "notes"})
    if unknown:
        raise ValueError("ActionInterpreter comfort has unknown fields: " + ", ".join(unknown))
    support_raw = value.get("support")
    if not isinstance(support_raw, list) or not support_raw:
        raise ValueError("ActionInterpreter comfort.support must be a non-empty array of support points.")
    support = [str(item or "").strip() for item in support_raw]
    if any(not item for item in support):
        raise ValueError("ActionInterpreter comfort.support entries must be non-empty strings.")
    balance = str(value.get("balance") or "").strip()
    if not balance:
        raise ValueError("ActionInterpreter comfort.balance is required.")
    notes = str(value.get("notes") or "").strip()
    return {"support": support, "balance": balance, "notes": notes}


def _first_value(overrides: dict[str, Any], control: str, kind: str) -> list[float] | None:
    spec = overrides.get(control)
    if not isinstance(spec, dict):
        return None
    points = spec.get(kind)
    if not isinstance(points, list) or not points:
        return None
    value = points[0].get("value")
    if isinstance(value, list) and len(value) == 3:
        return [float(x) for x in value]
    return None


def _check_gravity_comfort(limbs: dict[str, Any], torso_head: dict[str, Any]) -> None:
    overrides = {}
    overrides.update(limbs.get("overrides") or {})
    overrides.update(torso_head.get("overrides") or {})
    if not overrides:
        return
    root_rot = _first_value(overrides, "CTRL_root", "rotations")
    lying = bool(root_rot and abs(root_rot[0]) >= 60.0)
    if lying:
        return
    pelvis_rot = _first_value(overrides, "CTRL_pelvis", "rotations")
    spine_rot = _first_value(overrides, "CTRL_spine", "rotations")
    head_rot = _first_value(overrides, "CTRL_head", "rotations")
    torso_lean = abs((pelvis_rot or [0.0, 0.0, 0.0])[0] + (spine_rot or [0.0, 0.0, 0.0])[0])
    if torso_lean > 55.0:
        raise ValueError(f"ActionInterpreter comfort guard: seated torso recline {torso_lean:g}° exceeds 55°.")
    if head_rot and abs(head_rot[0]) > 45.0:
        raise ValueError(f"ActionInterpreter comfort guard: neck angle {abs(head_rot[0]):g}° exceeds 45°.")
    root_loc = _first_value(overrides, "CTRL_root", "locations")
    if root_loc and root_loc[2] < -0.85:
        raise ValueError(f"ActionInterpreter comfort guard: root z {root_loc[2]:g} is too low; keep supported sitting height.")
    pelvis_loc = _first_value(overrides, "CTRL_pelvis", "locations")
    if pelvis_loc and abs(pelvis_loc[2]) > 0.25:
        raise ValueError("ActionInterpreter comfort guard: pelvis vertical offset exceeds 0.25 m.")


def _channel(value: Any, allowed: tuple[str, ...], groups: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object.")
    unknown = sorted(set(value) - {"intent", "amplitude_scale", "include", "notes", "overrides"})
    if unknown:
        raise ValueError(f"{label} has unknown fields: {', '.join(unknown)}")
    intent = str(value.get("intent") or "").strip()
    if not intent:
        raise ValueError(f"{label}.intent must be a non-empty string.")
    include_raw = value.get("include")
    include: list[str] | None = None
    if include_raw is not None:
        if not isinstance(include_raw, list):
            raise ValueError(f"{label}.include must be an array of control names.")
        include = []
        for item in include_raw:
            name = str(item or "").strip()
            if name not in allowed:
                raise ValueError(f"{label}.include contains an unknown control: {name}")
            if name not in include:
                include.append(name)
        if not include:
            include = None
    notes = str(value.get("notes") or "").strip()
    location_allowed = label == "torso_head"
    overrides = _overrides(value.get("overrides"), allowed, location_allowed, label)
    return {
        "intent": intent,
        "amplitude_scale": _scale(value.get("amplitude_scale"), groups, label),
        "include": include,
        "notes": notes,
        "overrides": overrides,
    }


class ActionInterpreter(WorkflowStepNode):
    STEP_ID = "ActionInterpreter"
    TITLE = "解释动作并拆分四肢/躯干头部"
    PROMPT = (
        "Use the ActionCatalog output and the action library to interpret the user's action. "
        "Select one base_action (daily action id/label/alias, pose id/name/category, or a pose transition such as P015→P002). "
        "Split it into limbs and torso/head directives. Submitted JSON: "
        '{"interpretation":{"base_action":"wave","limbs":{"intent":"右臂抬起挥动，左臂跟随","amplitude_scale":{"arms":1.0,"legs":0.5},"include":[],"notes":""},'
        '"torso_head":{"intent":"躯干轻微摆动，头部跟随","amplitude_scale":{"torso":0.8,"head":0.7},"include":[]},"summary":"..."}}. '
        "Gravity and comfort are mandatory: prefer a safe action-library base pose and keep weight over a real support base (hips/feet/hands/forearms); do not flatten the torso/neck or lower the hips until the body collapses. "
        "Submit comfort: support (non-empty list of actual contact points), balance (how center of mass sits over support) and notes. "
        "A seated/non-lying override with pelvis+spine recline above 55°, head above 45°, root z below -0.85 or pelvis vertical offset above 0.25 m is rejected. "
        "Optional label overrides the final action label. Optional per-control overrides compose custom movement, e.g. "
        '"overrides":{"CTRL_thigh_R":{"rotations":[{"at":0,"value":[0,0,0]},{"at":0.5,"value":[0,30,0]},{"at":1,"value":[0,30,0]}]}}. '
        "Override values are absolute degrees (root/pelvis may also override locations in metres); at is 0–1 over the action. "
        "amplitude_scale is 0–2 (a number or group object: arms/legs for limbs; torso/head for torso_head). "
        "include optionally lists only the controls that should move; omitted or empty means all controls in that channel. "
        "The limb controls are: " + ", ".join(_LIMB_CONTROLS) + ". The torso/head controls are: "
        + ", ".join(_TORSO_HEAD_CONTROLS) + ". The base action must exist in the library."
    )
    DEPENDENCIES = ["CharacterRequest", "ActionCatalog"]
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
        request = dependency_results.get("CharacterRequest")
        catalog = dependency_results.get("ActionCatalog")
        if request is None or catalog is None:
            raise ValueError("ActionInterpreter requires CharacterRequest and ActionCatalog outputs.")
        raw = _payload(user_input)
        comfort = _comfort(raw.get("comfort"))
        base_action = str(raw.get("base_action") or "").strip()
        if not base_action:
            raise ValueError("ActionInterpreter interpretation.base_action is required.")
        limbs = _channel(raw.get("limbs"), _LIMB_CONTROLS, _LIMB_GROUPS, "limbs")
        torso_head = _channel(raw.get("torso_head"), _TORSO_HEAD_CONTROLS, _TORSO_GROUPS, "torso_head")
        _check_gravity_comfort(limbs, torso_head)
        label = str(raw.get("label") or "").strip()
        summary = str(raw.get("summary") or "").strip()
        query = str(request.derived.get("action") or "").strip()
        if not summary:
            summary = f"{query or base_action} → 四肢：{limbs['intent']}；躯干/头部：{torso_head['intent']}"
        rows = [
            {"name": "用户动作", "value": query or base_action},
            {"name": "动作名称", "value": label or base_action},
            {"name": "基础动作", "value": base_action},
            {"name": "四肢", "value": limbs["intent"]},
            {"name": "躯干/头部", "value": torso_head["intent"]},
            {"name": "重力支撑", "value": "、".join(comfort["support"])},
            {"name": "重心/平衡", "value": comfort["balance"]},
            {"name": "四肢幅度", "value": json.dumps(limbs["amplitude_scale"], ensure_ascii=False)},
            {"name": "躯干/头幅度", "value": json.dumps(torso_head["amplitude_scale"], ensure_ascii=False)},
        ]
        card = {
            "kind": "text",
            "label": "动作解释已拆分",
            "summary": summary,
            "rows": rows,
        }
        derived = {
            "base_action": base_action,
            "label": label or base_action,
            "limbs": limbs,
            "torso_head": torso_head,
            "summary": summary,
            "comfort": comfort,
            "query": query,
            "interpretation": {
                "base_action": base_action,
                "label": label,
                "limbs": limbs,
                "torso_head": torso_head,
                "summary": summary,
            },
            "catalog": {
                "daily_action_count": catalog.derived.get("daily_action_count"),
                "pose_count": catalog.derived.get("pose_count"),
                "library_root": catalog.derived.get("library_root"),
            },
        }
        return StepRunOutput(card=card, derived=derived)
