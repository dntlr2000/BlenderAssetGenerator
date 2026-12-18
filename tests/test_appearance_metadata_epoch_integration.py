"""Synthetic native evidence, real epoch authority and metadata CAS integration."""

import copy
import json
from types import SimpleNamespace as NS

from test_authoring_continuation import scope  # noqa: F401
from test_authoring_continuation_boundary import continuation_job  # noqa: F401
from test_authoring_source_transition import repaired  # noqa: F401
from test_detail_epoch import predecessor  # noqa: F401
from test_paired_revision_contract import _plan_payload
from test_standard_supplement import proposal, runtime  # noqa: F401

from codex_blender_modeler import workspace
from codex_blender_modeler.analysis.models import ModelingPlan
from codex_blender_modeler.authoring_policy import appearance_metadata as metadata
from codex_blender_modeler.authoring_policy import detail_epoch_runtime as api
from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.detail_epoch import AppearanceMetadataAppendV02
from codex_blender_modeler.authoring_policy.epoch_history import make_epoch_history
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01
from codex_blender_modeler.auto_revision import candidate_review_service
from codex_blender_modeler.auto_revision.candidate_review_models import (
    AuthoringCandidatePromotionReceiptV01,
)


def test_real_epoch_uv_metadata_material_resume(predecessor, monkeypatch):  # noqa: F811
    """Keep real V05 reservation/context/receipt checks; only native QA evidence is synthetic."""
    e = predecessor
    root = e.root

    def write(name, value):
        """Publish isolated fixture bytes, never production records."""
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode())
        return service.artifact(root, path)

    scene = json.loads((root / "analysis/scene_spec.json").read_bytes())
    target = e.model.scope.uv_targets[0]
    obj = next(o for o in scene["objects"] if o["id"] == target)
    payload = _plan_payload()
    payload["job_id"] = root.name
    payload["assembly_frame"]["root_object_id"] = target
    payload["objects"] = [{**payload["objects"][0], "id": target}]
    payload["assembly_relationships"] = []
    payload["surface_details"] = []
    old = ModelingPlan.model_validate(payload).model_dump(mode="json")
    baseline_plan = write("analysis/modeling_plan.json", old)
    detail = copy.deepcopy(_plan_payload()["surface_details"][0])
    detail.update(
        id="atlas-fixture",
        parent_object_id=target,
        target_material_id=obj["material_id"],
        uv_strategy="material_atlas",
    )
    new = copy.deepcopy(old)
    new["surface_details"].append(detail)
    candidate_plan = write("epoch_inputs/appearance.json", new)
    patch = AppearanceMetadataAppendV02(
        baseline_modeling_plan=baseline_plan,
        candidate_modeling_plan=candidate_plan,
        added_detail_ids=["atlas-fixture"],
        target_ids=[target],
    )
    model = e.model.model_copy(
        update={
            "appearance_metadata_append": patch,
            "history": make_epoch_history(e.repo, root),
        }
    )
    epoch = write("epoch_inputs/metadata_epoch.json", model.model_dump(mode="json"))
    monkeypatch.setattr(api, "get_settings", lambda: NS(repo_root=e.repo))
    monkeypatch.setattr(metadata, "job_dir", lambda job: root)
    monkeypatch.setattr(workspace, "job_dir", lambda job: root)

    workflow = "wf-uvsynthetic"
    plan_value = dict(
        job_id=root.name,
        workflow_id=workflow,
        intent="revise_asset",
        steps=[
            dict(
                step_id="revision.evaluate",
                execution_mode="host",
                tool_name="evaluate_candidate_revision",
            ),
            dict(
                step_id="revision.promotion_approval", execution_mode="approval", approval_gate=True
            ),
            dict(
                step_id="revision.promote",
                execution_mode="host",
                tool_name="promote_candidate_revision",
                parameters={"trial_id": "cr-synthetic"},
            ),
        ],
    )
    # Add workflow only after epoch activation so it cannot contaminate its immutable prefix.
    with api.detail_epoch_context(root, epoch, workflow_id=workflow, role="uv_only"):
        api.activate(root)
        plan_art = write(f"workflows/{workflow}/plan.json", plan_value)
        cost = AuthoringCostV01(
            build=4,
            inventory=4,
            qa_sets=2,
            qa_evaluations=2,
            diagnostic_images=8,
            promotion=1,
            native_calls=16,
        )
        base = service.reserve(
            root,
            operation_id=workflow,
            action="author_uv",
            target_sha256=plan_art.sha256,
            current_source_sha256=model.baseline_scene.sha256,
            reason="Synthetic native integration fixture",
            cost=cost,
        )
        gate = service.reserve(
            root,
            operation_id=workflow + ".revision.promotion_approval",
            action="promote",
            target_sha256="c" * 64,
            current_source_sha256=model.baseline_scene.sha256,
            reason="Synthetic native integration fixture",
            cost=AuthoringCostV01(),
        )
        archive = write("synthetic/baseline.json", (root / "analysis/scene_spec.json").read_bytes())
        # Explicitly synthetic candidate bytes; no assertion of actual UV quality or Blender output.
        scene["objects"][0]["name"] += " synthetic promoted fixture"
        candidate = write("synthetic/uv_scene.json", scene)
        inventory = write("synthetic/inventory.json", {"synthetic_native_only": True})
        blend = write("synthetic/scene.blend", b"NOT A BLENDER FILE: synthetic test only")
        validation = write("synthetic/validation.json", {"synthetic_native_only": True})
        decision = write(
            "qa/candidate_reviews/cr-synthetic/decision_manifest.json",
            {"synthetic_native_only": True},
        )
        policy = service.artifact(
            root, root / f"authoring_policy/decisions/{gate.sequence:04d}.json"
        )
        receipt = AuthoringCandidatePromotionReceiptV01(
            job_id=root.name,
            trial_id="cr-synthetic",
            workflow_id=workflow,
            decision_sha256=decision.sha256,
            approval_identity_sha256=policy.sha256,
            previous_canonical_sha256=archive.sha256,
            candidate_scene_spec_sha256=candidate.sha256,
            final_canonical_sha256=candidate.sha256,
            archived_scene_spec=archive.model_dump(),
            final_blend=blend.model_dump(),
            final_inventory=inventory.model_dump(),
            final_validation=validation.model_dump(),
            final_build_fingerprint="a" * 64,
            status="promoted",
            promoted_at="2026-11-08T06:00:00Z",
            policy_decision=policy.model_dump(),
        )
        receipt_art = write(
            "qa/candidate_reviews/cr-synthetic/promotion_receipt.json",
            receipt.model_dump(mode="json"),
        )
        write(
            f"workflows/{workflow}/attempts/revision.promote/one.json",
            dict(
                status="succeeded",
                workflow_id=workflow,
                step_id="revision.promote",
                plan_sha256=plan_art.sha256,
                outputs=[receipt_art.model_dump()],
            ),
        )
        monkeypatch.setattr(
            candidate_review_service,
            "validate_candidate_review_decision",
            lambda *args, **kwargs: NS(
                candidate_scene_spec=candidate,
                workflow_id=workflow,
                comparison_kind="uv_only",
                promotable=True,
                candidate_inventory=inventory,
            ),
        )
        write("analysis/scene_spec.json", (root / candidate.path).read_bytes())
        service.close(root, gate, outcome="succeeded", result_sha256=candidate.sha256)
        service.close(root, base, outcome="succeeded", result_sha256=decision.sha256)

    result = metadata.append_appearance_metadata(root.name, epoch.path)
    assert metadata.validate_committed_metadata(root, model)
    assert metadata.append_appearance_metadata(root.name, epoch.path) == result
    with api.detail_epoch_context(root, epoch, workflow_id="wf-material-next", role="material"):
        chain = service.decisions(root, service.load_mandate(root))
        entry = chain[-1]
        assert isinstance(entry, api.AuthoringDetailEpochDecisionV05)
        assert entry.action == "append_appearance_metadata"
        assert entry.epoch_role == "appearance_metadata"
        assert entry.cost == AuthoringCostV01()
        assert entry.human_approval is False
        assert (
            service.usage(chain)["native_calls"]
            == model.history.reserved_usage["native_calls"] + 16
        )
        assert api.active_context(root).role == "material"
        assert service.sha256_file(root / "analysis/modeling_plan.json") == candidate_plan.sha256
