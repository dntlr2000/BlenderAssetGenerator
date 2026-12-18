"""Historical inspection lookup on independent actual-record copies; no runtime-source mocks."""

import json
from pathlib import Path

import pytest

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.historical_qa_evidence import (
    historical_qa_finding_evidence,
)
from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01

ROOT = Path("E:/CodexTemp/hq14/ancient_bazooka_20261108")
OWNER = "wf-20261108t185705z-2101c31d"
REVIEW = f"workflows/{OWNER}/artifacts/authoring/qa_review.json"
REF = AuthoringArtifactV01(
    path="reports/material_validation.json",
    sha256="2009f9e3f49c8d28d3bac5e8bf493ad9edd18b08b606c040b5f557b610751653",
)
SNAP = f"workflows/{OWNER}/artifacts/s/3439172e6569763b.json"


@pytest.fixture
def root():
    """Use a separately copied real job; never mutate original evidence."""
    if not ROOT.exists():
        pytest.skip("independent local evidence fixture unavailable")
    return ROOT


def test_exact_historical_inspection(root):
    """Current14 differs while parent13 resolves only to its own exact snapshot."""
    assert service.sha256_file(root / REF.path) != REF.sha256
    found = historical_qa_finding_evidence(root, root / REVIEW, REF)
    assert found == root / SNAP and service.sha256_file(found) == REF.sha256


@pytest.mark.parametrize("target", ["snapshot", "state", "binding", "attempt"])
def test_changed_owner_proof_rejected(root, target):
    """Tampering any successful-owner proof in a byte copy cannot reuse its old result."""
    name = {
        "snapshot": SNAP,
        "state": f"workflows/{OWNER}/state.json",
        "binding": f"workflows/{OWNER}/authoring_binding.json",
        "attempt": f"workflows/{OWNER}/attempts/material.inspect/attempt-0001-b338e8da.json",
    }[target]
    path = root / name
    before = path.read_bytes()
    try:
        if target == "snapshot":
            path.write_bytes(before + b" ")
        else:
            value = json.loads(before)
            if target == "state":
                value["status"] = "blocked"
            elif target == "binding":
                value["reservation_sha256"] = "f" * 64
            else:
                value["status"] = "failed"
            path.write_text(json.dumps(value))
        with pytest.raises((ValueError, service.AuthoringBoundaryError)):
            historical_qa_finding_evidence(root, root / REVIEW, REF)
    finally:
        path.write_bytes(before)


@pytest.mark.parametrize(
    "kind", ["wrong_hash", "unsupported_path", "other_owner", "missing_snapshot"]
)
def test_wrong_reference_rejected(root, kind):
    """No global SHA search, cross-owner adoption or missing-file rescue is permitted."""
    ref = REF
    review = root / REVIEW
    backup = None
    if kind == "wrong_hash":
        ref = ref.model_copy(update={"sha256": "e" * 64})
    elif kind == "unsupported_path":
        ref = ref.model_copy(update={"path": "reports/validation.json"})
    elif kind == "other_owner":
        review = root / "workflows/wf-20261109t044442z-26362a6f/artifacts/authoring/qa_review.json"
    else:
        path = root / SNAP
        backup = path.read_bytes()
        path.unlink()
    try:
        with pytest.raises((ValueError, FileNotFoundError, service.AuthoringBoundaryError)):
            historical_qa_finding_evidence(root, review, ref)
    finally:
        if backup is not None:
            (root / SNAP).write_bytes(backup)


def test_later_canonical_replacement_keeps_parent_snapshot(root):
    """Simulate the next material generation's canonical replacement, not a real15 execution."""
    path = root / REF.path
    before = path.read_bytes()
    try:
        path.write_text(json.dumps({"fixture": "future-material15-canonical-only"}))
        assert historical_qa_finding_evidence(root, root / REVIEW, REF) == root / SNAP
        with pytest.raises(service.AuthoringBoundaryError):
            service.verify_artifact(root, REF)
    finally:
        path.write_bytes(before)
