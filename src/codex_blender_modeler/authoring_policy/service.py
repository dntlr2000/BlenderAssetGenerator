"""Single-writer, source-bound authoring reservations and read-only policy status."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from pathlib import Path

from ..blender_artifacts import native_json_bytes, publish_bytes_create_once, stable_json_digest
from ..config import REPO_ROOT
from ..orchestration.locks import _lock_transition_guard
from ..workspace import sha256_file
from .history_validation_phase import scoped_history_validation
from .models import (
    AuthoringArtifactV01,
    AuthoringCostV01,
    AuthoringFindingV01,
    AuthoringLimitsV01,
    AuthoringMandateV01,
    AuthoringOperationResultV01,
    AuthoringPolicyDecisionV01,
    AuthoringPolicyDecisionV02,
    AuthoringPolicyDecisionV03,
)

POLICY_DIRECTORY = "authoring_policy"
ROUTINE_GATES = frozenset({"proxy_geometry", "detailed_geometry", "material_swatches", "qa_review"})
DELIVERY_TOOLS = frozenset(
    {
        "initialize_asset_profile",
        "plan_asset_optimization",
        "preflight_asset",
        "optimize_asset",
        "convert_portable_materials",
        "package_asset",
        "validate_asset_package",
        "export_asset",
        "bake_textures",
        "create_destination_handoff",
    }
)


class AuthoringBoundaryError(PermissionError):
    """Expose a finite budget, integrity or delivery boundary without requesting fake approval."""


def now() -> str:
    """Serialize UTC timestamps in new immutable policy records."""
    return datetime.now(UTC).isoformat()


def source_digest() -> str:
    """Hash executable source, schemas and dependency/configuration definitions."""
    paths = list((REPO_ROOT / "src").rglob("*.py"))
    paths += list((REPO_ROOT / "schemas").glob("*.json"))
    paths += [REPO_ROOT / name for name in ("pyproject.toml", "uv.lock", "cbm.toml")]
    return stable_json_digest(
        {
            path.relative_to(REPO_ROOT).as_posix(): sha256_file(path)
            for path in sorted(paths)
            if path.is_file()
        }
    )


def contained(root: Path, relative: str) -> Path:
    """Reject absolute paths, traversal and links, including linked ancestors."""
    base = root.resolve(strict=True)
    value = Path(relative)
    if value.is_absolute() or ".." in value.parts or not value.parts:
        raise AuthoringBoundaryError("authoring evidence path escapes job")
    path = base / value
    for item in (path, *path.parents):
        if item == base:
            break
        if item.is_symlink() or (hasattr(item, "is_junction") and item.is_junction()):
            raise AuthoringBoundaryError("linked authoring evidence is not permitted")
    if not path.resolve().is_relative_to(base):
        raise AuthoringBoundaryError("authoring evidence path escapes job")
    return path


def publish(path: Path, model) -> None:
    """Publish immutable policy JSON through the existing exclusive host writer."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = model.model_dump(mode="json") if hasattr(model, "model_dump") else model
    publish_bytes_create_once(path, native_json_bytes(payload))


def artifact(root: Path, path: Path) -> AuthoringArtifactV01:
    """Capture exact job-contained evidence, rejecting links before hashing."""
    relative = path.absolute().relative_to(root.resolve()).as_posix()
    checked = contained(root, relative)
    return AuthoringArtifactV01(path=relative, sha256=sha256_file(checked))


def verify_artifact(root: Path, item: AuthoringArtifactV01) -> Path:
    """Rehash evidence instead of trusting a historical receipt's path or digest."""
    path = contained(root, item.path)
    if not path.is_file() or sha256_file(path) != item.sha256:
        raise AuthoringBoundaryError(f"stale authoring evidence: {item.path}")
    return path


def read_verified_artifact(root: Path, item: AuthoringArtifactV01) -> bytes:
    """Return the exact bytes whose hash passed, with unchanged containment/link checks."""
    path = contained(root, item.path)
    if not path.is_file():
        raise AuthoringBoundaryError(f"stale authoring evidence: {item.path}")
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != item.sha256:
        raise AuthoringBoundaryError(f"stale authoring evidence: {item.path}")
    return payload


