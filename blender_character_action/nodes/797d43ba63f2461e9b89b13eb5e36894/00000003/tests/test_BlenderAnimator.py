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


def _deps(found=False, blend_path="", keyframes=None):
    return {
        "CharacterRequest": StepRunOutput(card={}, derived={
            "name": "小岚", "width": 720, "height": 720, "fps": 24,
            "duration_seconds": 4.0, "frame_count": 96,
            "appearance_text": "短黑发、蓝绿色夹克、戴眼镜",
        }),
        "CharacterLookup": StepRunOutput(card={}, derived={
            "found": found, "name": "小岚", "appearance": {
                "height_m": 1.7, "hair_style": "short", "outfit_type": "jacket",
                "outfit_primary": "#2a9d8f", "accessories": ["glasses"], "species": "human",
            }, "blend_path": blend_path,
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


def _run(monkeypatch, tmp_path, found=False, blend_path=""):
    monkeypatch.setenv("UTTER_MEDIA_DRY_RUN", "1")
    monkeypatch.delenv("UTTER_ENABLE_BLENDER", raising=False)
    state = {WORKFLOW_ROOT_KEY: str(tmp_path), REQUEST_ID_KEY: "test-run"}
    return NODE.BlenderAnimator().process_input("", _deps(found=found, blend_path=blend_path), state)


def test_identity():
    node = NODE.BlenderAnimator
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == ["CharacterRequest", "CharacterLookup", "ActionPlan"]
    assert node.INPUT_REQUIRED is False
    assert "save_as_mainfile" in NODE._BLENDER_SCRIPT
    assert "open_mainfile" in NODE._BLENDER_SCRIPT


def test_dry_run_create_returns_video_and_script(monkeypatch, tmp_path):
    out = _run(monkeypatch, tmp_path)
    d = out.derived
    assert d["dry_run"] is True
    assert d["mode"] == "create"
    assert d["blend_path"] == ""
    assert d["blend_relpath"] == ""
    assert Path(d["video_path"]).is_file()
    assert Path(d["preview_path"]).is_file()
    assert out.card["kind"] == "video"
    payload_path = tmp_path / d["payload_relpath"]
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    assert payload["mode"] == "create"
    assert payload["source_blend"] == ""
    assert payload["action"]["preset"] == "wave"
    assert payload["output"]["width"] == 720
    assert payload["output"]["blend_path"].endswith(".blend")
    script_path = tmp_path / d["script_relpath"]
    assert script_path.is_file()
    assert "CTRL_root" in script_path.read_text(encoding="utf-8")


def test_dry_run_reuse_passes_library_blend(monkeypatch, tmp_path):
    blend = tmp_path / "library.blend"
    blend.write_bytes(b"BLENDER")
    out = _run(monkeypatch, tmp_path, found=True, blend_path=str(blend))
    payload = json.loads((tmp_path / out.derived["payload_relpath"]).read_text(encoding="utf-8"))
    assert out.derived["mode"] == "reuse"
    assert out.derived["source_blend"] == str(blend)
    assert payload["mode"] == "reuse"
    assert payload["source_blend"] == str(blend)


def test_missing_library_blend_is_rejected(monkeypatch, tmp_path):
    with pytest.raises(ValueError, match="Library character .blend"):
        _run(monkeypatch, tmp_path, found=True, blend_path=str(tmp_path / "missing.blend"))


def test_missing_dependency_is_rejected(monkeypatch, tmp_path):
    monkeypatch.setenv("UTTER_MEDIA_DRY_RUN", "1")
    deps = _deps()
    del deps["ActionPlan"]
    with pytest.raises(ValueError, match="requires"):
        NODE.BlenderAnimator().process_input("", deps, {WORKFLOW_ROOT_KEY: str(tmp_path), REQUEST_ID_KEY: "test-run"})
