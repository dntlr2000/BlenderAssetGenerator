"""Exact paid material-native output succession without treating canonical files as mutable."""

import json

from . import service
from .models import AuthoringArtifactV01


def proven_material_native_alias(root, model, name, digest):
    """Accept an exact immutable snapshot from this epoch's successfully executed native step."""
    from ..orchestration.models import WorkflowAttempt, WorkflowPlan, WorkflowRequest
    from .detail_epoch_runtime import epoch_paths
    from .detail_epoch_source_repair import decision_source

    tools = {
        "blender/scene.blend": {"build_scene"},
        "reports/scene_inventory.json": {"build_scene", "inspect_scene"},
        "reports/validation.json": {"build_scene", "validate_scene"},
        "analysis/material_plan.json": {"promote_material_contracts"},
        "reports/material_contract_validation.json": {"validate_material_contracts"},
        "reports/material_fidelity_validation.json": {"validate_material_fidelity"},
        "reports/material_validation.json": {"inspect_materials"},
        "reports/material_swatches.json": {"render_material_swatches"},
    }
    if name not in tools:
        return False
    canonical_epoch = service.artifact(root, root / epoch_paths(model)[0])
    for path in sorted((root / "authoring_policy/decisions").glob("*.json"), reverse=True):
        raw = json.loads(path.read_bytes())
        if (
            raw.get("sequence", 0) <= model.history.ledger_sequence
            or raw.get("action") != "revise_local_material"
            or raw.get("epoch") != canonical_epoch.model_dump(mode="json")
            or raw.get("epoch_role") != "material"
        ):
            continue
        paid = service.parse_decision(path.read_bytes())
        owner = paid.operation_id
        folder = service.contained(root, f"workflows/{owner}")
        request = WorkflowRequest.model_validate_json((folder / "request.json").read_bytes())
        plan = WorkflowPlan.model_validate_json((folder / "plan.json").read_bytes())
        binding = json.loads((folder / "authoring_binding.json").read_bytes())
        if (
            request.job_id != root.name
            or plan.job_id != root.name
            or request.workflow_id != owner
            or plan.workflow_id != owner
            or plan.intent != "material_authoring"
            or request.requested_scope != "material_only"
            or request.authoring_detail_epoch is None
            or request.authoring_detail_epoch.sha256 != canonical_epoch.sha256
            or paid.target_sha256 != service.sha256_file(folder / "plan.json")
            or plan.request_sha256 != service.sha256_file(folder / "request.json")
            or binding.get("reservation_sha256") != service.sha256_file(path)
            or binding.get("reservation") != path.relative_to(root).as_posix()
            or paid.source_sha256 != decision_source(root, model, paid.sequence)
            or paid.current_source_sha256 != service.sha256_file(root / "analysis/scene_spec.json")
        ):
            raise service.AuthoringBoundaryError("material native succession authority differs")
        service.verify_artifact(root, request.authoring_detail_epoch)
        for step in plan.steps:
            if step.execution_mode != "host" or step.tool_name not in tools[name]:
                continue
            required = [
                o
                for o in step.outputs
                if o.source_path == name and o.lifecycle == "workflow_snapshot"
            ]
            if len(required) != 1:
                continue
            target = required[0]
            for file in (folder / "attempts" / step.step_id).glob("*.json"):
                attempt = WorkflowAttempt.model_validate_json(file.read_bytes())
                if (
                    attempt.status != "succeeded"
                    or attempt.workflow_id != owner
                    or attempt.job_id != root.name
                    or attempt.step_id != step.step_id
                    or attempt.plan_sha256 != paid.target_sha256
                ):
                    continue
                matches = [
                    o
                    for o in attempt.outputs
                    if o.artifact_id == target.artifact_id
                    and o.path == target.path
                    and o.sha256 == digest
                    and o.integrity == "valid"
                ]
                if len(matches) != 1:
                    continue
                from ..orchestration.service import _artifact_fingerprint

                if attempt.output_fingerprint != _artifact_fingerprint(attempt.outputs):
                    raise service.AuthoringBoundaryError(
                        "material native attempt fingerprint differs"
                    )
                for output in attempt.outputs:
                    service.verify_artifact(
                        root, AuthoringArtifactV01(path=output.path, sha256=output.sha256)
                    )
                if name.endswith(".json"):
                    value = json.loads(
                        service.verify_artifact(
                            root, AuthoringArtifactV01(path=target.path, sha256=digest)
                        ).read_bytes()
                    )
                    if name == "reports/validation.json" and (
                        value.get("ok") is not True or value.get("errors") != []
                    ):
                        raise service.AuthoringBoundaryError(
                            "material native validation is not successful"
                        )
                    if name == "reports/scene_inventory.json" and value.get("job_id") != root.name:
                        raise service.AuthoringBoundaryError(
                            "material native inventory belongs to another job"
                        )
                if name in MATERIAL_OUTPUTS:
                    validate_material_output(root, paid, step, attempt, name, digest)
                return True
    return False


