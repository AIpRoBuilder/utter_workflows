from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "ActionLibrary.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("ActionLibrary.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("ActionLibrary_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _controls(*, root_z=0.0, arm=0.0):
    return {
        "rotations": {"CTRL_upper_arm_R": [0.0, arm, 0.0]},
        "locations": {"CTRL_root": [0.0, 0.0, root_z]},
    }


def _library(tmp_path: Path) -> Path:
    root = tmp_path / "blender-actions"
    root.mkdir(exist_ok=True)
    library = {
        "schema_version": 1,
        "pose_count": 3,
        "daily_action_count": 1,
        "transition_count": 6,
        "poses": [
            {"id": "P001", "name": "坐姿・测试", "category": "坐姿", "controls": _controls(root_z=-0.7)},
            {"id": "P002", "name": "跪立・测试", "category": "跪立", "controls": _controls(root_z=-0.4)},
            {"id": "P003", "name": "站立・测试", "category": "站姿", "controls": _controls(arm=30.0)},
        ],
        "daily_actions": [{"id": "wave", "label": "挥手", "aliases": ["wave", "挥手", "打招呼"], "plan": {"preset": "wave"}}],
        "category_defaults": {"站姿": "P003", "坐姿": "P001", "跪立": "P002"},
        "category_aliases": {
            "站姿": ["站姿", "站立", "站"],
            "坐姿": ["坐姿", "坐"],
            "跪立": ["跪立", "跪"],
        },
        "transition_aliases": {"站起": ["P001", "P003"]},
    }
    (root / "action-library.json").write_text(json.dumps(library, ensure_ascii=False), encoding="utf-8")
    return root


def _run(monkeypatch, tmp_path, query="挥手"):
    monkeypatch.setenv("BLENDER_ACTION_LIBRARY_ROOT", str(_library(tmp_path)))
    deps = {
        "CharacterRequest": StepRunOutput(card={}, derived={"action": query, "duration_seconds": 4.0}),
        "ActionInterpreter": StepRunOutput(card={}, derived={"base_action": query}),
    }
    return NODE.ActionLibrary().process_input("", deps, {})


def test_identity():
    meta = NODE.ActionLibrary().step_meta()
    assert meta["id"] == "ActionLibrary"
    assert meta["dependencies"] == ["CharacterRequest", "ActionInterpreter"]
    assert NODE.ActionLibrary.INPUT_REQUIRED is False


def test_daily_action_lookup(monkeypatch, tmp_path):
    out = _run(monkeypatch, tmp_path, "挥手")
    d = out.derived
    assert d["action_type"] == "daily_action"
    assert d["action_id"] == "wave"
    assert d["plan"] == {"preset": "wave"}
    assert d["user_query"] == "挥手"
    assert out.card["kind"] == "text"
    assert "动作库命中" in out.card["label"]


def test_pose_lookup_and_hold_keyframes(monkeypatch, tmp_path):
    out = _run(monkeypatch, tmp_path, "P001")
    d = out.derived
    assert d["action_type"] == "pose"
    assert d["action_id"] == "P001"
    assert d["pose_ids"] == ["P001"]
    keyframes = d["plan"]["keyframes"]
    assert len(keyframes) == 2
    assert keyframes[0]["at_seconds"] == 0.0
    assert keyframes[1]["at_seconds"] == 4.0
    assert keyframes[0]["rotations"] == keyframes[1]["rotations"]
    assert d["plan"]["label"] == "坐姿・测试"


def test_category_and_transition_lookup(monkeypatch, tmp_path):
    static = _run(monkeypatch, tmp_path, "站姿")
    assert static.derived["pose_ids"] == ["P003"]
    trans = _run(monkeypatch, tmp_path, "从站姿到坐姿")
    d = trans.derived
    assert d["action_type"] == "transition"
    assert d["pose_ids"] == ["P003", "P001"]
    assert len(d["plan"]["keyframes"]) == 2
    assert d["plan"]["keyframes"][0]["at_seconds"] == 0.0
    assert d["plan"]["keyframes"][1]["at_seconds"] == 4.0
    assert "→" in d["action_label"]
    alias = _run(monkeypatch, tmp_path, "站起")
    assert alias.derived["action_type"] == "transition"
    assert alias.derived["pose_ids"] == ["P001", "P003"]


def test_multi_pose_transition(monkeypatch, tmp_path):
    out = _run(monkeypatch, tmp_path, "P003→P002→P001")
    d = out.derived
    assert d["action_type"] == "transition"
    assert d["pose_ids"] == ["P003", "P002", "P001"]
    assert [item["at_seconds"] for item in d["plan"]["keyframes"]] == [0.0, 2.0, 4.0]


def test_unknown_or_ambiguous_action_fails(monkeypatch, tmp_path):
    with pytest.raises(ValueError, match="动作库中没有找到"):
        _run(monkeypatch, tmp_path, "不存在的动作")
