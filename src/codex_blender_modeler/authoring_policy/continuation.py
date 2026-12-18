"""Explicit, finite same-job continuation over an immutable source and reservation prefix."""

from __future__ import annotations

import hashlib
import json
import stat
import zipfile
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from ..blender_artifacts import stable_json_digest
from . import service
from .models import (
    AuthoringArtifactV01,
    AuthoringContinuationV01,
    AuthoringCostV01,
    AuthoringMandateV01,
    AuthoringPolicyDecisionV01,
    AuthoringPolicyDecisionV02,
    AuthoringSourceTransitionV02,
    AuthoringSourceValidationV01,
    parse_authoring_continuation,
)

CONTINUATION_PATH = "authoring_policy/continuation.json"
ROLE_COSTS = {
    "materialize": AuthoringCostV01(materialize=1, native_calls=1),
    "revision": AuthoringCostV01(
        build=4,
        inventory=4,
        qa_sets=2,
        qa_evaluations=2,
        diagnostic_images=8,
        promotion=1,
        native_calls=16,
    ),
    "final_qa": AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1),
}
ROLE_ACTIONS = {"materialize": "materialize", "revision": "revise_structure", "final_qa": "qa"}


@dataclass
class _Context:
    """Keep authority task-local and narrow it to one exact workflow before reserving."""

    root: Path
    artifact: AuthoringArtifactV01
    model: AuthoringContinuationV01
    workflow_id: str | None
    role: str | None


_ACTIVE: ContextVar[_Context | None] = ContextVar("authoring_continuation", default=None)


def _context(root: Path) -> _Context | None:
    """Reject cross-job reuse of an active context instead of silently falling back."""
    current = _ACTIVE.get()
    if current is not None and current.root != root.resolve():
        raise service.AuthoringBoundaryError("continuation context belongs to another job")
    return current


def _snapshot_digest(path: Path) -> str:
    """Reconstruct the original runtime digest from contained ZIP bytes without extraction."""
    files = {}
    seen = set()
    with zipfile.ZipFile(path) as archive:
        for item in archive.infolist():
            name = item.filename.rstrip("/")
            parts = PurePosixPath(name).parts
            if (
                not name
                or "\\" in name
                or ":" in name
                or name.startswith("/")
                or any(part in {"", ".", ".."} for part in name.split("/"))
                or name.casefold() in seen
                or stat.S_ISLNK(item.external_attr >> 16)
            ):
                raise service.AuthoringBoundaryError("unsafe or duplicate source snapshot entry")
            seen.add(name.casefold())
            selected = (
                name.startswith("src/")
                and name.endswith(".py")
                or len(parts) == 2
                and parts[0] == "schemas"
                and name.endswith(".json")
                or name in {"pyproject.toml", "uv.lock", "cbm.toml"}
            )
            if selected and not item.is_dir():
                files[name] = hashlib.sha256(archive.read(item)).hexdigest()
    if not {"pyproject.toml", "uv.lock", "cbm.toml"}.issubset(files) or not any(
        name.startswith("src/") for name in files
    ):
        raise service.AuthoringBoundaryError("source snapshot is incomplete")
    return stable_json_digest(files)


