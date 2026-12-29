from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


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


def _run(text: str):
    return NODE.CharacterRequest().process_input(text, {}, {})


def test_identity():
    node = NODE.CharacterRequest
    assert node().step_meta()["id"] == node.STEP_ID
    assert node.DEPENDENCIES == []
    assert node.INPUT_REQUIRED is True
    assert "动作" in node.PROMPT
    assert "白模" in node.PROMPT


def test_action_only_defaults():
    out = _run("动作：挥手")
    d = out.derived
    assert d["name"] == "white_model"
    assert d["action"] == "挥手"
    assert d["duration_seconds"] == 4.0
    assert d["fps"] == 24
    assert d["width"] == 720 and d["height"] == 720
    assert d["frame_count"] == 96
    assert d["appearance_text"] == ""
    assert out.card["kind"] == "text"
    assert "统一标准白模" in [row["value"] for row in out.card["rows"]]


def test_options_and_ignores_legacy_character_labels():
    out = _run("名字：小岚；形象：短黑发；动作：跑步；时长：6；帧率：30；分辨率：768x1024")
    d = out.derived
    assert d["name"] == "white_model"
    assert d["action"] == "跑步"
    assert d["duration_seconds"] == 6.0
    assert d["fps"] == 30
    assert d["width"] == 768 and d["height"] == 1024
    assert d["frame_count"] == 180


def test_missing_action_fails():
    with pytest.raises(ValueError, match="缺少必填字段"):
        _run("时长：4")


@pytest.mark.parametrize("text", ["动作：挥手；时长：0", "动作：挥手；时长：11", "动作：挥手；帧率：0", "动作：挥手；帧率：31", "动作：挥手；分辨率：721x720", "动作：挥手；分辨率：100x100"])
def test_invalid_optional_values(text):
    with pytest.raises(ValueError):
        _run(text)


def test_empty_request_rejected():
    with pytest.raises(ValueError, match="non-empty"):
        _run("   ")