MATERIAL_OUTPUTS = {
    "analysis/material_plan.json",
    "reports/material_contract_validation.json",
    "reports/material_fidelity_validation.json",
    "reports/material_validation.json",
    "reports/material_swatches.json",
}


def validate_material_output(root, paid, step, attempt, name, digest):
    """Validate exact canonical material outputs, without changing quality or gate decisions."""
    from .models import AuthoringArtifactV01

    service.verify_artifact(root, AuthoringArtifactV01(path=name, sha256=digest))
    value = json.loads((root / name).read_bytes())
    if value.get("job_id") != root.name:
        raise service.AuthoringBoundaryError("material output job differs")
    if name == "analysis/material_plan.json":
        receipts = [
            o for o in attempt.outputs if o.artifact_id == "material.plan.promotion_receipt"
        ]
        if len(receipts) != 1:
            raise service.AuthoringBoundaryError("material promotion receipt missing")
        from ..materials.models import MaterialPromotionReceipt
        from ..materials.promotion import _directory_digest

        ref = receipts[0]
        receipt = json.loads(
            service.verify_artifact(
                root, AuthoringArtifactV01(path=ref.path, sha256=ref.sha256)
            ).read_bytes()
        )
        if (
            receipt.get("schema_version") != "0.8.0"
            or receipt.get("status") != "promoted"
            or receipt.get("ok") is not True
            or receipt.get("job_id") != root.name
            or receipt.get("workflow_id") != paid.operation_id
            or receipt.get("step_id") != step.step_id
            or receipt.get("input_fingerprint") != attempt.input_fingerprint
            or receipt.get("canonical_plan_path") != name
            or receipt.get("canonical_plan_sha256") != digest
            or receipt.get("candidate_plan_sha256") != digest
            or receipt.get("scene_spec_sha256") != paid.current_source_sha256
        ):
            raise service.AuthoringBoundaryError("material promotion receipt binding differs")
        MaterialPromotionReceipt.model_validate(receipt)
        candidate = receipt.get("candidate_plan_path", "")
        if not candidate.startswith(f"workflows/{paid.operation_id}/artifacts/"):
            raise service.AuthoringBoundaryError("material candidate path outside paid workflow")
        service.verify_artifact(root, AuthoringArtifactV01(path=candidate, sha256=digest))
        if (
            _directory_digest(service.contained(root, candidate).parent)
            != receipt["candidate_bundle_sha256"]
        ):
            raise service.AuthoringBoundaryError("material bundle bytes changed")
        dependencies = receipt.get("dependency_sha256")
        if not isinstance(dependencies, dict) or not dependencies:
            raise service.AuthoringBoundaryError("material dependency closure missing")
        for path, expected in dependencies.items():
            if not path.startswith(f"workflows/{paid.operation_id}/artifacts/"):
                raise service.AuthoringBoundaryError("material dependency outside paid workflow")
            service.verify_artifact(root, AuthoringArtifactV01(path=path, sha256=expected))
        previous = receipt.get("previous_canonical_sha256")
        if previous is not None:
            history = receipt.get("history_path", "")
            if not history.startswith("history/materials/"):
                raise service.AuthoringBoundaryError("material prior history path differs")
            service.verify_artifact(root, AuthoringArtifactV01(path=history, sha256=previous))
    elif name == "reports/material_contract_validation.json":
        if value.get("ok") is not True or value.get("failed") != 0:
            raise service.AuthoringBoundaryError("material contract validation failed")
    elif name == "reports/material_fidelity_validation.json":
        if value.get("ok") is not True or value.get("failed") != 0:
            raise service.AuthoringBoundaryError("material fidelity validation failed")
        service.verify_artifact(
            root,
            AuthoringArtifactV01(path=value["reference_path"], sha256=value["reference_sha256"]),
        )
    elif name == "reports/material_validation.json":
        if (
            value.get("ok") is not True
            or value.get("errors") != []
            or value.get("blender_version") != "5.0.1"
        ):
            raise service.AuthoringBoundaryError("material inspection failed")
    elif value.get("blender_version") != "5.0.1":
        raise service.AuthoringBoundaryError("material swatch runtime differs")
