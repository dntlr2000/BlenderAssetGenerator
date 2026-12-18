"""Explicit UV/detail epoch authority; no implicit renewals or legacy record replacement."""

from __future__ import annotations

import json
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from ..blender_artifacts import publish_bytes_create_once
from ..config import get_settings
from ..orchestration.locks import _lock_transition_guard
from . import service
from .detail_epoch import (
    StandardDetailEpochProposalV02,
    parse_detail_epoch,
    validate_detail_epoch_proposal,
)
from .detail_epoch_source_repair import effective_source
from .epoch_history import EpochHistoryV01, validate_epoch_history
from .models import (
    AuthoringArtifactV01,
    AuthoringCostV01,
    AuthoringPolicyDecisionV01,
    Digest,
    StrictModel,
)
from .supplement import SupplementSourceValidationV01

ACTIONS = {
    "structural_detail": "revise_structure",
    "uv_only": "author_uv",
    "material": "revise_local_material",
    "final_qa": "qa",
    "appearance_metadata": "append_appearance_metadata",
}


class AuthoringDetailEpochDecisionV05(AuthoringPolicyDecisionV01):
    """New typed actions never reclassify UV authoring as a material correction."""

    schema_version: Literal["0.5.0"] = "0.5.0"
    action: Literal[
        "author_uv",
        "revise_local_material",
        "qa",
        "append_appearance_metadata",
        "routine_gate",
        "promote",
    ]
    epoch: AuthoringArtifactV01
    epoch_role: Literal["uv_only", "material", "final_qa", "appearance_metadata"]
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    human_approval: Literal[False] = False


class AuthoringQualityEpochDecisionV06(AuthoringDetailEpochDecisionV05):
    """Explicit topology authority, never a retroactive expansion of UV-only decisions."""

    schema_version: Literal["0.6.0"] = "0.6.0"
    action: Literal["revise_structure", "revise_local_material", "qa", "routine_gate", "promote"]
    epoch_role: Literal["structural_detail", "material", "final_qa"]


class AuthoringTopologyRecoveryDecisionV07(AuthoringQualityEpochDecisionV06):
    """One separately charged topology inspection; no asset revision or retry allowance."""

    schema_version: Literal["0.7.0"] = "0.7.0"
    action: Literal["inspect_topology_recovery"]
    epoch_role: Literal["structural_detail"] = "structural_detail"
    native_stage_repair: AuthoringArtifactV01


