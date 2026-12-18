"""Real public planning and V05 binding with explicitly synthetic prior QA evidence."""

import json
from types import SimpleNamespace as NS

import pytest
from test_authoring_continuation import scope  # noqa: F401
from test_authoring_continuation_boundary import continuation_job  # noqa: F401
from test_authoring_source_transition import repaired  # noqa: F401
from test_candidate_review import _fake_candidate_qa
from test_detail_epoch import predecessor  # noqa: F401
from test_standard_supplement import proposal, runtime  # noqa: F401

from codex_blender_modeler.authoring_policy import detail_epoch_runtime as api
from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.epoch_history import make_epoch_history
from codex_blender_modeler.orchestration import service as workflows


@pytest.mark.parametrize("role", ["uv_only", "material"])
@pytest.mark.parametrize("fatal", [False, True])
def test_public_plan_binds_funded_role_with_unresolved_structure(
    predecessor,  # noqa: F811
    monkeypatch,
    role,
    fatal,  # noqa: F811
):
    """Exercise actual request staging, scope, reviewed intent, routing, reservation and binding."""
    e = predecessor
    root = e.root

    def write(path, value):
        """Add new synthetic evidence without rewriting inherited artifacts."""
        service.publish(root / path, value)
        return service.artifact(root, root / path)

    baseline_path = root / "analysis/scene_spec.json"
    frozen = root / "epoch_inputs/frozen.json"
    frozen.parent.mkdir(exist_ok=True)
    frozen.write_bytes(baseline_path.read_bytes())
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(root.parent))
    write(
        "job.json",
        dict(
            job_id=root.name,
            mode="concept",
            scale_anchors=[],
            sources=[
                dict(
                    id="reference",
                    kind="reference",
                    path="input/reference.png",
                    sha256=service.sha256_file(root / "input/reference.png"),
                )
            ],
        ),
    )
    write(
        "analysis/modeling_plan.json",
        dict(
            schema_version="0.4.0",
            job_id=root.name,
            stage="authored",
            reference_analysis_path="analysis/reference_analysis.json",
            camera_solution_path="analysis/camera_solution.json",
            objects=[dict(id=t, label=t) for t in e.model.scope.uv_targets],
            assembly_consistency_policy="legacy_unbound",
        ),
    )
    qa = root / "qa/runs/fixture"
    _fake_candidate_qa(
        root.name,
        scene_spec_path=baseline_path,
        blend_path=root / "unused.blend",
        run_dir=qa,
        run_id="fixture",
    )
    review = dict(
        scene_sha256=service.sha256_file(baseline_path),
        qa_request=service.artifact(root, qa / "request.json").model_dump(),
        render_manifest=service.artifact(root, qa / "render_pass_manifest.json").model_dump(),
        qa_report=service.artifact(root, qa / "visual_qa_report.json").model_dump(),
    )
    finding = dict(
        candidate_sha256=review["scene_sha256"],
        evidence=[service.artifact(root, qa / "passes/beauty.png").model_dump()],
        improved=False,
        comparison_conditions_sha256="d" * 64,
    )
    finding.update(kind="local_material", defect="synthetic_missing_uv", strategy="baseline")
    review["findings"] = [finding]
    review["observations"] = ["Synthetic absence fixture; no actual native execution claimed."]
    basis = write("workflows/epoch-evidence/qa_review.json", review)
    structural = {
        **review,
        "findings": [
            {
                **finding,
                "kind": "integrity" if fatal else "structural",
                "defect": "unresolved_prior_structure",
            }
        ],
    }
    write("workflows/old-pending/artifacts/authoring/qa_review.json", structural)
    inventory = write(
        "workflows/epoch-evidence/inventory.json",
        {
            "job_id": root.name,
            "blender_version": "5.0.1",
            "objects": [
                {"cbm_id": target, "uv_layers": [], "active_uv": None}
                for target in e.model.scope.uv_targets
            ],
        },
    )
    write(
        "workflows/epoch-evidence/attempts/inventory/one.json",
        {
            "status": "succeeded",
            "synthetic_native_only": True,
            "outputs": [inventory.model_dump()],
        },
    )
    model = e.model.model_copy(
        update={
            "findings": [*e.model.findings, basis, inventory],
            "history": make_epoch_history(e.repo, root),
        }
    )
    epoch = write("epoch_inputs/public_epoch.json", model.model_dump(mode="json"))
    intent = write(
        "epoch_inputs/public_intent.json",
        dict(
            schema_version="0.2.0" if role == "uv_only" else "0.1.0",
            job_id=root.name,
            purpose="uv_authoring" if role == "uv_only" else "local_material",
            baseline_scene=service.artifact(root, frozen).model_dump(),
            basis_review=basis.model_dump(),
            target_ids=model.scope.uv_targets,
            hypothesis="Synthetic bounded correction hypothesis",
            defect="synthetic_missing_uv",
            previous_strategy="baseline",
            proposed_strategy="baseline",
        ),
    )
    monkeypatch.setattr(api, "get_settings", lambda: NS(repo_root=e.repo))
    prefix = {p: p.read_bytes() for p in (root / "authoring_policy/decisions").glob("*.json")}
    from codex_blender_modeler.authoring_policy.workflow import continuation

    with api.detail_epoch_context(root, epoch, role=role):
        original_route = continuation(root)
        assert original_route["status"] == ("stopped" if fatal else "budget_exhausted")
    arguments = dict(
        request_text="Synthetic public planning, no native execution",
        job_id=root.name,
        intent="revise_asset" if role == "uv_only" else "material_authoring",
        scope="geometry_only" if role == "uv_only" else "material_only",
        revision_strategy="candidate_review",
        delivery_scope="preview_only",
        authoring_revision_intent_path=intent.path,
        authoring_detail_epoch_path=epoch.path,
    )
    if fatal:
        with pytest.raises(service.AuthoringBoundaryError):
            workflows.plan_workflow(**arguments)
        assert len(list((root / "authoring_policy/decisions").glob("*.json"))) == len(prefix)
        return
    state = workflows.plan_workflow(**arguments)
    assert all(p.read_bytes() == raw for p, raw in prefix.items())
    folder = root / "workflows" / state.workflow_id
    binding = json.loads((folder / "authoring_binding.json").read_bytes())
    reserved = service.parse_decision((root / binding["reservation"]).read_bytes())
    assert isinstance(reserved, api.AuthoringDetailEpochDecisionV05)
    assert reserved.action == ("author_uv" if role == "uv_only" else "revise_local_material")
    assert reserved.operation_id == state.workflow_id and reserved.epoch_role == role
    assert not reserved.human_approval
    assert reserved.cost.native_calls == (16 if role == "uv_only" else 5)
    assert (folder / "state.json").exists()
    assert not list((folder / "attempts").rglob("*.json"))

    if role == "uv_only":
        from codex_blender_modeler.authoring_policy.revision_intent import (
            load_workflow_intent,
            validate_revision_intent,
        )
        from codex_blender_modeler.orchestration.models import WorkflowRequest

        frozen_request = WorkflowRequest.model_validate_json((folder / "request.json").read_bytes())
        with api.detail_epoch_context(root, epoch, role="material"):
            assert load_workflow_intent(root, state.workflow_id).purpose == "uv_authoring"
            # Reading paid history never authorizes a new UV operation from material scope.
            with pytest.raises(service.AuthoringBoundaryError, match="UV need is not bound"):
                validate_revision_intent(root, frozen_request)
            frozen_intent = frozen_request.authoring_revision_intent
            changed = frozen_request.model_copy(
                update={
                    "authoring_revision_intent": frozen_intent.model_copy(
                        update={"path": intent.path}
                    )
                }
            )
            with pytest.raises(
                service.AuthoringBoundaryError, match="historical UV request artifact"
            ):
                validate_revision_intent(root, changed, require_current=False)

    # Replanning never reuses the exhausted UV/material slot or repays a failed prefix.
    if role == "material":
        workflows.plan_workflow(**arguments)
    count = len(list((root / "authoring_policy/decisions").glob("*.json")))
    with pytest.raises(service.AuthoringBoundaryError):
        workflows.plan_workflow(**arguments)
    assert len(list((root / "authoring_policy/decisions").glob("*.json"))) == count