def _validate(root: Path, artifact: AuthoringArtifactV01) -> AuthoringContinuationV01:
    """Rehash authority, baseline, source proof and the complete historical ledger prefix."""
    path = service.verify_artifact(root, artifact)
    model = parse_authoring_continuation(path.read_bytes())
    if model.job_id != root.name or model.source_after != service.source_digest():
        raise service.AuthoringBoundaryError("continuation job/current source differs")
    if (
        service.select_profile(
            "improvement_first_v1",
            request=model.request,
            purpose="production",
            scope="geometry_only",
        )
        != "improvement_first_v1"
    ):
        raise service.AuthoringBoundaryError("continuation requires an actual production request")
    if model.mandate.path != "authoring_policy/mandate.json":
        raise service.AuthoringBoundaryError(
            "continuation must retain the canonical original mandate"
        )
    mandate = AuthoringMandateV01.model_validate_json(
        service.verify_artifact(root, model.mandate).read_bytes()
    )
    if mandate.source_sha256 != model.source_before or mandate.reference != model.reference:
        raise service.AuthoringBoundaryError("continuation original source/reference differs")
    if isinstance(model, AuthoringSourceTransitionV02) and (
        model.request != mandate.request or model.request_sha256 != mandate.request_sha256
    ):
        raise service.AuthoringBoundaryError(
            "source repair must retain the actual original request"
        )
    service.verify_artifact(root, model.reference)
    if model.baseline_scene.path == "analysis/scene_spec.json":
        raise service.AuthoringBoundaryError("continuation baseline must be an immutable snapshot")
    baseline = service.verify_artifact(root, model.baseline_scene)
    from ..models import SceneSpec
    from ..orchestration.revision_payloads import geometry_dependency_hashes

    scene = SceneSpec.model_validate_json(baseline.read_bytes())
    if (
        scene.job_id != root.name
        or geometry_dependency_hashes(root, scene) != model.baseline_dependencies
    ):
        raise service.AuthoringBoundaryError("continuation baseline geometry dependencies differ")
    verification = AuthoringSourceValidationV01.model_validate_json(
        service.verify_artifact(root, model.validation).read_bytes()
    )
    if (verification.source_before, verification.source_after) != (
        model.source_before,
        model.source_after,
    ):
        raise service.AuthoringBoundaryError("continuation validation source binding differs")
    archive = service.verify_artifact(root, verification.previous_source_snapshot)
    if _snapshot_digest(archive) != model.source_before:
        raise service.AuthoringBoundaryError("archived runtime differs from the original source")
    for item in verification.evidence:
        service.verify_artifact(root, item)
    prefix = []
    previous = None
    for sequence in range(1, model.ledger_sequence + 1):
        item_path = service.contained(root, f"authoring_policy/decisions/{sequence:04d}.json")
        item = AuthoringPolicyDecisionV01.model_validate_json(item_path.read_bytes())
        if (
            item.sequence != sequence
            or item.previous_sha256 != previous
            or item.job_id != root.name
            or item.mandate_sha256 != model.mandate.sha256
            or item.source_sha256 != model.source_before
        ):
            raise service.AuthoringBoundaryError(
                "continuation historical reservation chain differs"
            )
        prefix.append(item)
        previous = service.sha256_file(item_path)
    if previous != model.ledger_head_sha256 or service.usage(prefix) != model.prior_usage:
        raise service.AuthoringBoundaryError("continuation historical consumption/prefix differs")
    singleton = service.contained(root, CONTINUATION_PATH)
    if singleton.exists() and singleton.read_bytes() != path.read_bytes():
        raise service.AuthoringBoundaryError("another continuation already owns this job")
    suffix = sorted((root / "authoring_policy/decisions").glob("*.json"))[model.ledger_sequence :]
    if suffix and not singleton.exists():
        raise service.AuthoringBoundaryError("unactivated continuation has later reservations")
    return model


@contextmanager
def continuation_context(root: Path, artifact: AuthoringArtifactV01, workflow_id=None, role=None):
    """Permit explicit validated source transition only within this lexical host operation."""
    model = _validate(root, artifact)
    permitted_roles = (
        {"revision", "material", "final_qa"}
        if isinstance(model, AuthoringSourceTransitionV02)
        else ROLE_COSTS
    )
    if role is not None and role not in permitted_roles:
        raise service.AuthoringBoundaryError("unknown continuation operation role")
    existing = _context(root)
    if existing is not None and (
        existing.artifact.sha256 != artifact.sha256
        or existing.workflow_id is not None
        and existing.workflow_id != workflow_id
        or existing.role is not None
        and existing.role != role
    ):
        raise service.AuthoringBoundaryError("nested continuation widens its operation")
    token = _ACTIVE.set(_Context(root.resolve(), artifact, model, workflow_id, role))
    try:
        yield model
    finally:
        _ACTIVE.reset(token)


def current_continuation(root: Path) -> AuthoringContinuationV01 | None:
    """Expose only the already validated explicit context, never discover authority on disk."""
    current = _context(root)
    return current.model if current else None


def authorize_source(root: Path, mandate: AuthoringMandateV01) -> bool:
    """Allow exactly the declared runtime transition while keeping the old mandate immutable."""

    from . import detail_epoch_runtime as epoch

    if epoch.active_context(root) is not None:
        return epoch.authorize_source(root, mandate)

    from . import supplement_runtime

    if supplement_runtime.active_context(root) is not None:
        return supplement_runtime.authorize_source(root, mandate)
    current = _context(root)
    if current is None:
        return False
    service.verify_artifact(root, current.artifact)
    return (
        current.model.source_before == mandate.source_sha256
        and current.model.source_after == service.source_digest()
        and current.model.mandate.sha256
        == service.sha256_file(root / "authoring_policy/mandate.json")
    )