class DetailEpochActivationV02(StrictModel):
    """Completed host activation, linking one immutable child to one exact predecessor."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    proposal: AuthoringArtifactV01
    parent_proposal: AuthoringArtifactV01
    parent_activation: AuthoringArtifactV01
    ledger_head_sha256: Digest
    source_sha256: Digest
    activated_at: str
    human_approval: Literal[False] = False
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"


@dataclass
class EpochContext:
    """Only an explicit current call carries this narrow epoch authority."""

    root: Path
    artifact: AuthoringArtifactV01
    model: StandardDetailEpochProposalV02
    workflow_id: str | None = None
    role: str | None = None
    validated: bool = False
    validation_source: str | None = None


_ACTIVE = ContextVar("standard_detail_epoch", default=None)


def active_context(root):
    """Prevent cross-job context reuse."""
    current = _ACTIVE.get()
    if current is not None and current.root != root.resolve():
        raise service.AuthoringBoundaryError("detail epoch belongs to another job")
    return current


def ensure_mutation_allowed(root):
    """Reject host mutations while only provisional source-bound reads are authorized."""
    current = active_context(root)
    if current is not None and not current.validated:
        raise service.AuthoringBoundaryError("detail epoch is in read-only validation")


def epoch_paths(model):
    """Return separate immutable per-epoch namespaces, never old singleton paths."""
    base = f"authoring_policy/detail_epochs/{model.epoch_id}"
    return f"{base}/proposal.json", f"{base}/activation.json", f"{base}/history"


def _child_path(model):
    """Permit one exact child per parent without a mutable latest-authority pointer."""
    return f"authoring_policy/detail_epoch_children/{model.parent_proposal.sha256}.json"


def _snapshot_history(root, model):
    """Rebind preserved historical bytes to epoch-owned snapshots, retaining original key names."""
    data = model.history.model_dump(mode="json")
    base = epoch_paths(model)[2]
    data["files"] = {
        name: service.artifact(
            root,
            root / f"{base}/{item.sha256}.blob"
            if model.schema_version in {"0.4.0", "0.5.0"}
            else root / f"{base}/{name}",
        ).model_dump(mode="json")
        for name, item in model.history.files.items()
    }
    result = EpochHistoryV01.model_validate_json(json.dumps(data))
    if any(
        result.files[name].sha256 != artifact.sha256
        for name, artifact in model.history.files.items()
    ):
        raise service.AuthoringBoundaryError("detail epoch snapshot changed")
    return result


def _activation(root, model):
    """Require exact activation and predecessor-child link before any new decision."""
    proposal, receipt, _ = epoch_paths(model)
    value = DetailEpochActivationV02.model_validate_json(
        service.contained(root, receipt).read_bytes()
    )
    if (
        value.proposal != service.artifact(root, root / proposal)
        or value.parent_proposal != model.parent_proposal
        or value.parent_activation != model.parent_activation
        or value.ledger_head_sha256 != model.history.ledger_head_sha256
        or value.source_sha256 != model.proposed_source_sha256
        or json.loads(service.contained(root, _child_path(model)).read_bytes())
        != value.proposal.model_dump(mode="json")
    ):
        raise service.AuthoringBoundaryError("detail epoch activation/parent link differs")
    from datetime import datetime

    if datetime.fromisoformat(value.activated_at).tzinfo is None:
        raise service.AuthoringBoundaryError("detail epoch activation time lacks timezone")
    return value


def _quality_modeling(root, model):
    """Require baseline bytes or the exact policy-bound completed paired promotion."""
    current = service.sha256_file(root / model.retained_modeling_plan.path)
    if current == model.retained_modeling_plan.sha256:
        return
    if model.paired_modeling_plan is None or current != model.paired_modeling_plan.sha256:
        raise service.AuthoringBoundaryError("quality ModelingPlan changed outside exact pair")
    from .quality_paired import validate_committed_quality_pair

    validate_committed_quality_pair(root, model)


def _scene(root, model, allow_pending_metadata=False):
    """Allow canonical movement only with completed exact UV promotion evidence."""
    actual = service.sha256_file(root / "analysis/scene_spec.json")
    if model.schema_version == "0.5.0":
        _quality_modeling(root, model)
        if actual != model.baseline_scene.sha256:
            if model.limits.structural_detail == 0:
                raise service.AuthoringBoundaryError(
                    "material-only quality epoch changed geometry/UV"
                )
            from .detail_epoch_promotion import validate_promoted_scene

            validate_promoted_scene(root, model, actual)
        return
    if model.schema_version == "0.4.0":
        service.verify_artifact(root, model.retained_modeling_plan)
        if actual != model.baseline_scene.sha256:
            raise service.AuthoringBoundaryError(
                "material-only epoch changed canonical geometry/UV"
            )
    if actual != model.baseline_scene.sha256:
        from .detail_epoch_promotion import validate_promoted_scene

        validate_promoted_scene(root, model, actual)
    patch = model.appearance_metadata_append
    if (
        patch is not None
        and service.sha256_file(root / patch.baseline_modeling_plan.path)
        != patch.baseline_modeling_plan.sha256
    ):
        from .appearance_metadata import validate_committed_metadata

        validate_committed_metadata(
            root, model, require_current=True, allow_pending=allow_pending_metadata
        )


def _proven_current_native_alias(root, model, name, digest):
    """Try exact paid material succession before the distinct structural-source boundary."""
    from .native_output_succession import proven_material_native_alias
    from .postpromotion_reconciliation import proven_promoted_native_alias

    if proven_material_native_alias(root, model, name, digest):
        return True
    return proven_promoted_native_alias(root, model, name, digest)


def _validate_active(root, model, raw, allow_pending=False, role=None):
    """Verify complete immutable prefix, current source, and proved canonical transitions."""
    proposal, receipt, _ = epoch_paths(model)
    if service.contained(
        root, proposal
    ).read_bytes() != raw or service.source_digest() != effective_source(root, model):
        raise service.AuthoringBoundaryError("detail epoch proposal/runtime changed")
    validate_epoch_history(root, _snapshot_history(root, model))
    for name, artifact in model.history.files.items():
        if name == "analysis/scene_spec.json" or name.startswith("workflows/"):
            continue
        if model.schema_version == "0.5.0" and name == model.retained_modeling_plan.path:
            continue
        if (
            model.appearance_metadata_append is not None
            and name == model.appearance_metadata_append.baseline_modeling_plan.path
        ):
            continue
        actual_digest = service.sha256_file(service.contained(root, name))
        if actual_digest != artifact.sha256:
            if not _proven_current_native_alias(root, model, name, actual_digest):
                raise service.AuthoringBoundaryError("detail epoch original history changed")
    proof = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, model.source_validation).read_bytes()
    )
    if (proof.source_before, proof.source_after) != (
        model.source_before,
        model.proposed_source_sha256,
    ):
        raise service.AuthoringBoundaryError("detail epoch source validation changed")
    for item in [
        *proof.evidence,
        *model.findings,
        model.parent_outcome,
        model.parent_proposal,
        model.parent_activation,
    ]:
        service.verify_artifact(root, item)
    if model.schema_version in {"0.4.0", "0.5.0"}:
        for item in (
            model.basis_review,
            model.parent_material_workflow_state,
            *([] if model.schema_version == "0.5.0" else [model.retained_modeling_plan]),
        ):
            service.verify_artifact(root, item)
    if model.schema_version == "0.5.0":
        for item in (model.paired_modeling_plan, model.geometry_appearance_decisions):
            if item is not None:
                service.verify_artifact(root, item)
    if model.schema_version == "0.3.0":
        for item in (model.failed_workflow_state, model.failed_attempt, model.corrected_candidate):
            service.verify_artifact(root, item)
    if model.appearance_metadata_append is not None:
        service.verify_artifact(root, model.appearance_metadata_append.candidate_modeling_plan)
    if (root / receipt).exists():
        _activation(root, model)
    elif (
        not allow_pending
        or len(list((root / "authoring_policy/decisions").glob("*.json")))
        != model.history.ledger_sequence
    ):
        raise service.AuthoringBoundaryError("detail epoch activation missing")
    _scene(root, model, allow_pending_metadata=role == "appearance_metadata")


@contextmanager
def detail_epoch_context(root, artifact, workflow_id=None, role=None):
    """Validate explicit request evidence without publishing or automatically renewing authority."""
    from .continuation import current_continuation
    from .supplement_runtime import active_context as legacy_context

    if current_continuation(root) is not None or legacy_context(root) is not None:
        raise service.AuthoringBoundaryError("detail epoch cannot mix legacy authority")
    raw = service.verify_artifact(root, artifact).read_bytes()
    model = parse_detail_epoch(raw)
    if model.job_id != root.name or role not in {None, *ACTIONS}:
        raise service.AuthoringBoundaryError("detail epoch job/role differs")
    prior = active_context(root)
    if prior is not None and not prior.validated:
        raise service.AuthoringBoundaryError("cannot nest authoring during read-only validation")
    if prior is not None and (
        prior.artifact.sha256 != artifact.sha256
        or prior.workflow_id not in {None, workflow_id}
        or prior.role not in {None, role}
    ):
        raise service.AuthoringBoundaryError("detail epoch nested scope changed")
    context = EpochContext(root.resolve(), artifact, model, workflow_id, role)
    token = _ACTIVE.set(context)
    try:
        # Read-only native evidence validators may need the exact source-bound mandate.
        # Mutation boundaries reject this context until every proof below succeeds.
        from .history_validation_phase import history_validation_phase

        with history_validation_phase(root):
            if (root / epoch_paths(model)[0]).exists():
                _validate_active(root, model, raw, allow_pending=True, role=role)
            else:
                validate_detail_epoch_proposal(get_settings().repo_root, root, model)
        context.validated = True
        yield model
    finally:
        _ACTIVE.reset(token)


def activate(root):
    """Create one exact child and activation receipt under the shared reservation lock."""
    from .history_validation_phase import history_validation_phase

    current = active_context(root)
    if current is None or not current.validated:
        raise service.AuthoringBoundaryError("validated explicit detail epoch required")
    model = current.model
    raw = service.verify_artifact(root, current.artifact).read_bytes()
    proposal, receipt, snapshot = epoch_paths(model)
    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        if (root / proposal).exists():
            with history_validation_phase(root):
                _validate_active(root, model, raw, allow_pending=True, role=current.role)
        else:
            with history_validation_phase(root):
                validate_detail_epoch_proposal(get_settings().repo_root, root, model)
            for name, item in model.history.files.items():
                destination = service.contained(
                    root,
                    f"{snapshot}/{item.sha256}.blob"
                    if model.schema_version in {"0.4.0", "0.5.0"}
                    else f"{snapshot}/{name}",
                )
                data = service.verify_artifact(root, item).read_bytes()
                destination.parent.mkdir(parents=True, exist_ok=True)
                if destination.exists():
                    if destination.read_bytes() != data:
                        raise service.AuthoringBoundaryError(
                            "detail epoch interrupted snapshot changed"
                        )
                else:
                    publish_bytes_create_once(destination, data)
            # New snapshot files are not new authority; original prefix bytes and head remain exact.
            validate_epoch_history(root, _snapshot_history(root, model))
            if (
                service.sha256_file(root / "analysis/scene_spec.json")
                != model.baseline_scene.sha256
            ):
                raise service.AuthoringBoundaryError(
                    "detail epoch baseline changed before activation"
                )
            for original in model.history.files.values():
                service.verify_artifact(root, original)
            if (
                len(list((root / "authoring_policy/decisions").glob("*.json")))
                != model.history.ledger_sequence
            ):
                raise service.AuthoringBoundaryError(
                    "detail epoch prefix changed before activation"
                )
            publish_bytes_create_once(root / proposal, raw)
        child = service.artifact(root, root / proposal)
        link = root / _child_path(model)
        if link.exists():
            if json.loads(link.read_bytes()) != child.model_dump(mode="json"):
                raise service.AuthoringBoundaryError(
                    "detail epoch parent already has another child"
                )
        else:
            service.publish(link, child)
        if not (root / receipt).exists():
            if (
                len(list((root / "authoring_policy/decisions").glob("*.json")))
                != model.history.ledger_sequence
            ):
                raise service.AuthoringBoundaryError("unactivated detail epoch has reservations")
            service.publish(
                root / receipt,
                DetailEpochActivationV02(
                    proposal=child,
                    parent_proposal=model.parent_proposal,
                    parent_activation=model.parent_activation,
                    ledger_head_sha256=model.history.ledger_head_sha256,
                    source_sha256=model.proposed_source_sha256,
                    activated_at=service.now(),
                ),
            )
        _activation(root, model)
        return child


def authorize_source(root, mandate):
    """Allow only the explicit verified new source over the unchanged original mandate."""
    current = active_context(root)
    return (
        current is not None
        and current.model.mandate == service.artifact(root, root / "authoring_policy/mandate.json")
        and (
            current.validation_source
            if not current.validated and current.validation_source
            else effective_source(root, current.model)
        )
        == service.source_digest()
    )


def require_operation(root, workflow_id, role=None):
    """Exclude all prior operations and cancelled/failed current workflows from new reserves."""
    current = active_context(root)
    if (
        current is None
        or not current.validated
        or current.workflow_id != workflow_id
        or role not in {None, current.role}
    ):
        raise service.AuthoringBoundaryError("detail epoch operation scope differs")
    if current.model.schema_version == "0.4.0" and current.role not in {"material", "final_qa"}:
        raise service.AuthoringBoundaryError(
            "material-only epoch excludes UV and metadata authoring"
        )
    for i in range(1, current.model.history.ledger_sequence + 1):
        item = service.parse_decision(
            (root / f"authoring_policy/decisions/{i:04d}.json").read_bytes()
        )
        if item.operation_id == workflow_id or item.operation_id.startswith(workflow_id + "."):
            raise service.AuthoringBoundaryError("detail epoch cannot resume historical work")
    if current.model.schema_version == "0.5.0" and current.role not in {
        "structural_detail",
        "material",
        "final_qa",
    }:
        raise service.AuthoringBoundaryError("quality epoch excludes UV-only/metadata authority")
    if current.model.schema_version == "0.5.0" and (
        (current.role == "structural_detail" and current.model.limits.structural_detail == 0)
        or (current.role == "material" and current.model.limits.local_material == 0)
    ):
        raise service.AuthoringBoundaryError("quality role has zero declared allowance")
    if f"workflows/{workflow_id}/state.json" in current.model.history.files:
        raise service.AuthoringBoundaryError("detail epoch cannot resume historical workflow")
    state = root / f"workflows/{workflow_id}/state.json"
    if state.exists():
        status = json.loads(state.read_bytes()).get("status")
        if status == "cancelled":
            raise service.AuthoringBoundaryError("detail epoch workflow is cancelled")
        if status == "failed":
            if current.model.schema_version != "0.5.0" or current.role != "structural_detail":
                raise service.AuthoringBoundaryError("detail epoch workflow is failed")
            from .detail_epoch_native_checkpoint import (
                native_stage_path,
                validated_native_stage_repair,
            )

            if (root / native_stage_path(current.model)).exists():
                from ..auto_revision.native_stage_recovery import validate_native_stage_checkpoint

                repair = validated_native_stage_repair(root, current.model, workflow_id)
                validate_native_stage_checkpoint(
                    root, workflow_id, repair.trial_id, allow_running_attempt=True
                )
            else:
                from ..auto_revision.pre_native_recovery import validate_pre_native_trial
                from .detail_epoch_prenative_repair import validated_pre_native_repair

                repair = validated_pre_native_repair(root, current.model, workflow_id)
                validate_pre_native_trial(
                    root,
                    workflow_id,
                    repair.trial_id,
                    repair.input_fingerprint,
                    service.verify_artifact(root, repair.revision_plan),
                )


@contextmanager
def bindrequire(root, workflow_id, role):
    """Narrow a planning context before pricing or reserving work."""
    current = active_context(root)
    if current.workflow_id not in {None, workflow_id} or current.role not in {None, role}:
        raise service.AuthoringBoundaryError("detail epoch binding changed")
    previous = current.workflow_id, current.role
    current.workflow_id, current.role = workflow_id, role
    try:
        require_operation(root, workflow_id, role)
        yield
    finally:
        current.workflow_id, current.role = previous


def effective_limits(root, mandate):
    """Keep prior consumed totals and add only this epoch's own finite counter budget."""
    model = active_context(root).model
    added = model.limits.resources.model_dump() | dict(
        initial_versions=0,
        structural_revisions=model.limits.structural_detail,
        local_material_revisions=model.limits.local_material,
        total_versions=model.limits.uv_authoring
        + model.limits.local_material
        + model.limits.structural_detail,
        strategy_switches=model.limits.strategy_switches,
        camera_changes=0,
        technical_retries=0,
        uv_authoring=model.limits.uv_authoring,
    )
    from .detail_epoch_native_checkpoint import (
        DetailEpochSourceRepairV04,
        native_stage_path,
        validate_native_stage_repair,
    )

    path = root / native_stage_path(model)
    if path.exists():
        repair = DetailEpochSourceRepairV04.model_validate_json(path.read_bytes())
        validate_native_stage_repair(root, model, repair)
        added["inventory"] += 1
        added["native_calls"] += 1
    return {
        name: model.history.reserved_usage.get(name, 0) + count for name, count in added.items()
    }