def select_profile(profile: str, *, request: str, purpose: str, scope: str) -> str:
    """Never mint production authority for an explicit analysis or planning request."""
    if profile not in {"improvement_first_v1", "legacy_interactive"}:
        raise ValueError("unknown authoring policy profile")
    if purpose not in {"production", "analysis", "planning"}:
        raise ValueError("unknown request purpose")
    if not request.strip():
        raise ValueError("an actual nonempty user request is required")
    if purpose != "production" or scope == "analysis_only":
        return "legacy_interactive"
    # An explicit no-execution instruction takes precedence over an API default.
    if re.search(
        r"(?:아직|지금은).*?(?:작업|실행).*?(?:말|않)|분석만|조사만|계획만|"
        r"(?:do not|don't) (?:implement|execute|build)|analysis only|plan only",
        request,
        flags=re.I,
    ):
        return "legacy_interactive"
    # A production default is not authority for a request that only asks for a plan/review.
    planning_request = re.search(
        r"계획(?:을|부터)?\s*(?:세워|수립|정리|제안)|(?:조사|분석|검토)(?:만|해)|"
        r"\b(?:propose|write|prepare)\b.*?\b(?:plan|proposal)\b|"
        r"^(?:please\s+)?(?:plan|analyze|investigate|review)\b",
        request,
        flags=re.I,
    )
    execution_request = re.search(
        r"(?:구현|실행|제작|생성|수정|수행|진행)(?:해\s*(?:줘|주세요)?|하라|하자)"
        r"(?=$|[.!?])|만들(?:어\s*(?:줘|주세요)?|자)(?=$|[.!?])|"
        r"(?:^|[.!?]\s*|\b(?:and|then|also)\s+)(?:please\s+)?"
        r"(?:implement|execute|build|create|generate|modify|fix|perform)\b",
        request,
        flags=re.I,
    )
    if planning_request and not execution_request:
        return "legacy_interactive"
    return profile


def create_mandate(
    root: Path,
    *,
    request: str,
    reference: Path,
    limits: AuthoringLimitsV01 | None = None,
    previous_consumption: dict[str, int] | None = None,
    prior_evidence: list[AuthoringArtifactV01] | None = None,
) -> AuthoringMandateV01:
    """Create one nonreplaceable lifetime mandate; historical work requires explicit anchors."""
    path = contained(root, f"{POLICY_DIRECTORY}/mandate.json")
    if path.exists():
        raise FileExistsError("a job cannot reset or replace its authoring mandate")
    request_digest = hashlib.sha256(request.encode("utf-8")).hexdigest()
    reference_digest = sha256_file(reference)
    for previous in root.parent.glob(f"*/{POLICY_DIRECTORY}/mandate.json"):
        if previous.parent.parent == root:
            continue
        prior = AuthoringMandateV01.model_validate_json(previous.read_bytes())
        if prior.request_sha256 == request_digest and prior.reference.sha256 == reference_digest:
            raise AuthoringBoundaryError(
                "same request/reference already has a lifetime mandate; resume it"
            )
    anchors = prior_evidence or []
    if previous_consumption and not anchors:
        raise ValueError("historical consumption requires exact preserved evidence")
    for item in anchors:
        verify_artifact(root, item)
    result = AuthoringMandateV01(
        job_id=root.name,
        request=request,
        request_sha256=request_digest,
        source_sha256=source_digest(),
        reference=artifact(root, reference),
        limits=limits or AuthoringLimitsV01(),
        previous_consumption=previous_consumption or {},
        prior_evidence=anchors,
        created_at=now(),
    )
    publish(path, result)
    return result


def load_mandate(root: Path) -> AuthoringMandateV01 | None:
    """Treat absent companions as legacy, and reject stale or foreign companions."""
    from .continuation import authorize_source, current_continuation

    current_continuation(root)
    path = contained(root, f"{POLICY_DIRECTORY}/mandate.json")
    if not path.exists():
        return None
    value = AuthoringMandateV01.model_validate_json(path.read_bytes())
    if value.job_id != root.name or (
        value.source_sha256 != source_digest() and not authorize_source(root, value)
    ):
        raise AuthoringBoundaryError("authoring source/job binding changed")
    if value.request_sha256 != hashlib.sha256(value.request.encode("utf-8")).hexdigest():
        raise AuthoringBoundaryError("authoring request digest changed")
    verify_artifact(root, value.reference)
    for item in value.prior_evidence:
        verify_artifact(root, item)
    return value