def activate_continuation(root: Path) -> AuthoringArtifactV01:
    """Publish one exact singleton or recover its identical interrupted activation."""

    from . import detail_epoch_runtime as epoch

    if epoch.active_context(root) is not None:
        return epoch.activate(root)

    from . import supplement_runtime

    if supplement_runtime.active_context(root) is not None:
        return supplement_runtime.activate(root)
    current = _context(root)
    if current is None:
        raise service.AuthoringBoundaryError("continuation activation requires explicit context")
    if isinstance(current.model, AuthoringSourceTransitionV02):
        from .source_transition import activate

        return activate(root, current)
    from ..orchestration.locks import _lock_transition_guard

    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        _validate(root, current.artifact)
        mandate = AuthoringMandateV01.model_validate_json(
            service.verify_artifact(root, current.model.mandate).read_bytes()
        )
        caps = effective_limits(root, mandate)
        additional = {
            name: sum(cost.model_dump()[name] for cost in ROLE_COSTS.values())
            for name in AuthoringCostV01.model_fields
        } | {"structural_revisions": 1, "total_versions": 1, "strategy_switches": 1}
        if any(
            current.model.prior_usage[name] + count > caps[name]
            for name, count in additional.items()
        ):
            raise service.AuthoringBoundaryError(
                "continuation cannot fund its complete finite cycle"
            )
        path = service.contained(root, CONTINUATION_PATH)
        raw = service.verify_artifact(root, current.artifact).read_bytes()
        if path.exists():
            if path.read_bytes() != raw:
                raise service.AuthoringBoundaryError("continuation activation identity differs")
        else:
            if (
                service.sha256_file(root / "analysis/scene_spec.json")
                != current.model.baseline_scene.sha256
            ):
                raise service.AuthoringBoundaryError(
                    "continuation baseline changed before activation"
                )
            from ..blender_artifacts import publish_bytes_create_once

            publish_bytes_create_once(path, raw)
    return service.artifact(root, path)


def effective_limits(root: Path, mandate: AuthoringMandateV01) -> dict[str, int]:
    """Add only the approved QA/diagnostic delta without changing other lifetime ceilings."""

    from . import detail_epoch_runtime as epoch

    if epoch.active_context(root) is not None:
        return epoch.effective_limits(root, mandate)

    from . import supplement_runtime

    if supplement_runtime.active_context(root) is not None:
        return supplement_runtime.effective_limits(root, mandate)
    caps = mandate.limits.model_dump(exclude={"resources"}) | mandate.limits.resources.model_dump()
    model = current_continuation(root)
    if model is not None:
        for name, amount in model.resource_delta.model_dump().items():
            caps[name] += amount
    return caps


def validate_decision_source(root: Path, mandate, decision) -> bool:
    """Validate the unchanged v1 prefix or the exact explicit v2 continuation suffix."""

    if decision.schema_version == "0.8.0":
        from .uv_diagnostic import validate_decision

        validate_decision(root, decision)
        return decision.mandate_sha256 == service.sha256_file(
            root / "authoring_policy/mandate.json"
        )

    from . import detail_epoch_runtime as epoch

    if epoch.active_context(root) is not None:
        return epoch.valid_source(root, mandate, decision)

    from . import supplement_runtime

    if supplement_runtime.active_context(root) is not None:
        return supplement_runtime.valid_source(root, mandate, decision)
    model = current_continuation(root)
    if isinstance(model, AuthoringSourceTransitionV02):
        from .source_transition import valid_source

        return valid_source(root, model, mandate, decision)
    if isinstance(decision, AuthoringPolicyDecisionV02):
        if model is None:
            return False
        path = service.contained(root, CONTINUATION_PATH)
        return (
            path.is_file()
            and decision.sequence > model.ledger_sequence
            and decision.source_sha256 == model.source_after
            and decision.continuation == service.artifact(root, path)
        )
    return decision.source_sha256 == mandate.source_sha256 and (
        model is None or decision.sequence <= model.ledger_sequence
    )


