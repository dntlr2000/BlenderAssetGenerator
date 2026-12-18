"""Explicit tested-source succession for one preserved, unreserved material plan."""

import json
from datetime import datetime
from typing import Literal

from pydantic import Field

from . import service
from .models import AuthoringArtifactV01, Digest, StrictModel
from .supplement import SupplementSourceValidationV01


class PrebindingSourceSuccessorV01(StrictModel):
    """Bind one pre-reservation repair without minting work, capacity or acceptance."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    kind: Literal["material_prebinding_source_successor"] = "material_prebinding_source_successor"
    job_id: str
    proposal: AuthoringArtifactV01
    activation: AuthoringArtifactV01
    successful_amendment: AuthoringArtifactV01
    workflow_id: str
    source_before: Digest
    source_after: Digest
    source_validation: AuthoringArtifactV01
    ledger_sequence: int = Field(gt=0)
    ledger: dict[str, AuthoringArtifactV01]
    partial_files: dict[str, AuthoringArtifactV01]
    canonical_scene: AuthoringArtifactV01
    canonical_model: AuthoringArtifactV01
    qa_correction: AuthoringArtifactV01
    qa_source_validation: AuthoringArtifactV01
    added_native_allowance: Literal[0] = 0
    added_role_allowance: Literal[0] = 0
    human_approval: Literal[False] = False
    native_execution: Literal[False] = False
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    reason: str = Field(min_length=1)
    recorded_at: str


def successor_path(model):
    """Keep the existing successful amendment immutable under its original meaning."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/prebinding_source_successor.json"


