"""Pre-effect validation of observed metadata and finite revision prerequisites."""

import json
import sys
from pathlib import Path

import pytest
from test_reference_fidelity_files import file_fixture
from test_reference_validation_decision import request_fixture

from codex_blender_modeler.reference_fidelity.service import artifact_at, publish
from codex_blender_modeler.reference_fidelity.validation_decision import (
    ReferenceValidationRequestV01,
    publish_validation_decision,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from quad_revalidation import observed_scene, revision_evidence, validate_run_request  # noqa: E402


def test_observed_bounds_are_added_before_seed_validation(tmp_path, monkeypatch):
    """Regress the real missing observed-bounds failure without spending Blender work."""
    root, _ = file_fixture(tmp_path, monkeypatch)
    spec = json.loads((root / "analysis/scene_spec.json").read_bytes())
    spec["objects"] = [spec["objects"][0]]
    hypothesis = json.loads((root / "fidelity/hypothesis.json").read_bytes())
    hypothesis["reference_mask_seed_evidence"] = {
        "schema_version": "0.1.0",
        "job_id": spec["job_id"],
        "reference": hypothesis["reference"],
        "seeds": [
            {
                "source_id": spec["sources"][0]["id"],
                "object_id": spec["objects"][0]["id"],
                "bbox_norm": hypothesis["observations"][0]["region"],
                "confidence": 0.9,
                "observation_id": hypothesis["observations"][0]["observation_id"],
            }
        ],
    }
    directory = root / "fidelity/test_run"
    directory.mkdir()
    (directory / "hypothesis.json").write_text(json.dumps(hypothesis))
    spec["objects"][0]["evidence"] = []
    original_geometry = json.loads(json.dumps(spec["objects"][0]["geometry"]))
    scene = observed_scene(root, {"run_id": "test_run"}, spec)
    assert scene.objects[0].evidence[0].status == "observed"
    assert scene.objects[0].geometry.model_dump(mode="json") == original_geometry


@pytest.mark.parametrize("ordinal", [3, 6, None])
def test_undeclared_candidate_ordinal_cannot_advance(tmp_path, ordinal):
    """Renaming a candidate cannot add an initial/revision slot outside the finite plan."""
    with pytest.raises(ValueError, match="declared"):
        revision_evidence(tmp_path, {"run_id": "test"}, {"asset": "rock", "ordinal": ordinal}, None)


def test_revision_without_prior_decision_fails_before_effects(tmp_path):
    """A verbal observation alone cannot bypass structured source-bound revision review."""
    with pytest.raises(ValueError, match="source-bound"):
        revision_evidence(tmp_path, {"run_id": "test"}, {"asset": "wood", "ordinal": 5}, None)


@pytest.mark.parametrize("author", ["defect", "satisfied"])
def test_revision_rehashes_exact_preceding_decision(tmp_path, monkeypatch, author):
    """Both agreed defects and disagreement permit bounded correction, never final acceptance."""
    root, original = request_fixture(tmp_path, monkeypatch, author, "defect")
    data = json.loads((root / original.path).read_bytes())
    previous = root / "fidelity/test/items/wood-v004/scene_spec.json"
    previous.parent.mkdir(parents=True)
    previous.write_bytes((root / data["candidate_scene"]["path"]).read_bytes())
    data["candidate_scene"] = artifact_at(root, previous).model_dump(mode="json")
    request = publish(
        root,
        root / "fidelity/prior-request.json",
        ReferenceValidationRequestV01.model_validate_json(json.dumps(data)),
    )
    decision = publish_validation_decision(root, root / request.path, root / "fidelity/prior.json")
    item = {"asset": "wood", "ordinal": 5}
    assert revision_evidence(
        root, {"run_id": "test"}, item, root / decision.path
    ) == decision.model_dump(mode="json")
    with pytest.raises(ValueError):
        revision_evidence(root, {"run_id": "another"}, item, root / decision.path)
    previous.write_bytes(b"tampered prior source")
    with pytest.raises(ValueError, match="changed"):
        revision_evidence(root, {"run_id": "test"}, item, root / decision.path)


def test_run_request_cannot_waive_comparison(tmp_path, monkeypatch):
    """The mandatory task gate rejects a structurally valid request that disables pairing."""
    root, artifact = request_fixture(tmp_path, monkeypatch)
    request = ReferenceValidationRequestV01.model_validate_json((root / artifact.path).read_bytes())
    with pytest.raises(ValueError, match="comparison requirement"):
        validate_run_request(
            {"run_id": "test", "items": {}},
            {"asset": "wood"},
            root,
            root / request.candidate_scene.path,
            root / artifact.path,
        )
