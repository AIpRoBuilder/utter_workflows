from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "ActionCatalog.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("ActionCatalog.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("ActionCatalog_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def test_identity():
    meta = NODE.ActionCatalog().step_meta()
    assert meta["id"] == "ActionCatalog"
    assert meta["dependencies"] == ["CharacterRequest"]
    assert NODE.ActionCatalog.INPUT_REQUIRED is False


def test_catalog_reads_daily_and_pose_library(monkeypatch, tmp_path):
    root = tmp_path / "blender-actions"
    root.mkdir()
    library = {
        "schema_version": 1,
        "transition_count": 6,
        "poses": [
            {"id": "P001", "name": "坐姿・测试", "category": "坐姿"},
            {"id": "P002", "name": "站立・测试", "category": "站姿"},
        ],
        "daily_actions": [
            {"id": "wave", "label": "挥手", "aliases": ["wave", "挥手"], "plan": {"preset": "wave"}}
        ],
    }
    (root / "action-library.json").write_text(json.dumps(library, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("BLENDER_ACTION_LIBRARY_ROOT", str(root))
    deps = {"CharacterRequest": StepRunOutput(card={}, derived={"action": "挥手"})}
    out = NODE.ActionCatalog().process_input("", deps, {})
    d = out.derived
    assert d["daily_action_count"] == 1
    assert d["pose_count"] == 2
    assert d["daily_actions"][0]["id"] == "wave"
    assert d["poses"][1]["name"] == "站立・测试"
    assert "挥手(wave)" in out.card["rows"][0]["value"]
    assert "P001 坐姿・测试" in out.card["rows"][1]["value"]
    assert "upper_arm" in out.card["rows"][3]["value"]