def validate_continuation_chain(root: Path, items) -> None:
    """Reject modified role costs or repeated roles anywhere in the immutable v2 suffix."""

    from . import detail_epoch_runtime as epoch

    if epoch.active_context(root) is not None:
        return epoch.validate_chain(root, items)

    from . import supplement_runtime

    if supplement_runtime.active_context(root) is not None:
        return supplement_runtime.validate_chain(root, items)
    model = current_continuation(root)
    if model is None:
        return
    if isinstance(model, AuthoringSourceTransitionV02):
        from .source_transition import validate_chain

        return validate_chain(root, model, items)
    bases = {}
    for decision in items:
        if decision.sequence <= model.ledger_sequence:
            continue
        if not isinstance(decision, AuthoringPolicyDecisionV02):
            raise service.AuthoringBoundaryError(
                "continuation suffix requires version 0.2 decisions"
            )
        role = decision.continuation_role
        if decision.action == ROLE_ACTIONS[role]:
            if (
                role in bases
                or decision.cost != ROLE_COSTS[role]
                or decision.strategy_switch != (role == "revision")
                or role in {"materialize", "revision"}
                and decision.current_source_sha256 != model.baseline_scene.sha256
            ):
                raise service.AuthoringBoundaryError(
                    "continuation role history was altered or duplicated"
                )
            bases[role] = decision.operation_id
        else:
            gate = "revision.promotion_approval" if role == "revision" else "qa.review"
            action = "promote" if role == "revision" else "routine_gate"
            if (
                role not in {"revision", "final_qa"}
                or role not in bases
                or decision.action != action
                or decision.operation_id != f"{bases[role]}.{gate}"
                or decision.cost != AuthoringCostV01()
                or decision.strategy_switch
            ):
                raise service.AuthoringBoundaryError(
                    "continuation gate history exceeds its prepaid role"
                )


def require_continuation_operation(root: Path, workflow_id: str, role: str | None = None) -> None:
    """Block old or unrelated pending operations even while historical evidence is readable."""

    from . import detail_epoch_runtime as epoch

    if epoch.active_context(root) is not None:
        return epoch.require_operation(root, workflow_id, role)

    from . import supplement_runtime

    if supplement_runtime.active_context(root) is not None:
        return supplement_runtime.require_operation(root, workflow_id, role)
    current = _context(root)
    if current is None:
        return
    if current.workflow_id != workflow_id or role is not None and current.role != role:
        raise service.AuthoringBoundaryError("continuation operation is outside its exact context")
    for path in (root / "authoring_policy/decisions").glob("*.json"):
        decision = service.parse_decision(path.read_bytes())
        if (
            decision.operation_id == workflow_id
            and decision.sequence <= current.model.ledger_sequence
        ):
            raise service.AuthoringBoundaryError(
                "continuation cannot execute a historical operation"
            )


@contextmanager
def bindrequire(root: Path, workflow_id: str, role: str):
    """Narrow a planning context to the exact role and workflow before binding its reservation."""

    from . import detail_epoch_runtime as epoch

    if epoch.active_context(root) is not None:
        with epoch.bindrequire(root, workflow_id, role):
            yield
        return

    from . import supplement_runtime

    if supplement_runtime.active_context(root) is not None:
        with supplement_runtime.bindrequire(root, workflow_id, role):
            yield
        return
    current = _context(root)
    if current is None:
        yield
        return
    if current.workflow_id not in {None, workflow_id} or current.role not in {None, role}:
        raise service.AuthoringBoundaryError("continuation workflow binding differs")
    previous = (current.workflow_id, current.role)
    current.workflow_id, current.role = workflow_id, role
    try:
        yield
    finally:
        current.workflow_id, current.role = previous


