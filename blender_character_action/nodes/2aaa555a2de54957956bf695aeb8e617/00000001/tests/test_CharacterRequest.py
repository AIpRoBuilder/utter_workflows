from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "CharacterRequest.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("CharacterRequest.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("CharacterRequest_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _run(text: str) -> StepRunOutput:
    return NODE.CharacterRequest().process_input(text, {}, {})


def test_identity():
    node = NODE.CharacterRequest
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == []
    assert node.INPUT_REQUIRED is True
    assert "名字" in node.PROMPT


def test_labeled_request_defaults():
    out = _run("名字：小岚；形象：短黑发、蓝绿色夹克、戴眼镜；动作：挥手打招呼")
    assert out.derived["name"] == "小岚"
    assert out.derived["appearance_text"] == "短黑发、蓝绿色夹克、戴眼镜"
    assert out.derived["action"] == "挥手打招呼"
    assert out.derived["duration_seconds"] == 4.0
    assert out.derived["fps"] == 24
    assert (out.derived["width"], out.derived["height"]) == (720, 720)
    assert out.derived["resolution"] == "720x720"
    assert out.derived["frame_count"] == 96
    assert out.card["kind"] == "text"


def test_labeled_request_with_options():
    out = _run("名字：Ada；形象：金色长发；动作：跳舞；时长：6秒；帧率：30；分辨率：960×720")
    d = out.derived
    assert d["name"] == "Ada"
    assert d["duration_seconds"] == 6.0
    assert d["fps"] == 30
    assert (d["width"], d["height"]) == (960, 720)
    assert d["frame_count"] == 180


def test_missing_fields():
    with pytest.raises(ValueError, match="缺少必填字段"):
        _run("名字：小岚；动作：挥手")
    with pytest.raises(ValueError, match="缺少必填字段"):
        _run("形象：短发；动作：挥手")


def test_invalid_optional_values():
    with pytest.raises(ValueError, match="时长"):
        _run("名字：A；形象：B；动作：C；时长：20")
    with pytest.raises(ValueError, match="帧率"):
        _run("名字：A；形象：B；动作：C；帧率：60")
    with pytest.raises(ValueError, match="偶数"):
        _run("名字：A；形象：B；动作：C；分辨率：721x720")


def test_empty_request_rejected():
    with pytest.raises(ValueError, match="non-empty"):
        _run("")
