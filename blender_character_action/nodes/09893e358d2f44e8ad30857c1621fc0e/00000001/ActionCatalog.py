from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_DEFAULT_LIBRARY_ROOT = Path("/Users/xiechuxi/Documents/deepseek-harness/default-workspace/blender-actions")
_LIMB_CONTROLS = (
    "CTRL_upper_arm_R", "CTRL_forearm_R", "CTRL_hand_R",
    "CTRL_upper_arm_L", "CTRL_forearm_L", "CTRL_hand_L",
    "CTRL_thigh_R", "CTRL_shin_R", "CTRL_foot_R",
    "CTRL_thigh_L", "CTRL_shin_L", "CTRL_foot_L",
)
_TORSO_HEAD_CONTROLS = ("CTRL_root", "CTRL_pelvis", "CTRL_spine", "CTRL_head")


def _library_root() -> Path:
    root = os.environ.get("BLENDER_ACTION_LIBRARY_ROOT") or str(_DEFAULT_LIBRARY_ROOT)
    return Path(root).expanduser().resolve()


class ActionCatalog(WorkflowStepNode):
    STEP_ID = "ActionCatalog"
    TITLE = "读取动作库目录"
    PROMPT = "no need for ext data"
    DEPENDENCIES = ["CharacterRequest"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input, session_state
        request = dependency_results.get("CharacterRequest")
        if request is None:
            raise ValueError("ActionCatalog requires the CharacterRequest output.")
        root = _library_root()
        path = root / "action-library.json"
        if not path.is_file():
            raise FileNotFoundError(f"Action library not found: {path}")
        try:
            library = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Action library is not valid JSON: {path}") from exc
        if not isinstance(library, dict) or not isinstance(library.get("daily_actions"), list) or not isinstance(library.get("poses"), list):
            raise ValueError("Action library must contain daily_actions and poses.")
        daily = [
            {
                "id": str(item.get("id") or ""),
                "label": str(item.get("label") or item.get("id") or ""),
                "description": str(item.get("description") or ""),
                "aliases": [str(alias) for alias in item.get("aliases", [])],
            }
            for item in library["daily_actions"]
            if isinstance(item, dict)
        ]
        poses = [
            {
                "id": str(item.get("id") or ""),
                "name": str(item.get("name") or ""),
                "category": str(item.get("category") or ""),
            }
            for item in library["poses"]
            if isinstance(item, dict)
        ]
        daily_text = "、".join(f"{item['label']}({item['id']})" for item in daily)
        pose_text = "、".join(f"{item['id']} {item['name']}" for item in poses)
        card_rows = [
            {"name": "日常动作", "value": daily_text},
            {"name": "姿势目录", "value": pose_text},
            {"name": "过渡语法", "value": "从A到B / A→B / A转B；多段用箭头展开"},
            {"name": "四肢控制", "value": "upper_arm/forearm/hand + thigh/shin/foot（左右共12个）"},
            {"name": "躯干头部控制", "value": "root/pelvis/spine/head（旋转）和 root/pelvis（位置）"},
            {"name": "动作库路径", "value": str(path)},
        ]
        card = {
            "kind": "text",
            "label": "动作库目录",
            "summary": f"动作库：{len(daily)} 个日常动作、{len(poses)} 个安全标准姿势、{int(library.get('transition_count') or 0)} 个有序过渡",
            "rows": card_rows,
        }
        derived = {
            "library_root": str(root),
            "library_path": str(path),
            "daily_actions": daily,
            "poses": poses,
            "daily_action_count": len(daily),
            "pose_count": len(poses),
            "transition_count": int(library.get("transition_count") or 0),
            "category_defaults": library.get("category_defaults") if isinstance(library.get("category_defaults"), dict) else {},
            "category_aliases": library.get("category_aliases") if isinstance(library.get("category_aliases"), dict) else {},
            "transition_aliases": library.get("transition_aliases") if isinstance(library.get("transition_aliases"), dict) else {},
            "limb_controls": list(_LIMB_CONTROLS),
            "torso_head_controls": list(_TORSO_HEAD_CONTROLS),
            "limb_groups": {
                "arms": ["CTRL_upper_arm_R", "CTRL_forearm_R", "CTRL_hand_R", "CTRL_upper_arm_L", "CTRL_forearm_L", "CTRL_hand_L"],
                "legs": ["CTRL_thigh_R", "CTRL_shin_R", "CTRL_foot_R", "CTRL_thigh_L", "CTRL_shin_L", "CTRL_foot_L"],
            },
            "torso_head_groups": {
                "torso": ["CTRL_root", "CTRL_pelvis", "CTRL_spine"],
                "head": ["CTRL_head"],
            },
            "source": library.get("source") if isinstance(library.get("source"), dict) else {},
        }
        return StepRunOutput(card=card, derived=derived)