def valid_source(root, mandate, decision):
    """Preserve every inherited decision byte and require exact V05 epoch binding for new work."""
    model = active_context(root).model
    if decision.sequence <= model.history.ledger_sequence:
        name = f"authoring_policy/decisions/{decision.sequence:04d}.json"
        return service.sha256_file(root / name) == model.history.files[name].sha256
    from .detail_epoch_source_repair import decision_source

    return (
        isinstance(decision, AuthoringDetailEpochDecisionV05)
        and decision.epoch == service.artifact(root, root / epoch_paths(model)[0])
        and decision.source_sha256 == decision_source(root, model, decision.sequence)
    )


def validate_chain(root, items):
    """Reprice exact frozen plans and enforce independent UV/material/metadata quotas."""
    from .source_transition import _plan_cost

    model = active_context(root).model
    bases = {}
    counts = dict(uv_only=0, structural_detail=0, material=0, final_qa=0, appearance_metadata=0)
    suffix = [item for item in items if item.sequence > model.history.ledger_sequence]
    for item in suffix:
        if item.schema_version == "0.8.0":
            from .uv_diagnostic import validate_decision

            diagnostic = validate_decision(root, item)
            if diagnostic.parent_epoch != service.artifact(root, root / epoch_paths(model)[0]):
                raise service.AuthoringBoundaryError("diagnostic is not bound to this predecessor")
            continue
        if not isinstance(item, AuthoringDetailEpochDecisionV05):
            raise service.AuthoringBoundaryError("detail epoch suffix requires V05")
        if item.schema_version == "0.7.0":
            from .detail_epoch_native_checkpoint import validate_topology_decision

            validate_topology_decision(root, model, item)
            if any(
                old.action == "inspect_topology_recovery"
                for old in suffix
                if old.sequence < item.sequence
            ):
                raise service.AuthoringBoundaryError("topology reinspection already charged")
            continue
        expected_version = "0.6.0" if model.schema_version == "0.5.0" else "0.5.0"
        if item.schema_version != expected_version:
            raise service.AuthoringBoundaryError(
                "epoch decision version differs from explicit proposal"
            )
        role = item.epoch_role
        if item.action == ACTIONS[role]:
            if item.operation_id in bases:
                raise service.AuthoringBoundaryError("detail epoch operation repeated")
            if role == "appearance_metadata":
                patch = model.appearance_metadata_append
                if (
                    patch is None
                    or item.cost != AuthoringCostV01()
                    or item.target_sha256 != patch.candidate_modeling_plan.sha256
                    or item.strategy_switch
                ):
                    raise service.AuthoringBoundaryError(
                        "detail epoch metadata exceeds exact append contract"
                    )
            else:
                cost, plan = _plan_cost(root, item.operation_id)
                if (
                    cost != item.cost
                    or service.sha256_file(root / f"workflows/{item.operation_id}/plan.json")
                    != item.target_sha256
                ):
                    raise service.AuthoringBoundaryError("detail epoch frozen native price differs")
                if (
                    plan["intent"]
                    != {
                        "uv_only": "revise_asset",
                        "structural_detail": "revise_asset",
                        "material": "material_authoring",
                        "final_qa": "visual_qa",
                    }[role]
                ):
                    raise service.AuthoringBoundaryError("detail epoch role/intent differs")
            bases[item.operation_id] = role
            counts[role] += 1
        else:
            matches = []
            for workflow, base_role in bases.items():
                if base_role != role or base_role == "appearance_metadata":
                    continue
                _, plan = _plan_cost(root, workflow)
                matches.extend(
                    step
                    for step in plan["steps"]
                    if step.get("approval_gate")
                    and item.operation_id == f"{workflow}.{step['step_id']}"
                )
            expected = "promote" if role in {"uv_only", "structural_detail"} else "routine_gate"
            if (
                len(matches) != 1
                or item.action != expected
                or item.cost != AuthoringCostV01()
                or item.strategy_switch
            ):
                raise service.AuthoringBoundaryError("detail epoch gate is not exactly prepaid")
    if any(
        counts[role] > cap
        for role, cap in dict(
            uv_only=model.limits.uv_authoring,
            structural_detail=model.limits.structural_detail,
            material=model.limits.local_material,
            final_qa=model.limits.final_qa,
            appearance_metadata=int(model.appearance_metadata_append is not None),
        ).items()
    ):
        raise service.AuthoringBoundaryError("detail epoch role allowance exhausted")
    # Independent V08 is charged globally, never consumed from or added to this epoch role cap.
    used = service.usage([item for item in suffix if item.schema_version != "0.8.0"])
    caps = effective_limits(root, None)
    if any(
        used.get(name, 0) > cap - model.history.reserved_usage.get(name, 0)
        for name, cap in caps.items()
    ):
        raise service.AuthoringBoundaryError("detail epoch finite reserve exhausted")