def parse_decision(raw: bytes) -> AuthoringPolicyDecisionV01 | AuthoringPolicyDecisionV02:
    """Select the declared decision version without migrating historical reservation bytes."""
    import json

    version = json.loads(raw).get("schema_version")
    if version == "0.8.0":
        from .uv_diagnostic import EvaluatedUVDiagnosticDecisionV08

        return EvaluatedUVDiagnosticDecisionV08.model_validate_json(raw)
    if version == "0.7.0":
        from .detail_epoch_runtime import AuthoringTopologyRecoveryDecisionV07

        return AuthoringTopologyRecoveryDecisionV07.model_validate_json(raw)
    if version == "0.6.0":
        from .detail_epoch_runtime import AuthoringQualityEpochDecisionV06

        return AuthoringQualityEpochDecisionV06.model_validate_json(raw)
    if version == "0.5.0":
        from .detail_epoch_runtime import AuthoringDetailEpochDecisionV05

        return AuthoringDetailEpochDecisionV05.model_validate_json(raw)
    if version == "0.4.0":
        from .supplement_runtime import AuthoringSupplementDecisionV04

        return AuthoringSupplementDecisionV04.model_validate_json(raw)
    if version == "0.1.0":
        return AuthoringPolicyDecisionV01.model_validate_json(raw)
    if version == "0.2.0":
        return AuthoringPolicyDecisionV02.model_validate_json(raw)
    if version == "0.3.0":
        return AuthoringPolicyDecisionV03.model_validate_json(raw)
    raise AuthoringBoundaryError("unknown authoring policy decision version")


@scoped_history_validation
def decisions(root: Path, mandate: AuthoringMandateV01) -> list[AuthoringPolicyDecisionV01]:
    """Reconstruct the immutable reservation chain; missing or mixed rounds fail closed."""
    from .continuation import validate_continuation_chain, validate_decision_source

    directory = contained(root, f"{POLICY_DIRECTORY}/decisions")
    result = []
    previous = None
    mandate_hash = sha256_file(root / POLICY_DIRECTORY / "mandate.json")
    seen = set()
    for index, path in enumerate(sorted(directory.glob("*.json")), 1):
        contained(root, path.relative_to(root).as_posix())
        value = parse_decision(path.read_bytes())
        if (
            path.name != f"{index:04d}.json"
            or value.sequence != index
            or value.previous_sha256 != previous
            or value.job_id != root.name
            or value.mandate_sha256 != mandate_hash
            or not validate_decision_source(root, mandate, value)
            or value.operation_id in seen
        ):
            raise AuthoringBoundaryError("authoring reservation chain is inconsistent")
        seen.add(value.operation_id)
        result.append(value)
        previous = sha256_file(path)
    validate_continuation_chain(root, result)
    return result


def usage(items: list[AuthoringPolicyDecisionV01]) -> dict[str, int]:
    """Count all reservations including failed, rejected and interrupted operations."""
    totals = {name: 0 for name in AuthoringCostV01.model_fields}
    totals.update(
        initial_versions=0,
        structural_revisions=0,
        local_material_revisions=0,
        total_versions=0,
        strategy_switches=0,
        camera_changes=0,
        technical_retries=0,
    )
    versions = {
        "author_initial": "initial_versions",
        "revise_structure": "structural_revisions",
        "revise_local_material": "local_material_revisions",
        "change_camera": "local_material_revisions",
    }
    if any(item.schema_version == "0.5.0" for item in items):
        totals["uv_authoring"] = 0
    for item in items:
        if item.schema_version == "0.5.0" and item.action == "author_uv":
            totals["uv_authoring"] += 1
            totals["total_versions"] += 1
        for name, cost in item.cost.model_dump().items():
            totals[name] += cost
        if item.action in versions:
            totals[versions[item.action]] += 1
            totals["total_versions"] += 1
        totals["camera_changes"] += item.action == "change_camera"
        totals["technical_retries"] += item.action == "technical_retry"
        totals["strategy_switches"] += item.strategy_switch
    return totals


