"""Exact omission supersession preserves evidence and IDs in an isolated model fixture."""

import copy
import json
from types import SimpleNamespace as NS

import pytest
from test_paired_revision_contract import _plan_payload, _scene_payload

from codex_blender_modeler.analysis.models import ModelingPlan
from codex_blender_modeler.authoring_policy import quality_paired as pair
from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.models import SceneSpec


@pytest.mark.parametrize(
    "fault", [None, "label", "observation", "texture", "unknown_id", "wrong_hash"]
)
def test_exact_omission_supersession(tmp_path, fault):
    """Only a declared old omission may disappear; unrelated semantic evidence is immutable."""
    root = tmp_path / "paired_asset"
    root.mkdir()

    def write(relative, value):
        """Write one synthetic artifact and retain the exact bytes used by validation."""
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")
        return service.artifact(root, path)

    raw = _plan_payload()
    raw["surface_details"][0].update(
        representation="omit", channels=[], target_material_id=None, uv_strategy=None
    )
    old = ModelingPlan.model_validate(raw).model_dump(mode="json")
    new = copy.deepcopy(old)
    new["surface_details"] = []
    new["global_notes"].append("The prior omitted mark is now authored geometry.")
    if fault == "label":
        new["objects"][0]["label"] = "different identity"
    if fault == "observation":
        new["objects"][0]["confidence"] = 0.1
    if fault == "texture":
        old = ModelingPlan.model_validate(_plan_payload()).model_dump(mode="json")
    baseline = write("analysis/modeling_plan.json", old)
    candidate = write("candidate.json", new)
    scene = write(
        "analysis/scene_spec.json",
        SceneSpec.model_validate(_scene_payload()).model_dump(mode="json"),
    )
    write("job.json", {"reference_content_scope": "full_reference"})
    ids = [o["id"] for o in new["objects"]]
    evidence = dict(
        source_modeling_sha256=baseline.sha256,
        candidate_modeling_sha256=candidate.sha256,
        removed_stale_decision_ids=["detail.body.mark"],
        geometry_object_ids=ids,
        atlas_detail_ids=[],
        decisions=[dict(id="geometry.body", object_id=ids[0], representation="geometry")],
    )
    if fault == "unknown_id":
        evidence["decisions"][0]["object_id"] = "unknown"
    if fault == "wrong_hash":
        evidence["candidate_modeling_sha256"] = "0" * 64
    model = NS(
        schema_version="0.5.0",
        epoch_id="fixture",
        retained_modeling_plan=baseline,
        paired_modeling_plan=candidate,
        baseline_scene=scene,
        geometry_appearance_decisions=write("decisions.json", evidence),
        superseded_surface_detail_ids=["detail.body.mark"],
        scope=NS(structural_targets=[ids[0]]),
    )
    if fault:
        with pytest.raises(ValueError):
            pair.validate_quality_modeling_candidate(root, model)
    else:
        result = pair.validate_quality_modeling_candidate(root, model)
        assert result.surface_details == []
        assert service.sha256_file(root / baseline.path) == baseline.sha256
