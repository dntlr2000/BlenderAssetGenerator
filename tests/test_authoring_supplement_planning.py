"""Exercise real public planning and reservation against a synthetic preserved history."""

import json

from test_authoring_continuation import scope  # noqa: F401
from test_authoring_source_transition import repaired  # noqa: F401
from test_standard_supplement import proposal, runtime  # noqa: F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.orchestration import service as workflow


def test_public_plan_stages_and_reserves_exact_supplement(runtime, monkeypatch):  # noqa: F811
    """Plan one QA-only fixture without launching Blender or changing its canonical scene."""
    root = runtime.root
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(root.parent))
    reference = runtime.value.reference
    service.publish(
        root / "job.json",
        {
            "job_id": root.name,
            "mode": "concept",
            "scale_anchors": [],
            "reference_content_scope": "full_reference",
            "target_subject": None,
            "sources": [{"kind": "reference", "path": reference.path, "sha256": reference.sha256}],
        },
    )
    old = {p: p.read_bytes() for p in (root / "authoring_policy/decisions").glob("*.json")}
    before = (root / "analysis/scene_spec.json").read_bytes()
    state = workflow.plan_workflow(
        "Run final QA on this isolated fixture",
        job_id=root.name,
        intent="visual_qa",
        scope="qa_only",
        authoring_supplement_path=runtime.artifact.path,
    )
    folder = root / "workflows" / state.workflow_id
    request = json.loads((folder / "request.json").read_bytes())
    assert request["authoring_supplement"]["sha256"] == runtime.artifact.sha256
    assert "authoring_continuation" not in request
    assert (folder / "inputs/authoring_supplement.json").read_bytes() == service.verify_artifact(
        root, runtime.artifact
    ).read_bytes()
    assert all(p.read_bytes() == raw for p, raw in old.items())
    assert (root / "analysis/scene_spec.json").read_bytes() == before
    assert not (root / "blender/scene.blend").exists()
    binding = json.loads((folder / "authoring_binding.json").read_bytes())
    reservation = service.parse_decision((root / binding["reservation"]).read_bytes())
    assert reservation.schema_version == "0.4.0"
    assert reservation.human_approval is False
    assert reservation.cost.native_calls == 1
    assert reservation.supplement_role == "final_qa"
    assert (
        workflow.get_workflow_status(root.name, state.workflow_id)["workflow_id"]
        == state.workflow_id
    )