def reserve(
    root: Path,
    *,
    operation_id: str,
    action: str,
    target_sha256: str,
    current_source_sha256: str,
    reason: str,
    cost: AuthoringCostV01,
    strategy_switch: bool = False,
) -> AuthoringPolicyDecisionV01:
    """Reserve complete native costs before side effects, without refunds or duplicate work."""
    from .detail_epoch_runtime import ensure_mutation_allowed

    ensure_mutation_allowed(root)
    mandate = load_mandate(root)
    if mandate is None:
        raise AuthoringBoundaryError("historical jobs have no implicit production authority")
    directory = root / POLICY_DIRECTORY
    with _lock_transition_guard(directory / "reservation.lock"):
        items = decisions(root, mandate)
        from .continuation import decision_fields, effective_limits

        extension = decision_fields(
            root,
            operation_id=operation_id,
            action=action,
            cost=cost,
            strategy_switch=strategy_switch,
            items=items,
        )
        existing = next((item for item in items if item.operation_id == operation_id), None)
        if existing is not None:
            if (
                existing.action != action
                or existing.target_sha256 != target_sha256
                or existing.current_source_sha256 != current_source_sha256
                or existing.cost != cost
                or existing.strategy_switch != strategy_switch
            ):
                raise AuthoringBoundaryError("operation ID was reused for different work")
            raise AuthoringBoundaryError("operation already reserved; inspect result or recover")
        previous = (
            sha256_file(directory / "decisions" / f"{len(items):04d}.json") if items else None
        )
        from . import detail_epoch_runtime as epoch
        from .supplement_runtime import (
            AuthoringSupplementDecisionV04,
            active_context,
            validate_chain,
        )

        decision_type = (
            epoch.AuthoringTopologyRecoveryDecisionV07
            if extension.get("schema_version") == "0.7.0"
            else epoch.AuthoringQualityEpochDecisionV06
            if extension.get("schema_version") == "0.6.0"
            else epoch.AuthoringDetailEpochDecisionV05
            if extension.get("schema_version") == "0.5.0"
            else AuthoringSupplementDecisionV04
            if extension.get("schema_version") == "0.4.0"
            else AuthoringPolicyDecisionV03
            if extension.get("schema_version") == "0.3.0"
            else AuthoringPolicyDecisionV02
            if extension
            else AuthoringPolicyDecisionV01
        )
        decision = decision_type(
            job_id=root.name,
            mandate_sha256=sha256_file(directory / "mandate.json"),
            **({"source_sha256": mandate.source_sha256} | extension),
            sequence=len(items) + 1,
            previous_sha256=previous,
            operation_id=operation_id,
            action=action,
            target_sha256=target_sha256,
            current_source_sha256=current_source_sha256,
            reason=reason,
            cost=cost,
            strategy_switch=strategy_switch,
            created_at=now(),
        )
        if strategy_switch and action not in {"revise_structure", "revise_local_material"}:
            raise AuthoringBoundaryError("strategy switch must consume a revision")
        if active_context(root) is not None:
            if action in {"revise_structure", "revise_local_material", "qa"} and (
                current_source_sha256 != sha256_file(root / "analysis/scene_spec.json")
            ):
                raise AuthoringBoundaryError("supplement reservation canonical baseline changed")
            validate_chain(root, [*items, decision])
        if epoch.active_context(root) is not None:
            if action in {
                "author_uv",
                "revise_local_material",
                "qa",
                "append_appearance_metadata",
            } and current_source_sha256 != sha256_file(root / "analysis/scene_spec.json"):
                raise AuthoringBoundaryError("detail epoch reservation baseline changed")
            epoch.validate_chain(root, [*items, decision])
        consumed = usage([*items, decision])
        caps = effective_limits(root, mandate)
        exceeded = [name for name in caps if consumed[name] > caps[name]]
        if exceeded:
            raise AuthoringBoundaryError("authoring budget exhausted: " + ", ".join(exceeded))
        publish(directory / "decisions" / f"{decision.sequence:04d}.json", decision)
        return decision


def close(root: Path, decision: AuthoringPolicyDecisionV01, *, outcome: str, result_sha256: str):
    """Close exactly one reservation while retaining charged costs after every outcome."""
    from .detail_epoch_runtime import ensure_mutation_allowed

    ensure_mutation_allowed(root)
    path = contained(root, f"{POLICY_DIRECTORY}/decisions/{decision.sequence:04d}.json")
    from .detail_epoch_runtime import AuthoringDetailEpochDecisionV05
    from .supplement_runtime import AuthoringSupplementDecisionV04

    if isinstance(
        decision,
        (
            AuthoringPolicyDecisionV02,
            AuthoringPolicyDecisionV03,
            AuthoringSupplementDecisionV04,
            AuthoringDetailEpochDecisionV05,
        ),
    ):
        from .continuation import validate_decision_source

        if not validate_decision_source(root, load_mandate(root), decision):
            raise AuthoringBoundaryError("continuation result requires its exact active authority")
    if parse_decision(path.read_bytes()) != decision:
        raise AuthoringBoundaryError("different decision supplied to close")
    result = AuthoringOperationResultV01(
        decision_sha256=sha256_file(path),
        outcome=outcome,
        result_sha256=result_sha256,
        created_at=now(),
    )
    publish(root / POLICY_DIRECTORY / "results" / f"{decision.sequence:04d}.json", result)
    return result