def guard_existing_workflow(root: Path, request, plan) -> None:
    """Revalidate a persisted request without activating or rewriting any authority."""

    from . import detail_epoch_runtime as epoch

    if epoch.active_context(root) is not None:
        from .detail_epoch_workflow import guard_existing_workflow as guard

        return guard(root, request, plan)

    from . import supplement_runtime

    if supplement_runtime.active_context(root) is not None:
        from .supplement_workflow import guard_existing_workflow as supplement_guard

        return supplement_guard(root, request, plan)
    current = _context(root)
    reference = getattr(request, "authoring_continuation", None)
    if current is None:
        if reference is not None:
            raise service.AuthoringBoundaryError("continuation workflow requires explicit context")
        return
    if reference is None or reference.sha256 != current.artifact.sha256:
        raise service.AuthoringBoundaryError(
            "continuation request artifact is missing or different"
        )
    service.verify_artifact(
        root, AuthoringArtifactV01(path=reference.path, sha256=reference.sha256)
    )
    if isinstance(current.model, AuthoringSourceTransitionV02):
        from .source_transition import guard

        return guard(root, current, request, plan)
    role = (
        "revision"
        if plan.intent == "revise_asset"
        else "final_qa"
        if plan.intent == "visual_qa"
        else None
    )
    if (
        role is None
        or current.role not in {None, role}
        or request.execution_policy != "standard"
        or request.delivery_scope != "preview_only"
        or role == "revision"
        and request.revision_strategy != "candidate_review"
    ):
        raise service.AuthoringBoundaryError(
            "continuation workflow exceeds its structural/QA scope"
        )
    if current.workflow_id not in {None, plan.workflow_id}:
        raise service.AuthoringBoundaryError("continuation workflow identity differs")
    if current.workflow_id is not None:
        require_continuation_operation(root, plan.workflow_id, role)


def guard_workflow_scope(root: Path, request, plan) -> None:
    """Admit only a new exact bound workflow and activate its create-once authority."""

    from . import detail_epoch_runtime as epoch

    if epoch.active_context(root) is not None:
        from .detail_epoch_workflow import guard_workflow_scope as guard

        return guard(root, request, plan)

    from . import supplement_runtime

    if supplement_runtime.active_context(root) is not None:
        from .supplement_workflow import guard_workflow_scope as supplement_guard

        return supplement_guard(root, request, plan)
    guard_existing_workflow(root, request, plan)
    current = _context(root)
    if current is None:
        return
    current.workflow_id = plan.workflow_id
    current.role = (
        "material"
        if plan.intent == "material_authoring"
        and isinstance(current.model, AuthoringSourceTransitionV02)
        else "revision"
        if plan.intent == "revise_asset"
        else "final_qa"
    )
    require_continuation_operation(root, plan.workflow_id, current.role)
    activate_continuation(root)


def _require_promoted_revision(root: Path, suffix) -> None:
    """Allow final QA only for the exact successfully promoted sole continuation candidate."""
    revisions = [item for item in suffix if item.action == "revise_structure"]
    if len(revisions) != 1:
        raise service.AuthoringBoundaryError("final QA requires the sole continuation revision")
    revision = revisions[0]
    workflow = root / "workflows" / revision.operation_id
    state = json.loads(
        service.contained(root, f"workflows/{revision.operation_id}/state.json").read_bytes()
    )
    result_path = service.contained(root, f"authoring_policy/results/{revision.sequence:04d}.json")
    if not result_path.is_file():
        raise service.AuthoringBoundaryError("final QA requires a completed revision reservation")
    result = json.loads(result_path.read_bytes())
    if (
        state.get("status") != "completed"
        or result.get("outcome") != "succeeded"
        or result.get("decision_sha256")
        != service.sha256_file(root / f"authoring_policy/decisions/{revision.sequence:04d}.json")
    ):
        raise service.AuthoringBoundaryError("final QA cannot follow a failed or rejected revision")
    plan = json.loads((workflow / "plan.json").read_bytes())
    if service.sha256_file(workflow / "plan.json") != revision.target_sha256:
        raise service.AuthoringBoundaryError("final QA revision plan changed")
    step = next(
        (item for item in plan["steps"] if item.get("tool_name") == "promote_candidate_revision"),
        None,
    )
    if step is None:
        raise service.AuthoringBoundaryError("final QA requires the paired promotion path")
    trial = service.contained(root, f"qa/candidate_reviews/{step['parameters']['trial_id']}")
    receipt_path = service.contained(
        root, (trial / "promotion_receipt.json").relative_to(root).as_posix()
    )
    receipt = json.loads(receipt_path.read_bytes())
    decision_path = service.contained(
        root, (trial / "decision_manifest.json").relative_to(root).as_posix()
    )
    candidate = json.loads(decision_path.read_bytes())
    policy_ref = AuthoringArtifactV01.model_validate(receipt.get("policy_decision"))
    authority = service.parse_decision(service.verify_artifact(root, policy_ref).read_bytes())
    if (
        receipt.get("status") != "promoted"
        or receipt.get("workflow_id") != revision.operation_id
        or receipt.get("decision_sha256") != service.sha256_file(decision_path)
        or receipt.get("final_canonical_sha256") != candidate["candidate_scene_spec"]["sha256"]
        or receipt.get("final_canonical_sha256")
        != service.sha256_file(root / "analysis/scene_spec.json")
        or not isinstance(authority, AuthoringPolicyDecisionV02)
        or authority.operation_id != f"{revision.operation_id}.revision.promotion_approval"
        or authority.action != "promote"
        or authority.continuation != revision.continuation
        or authority not in suffix
        or policy_ref.path != f"authoring_policy/decisions/{authority.sequence:04d}.json"
    ):
        raise service.AuthoringBoundaryError("final QA promoted source or authority differs")
    gate_result = json.loads(
        service.contained(
            root, f"authoring_policy/results/{authority.sequence:04d}.json"
        ).read_bytes()
    )
    if (
        gate_result.get("outcome") != "succeeded"
        or gate_result.get("decision_sha256") != policy_ref.sha256
    ):
        raise service.AuthoringBoundaryError(
            "final QA promotion authority did not complete successfully"
        )


