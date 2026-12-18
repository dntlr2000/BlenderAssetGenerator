"""Regression coverage for optional camera roll and unchanged zero-roll fingerprints."""

import pytest

from codex_blender_modeler.build_provenance import (
    BuildProvenanceError,
    camera_contract_fingerprint,
    camera_contract_payload,
)
from codex_blender_modeler.models import CameraSpec
from codex_blender_modeler.qa.camera_fingerprint import camera_fingerprint

BASE = dict(
    projection="ORTHO",
    location=[3.4, -6.0, 3.1],
    target=[0.0, 0.0, 0.67],
    focal_length_mm=70.0,
    ortho_scale=2.5,
    resolution=[960, 960],
)


def test_zero_roll_legacy_serialization():
    """Implicit and explicit zero preserve the legacy camera contract exactly."""
    assert CameraSpec.model_validate(BASE).model_dump(mode="json") == BASE
    explicit = dict(BASE, roll_deg=0.0)
    assert camera_contract_payload(explicit) == BASE
    assert CameraSpec.model_validate(explicit).model_dump(mode="json") == BASE
    assert camera_fingerprint(BASE) == camera_fingerprint(explicit)
    assert camera_contract_fingerprint(BASE) == camera_contract_fingerprint(explicit)


def test_nonzero_roll_hash_bound():
    """Host and Blender provenance include exactly the same nonzero roll."""
    camera = dict(BASE, roll_deg=-30.0)
    assert CameraSpec.model_validate(camera).model_dump(mode="json") == camera
    assert camera_contract_payload(camera) == camera
    assert camera_contract_fingerprint(camera) == camera_fingerprint(camera)
    assert camera_fingerprint(camera) != camera_fingerprint(BASE)


@pytest.mark.parametrize("roll", [float("nan"), float("inf"), -181.0, 181.0])
def test_invalid_roll_rejected(roll):
    """Nonfinite and out-of-range roll cannot enter model or provenance."""
    with pytest.raises(ValueError):
        CameraSpec.model_validate(dict(BASE, roll_deg=roll))
    with pytest.raises(BuildProvenanceError):
        camera_contract_payload(dict(BASE, roll_deg=roll))
    with pytest.raises(ValueError):
        camera_fingerprint(dict(BASE, roll_deg=roll))


def test_roll_can_be_added_to_legacy_revision():
    """An explicit camera operation can add roll, but unrelated missing fields stay invalid."""
    from codex_blender_modeler.revision import RevisionOperation, _apply_operation

    raw = {"camera": dict(BASE)}
    op = RevisionOperation(
        op="set",
        target_type="camera",
        path=["roll_deg"],
        value=-30.0,
        reason="Explicit funded camera correction",
    )
    assert _apply_operation(raw, op) == (0.0, -30.0)
    assert raw["camera"]["roll_deg"] == -30.0
    bad = op.model_copy(update={"path": ["unknown_camera_field"]})
    with pytest.raises(KeyError):
        _apply_operation(raw, bad)
