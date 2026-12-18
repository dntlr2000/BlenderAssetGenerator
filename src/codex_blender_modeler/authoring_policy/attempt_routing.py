"""Route verified visual attempts by their paid operation rather than SceneSpec metadata."""

import json
from pathlib import Path

from .models import AuthoringArtifactV01
from .revision_intent import load_workflow_intent, validate_observed_intent
from .service import AuthoringBoundaryError, decisions, load_mandate, usage, verify_artifact


def observed_scene(root: Path, operation_id: str, findings):
    """Locate an immutable reviewed candidate, including candidates never promoted."""
    workflow = root / "workflows" / operation_id
    manifest = workflow / "artifacts/authoring/manifest.json"
    if manifest.exists():
        payload = json.loads(manifest.read_bytes())
        reference = AuthoringArtifactV01.model_validate(payload["scene"])
        if any(item.candidate_sha256 == reference.sha256 for item in findings):
            return verify_artifact(root, reference)
    for path in (root / "qa/candidate_reviews").glob("*/decision_manifest.json"):
        value = json.loads(path.read_bytes())
        if value.get("workflow_id") == operation_id:
            reference = AuthoringArtifactV01.model_validate(value["candidate_scene_spec"])
            if any(item.candidate_sha256 == reference.sha256 for item in findings):
                return verify_artifact(root, reference)
    rejection = workflow / "authoring_rejection.json"
    if rejection.exists():
        value = json.loads(rejection.read_bytes())
        for item in value["finding"]["evidence"]:
            if item["sha256"] == value["finding"]["candidate_sha256"] and any(
                finding.candidate_sha256 == item["sha256"] for finding in findings
            ):
                return verify_artifact(root, AuthoringArtifactV01.model_validate(item))
    return None


def attempt_targets(root: Path, operation_id: str, findings) -> tuple[str, ...]:
    """Use explicit correction targets or the initial observed scene's complete semantic scope."""
    intent = load_workflow_intent(root, operation_id)
    if intent is not None and intent.target_ids:
        return tuple(sorted(intent.target_ids))
    scene = observed_scene(root, operation_id, findings)
    if scene is None:
        return ()
    return tuple(sorted(item["id"] for item in json.loads(scene.read_bytes()).get("objects", [])))


