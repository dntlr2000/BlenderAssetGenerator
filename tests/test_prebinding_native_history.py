"""Mode-propagation seams complement real paid-native succession regression tests."""

import json

import pytest
from test_prebinding_source_successor import successor  # noqa: F401
from test_qa_strategy_correction import case  # noqa: F401

from codex_blender_modeler.authoring_policy import postpromotion_reconciliation as old
from codex_blender_modeler.authoring_policy import prebinding_source_successor as p
from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01
from codex_blender_modeler.authoring_policy.native_output_succession import (
    proven_material_native_alias,
)


@pytest.fixture
def native_mode_case(successor, monkeypatch):  # noqa: F811
    """Use real native/archive byte checks at the terminal-reader seam, not native execution."""
    root, model, item, put = successor
    model.history.ledger_sequence = item.ledger_sequence
    names = ["blender/scene.blend", "reports/scene_inventory.json", "analysis/material_plan.json"]
    refs = {name: put(name, {"job_id": root.name, "checkpoint": "old"}) for name in names}
    archived = {}
    for name, ref in refs.items():
        destination = root / f"native-fixture-history/{ref.sha256}.blob"
        destination.parent.mkdir(exist_ok=True)
        destination.write_bytes((root / name).read_bytes())
        archived[name] = service.artifact(root, destination)
    modes = []

    def terminal_reader(_root, _model, _item, *, live=False):
        """Observe selection of live versus archived bytes at the existing terminal API seam."""
        modes.append(live)
        for ref in (refs if live else archived).values():
            service.verify_artifact(root, ref)
        return item.source_before

    monkeypatch.setattr(old, "validate_postpromotion_amendment", terminal_reader)
    return root, model, item, put, refs, archived, modes


@pytest.mark.parametrize(
    "canonical",
    [
        "blender/scene.blend",
        "reports/scene_inventory.json",
        "analysis/material_plan.json",
    ],
)
def test_initial_admission_rejects_live_native_drift(native_mode_case, canonical):
    """Initial admission requests strict live proof and fails before publishing on drift."""
    root, model, item, put, _, _, modes = native_mode_case
    put(canonical, {"changed": True})
    with pytest.raises(service.AuthoringBoundaryError):
        p.append_prebinding_source_successor(root, model, item)
    assert modes == [False, True]
    assert not (root / p.successor_path(model)).exists()


@pytest.mark.parametrize(
    "canonical",
    [
        "blender/scene.blend",
        "reports/scene_inventory.json",
        "analysis/material_plan.json",
    ],
)
def test_historical_reader_does_not_recheck_old_live_native_bytes(native_mode_case, canonical):
    """After publication only archives are checked; separate paid-native guards own new outputs."""
    root, model, item, put, _, _, modes = native_mode_case
    p.append_prebinding_source_successor(root, model, item)
    modes.clear()
    put(canonical, {"new_material_output": True})
    assert p.validate_successor(root, model, item) == item.source_after
    assert modes == [False]
    # A historical source check alone is deliberately not authority for new native bytes.
    assert not proven_material_native_alias(
        root, model, canonical, service.sha256_file(root / canonical)
    )


def test_historical_native_archive_tamper_rejected(native_mode_case):
    """Historical mode still verifies the frozen native checkpoint, never a blanket bypass."""
    root, model, item, _, _, archived, modes = native_mode_case
    p.append_prebinding_source_successor(root, model, item)
    modes.clear()
    (root / archived["blender/scene.blend"].path).write_bytes(b"tampered")
    with pytest.raises(service.AuthoringBoundaryError):
        p.validate_successor(root, model, item)
    assert modes == [False]


def test_rebound_original_native_proof_is_not_silently_accepted(native_mode_case):
    """Changing the bound predecessor record is caught before the terminal-reader seam."""
    root, model, item, _, _, _, modes = native_mode_case
    p.append_prebinding_source_successor(root, model, item)
    modes.clear()
    path = root / item.successful_amendment.path
    value = json.loads(path.read_bytes())
    value["proof"]["scene_after"] = AuthoringArtifactV01(
        path="analysis/scene_spec.json", sha256="f" * 64
    ).model_dump()
    path.write_text(json.dumps(value))
    with pytest.raises(service.AuthoringBoundaryError):
        p.validate_successor(root, model, item)
    assert not modes
