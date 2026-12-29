from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput

WORKFLOW_ROOT_KEY = "__utter_workflow_root__"
REQUEST_ID_KEY = "__utter_request_id__"


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "BlenderAnimator.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("BlenderAnimator.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("BlenderAnimator_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _deps(keyframes=None):
    return {
        "CharacterRequest": StepRunOutput(card={}, derived={
            "name": "white_model", "width": 720, "height": 720, "fps": 24,
            "duration_seconds": 4.0, "frame_count": 96,
        }),
        "ActionPlan": StepRunOutput(card={}, derived={
            "mode": "preset", "preset": "wave", "action_label": "挥手",
            "duration_seconds": 4.0, "fps": 24, "frame_count": 96, "needs_seat": False,
            "keyframes": keyframes if keyframes is not None else [
                {"frame": 1, "rotations": {"CTRL_root": [0, 0, 0]}, "locations": {"CTRL_root": [0, 0, 0]}},
                {"frame": 96, "rotations": {"CTRL_root": [0, 0, 0]}, "locations": {"CTRL_root": [0, 0, 0]}},
            ],
        }),
    }


def _white_model(tmp_path: Path) -> Path:
    path = tmp_path / "white_model.blend"
    path.write_bytes(b"BLENDER white model placeholder")
    return path


def _run(monkeypatch, tmp_path, white_model: Path):
    monkeypatch.setenv("UTTER_MEDIA_DRY_RUN", "1")
    monkeypatch.setenv("BLENDER_WHITE_MODEL_PATH", str(white_model))
    monkeypatch.delenv("UTTER_ENABLE_BLENDER", raising=False)
    state = {WORKFLOW_ROOT_KEY: str(tmp_path), REQUEST_ID_KEY: "test-run"}
    return NODE.BlenderAnimator().process_input("", _deps(), state)


def test_identity():
    node = NODE.BlenderAnimator
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == ["CharacterRequest", "ActionPlan"]
    assert node.INPUT_REQUIRED is False
    assert "save_as_mainfile" in NODE._BLENDER_SCRIPT
    assert "open_mainfile" in NODE._BLENDER_SCRIPT
    assert "CAMERA_DIRECTION = (-2.4, -6.0, 0.9)" in NODE._BLENDER_SCRIPT


def test_dry_run_uses_white_model(monkeypatch, tmp_path):
    white = _white_model(tmp_path)
    out = _run(monkeypatch, tmp_path, white)
    d = out.derived
    assert d["dry_run"] is True
    assert d["mode"] == "reuse"
    assert d["source_blend"] == str(white.resolve())
    assert d["blend_path"] == ""
    assert Path(d["video_path"]).is_file()
    assert Path(d["preview_path"]).is_file()
    assert out.card["kind"] == "video"
    assert out.card["label"] == "白模动作已渲染"
    payload = json.loads((tmp_path / d["payload_relpath"]).read_text(encoding="utf-8"))
    assert payload["mode"] == "reuse"
    assert payload["source_blend"] == str(white.resolve())
    assert payload["character"]["appearance"] == {}
    assert payload["action"]["preset"] == "wave"
    assert payload["output"]["width"] == 720
    script_path = tmp_path / d["script_relpath"]
    assert script_path.is_file()
    assert "CTRL_root" in script_path.read_text(encoding="utf-8")


def test_missing_white_model_is_rejected(monkeypatch, tmp_path):
    with pytest.raises(ValueError, match="white-model"):
        _run(monkeypatch, tmp_path, tmp_path / "missing.blend")


def test_missing_dependency_is_rejected(monkeypatch, tmp_path):
    monkeypatch.setenv("UTTER_MEDIA_DRY_RUN", "1")
    monkeypatch.setenv("BLENDER_WHITE_MODEL_PATH", str(_white_model(tmp_path)))
    deps = _deps()
    del deps["ActionPlan"]
    with pytest.raises(ValueError, match="requires"):
        NODE.BlenderAnimator().process_input("", deps, {WORKFLOW_ROOT_KEY: str(tmp_path), REQUEST_ID_KEY: "test-run"})
