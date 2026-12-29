from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "ActionInterpreter.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("ActionInterpreter.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("ActionInterpreter_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _deps():
    return {
        "CharacterRequest": StepRunOutput(card={}, derived={"action": "挥手", "duration_seconds": 4.0}),
        "ActionCatalog": StepRunOutput(card={}, derived={"daily_action_count": 20, "pose_count": 73, "library_root": "/tmp/lib"}),
    }


def _run(payload, *, with_comfort=True):
    if with_comfort and "comfort" not in payload:
        payload = dict(payload)
        payload["comfort"] = {
            "support": ["臀部", "双脚", "双手/前臂"],
            "balance": "重心落在臀部-双脚-手部支撑面内",
            "notes": "使用安全库姿势，只做小幅关节调整",
        }
    return NODE.ActionInterpreter().process_input(json.dumps({"interpretation": payload}, ensure_ascii=False), _deps(), {})


def test_identity():
    meta = NODE.ActionInterpreter().step_meta()
    assert meta["id"] == "ActionInterpreter"
    assert meta["dependencies"] == ["CharacterRequest", "ActionCatalog"]
    assert NODE.ActionInterpreter.INPUT_REQUIRED is True


def test_interpreter_splits_and_normalizes_scales():
    out = _run({
        "base_action": "wave",
        "limbs": {"intent": "右臂抬起挥动", "amplitude_scale": {"arms": 1.0, "legs": 0.5}},
        "torso_head": {"intent": "躯干轻微摆动", "amplitude_scale": 0.8},
        "summary": "右手挥手并轻微带动躯干",
    })
    d = out.derived
    assert d["base_action"] == "wave"
    assert d["limbs"]["amplitude_scale"] == {"arms": 1.0, "legs": 0.5}
    assert d["torso_head"]["amplitude_scale"] == {"torso": 0.8, "head": 0.8}
    assert out.card["kind"] == "text"
    assert "动作解释已拆分" in out.card["label"]


def test_interpreter_accepts_include_and_rejects_unknown_control():
    out = _run({
        "base_action": "wave",
        "limbs": {"intent": "只动右臂", "include": ["CTRL_upper_arm_R", "CTRL_forearm_R"]},
        "torso_head": {"intent": "保持躯干", "include": ["CTRL_spine"]},
    })
    assert out.derived["limbs"]["include"] == ["CTRL_upper_arm_R", "CTRL_forearm_R"]
    with pytest.raises(ValueError, match="unknown control"):
        _run({
            "base_action": "wave",
            "limbs": {"intent": "错误肢体", "include": ["CTRL_head"]},
            "torso_head": {"intent": "躯干"},
        })


def test_interpreter_rejects_bad_scale_and_missing_parts():
    with pytest.raises(ValueError, match="between 0 and 2"):
        _run({
            "base_action": "wave",
            "limbs": {"intent": "挥手", "amplitude_scale": 3.0},
            "torso_head": {"intent": "躯干"},
        })
    with pytest.raises(ValueError, match="base_action"):
        _run({
            "limbs": {"intent": "挥手"},
            "torso_head": {"intent": "躯干"},
        })
    with pytest.raises(ValueError, match="limbs"):
        _run({
            "base_action": "wave",
            "torso_head": {"intent": "躯干"},
        })


def test_interpreter_accepts_label_and_per_control_overrides():
    out = _run({
        "base_action": "lie_open",
        "label": "躺在地上从双腿合并再张开双腿",
        "limbs": {
            "intent": "仰卧，双腿先并拢再张开",
            "amplitude_scale": 1.0,
            "overrides": {
                "CTRL_thigh_R": {"rotations": [
                    {"at": 0.0, "value": [0, 0, 0]},
                    {"at": 0.25, "value": [0, 0, 0]},
                    {"at": 0.75, "value": [0, 22, 0]},
                    {"at": 1.0, "value": [0, 22, 0]},
                ]},
            },
        },
        "torso_head": {
            "intent": "仰卧保持躯干稳定",
            "overrides": {"CTRL_root": {"rotations": [{"at": 0, "value": [-90, 0, 0]}], "locations": [{"at": 0, "value": [0, 0, 0.2]}]}},
        },
    })
    d = out.derived
    assert d["label"] == "躺在地上从双腿合并再张开双腿"
    assert d["limbs"]["overrides"]["CTRL_thigh_R"]["rotations"][2]["value"] == [0.0, 22.0, 0.0]
    assert d["torso_head"]["overrides"]["CTRL_root"]["locations"][0]["value"] == [0.0, 0.0, 0.2]
    assert out.card["rows"][1]["name"] == "动作名称"


def test_interpreter_rejects_bad_override_shape_and_control_placement():
    with pytest.raises(ValueError, match="unknown control"):
        _run({
            "base_action": "lie_open",
            "limbs": {
                "intent": "错误",
                "overrides": {"CTRL_spine": {"rotations": [{"at": 0, "value": [0, 0, 0]}]}},
            },
            "torso_head": {"intent": "躯干"},
        })
    with pytest.raises(ValueError, match="cannot override locations"):
        _run({
            "base_action": "lie_open",
            "limbs": {
                "intent": "错误位置",
                "overrides": {"CTRL_thigh_R": {"locations": [{"at": 0, "value": [0, 0, 0]}]}},
            },
            "torso_head": {"intent": "躯干"},
        })


def test_interpreter_requires_comfort_plan():
    payload = {
        "base_action": "wave",
        "limbs": {"intent": "挥手"},
        "torso_head": {"intent": "站立"},
    }
    with pytest.raises(ValueError, match="comfort is required"):
        _run(payload, with_comfort=False)


def test_interpreter_guard_rejects_excessive_seated_recline_but_allows_lying():
    base = {
        "base_action": "P003",
        "limbs": {"intent": "坐姿"},
        "torso_head": {
            "intent": "后仰",
            "overrides": {
                "CTRL_pelvis": {"rotations": [{"at": 0, "value": [-40, 0, 0]}]},
                "CTRL_spine": {"rotations": [{"at": 0, "value": [-30, 0, 0]}]},
            },
        },
        "comfort": {"support": ["臀部", "双手"], "balance": "重心在支撑面内"},
    }
    with pytest.raises(ValueError, match="seated torso recline"):
        _run(base)
    lying = {
        "base_action": "lie_open",
        "limbs": {"intent": "仰卧"},
        "torso_head": {
            "intent": "仰卧",
            "overrides": {
                "CTRL_root": {"rotations": [{"at": 0, "value": [-90, 0, 0]}]},
                "CTRL_pelvis": {"rotations": [{"at": 0, "value": [-40, 0, 0]}]},
                "CTRL_spine": {"rotations": [{"at": 0, "value": [-30, 0, 0]}]},
            },
        },
        "comfort": {"support": ["背部", "双臂", "双腿"], "balance": "仰卧由背部支撑"},
    }
    out = _run(lying)
    assert out.derived["comfort"]["support"][0] == "背部"
