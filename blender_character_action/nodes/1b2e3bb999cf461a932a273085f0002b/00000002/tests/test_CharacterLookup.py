from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "CharacterLookup.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("CharacterLookup.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("CharacterLookup_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _upstream(name="小岚", appearance="短黑发、蓝绿色夹克、戴眼镜"):
    return {"CharacterRequest": StepRunOutput(card={}, derived={"name": name, "appearance_text": appearance})}


def _library(tmp_path: Path, entries):
    root = tmp_path / "characters"
    root.mkdir()
    (root / "index.json").write_text(json.dumps({"schema_version": 1, "characters": entries}), encoding="utf-8")
    return root


def _entry(blend="char_a/char_a.blend", library_id="char_a", name="小岚", aliases=None, initial=True):
    entry = {
        "library_id": library_id,
        "name": name,
        "aliases": aliases or [],
        "appearance": {"hair_style": "短发", "hair_color": "黑色"},
        "blend_path": blend,
        "preview_path": f"{library_id}/preview.png",
    }
    if initial:
        entry["initial_image_path"] = f"{library_id}/initial.jpg"
    return entry


def _payload(root: Path, name="小岚", appearance=None, initial_image=None, note=""):
    lookup = {
        "name": name,
        "library_root": str(root),
        "appearance": appearance if appearance is not None else {},
        "lookup_note": note,
    }
    if initial_image is not None:
        lookup["initial_image_path"] = str(initial_image)
    return json.dumps({"lookup": lookup}, ensure_ascii=False)


def _image(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\xff\xd8\xff\xe0" + b"0" * 64)
    return path


def _found_files(root: Path, library_id: str = "char_a") -> Path:
    (root / library_id).mkdir()
    (root / library_id / f"{library_id}.blend").write_bytes(b"BLENDER")
    (root / library_id / "preview.png").write_bytes(b"png")
    image = _image(root / library_id / "initial.jpg")
    return image


def test_identity():
    node = NODE.CharacterLookup
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == ["CharacterRequest"]
    assert node.INPUT_REQUIRED is True
    assert "appearance" in node.PROMPT
    assert "initial_image_path" in node.PROMPT


def test_found_by_name_uses_library_asset_and_initial_image(tmp_path):
    root = _library(tmp_path, [_entry()])
    _found_files(root)
    out = NODE.CharacterLookup().process_input(_payload(root), _upstream(), {})
    d = out.derived
    assert d["found"] is True
    assert d["character_source"] == "library"
    assert d["matched_by"] == "name"
    assert d["library_id"] == "char_a"
    assert d["blend_path"].endswith("char_a.blend")
    assert d["preview_path"].endswith("preview.png")
    assert d["initial_image_path"].endswith("initial.jpg")
    assert d["initial_image_relpath"] == "char_a/initial.jpg"
    assert d["initial_image_source"] == "library"
    assert d["initial_image_archive_required"] is False
    assert d["appearance"]["hair_style"] == "short"
    assert d["appearance"]["hair_color"] == "#101114"
    assert d["archive_required"] is False
    assert out.card["kind"] == "text"


def test_found_by_alias_and_missing_index_is_empty(tmp_path):
    root = _library(tmp_path, [_entry(aliases=["小岚同学"])])
    _found_files(root)
    out = NODE.CharacterLookup().process_input(_payload(root, name="小岚同学"), _upstream(name="小岚同学"), {})
    assert out.derived["found"] is True
    assert out.derived["matched_by"] == "alias"
    empty = tmp_path / "empty"
    empty.mkdir()
    initial = _image(tmp_path / "new.jpg")
    out2 = NODE.CharacterLookup().process_input(
        _payload(empty, appearance={"hair_style": "bob"}, initial_image=initial),
        _upstream(name="小岚"),
        {},
    )
    assert out2.derived["found"] is False
    assert out2.derived["appearance"]["hair_style"] == "bob"
    assert out2.derived["initial_image_source"] == "supplied"
    assert out2.derived["initial_image_relpath"].endswith("/initial.jpg")


def test_new_character_normalizes_aliases_and_uses_upstream_description(tmp_path):
    root = tmp_path / "characters"
    root.mkdir()
    initial = _image(tmp_path / "new-character.jpg")
    appearance = {
        "height_m": "1.65",
        "body_type": "苗条",
        "hair_style": "波波头",
        "hair_color": "blue",
        "outfit_type": "夹克",
        "outfit_primary": "蓝绿色",
        "accessories": ["眼镜", "围巾", "眼镜"],
        "species": "精灵",
    }
    out = NODE.CharacterLookup().process_input(
        _payload(root, appearance=appearance, initial_image=initial), _upstream(), {}
    )
    d = out.derived
    assert d["found"] is False
    assert d["character_source"] == "generated"
    assert d["appearance"]["body_type"] == "slim"
    assert d["appearance"]["hair_style"] == "bob"
    assert d["appearance"]["hair_color"] == "#2563eb"
    assert d["appearance"]["outfit_type"] == "jacket"
    assert d["appearance"]["outfit_primary"] == "#2a9d8f"
    assert d["appearance"]["accessories"] == ["glasses", "scarf"]
    assert d["appearance"]["species"] == "elf"
    assert d["appearance"]["source_description"] == "短黑发、蓝绿色夹克、戴眼镜"
    assert d["initial_image_path"].endswith("new-character.jpg")
    assert d["initial_image_source"] == "supplied"
    assert d["initial_image_archive_required"] is True
    assert d["library_id"].startswith("char_")
    assert d["blend_path"] == ""
    assert d["archive_required"] is True


def test_missing_blend_fails_instead_of_creating_duplicate(tmp_path):
    root = _library(tmp_path, [_entry()])
    with pytest.raises(ValueError, match="blend_path"):
        NODE.CharacterLookup().process_input(_payload(root), _upstream(), {})
    empty = tmp_path / "other_characters"
    empty.mkdir()
    with pytest.raises(ValueError, match="appearance"):
        NODE.CharacterLookup().process_input(
            json.dumps({"lookup": {"name": "小月", "library_root": str(empty), "appearance": {}}}),
            _upstream(name="小月"),
            {},
        )


def test_initial_image_is_required_for_new_and_existing_characters(tmp_path):
    root = _library(tmp_path, [_entry(initial=False)])
    _found_files(root)
    with pytest.raises(ValueError, match="initial_image_path"):
        NODE.CharacterLookup().process_input(_payload(root), _upstream(), {})
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ValueError, match="initial_image_path"):
        NODE.CharacterLookup().process_input(
            _payload(empty, appearance={"hair_style": "bob"}), _upstream(), {}
        )


def test_duplicate_name_is_ambiguous(tmp_path):
    root = _library(tmp_path, [_entry(), _entry(library_id="char_b", name="小岚")])
    with pytest.raises(ValueError, match="多个条目"):
        NODE.CharacterLookup().process_input(_payload(root), _upstream(), {})


def test_invalid_appearance_value_is_explicit(tmp_path):
    root = tmp_path / "characters"
    root.mkdir()
    initial = _image(tmp_path / "source.jpg")
    for bad in (
        {"hair_color": "斑马纹"},
        {"hair_style": "莫西干"},
        {"height_m": 3.0},
        {"accessories": "眼镜"},
    ):
        with pytest.raises(ValueError):
            NODE.CharacterLookup().process_input(
                _payload(root, appearance=bad, initial_image=initial), _upstream(), {}
            )


def test_invalid_initial_image_is_explicit(tmp_path):
    root = tmp_path / "characters"
    root.mkdir()
    not_image = tmp_path / "not-an-image.jpg"
    not_image.write_bytes(b"not an image" * 4)
    with pytest.raises(ValueError, match="PNG/JPEG/WebP"):
        NODE.CharacterLookup().process_input(
            _payload(
                root,
                appearance={"hair_style": "bob"},
                initial_image=not_image,
            ),
            _upstream(),
            {},
        )


def test_non_absolute_library_root_and_name_mismatch(tmp_path):
    root = tmp_path / "characters"
    root.mkdir()
    with pytest.raises(ValueError, match="绝对路径"):
        NODE.CharacterLookup().process_input(
            json.dumps({"lookup": {"name": "小岚", "library_root": "characters"}}), _upstream(), {}
        )
    with pytest.raises(ValueError, match="不一致"):
        NODE.CharacterLookup().process_input(_payload(root), _upstream(name="小月"), {})
