"""Exact archived material checkpoint collection without rewinding live workflow state."""

import json
from pathlib import Path

import pytest

from codex_blender_modeler.authoring_policy import epoch_history as h
from codex_blender_modeler.authoring_policy import service

ORIGINAL = Path("E:/Playground/BlenderAssetGenerator/workspaces/ancient_bazooka_20261108")
REPAIR = (
    "authoring_policy/detail_epochs/exterior_spiral_finish_20261108/material_source_repair.json"
)


@pytest.mark.parametrize("mutation", ["none", "tamper", "missing", "unrelated"])
def test_checkpoint_mapping(tmp_path, monkeypatch, mutation):
    """Resolve exact archived bytes only; malformed, absent and unrelated snapshots fail."""
    if not (ORIGINAL / REPAIR).is_file():
        pytest.skip("actual material repair fixture unavailable")
    repair = json.loads((ORIGINAL / REPAIR).read_bytes())
    ref = repair["proof"]["state"]
    old = (
        ORIGINAL
        / Path(REPAIR).parent
        / "material_source_repair_history"
        / (ref["sha256"] + ".blob")
    )
    root = tmp_path / ORIGINAL.name
    blobs = [*repair["ledger"].values(), *repair["proof"].values()]
    for item in blobs:
        name = Path(REPAIR).parent / "material_source_repair_history" / (item["sha256"] + ".blob")
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ORIGINAL / name).read_bytes())
    for name, data in [
        ("authoring_policy/mandate.json", b"{}"),
        ("analysis/scene_spec.json", b"{}"),
        ("input/reference.png", b"fixture"),
        (REPAIR, json.dumps(repair).encode()),
        (ref["path"], (ORIGINAL / ref["path"]).read_bytes()),
    ]:
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    assert service.sha256_file(root / ref["path"]) != ref["sha256"]
    archive = root / old.relative_to(ORIGINAL)
    if mutation == "tamper":
        archive.write_bytes(b"tampered")
    if mutation == "missing":
        archive.unlink()
    target = dict(ref)
    if mutation == "unrelated":
        target["path"] = "workflows/unrelated/state.json"
        path = root / target["path"]
        path.parent.mkdir(parents=True)
        path.write_bytes(b"{}")
    # Limit closure to the edge under test; no source or digest substitutions.
    monkeypatch.setattr(
        h,
        "_references",
        lambda parsed: iter([target]) if parsed.get("kind") == repair["kind"] else iter([]),
    )
    if mutation != "none":
        with pytest.raises((ValueError, FileNotFoundError)):
            h.collect_epoch_history(tmp_path, root)
    else:
        found = h.collect_epoch_history(tmp_path, root)
        assert found[ref["path"]].read_bytes() == (ORIGINAL / ref["path"]).read_bytes()
        assert found[archive.relative_to(root).as_posix()].read_bytes() == old.read_bytes()