def decision_fields(root: Path, *, operation_id, action, cost, strategy_switch, items) -> dict:
    """Constrain every new decision to one prepaid role and its zero-cost routine gates."""

    from . import detail_epoch_runtime as epoch

    if epoch.active_context(root) is not None:
        return epoch.decision_fields(
            root,
            operation_id=operation_id,
            action=action,
            cost=cost,
            strategy_switch=strategy_switch,
            items=items,
        )

    from . import supplement_runtime

    if supplement_runtime.active_context(root) is not None:
        return supplement_runtime.decision_fields(
            root,
            operation_id=operation_id,
            action=action,
            cost=cost,
            strategy_switch=strategy_switch,
            items=items,
        )
    current = _context(root)
    if current is None:
        return {}
    if isinstance(current.model, AuthoringSourceTransitionV02):
        from .source_transition import fields

        return fields(root, current, operation_id, action, cost, strategy_switch, items)
    role = current.role
    if role not in ROLE_COSTS or current.workflow_id is None:
        raise service.AuthoringBoundaryError(
            "continuation reservation requires an exact operation role"
        )
    require_continuation_operation(root, current.workflow_id, role)
    singleton = service.contained(root, CONTINUATION_PATH)
    if (
        not singleton.is_file()
        or singleton.read_bytes() != service.verify_artifact(root, current.artifact).read_bytes()
    ):
        raise service.AuthoringBoundaryError("continuation is not exactly activated")
    suffix = [item for item in items if item.sequence > current.model.ledger_sequence]
    base_action = ROLE_ACTIONS[role]
    if action == base_action:
        if operation_id != current.workflow_id or cost != ROLE_COSTS[role]:
            raise service.AuthoringBoundaryError("continuation role cost or operation differs")
        if strategy_switch != (role == "revision"):
            raise service.AuthoringBoundaryError(
                "continuation requires the one structural strategy switch"
            )
        if any(item.action == base_action for item in suffix):
            raise service.AuthoringBoundaryError("continuation role was already reserved")
        if (
            role in {"materialize", "revision"}
            and service.sha256_file(root / "analysis/scene_spec.json")
            != current.model.baseline_scene.sha256
        ):
            raise service.AuthoringBoundaryError(
                "continuation baseline changed before candidate preparation"
            )
        if role == "final_qa":
            _require_promoted_revision(root, suffix)
    elif action in {"routine_gate", "promote"} and role in {"revision", "final_qa"}:
        base = next((item for item in suffix if item.operation_id == current.workflow_id), None)
        expected_gate = (
            f"{current.workflow_id}.revision.promotion_approval"
            if role == "revision"
            else f"{current.workflow_id}.qa.review"
        )
        if (
            base is None
            or base.action != base_action
            or operation_id != expected_gate
            or cost != AuthoringCostV01()
            or strategy_switch
            or action != ("promote" if role == "revision" else "routine_gate")
        ):
            raise service.AuthoringBoundaryError(
                "continuation gate is not bound to its prepaid workflow"
            )
    else:
        raise service.AuthoringBoundaryError("continuation does not authorize this action or retry")
    return {
        "source_sha256": current.model.source_after,
        "continuation": service.artifact(root, singleton),
        "continuation_role": role,
    }