def archive_base(model):
    """Archive the canonical checkpoint before later material work changes live outputs."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/prebinding_source_history"


def load_successor(root, model):
    """Load only an explicitly published typed companion, never infer source authority."""
    path = service.contained(root, successor_path(model))
    return (
        PrebindingSourceSuccessorV01.model_validate_json(path.read_bytes())
        if path.exists()
        else None
    )


def checkpoint_refs(item):
    """Enumerate exact immutable checkpoint bytes for publication and history closure."""
    return [
        *item.ledger.values(),
        *item.partial_files.values(),
        item.canonical_scene,
        item.canonical_model,
        item.qa_correction,
        item.qa_source_validation,
    ]


def require_unreserved(root, item):
    """Reject executed, bound, stateful or charged workflows before source admission."""
    folder = service.contained(root, f"workflows/{item.workflow_id}")
    expected = set(item.partial_files)
    actual = {p.relative_to(root).as_posix() for p in folder.rglob("*") if p.is_file()}
    if actual != expected:
        raise service.AuthoringBoundaryError("prebinding workflow has additional artifacts")
    if any(
        (folder / name).exists()
        for name in (
            "authoring_binding.json",
            "state.json",
            "attempts",
            "completions",
            "authoring_gates",
        )
    ):
        raise service.AuthoringBoundaryError("prebinding workflow already started")
    paid = sorted((root / "authoring_policy/decisions").glob("*.json"))
    if len(paid) != item.ledger_sequence:
        raise service.AuthoringBoundaryError("prebinding live ledger advanced")
    for path in paid:
        decision = service.parse_decision(path.read_bytes())
        if decision.operation_id == item.workflow_id or decision.operation_id.startswith(
            item.workflow_id + "."
        ):
            raise service.AuthoringBoundaryError("prebinding workflow already reserved")


def validate_successor(root, model, item, *, live=False):
    """Verify exact completed predecessor, paid prefix and unmodified partial-plan evidence."""
    from ..orchestration.models import WorkflowPlan, WorkflowRequest
    from .detail_epoch import parse_detail_epoch
    from .detail_epoch_runtime import _activation, _snapshot_history, epoch_paths
    from .epoch_history import validate_epoch_history
    from .material_source_repair import load_repair
    from .models import parse_authoring_revision_intent
    from .postpromotion_reconciliation import (
        SuccessPromotionSourceAmendmentV01,
        success_amendment_path,
        validate_postpromotion_amendment,
    )
    from .qa_strategy_correction import QAReviewStrategyCorrectionV01, correction_path

    if (
        item.job_id != root.name
        or model.job_id != root.name
        or model.schema_version != "0.5.0"
        or item.proposal != service.artifact(root, root / epoch_paths(model)[0])
        or item.activation != service.artifact(root, root / epoch_paths(model)[1])
        or item.successful_amendment.path != success_amendment_path(model)
        or item.source_before == item.source_after
        or not item.reason.strip()
        or datetime.fromisoformat(item.recorded_at).tzinfo is None
        or load_repair(root, model) is not None
    ):
        raise service.AuthoringBoundaryError("prebinding successor identity differs")
    if parse_detail_epoch(service.verify_artifact(root, item.proposal).read_bytes()) != model:
        raise service.AuthoringBoundaryError("prebinding successor epoch payload differs")
    _activation(root, model)
    validate_epoch_history(root, _snapshot_history(root, model))
    terminal = SuccessPromotionSourceAmendmentV01.model_validate_json(
        service.verify_artifact(root, item.successful_amendment).read_bytes()
    )
    if (
        validate_postpromotion_amendment(root, model, terminal) != item.source_before
        or item.ledger_sequence != terminal.ledger_sequence
        or item.ledger != terminal.ledger
    ):
        raise service.AuthoringBoundaryError("prebinding successor paid prefix/source differs")
    proof = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, item.source_validation).read_bytes()
    )
    if (proof.source_before, proof.source_after) != (item.source_before, item.source_after):
        raise service.AuthoringBoundaryError("prebinding tested source differs")
    for ref in proof.evidence:
        service.verify_artifact(root, ref)
    for ref in checkpoint_refs(item):
        archived = (
            ref
            if live
            else AuthoringArtifactV01(
                path=f"{archive_base(model)}/{ref.sha256}.blob", sha256=ref.sha256
            )
        )
        service.verify_artifact(root, archived)
    for name, ref in item.ledger.items():
        if ref.path != name:
            raise service.AuthoringBoundaryError("prebinding ledger path differs")
        service.verify_artifact(root, ref)
    prefix = f"workflows/{item.workflow_id}"
    expected = {
        f"{prefix}/{name}"
        for name in (
            "request.json",
            "plan.json",
            "routing.json",
            "inputs/authoring_revision_intent.json",
            "inputs/authoring_detail_epoch.json",
        )
    }
    if set(item.partial_files) != expected:
        raise service.AuthoringBoundaryError("prebinding partial file set differs")
    for name, ref in item.partial_files.items():
        if ref.path != name:
            raise service.AuthoringBoundaryError("prebinding partial path differs")
        service.verify_artifact(root, ref)

    def data(name):
        """Read only the exact retained workflow inputs, also after publication."""
        return service.verify_artifact(root, item.partial_files[f"{prefix}/{name}"]).read_bytes()

    request = WorkflowRequest.model_validate_json(data("request.json"))
    plan = WorkflowPlan.model_validate_json(data("plan.json"))
    routing = json.loads(data("routing.json"))
    intent = parse_authoring_revision_intent(data("inputs/authoring_revision_intent.json"))
    intent_ref = item.partial_files[f"{prefix}/inputs/authoring_revision_intent.json"]
    epoch_ref = item.partial_files[f"{prefix}/inputs/authoring_detail_epoch.json"]
    if (
        request.job_id != root.name
        or plan.job_id != root.name
        or intent.job_id != root.name
        or request.workflow_id != item.workflow_id
        or plan.workflow_id != item.workflow_id
        or plan.request_sha256 != item.partial_files[f"{prefix}/request.json"].sha256
        or plan.routing_sha256 != item.partial_files[f"{prefix}/routing.json"].sha256
        or plan.intent != "material_authoring"
        or request.execution_policy != "standard"
        or plan.execution_policy != "standard"
        or plan.delivery_scope != "preview_only"
        or request.delivery_scope != "preview_only"
        or intent.purpose != "local_material"
        or request.primary_reference is None
        or request.primary_reference.path != model.reference.path
        or request.primary_reference.sha256 != model.reference.sha256
        or request.authoring_revision_intent is None
        or request.authoring_detail_epoch is None
        or request.authoring_revision_intent.path != intent_ref.path
        or request.authoring_revision_intent.sha256 != intent_ref.sha256
        or request.authoring_detail_epoch.path != epoch_ref.path
        or request.authoring_detail_epoch.sha256 != item.proposal.sha256
        or epoch_ref.sha256 != item.proposal.sha256
        or routing.get("workflow_id") != item.workflow_id
        or routing.get("job_id") != root.name
        or routing.get("intent") != "material_authoring"
        or routing.get("execution_policy") != "standard"
        or routing.get("delivery_scope") != "preview_only"
        or item.canonical_scene.path != "analysis/scene_spec.json"
        or item.canonical_model.path != "analysis/modeling_plan.json"
        or item.canonical_scene.sha256 != terminal.proof["scene_after"].sha256
        or item.canonical_model.sha256 != terminal.proof["model_after"].sha256
        or intent.baseline_scene.sha256 != item.canonical_scene.sha256
    ):
        raise service.AuthoringBoundaryError("prebinding material plan scope differs")
    correction = QAReviewStrategyCorrectionV01.model_validate_json(
        service.verify_artifact(root, item.qa_correction).read_bytes()
    )
    if (
        item.qa_correction.path != correction_path(correction.workflow_id)
        or correction.job_id != root.name
        or correction.source_after != terminal.source_before
        or correction.source_validation != item.qa_source_validation
        or model.basis_review != correction.review
        or model.parent_material_workflow_state != correction.state
        or any(
            model.history.files.get(ref.path) != ref
            for ref in (correction.decision, correction.result, correction.state)
        )
    ):
        raise service.AuthoringBoundaryError("prebinding historical correction differs")
    qa_proof = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, item.qa_source_validation).read_bytes()
    )
    if qa_proof.source_after != correction.source_after:
        raise service.AuthoringBoundaryError("prebinding correction tested source differs")
    for ref in qa_proof.evidence:
        service.verify_artifact(root, ref)
    from .qa_strategy_correction import _validate_correction_evidence

    _validate_correction_evidence(root, correction)
    if live:
        require_unreserved(root, item)
        validate_postpromotion_amendment(root, model, terminal, live=True)
        service.verify_artifact(root, item.canonical_scene)
        service.verify_artifact(root, item.canonical_model)
    return item.source_after


def append_prebinding_source_successor(root, model, item):
    """Publish one exact tested successor, preserving every paid and partial-plan byte."""
    from ..blender_artifacts import publish_bytes_create_once
    from ..orchestration.locks import _lock_transition_guard

    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        existing = load_successor(root, model)
        if existing is not None:
            if existing != item:
                raise service.AuthoringBoundaryError("different prebinding successor exists")
            validate_successor(root, model, existing)
            if service.source_digest() != item.source_after:
                raise service.AuthoringBoundaryError("prebinding successor runtime differs")
            return service.artifact(root, root / successor_path(model))
        validate_successor(root, model, item, live=True)
        if service.source_digest() != item.source_after:
            raise service.AuthoringBoundaryError("prebinding successor runtime differs")
        for ref in checkpoint_refs(item):
            path = root / f"{archive_base(model)}/{ref.sha256}.blob"
            if path.exists():
                service.verify_artifact(
                    root,
                    AuthoringArtifactV01(path=path.relative_to(root).as_posix(), sha256=ref.sha256),
                )
            else:
                publish_bytes_create_once(path, service.verify_artifact(root, ref).read_bytes())
        validate_successor(root, model, item)
        service.publish(root / successor_path(model), item)
        return service.artifact(root, root / successor_path(model))


def validate_prebinding_recovery(root, workflow_root, *, allow_reserved=False):
    """Require the published exact successor within an already validated active epoch."""
    from .detail_epoch_runtime import active_context

    context = active_context(root)
    if context is None or not context.validated:
        raise service.AuthoringBoundaryError("prebinding recovery requires validated epoch")
    item = load_successor(root, context.model)
    if (
        item is None
        or workflow_root.resolve() != root.resolve() / "workflows" / item.workflow_id
        or context.workflow_id not in {None, item.workflow_id}
        or context.role not in {None, "material"}
        or validate_successor(root, context.model, item) != service.source_digest()
    ):
        raise service.AuthoringBoundaryError("prebinding recovery source/workflow differs")
    if not allow_reserved:
        require_unreserved(root, item)
    return item
