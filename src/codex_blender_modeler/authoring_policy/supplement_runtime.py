"""Explicit one-shot host-policy supplement; legacy authorities remain unchanged."""

from __future__ import annotations

import json
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from ..autonomy_v2.delegation_models import StandardHistoryBindingV01
from ..autonomy_v2.standard_history import validate_standard_binding
from ..blender_artifacts import publish_bytes_create_once
from ..config import get_settings
from ..orchestration.locks import _lock_transition_guard
from . import service
from .models import (
    AuthoringArtifactV01,
    AuthoringCostV01,
    AuthoringPolicyDecisionV01,
    Digest,
    StrictModel,
)
from .supplement import (
    StandardSupplementProposalV01,
    SupplementSourceValidationV01,
    validate_supplement_proposal,
)

SINGLETON = "authoring_policy/supplement.json"
ACTIVATION = "authoring_policy/supplement_activation.json"
SNAPSHOT = "analysis/supplement_v01/history"
ACTIONS = {"revision": "revise_structure", "material": "revise_local_material", "final_qa": "qa"}


class SupplementActivationV01(StrictModel):
    """Actual host activation receipt, distinct from pending proposal and human approval."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    kind: Literal["standard_supplement_activation"] = "standard_supplement_activation"
    proposal: AuthoringArtifactV01
    job_id: str
    source_sha256: Digest
    ledger_head_sha256: Digest
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    human_approval: Literal[False] = False
    activated_at: str


def _require_activation(root, model):
    """Require the exact completed create-once host receipt before authority is usable."""
    receipt = SupplementActivationV01.model_validate_json(
        service.contained(root, ACTIVATION).read_bytes()
    )
    if (
        receipt.proposal != service.artifact(root, root / SINGLETON)
        or receipt.job_id != root.name
        or receipt.source_sha256 != model.proposed_source_sha256
        or receipt.ledger_head_sha256 != model.history.ledger_head_sha256
    ):
        raise service.AuthoringBoundaryError("supplement activation receipt differs")
    from datetime import datetime

    if datetime.fromisoformat(receipt.activated_at).tzinfo is None:
        raise service.AuthoringBoundaryError("supplement activation timestamp lacks timezone")
    return receipt


def _finish_activation(root, model):
    """Finalize a verified interrupted publication without resetting or extending anything."""
    if (root / ACTIVATION).exists():
        return _require_activation(root, model)
    if (
        len(list((root / "authoring_policy/decisions").glob("*.json")))
        != model.history.ledger_sequence
    ):
        raise service.AuthoringBoundaryError("unreceipted supplement already has new reservations")
    receipt = SupplementActivationV01(
        proposal=service.artifact(root, root / SINGLETON),
        job_id=root.name,
        source_sha256=model.proposed_source_sha256,
        ledger_head_sha256=model.history.ledger_head_sha256,
        activated_at=service.now(),
    )
    service.publish(root / ACTIVATION, receipt)
    return _require_activation(root, model)


class AuthoringSupplementDecisionV04(AuthoringPolicyDecisionV01):
    """Append exact supplement authority without changing any previous decision version."""

    schema_version: Literal["0.4.0"] = "0.4.0"
    supplement: AuthoringArtifactV01
    supplement_role: Literal["revision", "material", "final_qa"]
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    human_approval: Literal[False] = False


@dataclass
class SupplementContext:
    """Task-local narrowed operation; no ambient filesystem authority discovery."""

    root: Path
    artifact: AuthoringArtifactV01
    model: StandardSupplementProposalV01
    workflow_id: str | None = None
    role: str | None = None


_ACTIVE = ContextVar("standard_supplement", default=None)


def active_context(root):
    """Reject cross-job reuse of task-local authority."""
    current = _ACTIVE.get()
    if current is not None and current.root != root.resolve():
        raise service.AuthoringBoundaryError("supplement context belongs to another job")
    return current


def _repo(root):
    """Use the actual selected repository, never infer authority from another workspace."""
    return get_settings().repo_root


def _snapshot_binding(root, model):
    """Rebind historical bytes to their preserved activation snapshot without rewriting them."""
    from ..autonomy_v2.delegation_service import exact_artifact

    data = model.history.model_dump(mode="json")
    data["files"] = {
        name: exact_artifact(
            _repo(root), service.contained(root, f"{SNAPSHOT}/{name}"), "standard_history"
        ).model_dump(mode="json")
        for name in model.history.files
    }
    bound = StandardHistoryBindingV01.model_validate_json(json.dumps(data))
    for name, artifact in bound.files.items():
        if artifact.sha256 != model.history.files[name].sha256:
            raise service.AuthoringBoundaryError("supplement history snapshot changed")
    return bound


def _validate_active(root, model, raw, *, allow_pending=False):
    """Validate frozen prefix, immutable originals, and current source after activation."""
    if service.contained(root, SINGLETON).read_bytes() != raw:
        raise service.AuthoringBoundaryError("a different supplement already owns this job")
    if model.proposed_source_sha256 != service.source_digest():
        raise service.AuthoringBoundaryError("supplement runtime changed")
    validation = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, model.source_validation).read_bytes()
    )
    if (validation.source_before, validation.source_after) != (
        model.source_before,
        model.proposed_source_sha256,
    ):
        raise service.AuthoringBoundaryError("supplement validation binding changed")
    for evidence in validation.evidence:
        service.verify_artifact(root, evidence)
    validate_standard_binding(_repo(root), _snapshot_binding(root, model))
    for name, artifact in model.history.files.items():
        if name == "analysis/scene_spec.json" or name.startswith("workflows/"):
            continue
        path = service.contained(root, name)
        if service.sha256_file(path) != artifact.sha256:
            raise service.AuthoringBoundaryError("supplement original evidence changed")
    if (root / ACTIVATION).exists():
        _require_activation(root, model)
    elif (
        not allow_pending
        or len(list((root / "authoring_policy/decisions").glob("*.json")))
        != model.history.ledger_sequence
    ):
        raise service.AuthoringBoundaryError("supplement activation receipt missing")
    # Scene movement is accepted only from exact completed promotions below.
    _validate_current_scene(root, model)


def _validate_current_scene(root, model):
    """Reject changed canonical bytes unless exact successful supplement promotion proves them."""
    actual = service.sha256_file(root / "analysis/scene_spec.json")
    if actual == model.baseline_scene.sha256:
        return
    # Fail closed until the wrapper supplies a completed promotion proof; no baseline relaxation.
    from .supplement_promotion import validate_promoted_scene

    validate_promoted_scene(root, model, actual)


@contextmanager
def supplement_context(root, artifact, workflow_id=None, role=None):
    """Enter exact explicit proposal scope; merely entering never activates or adds budget."""
    from .continuation import current_continuation

    if current_continuation(root) is not None:
        raise service.AuthoringBoundaryError("supplement cannot mix with continuation")
    raw = service.verify_artifact(root, artifact).read_bytes()
    model = StandardSupplementProposalV01.model_validate_json(raw)
    if role not in {None, *ACTIONS} or model.job_id != root.name:
        raise service.AuthoringBoundaryError("supplement role/job differs")
    if service.contained(root, SINGLETON).exists():
        _validate_active(root, model, raw, allow_pending=True)
    else:
        validate_supplement_proposal(_repo(root), root, model)
    previous = active_context(root)
    if previous is not None and (
        previous.artifact.sha256 != artifact.sha256
        or previous.workflow_id not in {None, workflow_id}
        or previous.role not in {None, role}
    ):
        raise service.AuthoringBoundaryError("nested supplement scope widened")
    current = SupplementContext(root.resolve(), artifact, model, workflow_id, role)
    token = _ACTIVE.set(current)
    try:
        yield model
    finally:
        _ACTIVE.reset(token)


def activate(root):
    """Publish a single exact request-bound supplement after snapshot/CAS validation under lock."""
    current = active_context(root)
    if current is None:
        raise service.AuthoringBoundaryError("explicit supplement context required")
    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        raw = service.verify_artifact(root, current.artifact).read_bytes()
        path = service.contained(root, SINGLETON)
        if path.exists():
            _validate_active(root, current.model, raw, allow_pending=True)
            _finish_activation(root, current.model)
            return service.artifact(root, path)
        validate_supplement_proposal(_repo(root), root, current.model)
        for name in current.model.history.files:
            original = service.contained(root, name)
            destination = service.contained(root, f"{SNAPSHOT}/{name}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                if destination.read_bytes() != original.read_bytes():
                    raise service.AuthoringBoundaryError("supplement interrupted snapshot differs")
            else:
                publish_bytes_create_once(destination, original.read_bytes())
        validate_standard_binding(_repo(root), _snapshot_binding(root, current.model))
        # Revalidate baseline and reservations after all snapshot reads before publication.
        validate_supplement_proposal(_repo(root), root, current.model)
        publish_bytes_create_once(path, raw)
        _finish_activation(root, current.model)
        return service.artifact(root, path)


def authorize_source(root, mandate):
    """Keep mandate bytes fixed while permitting only the explicitly bound new source."""
    current = active_context(root)
    return (
        current is not None
        and current.model.mandate == service.artifact(root, root / "authoring_policy/mandate.json")
        and current.model.proposed_source_sha256 == service.source_digest()
    )


def require_operation(root, workflow_id, role=None):
    """Prevent old, foreign, cancelled or failed workflows from drawing new reserves."""
    current = active_context(root)
    if current is None or current.workflow_id != workflow_id or role not in {None, current.role}:
        raise service.AuthoringBoundaryError("supplement operation context differs")
    if f"workflows/{workflow_id}/state.json" in current.model.history.files:
        raise service.AuthoringBoundaryError("supplement cannot resume a historical workflow")
    for i in range(1, current.model.history.ledger_sequence + 1):
        decision = service.parse_decision(
            (root / f"authoring_policy/decisions/{i:04d}.json").read_bytes()
        )
        if decision.operation_id == workflow_id or decision.operation_id.startswith(
            workflow_id + "."
        ):
            raise service.AuthoringBoundaryError("supplement cannot fund a historical operation")
    state = root / f"workflows/{workflow_id}/state.json"
    if state.exists() and json.loads(state.read_bytes()).get("status") in {"cancelled", "failed"}:
        raise service.AuthoringBoundaryError("supplement cannot retry cancelled or failed work")


@contextmanager
def bindrequire(root, workflow_id, role):
    """Temporarily narrow a new planning scope to its exact operation."""
    current = active_context(root)
    if current.workflow_id not in {None, workflow_id} or current.role not in {None, role}:
        raise service.AuthoringBoundaryError("supplement scope differs")
    before = current.workflow_id, current.role
    current.workflow_id, current.role = workflow_id, role
    try:
        require_operation(root, workflow_id, role)
        yield
    finally:
        current.workflow_id, current.role = before


def effective_limits(root, mandate):
    """Cap combined accounting at preserved usage plus this finite supplement, not old residue."""
    model = active_context(root).model
    additions = (
        model.limits.model_dump(exclude={"resources", "final_qa_runs"})
        | model.limits.resources.model_dump()
    )
    return {name: model.history.reserved_usage[name] + count for name, count in additions.items()}


def valid_source(root, mandate, decision):
    """Validate unchanged old prefix or exact V04 suffix linked to the single supplement."""
    model = active_context(root).model
    if decision.sequence <= model.history.ledger_sequence:
        name = f"authoring_policy/decisions/{decision.sequence:04d}.json"
        return service.sha256_file(root / name) == model.history.files[name].sha256
    return (
        isinstance(decision, AuthoringSupplementDecisionV04)
        and decision.supplement == service.artifact(root, root / SINGLETON)
        and decision.source_sha256 == model.proposed_source_sha256
    )


def validate_chain(root, items):
    """Price every operation and gate independently of unused lifetime capacity."""
    from .source_transition import _plan_cost

    model = active_context(root).model
    bases = {}
    counts = dict(revision=0, material=0, final_qa=0)
    suffix = [item for item in items if item.sequence > model.history.ledger_sequence]
    for item in suffix:
        if not isinstance(item, AuthoringSupplementDecisionV04):
            raise service.AuthoringBoundaryError("supplement suffix requires V04")
        role = item.supplement_role
        if item.action == ACTIONS[role]:
            if item.operation_id in bases:
                raise service.AuthoringBoundaryError("supplement workflow reserved twice")
            cost, plan = _plan_cost(root, item.operation_id)
            if (
                cost != item.cost
                or service.sha256_file(root / f"workflows/{item.operation_id}/plan.json")
                != item.target_sha256
            ):
                raise service.AuthoringBoundaryError("supplement native price/plan changed")
            if (
                plan["intent"]
                != {
                    "revision": "revise_asset",
                    "material": "material_authoring",
                    "final_qa": "visual_qa",
                }[role]
            ):
                raise service.AuthoringBoundaryError("supplement intent differs")
            bases[item.operation_id] = role
            counts[role] += 1
        else:
            matches = []
            for workflow, base_role in bases.items():
                _, plan = _plan_cost(root, workflow)
                matches.extend(
                    step
                    for step in plan["steps"]
                    if base_role == role
                    and step.get("approval_gate")
                    and item.operation_id == f"{workflow}.{step['step_id']}"
                )
            expected = "promote" if role == "revision" else "routine_gate"
            if (
                len(matches) != 1
                or item.action != expected
                or item.cost != AuthoringCostV01()
                or item.strategy_switch
            ):
                raise service.AuthoringBoundaryError("supplement gate is not exactly prepaid")
    if (
        counts["revision"] > model.limits.structural_revisions
        or counts["material"] > model.limits.local_material_revisions
        or counts["final_qa"] > 1
    ):
        raise service.AuthoringBoundaryError("supplement role allowance exhausted")
    consumed = service.usage(suffix)
    limits = (
        model.limits.model_dump(exclude={"resources", "final_qa_runs"})
        | model.limits.resources.model_dump()
    )
    if any(consumed[name] > count for name, count in limits.items()):
        raise service.AuthoringBoundaryError("supplement finite reserve exhausted")


def decision_fields(root, *, operation_id, action, cost, strategy_switch, items):
    """Only exact current prepaid workflow actions can append supplemental decisions."""
    current = active_context(root)
    require_operation(root, current.workflow_id, current.role)
    if (
        not (root / SINGLETON).is_file()
        or (root / SINGLETON).read_bytes()
        != service.verify_artifact(root, current.artifact).read_bytes()
    ):
        raise service.AuthoringBoundaryError("supplement not exactly activated")
    _require_activation(root, current.model)
    parent_hash = service.sha256_file(root / SINGLETON)
    if (root / f"authoring_policy/detail_epoch_children/{parent_hash}.json").exists():
        raise service.AuthoringBoundaryError("supplement was superseded by an explicit child epoch")
    if current.model.proposed_source_sha256 != service.source_digest():
        raise service.AuthoringBoundaryError("supplement source changed before reservation")
    _validate_current_scene(root, current.model)
    if current.role not in ACTIONS or (
        operation_id != current.workflow_id
        and not operation_id.startswith(current.workflow_id + ".")
    ):
        raise service.AuthoringBoundaryError("supplement operation outside narrowed scope")
    return dict(
        schema_version="0.4.0",
        source_sha256=current.model.proposed_source_sha256,
        supplement=service.artifact(root, root / SINGLETON),
        supplement_role=current.role,
    )