def route_findings(root: Path, findings: list[AuthoringFindingV01]) -> dict[str, object]:
    """Route visual nonpasses into finite correction without accepting a defective candidate."""
    mandate = load_mandate(root)
    if mandate is None or not findings:
        raise AuthoringBoundaryError("new policy routing requires mandate and actual findings")
    for finding in findings:
        for evidence in finding.evidence:
            verify_artifact(root, evidence)
    latest = findings[-1]
    consumed = usage(decisions(root, mandate))
    if latest.kind in {"integrity", "authority", "recovery_failed"}:
        return {"status": "stopped", "reason": latest.kind, "adopt_candidate": False}
    if latest.kind == "quality_satisfied" and not latest.regression:
        return {
            "status": "waiting_for_delivery_decision",
            "adopt_candidate": True,
            "human_acceptance": False,
        }
    switch = (
        len(findings) >= 2
        and findings[-2].candidate_sha256 != latest.candidate_sha256
        and findings[-2].comparison_conditions_sha256 == latest.comparison_conditions_sha256
        and all(
            not item.improved and item.strategy == latest.strategy and item.defect == latest.defect
            for item in findings[-2:]
        )
    )
    counter = (
        "structural_revisions"
        if latest.kind in {"structural", "mesh_defect"}
        else "local_material_revisions"
    )
    from .supplement_runtime import active_context

    limits = mandate.limits.model_dump(exclude={"resources"})
    from .detail_epoch_runtime import active_context as epoch_context

    if active_context(root) is not None or epoch_context(root) is not None:
        from .continuation import effective_limits

        limits = effective_limits(root, mandate)
        if latest.kind == "camera_assumption":
            return {
                "status": "stopped",
                "reason": "supplement_excludes_camera",
                "adopt_candidate": False,
            }
    if (
        consumed[counter] >= limits[counter]
        or consumed["total_versions"] >= limits["total_versions"]
        or (switch and consumed["strategy_switches"] >= limits["strategy_switches"])
    ):
        return {
            "status": "budget_exhausted",
            "adopt_candidate": False,
            "preserve_best_and_findings": True,
        }
    return {
        "status": "revision_required",
        "route": counter,
        "strategy_switch": switch,
        "camera_change_required": latest.kind == "camera_assumption",
        "adopt_candidate": False,
        "preserve_best": True,
        "explicit_requirement_unchanged": latest.explicit_requirement,
    }


def status(root: Path, *, strategy_switch_required: bool | None = None) -> dict[str, object]:
    """Report paid capacity, requiring a remaining switch only when the current route needs it."""
    mandate = load_mandate(root)
    if mandate is None:
        return {"profile": "legacy_interactive", "authority": "none"}
    items = decisions(root, mandate)
    from .continuation import ROLE_COSTS, effective_limits

    limits = effective_limits(root, mandate)
    used = usage(items)
    remaining = {name: limit - used.get(name, 0) for name, limit in limits.items()}
    if strategy_switch_required is None and remaining["strategy_switches"] < 1:
        from .workflow import continuation

        strategy_switch_required = bool(continuation(root).get("strategy_switch"))
    next_cost = {
        name: sum(cost.model_dump()[name] for cost in ROLE_COSTS.values())
        for name in AuthoringCostV01.model_fields
    }
    pending = []
    for item in items:
        path = contained(root, f"{POLICY_DIRECTORY}/results/{item.sequence:04d}.json")
        if not path.exists():
            pending.append(item.operation_id)
        else:
            value = AuthoringOperationResultV01.model_validate_json(path.read_bytes())
            expected = sha256_file(
                root / POLICY_DIRECTORY / "decisions" / f"{item.sequence:04d}.json"
            )
            if value.decision_sha256 != expected:
                raise AuthoringBoundaryError("mixed authoring operation result")
    return {
        "profile": mandate.profile,
        "authority": "actual_user_request_through_qa",
        "human_acceptance": False,
        "used": used,
        "effective_limits": limits,
        "remaining_reservation_capacity": remaining,
        "next_complete_structural_cycle_cost": next_cost,
        "next_complete_structural_cycle_affordable": (
            all(remaining[name] >= count for name, count in next_cost.items())
            and remaining["structural_revisions"] >= 1
            and (not strategy_switch_required or remaining["strategy_switches"] >= 1)
            and remaining["total_versions"] >= 1
        ),
        "previous_consumption": mandate.previous_consumption,
        "pending_operations": pending,
        "status": "technical_recovery" if pending else "continue_authoring",
        "end_boundary": mandate.end_boundary,
    }