def route_operations(root: Path, reviews: list[tuple[str, list]]) -> dict:
    """Count each completed operation once while keeping technical metadata out of stagnation."""
    mandate = load_mandate(root)
    chain = decisions(root, mandate)
    reservations = {item.operation_id: item for item in chain}
    author_actions = {
        "author_initial",
        "author_uv",
        "revise_structure",
        "revise_local_material",
        "change_camera",
    }
    attempts = {}
    source_owners = {}
    latest_operation = None
    latest_findings = None
    for operation_id, findings in sorted(
        reviews, key=lambda item: reservations[item[0]].sequence if item[0] in reservations else -1
    ):
        if operation_id not in reservations:
            raise AuthoringBoundaryError("review has no exact authoring reservation")
        if not findings:
            continue
        scene = observed_scene(root, operation_id, findings)
        intent = load_workflow_intent(root, operation_id)
        if intent is not None and intent.purpose == "technical_metadata" and scene is None:
            raise AuthoringBoundaryError("metadata review lacks its exact immutable scene")
        if not validate_observed_intent(root, operation_id, scene, findings):
            # A verified metadata derivative aliases its previous author without becoming one.
            owner = source_owners.get(intent.baseline_scene.sha256)
            if owner is not None:
                for finding in findings:
                    source_owners[finding.candidate_sha256] = owner
            continue
        latest_operation, latest_findings = operation_id, findings
        if reservations[operation_id].action in author_actions:
            # Geometry and QA within the same authoring operation share its one candidate role.
            attempts[operation_id] = findings
            for finding in findings:
                source_owners[finding.candidate_sha256] = operation_id
            continue
        owners = {source_owners.get(item.candidate_sha256) for item in findings}
        owners.discard(None)
        if not owners:
            # The first actual QA can evaluate an authored candidate whose earlier review was empty.
            for candidate in reversed(chain):
                if (
                    candidate.sequence >= reservations[operation_id].sequence
                    or candidate.action not in author_actions
                ):
                    continue
                candidate_intent = load_workflow_intent(root, candidate.operation_id)
                if (
                    candidate_intent is not None
                    and candidate_intent.purpose == "technical_metadata"
                ):
                    continue
                if observed_scene(root, candidate.operation_id, findings) is not None:
                    owners.add(candidate.operation_id)
                    break
        if len(owners) > 1:
            raise AuthoringBoundaryError("one QA reading mixes distinct authored candidate roles")
        if owners:
            owner = next(iter(owners))
            # Re-reading can govern current routing, but cannot add or erase a completed attempt.
            attempts.setdefault(owner, findings)
            for finding in findings:
                source_owners[finding.candidate_sha256] = owner
    if latest_findings is None:
        return {"status": "continue_authoring", "new_reservation_allowed": True}
    ordered = sorted(attempts, key=lambda key: reservations[key].sequence)
    current = latest_findings
    if any(item.kind == "quality_satisfied" and item.regression for item in current):
        raise AuthoringBoundaryError("regressed finding cannot declare quality_satisfied")
    unresolved = [finding for finding in current if finding.kind != "quality_satisfied"]
    if not unresolved:
        return {
            "status": "waiting_for_delivery_decision",
            "adopt_candidate": True,
            "human_acceptance": False,
            "new_reservation_allowed": False,
        }
    priority = {
        "integrity": 0,
        "authority": 0,
        "recovery_failed": 0,
        "mesh_defect": 1,
        "structural": 2,
    }
    latest = min(unresolved, key=lambda item: priority.get(item.kind, 3))
    from .detail_epoch_runtime import active_context as active_epoch
    from .detail_epoch_runtime import effective_limits as epoch_limits
    from .supplement_runtime import active_context, effective_limits

    if (
        active_context(root) is not None or active_epoch(root) is not None
    ) and latest.kind == "camera_assumption":
        return {
            "status": "stopped",
            "reason": "detail epoch excludes camera"
            if active_epoch(root) is not None
            else "supplement excludes camera",
            "adopt_candidate": False,
        }
    if latest.kind in {"integrity", "authority", "recovery_failed"}:
        return {"status": "stopped", "reason": latest.kind, "adopt_candidate": False}
    latest_owner = source_owners.get(current[0].candidate_sha256)
    targets = attempt_targets(root, latest_owner or latest_operation, current)
    related = []
    for operation_id in ordered:
        other_targets = attempt_targets(root, operation_id, attempts[operation_id])
        if targets != other_targets:
            continue
        matches = [
            item
            for item in attempts[operation_id]
            if item.defect == latest.defect and item.kind == latest.kind
        ]
        if matches:
            related.append((operation_id, matches[-1]))
    switch = len(related) >= 2 and all(
        not item.improved
        and item.strategy == latest.strategy
        and item.comparison_conditions_sha256 == latest.comparison_conditions_sha256
        for _, item in related[-2:]
    )
    consumed = usage(chain)
    counter = (
        "structural_revisions"
        if latest.kind in {"structural", "mesh_defect"}
        else "local_material_revisions"
    )
    # Only the explicitly bound new companion changes correction capacity; old profiles
    # retain their original limits and stagnation history.
    limits = (
        epoch_limits(root, mandate)
        if active_epoch(root) is not None
        else effective_limits(root, mandate)
        if active_context(root) is not None
        else mandate.limits.model_dump()
    )
    exhausted = (
        consumed[counter] >= limits[counter]
        or consumed["total_versions"] >= limits["total_versions"]
        or (switch and consumed["strategy_switches"] >= limits["strategy_switches"])
    )
    return {
        "status": "budget_exhausted" if exhausted else "revision_required",
        "route": counter,
        "defect": latest.defect,
        "kind": latest.kind,
        "strategy": latest.strategy,
        "strategy_switch": switch,
        "camera_change_required": latest.kind == "camera_assumption",
        "adopt_candidate": False,
        "preserve_best_and_findings": True,
        "new_reservation_allowed": not exhausted,
        "evaluated_operation_ids": [operation_id for operation_id, _ in related],
        "latest_observation_operation_id": latest_operation,
        "evaluated_authoring_attempts": [
            {
                "operation_id": operation_id,
                "candidate_role": "initial"
                if reservations[operation_id].action == "author_initial"
                else "candidate",
            }
            for operation_id, _ in related
        ],
    }


def current_operation_route(root: Path, workflow_root: Path, next_route: dict, state=None) -> dict:
    """Permit an exact paid unfinished correction while keeping future capacity separate."""
    from .operation_recovery import validate_current_operation

    decision = validate_current_operation(root, workflow_root, require_pending=False)
    state = (
        state.model_dump(mode="json")
        if state is not None
        else json.loads((workflow_root / "state.json").read_bytes())
    )
    result = root / "authoring_policy/results" / f"{decision.sequence:04d}.json"
    output = dict(next_route)
    output["next_correction"] = dict(next_route)
    output["current_operation_id"] = decision.operation_id
    if next_route.get("status") == "stopped":
        return output
    if state["status"] in {"failed", "blocked", "stale"}:
        closed = json.loads(result.read_bytes()) if result.exists() else None
        if closed is None or closed.get("outcome") != "candidate_rejected":
            output["status"] = "technical_recovery"
        return output
    if (
        not result.exists()
        and state["status"] not in {"completed", "cancelled"}
        and decision.operation_id not in next_route.get("evaluated_operation_ids", [])
    ):
        output["status"] = "continue_authoring"
        output["current_operation_prepaid"] = True
    return output