def decision_fields(root, *, operation_id, action, cost, strategy_switch, items):
    """Bind a new decision to one current activated epoch and its exact operation."""
    current = active_context(root)
    if current is None or not current.validated:
        raise service.AuthoringBoundaryError("detail epoch validation has not completed")
    require_operation(root, current.workflow_id, current.role)
    _activation(root, current.model)
    child_link = root / f"authoring_policy/detail_epoch_children/{current.artifact.sha256}.json"
    if child_link.exists():
        raise service.AuthoringBoundaryError("detail epoch has an explicit successor")
    _scene(root, current.model, allow_pending_metadata=current.role == "appearance_metadata")
    if (
        service.source_digest() != effective_source(root, current.model)
        or current.role not in ACTIONS
    ):
        raise service.AuthoringBoundaryError("detail epoch source/role changed")
    if operation_id != current.workflow_id and not operation_id.startswith(
        current.workflow_id + "."
    ):
        raise service.AuthoringBoundaryError("detail epoch operation exceeds scoped workflow")
    if action == "inspect_topology_recovery":
        from .detail_epoch_native_checkpoint import native_stage_path, validated_native_stage_repair

        validated_native_stage_repair(root, current.model, current.workflow_id)
        if (
            operation_id != current.workflow_id + ".topology_reinspection"
            or current.role != "structural_detail"
            or cost != AuthoringCostV01(inventory=1, native_calls=1)
            or strategy_switch
        ):
            raise service.AuthoringBoundaryError(
                "topology recovery exceeds exact single inspection"
            )
        return dict(
            schema_version="0.7.0",
            source_sha256=effective_source(root, current.model),
            epoch=service.artifact(root, root / epoch_paths(current.model)[0]),
            epoch_role=current.role,
            native_stage_repair=service.artifact(root, root / native_stage_path(current.model)),
        )
    return dict(
        schema_version="0.6.0" if current.model.schema_version == "0.5.0" else "0.5.0",
        source_sha256=effective_source(root, current.model),
        epoch=service.artifact(root, root / epoch_paths(current.model)[0]),
        epoch_role=current.role,
    )


def reserve_metadata(root, operation_id, target_sha256, current_source_sha256):
    """Reserve one exact native-zero metadata append without bypassing separate UV/CAS proofs."""
    current = active_context(root)
    if current is None or current.role != "appearance_metadata":
        raise service.AuthoringBoundaryError("explicit metadata epoch role required")
    return service.reserve(
        root,
        operation_id=operation_id,
        action="append_appearance_metadata",
        target_sha256=target_sha256,
        current_source_sha256=current_source_sha256,
        reason="Exact request-authorized appearance metadata append after verified UV promotion",
        cost=AuthoringCostV01(),
    )
