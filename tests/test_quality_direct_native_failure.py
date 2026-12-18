"""Direct paid topology evidence never fabricates a second native operation."""

import json
from types import SimpleNamespace as NS

import pytest

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01
from codex_blender_modeler.authoring_policy.quality_native_failure import (
    QualityNativeFailureBasisV01,
    QualityNativeFailureBasisV02,
    parse_native_failure_basis,
    validate_direct_inspection,
)


def test_direct_basis_has_no_fabricated_diagnostic_or_inspection():
    """V02 declares a hypothesis with zero independent native calls and no V07 fields."""
    ref = dict(path="evidence.json", sha256="a" * 64)
    fields = {
        k: ref
        for k, v in QualityNativeFailureBasisV02.model_fields.items()
        if v.is_required() and k != "bevel_width_reductions"
    }
    fields["bevel_width_reductions"] = {"armor": 0.001}
    value = QualityNativeFailureBasisV02.model_validate(fields)
    assert parse_native_failure_basis(value.model_dump_json()) == value
    assert value.independent_diagnostic_native_calls == 0
    assert value.correction_status == "unverified_finite_candidate_hypothesis"
    for key, val in [
        ("inspection_decision", ref),
        ("diagnostic", ref),
        ("human_approval", True),
        ("quality_satisfied", True),
        ("independent_diagnostic_native_calls", 1),
    ]:
        with pytest.raises(ValueError):
            QualityNativeFailureBasisV02.model_validate(fields | {key: val})
    assert (
        QualityNativeFailureBasisV01.model_fields["independent_diagnostic_native_calls"].default
        == 1
    )


@pytest.mark.parametrize(
    "mutation",
    [None, "path", "cost", "runtime", "validation", "inspector", "baseline", "promotion"],
)
def test_direct_checkpoint_exact_binding(tmp_path, monkeypatch, mutation):
    """Synthetic machine evidence checks exact paid path/source and known-clean baseline."""
    root = tmp_path / "job"
    root.mkdir()
    repo = tmp_path / "repo"
    script = repo / "src/codex_blender_modeler/blender_scripts/inspect_scene.py"
    script.parent.mkdir(parents=True)
    script.write_bytes(b"actual inspector fixture")
    from codex_blender_modeler import config

    monkeypatch.setattr(config, "get_settings", lambda: NS(repo_root=repo))
    prefix = "qa/candidate_reviews/trial"

    def ref(path, sha="a" * 64):
        """Construct typed synthetic evidence reference."""
        return AuthoringArtifactV01(path=path, sha256=sha)

    b = NS(
        candidate_scene=ref(prefix + "/candidate/scene_spec.json"),
        candidate_blend=ref(prefix + "/candidate/build/scene.blend"),
        topology_inventory=ref(prefix + "/candidate/build/scene_inventory.json"),
        candidate_validation=ref(prefix + "/candidate/build/validation.json"),
        baseline_inventory=ref(prefix + "/baseline/build/scene_inventory.json"),
        inspector_source=ref("inspector.py", service.sha256_file(script)),
        bevel_width_reductions={"armor": 0.001},
    )
    inventory = {
        "job_id": "job",
        "blender_version": "5.0.1",
        "topology_inspection": {"inspector_sha256": b.inspector_source.sha256},
    }
    validation = {"ok": True, "errors": [], "runtime": {"blender_version": "5.0.1"}}
    baseline = {
        "job_id": "job",
        "objects": [
            {"cbm_id": "armor", "polygon_topology": {"evaluated": {"degenerate_faces": 0}}}
        ],
    }
    baseline_blend = root / prefix / "baseline/build/scene.blend"
    baseline_blend.parent.mkdir(parents=True)
    baseline_blend.write_bytes(b"synthetic native baseline")
    baseline["blender_version"] = "5.0.1"
    baseline["topology_inspection"] = {
        "source_blend_sha256": service.sha256_file(baseline_blend),
        "inspector_sha256": b.inspector_source.sha256,
        "scene_modified_or_saved": False,
    }
    paid = NS(cost=NS(native_calls=16))
    plan = NS(steps=[NS(tool_name="evaluate_candidate_revision", parameters={"trial_id": "trial"})])
    if mutation == "path":
        b.candidate_scene = ref("foreign.json")
    if mutation == "cost":
        paid.cost.native_calls = 0
    if mutation == "runtime":
        validation["runtime"]["blender_version"] = "unknown"
    if mutation == "validation":
        validation["ok"] = False
    if mutation == "inspector":
        inventory["topology_inspection"]["inspector_sha256"] = "b" * 64
    if mutation == "baseline":
        baseline["objects"][0]["polygon_topology"]["evaluated"]["degenerate_faces"] = 1
    if mutation == "promotion":
        path = root / prefix / "promotion_receipt.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}")

    def read(artifact):
        """Return synthetic bytes; actual full admission uses a separate real-artifact probe."""
        return json.dumps(validation if artifact == b.candidate_validation else baseline).encode()

    if mutation:
        with pytest.raises(ValueError):
            validate_direct_inspection(root, b, None, plan, paid, inventory, read)
    else:
        validate_direct_inspection(root, b, None, plan, paid, inventory, read)

