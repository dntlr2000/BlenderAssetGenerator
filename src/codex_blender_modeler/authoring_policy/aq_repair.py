"""Bounded correction of native geometry nonpasses before any canonical adoption."""

import json
from datetime import UTC, datetime

from ..blender_artifacts import stable_json_digest
from .aq import session_mandate
from .models import AuthoringCostV01, AuthoringPolicyDecisionV01
from .service import (
    artifact,
    close,
    contained,
    decisions,
    load_mandate,
    publish,
    reserve,
    verify_artifact,
)

KIND = "authoring_candidate_rejection_v01"


def active_repair(root, plan, state):
    """Rehash the latest unadopted correction marker only for a bound new authoring session."""
    for item in reversed(state.provenance):
        if item.kind == "geometry_candidate_validation_receipt":
            return None
        if item.kind != KIND:
            continue
        if session_mandate(root, plan.session_id) is None:
            raise PermissionError("legacy sessions cannot acquire candidate repair authority")
        from .models import AuthoringArtifactV01

        path = verify_artifact(root, AuthoringArtifactV01(path=item.path, sha256=item.sha256))
        value = json.loads(path.read_bytes())
        for key in ("validation", "controller_result", "reservation", "policy_authorization"):
            verify_artifact(root, AuthoringArtifactV01.model_validate(value[key]))
        return value
    return None


def close_repair(root, plan, state, receipt, *, outcome="succeeded"):
    """Close a correction reservation once; failed native work never refunds its version."""
    value = active_repair(root, plan, state)
    if value is None:
        return
    decision = AuthoringPolicyDecisionV01.model_validate_json(
        contained(root, value["reservation"]["path"]).read_bytes()
    )
    result = root / "authoring_policy/results" / f"{decision.sequence:04d}.json"
    if not result.exists():
        close(root, decision, outcome=outcome, result_sha256=receipt.sha256)


def reject_native_candidate(job_id, session_id, state, authorization_artifact):
    """Preserve a real native mesh nonpass and reserve one complete in-session correction."""
    from ..autonomy.worker import autonomy_session_lock
    from ..autonomy_v2.approval_models import AQV2PolicyDecisionReceipt
    from ..autonomy_v2.approval_policy_service import (
        _validate_policy_receipt_authorization,
        publish_policy_decision_receipt,
    )
    from ..autonomy_v2.candidate_validation_service import (
        _candidate_validation_root,
        _validate_controller_bundle,
        preflight_geometry_candidate_budget_v2,
    )
    from ..autonomy_v2.controller_bridge import _session_bundle
    from ..autonomy_v2.delivery_service import artifact_for_v2, write_immutable_v2_model
    from ..autonomy_v2.models import RootAuthorizationV2
    from ..autonomy_v2.transitions import transition_state

    root, session, plan, budget, current, _ = _session_bundle(job_id, session_id)
    if session_mandate(root, session_id) is None or current != state:
        return None
    bundle = _validate_controller_bundle(root=root, plan=plan, state=state)
    validation_root = _candidate_validation_root(root, plan, bundle.result)
    validation = root / "aq2w" / validation_root.name / "build/validation.json"
    if not validation.is_file() or (validation_root / "receipt.json").exists():
        return None
    report = json.loads(validation.read_bytes())
    if report.get("ok") is not False or not report.get("errors"):
        return None
    authorization = RootAuthorizationV2.model_validate_json(
        contained(root, plan.root_authorization.path).read_bytes()
    )
    used = preflight_geometry_candidate_budget_v2(
        root=root, plan=plan, budget=budget, state=state, authorization=authorization
    )
    price = budget.funding.route_cost("structural_reentry")
    if (
        used.structural_rounds >= budget.structural_rounds
        or used.total_blender_builds + price["materializations"] + price["builds"]
        > budget.total_blender_builds
        or used.canonical_promotions + price["promotions"] > budget.canonical_promotions
        or used.material_rounds + price["closure_runs"] > budget.material_rounds
        or used.total_quality_evaluations + price["qa_runs"] > budget.total_quality_evaluations
    ):
        return None
    marker_path = session / "authoring_rejections" / f"{state.sequence:04d}.json"
    with autonomy_session_lock(root, session, owner_id="authoring-candidate-correction"):
        if _session_bundle(job_id, session_id)[4] != state:
            raise ValueError("candidate state changed before correction reservation")
        if not marker_path.exists():
            previous = active_repair(root, plan, state)
            defect_signature = stable_json_digest(report["errors"])
            switch = previous is not None and previous.get("defect_signature") == defect_signature
            close_repair(
                root, plan, state, artifact(root, validation), outcome="candidate_rejected"
            )
            reservation_args = dict(
                operation_id=f"{session_id}.mesh-repair-{state.sequence}",
                action="revise_structure",
                target_sha256=bundle.result_artifact.sha256,
                current_source_sha256=bundle.result_artifact.sha256,
                reason="Native mesh rejected; complete correction uses the prepaid schedule.",
                cost=AuthoringCostV01(),
                strategy_switch=switch,
            )
            pending = next(
                (
                    item
                    for item in decisions(root, load_mandate(root))
                    if item.operation_id == reservation_args["operation_id"]
                ),
                None,
            )
            if pending is not None:
                # A crash may leave the exact reservation before the immutable marker.
                if any(getattr(pending, key) != value for key, value in reservation_args.items()):
                    raise ValueError("pending mesh repair differs from the exact failed candidate")
                decision = pending
            else:
                decision = reserve(root, **reservation_args)
            publish(
                marker_path,
                {
                    "schema_version": "0.1.0",
                    "contract_kind": KIND,
                    "validation": artifact(root, validation).model_dump(),
                    "controller_result": artifact(
                        root, root / bundle.result_artifact.path
                    ).model_dump(),
                    "policy_authorization": artifact(
                        root, root / authorization_artifact.path
                    ).model_dump(),
                    "source_state_sha256": stable_json_digest(state.model_dump(mode="json")),
                    "reservation": artifact(
                        root, root / "authoring_policy/decisions" / f"{decision.sequence:04d}.json"
                    ).model_dump(),
                    "requires_strategy_switch": switch,
                    "defect_signature": defect_signature,
                    "human_acceptance": False,
                    "canonical_adopted": False,
                },
            )
        marker = json.loads(marker_path.read_bytes())
        if marker["source_state_sha256"] != stable_json_digest(state.model_dump(mode="json")):
            raise ValueError("mesh rejection belongs to another state")
        if (
            marker["policy_authorization"]
            != artifact(root, root / authorization_artifact.path).model_dump()
        ):
            raise ValueError("mesh rejection belongs to another authority")
        for key in ("validation", "controller_result", "reservation", "policy_authorization"):
            from .models import AuthoringArtifactV01

            verify_artifact(root, AuthoringArtifactV01.model_validate(marker[key]))
        # Adopt an exact orphaned rejection receipt; never consume another authorization.
        auth = json.loads((root / authorization_artifact.path).read_bytes())
        receipt_path = (
            session
            / "approval_envelope/decisions"
            / (f"{auth['budget_after']['routine_policy_authorizations']:04d}.json")
        )
        if receipt_path.exists():
            rejected = AQV2PolicyDecisionReceipt.model_validate_json(receipt_path.read_bytes())
            _validate_policy_receipt_authorization(root, rejected, require_current_canonical=True)
            if (
                rejected.outcome != "rejected"
                or rejected.policy_authorization.sha256 != authorization_artifact.sha256
            ):
                raise ValueError("mesh rejection has a conflicting policy consumption")
        else:
            publish_policy_decision_receipt(
                job_id,
                session_id,
                policy_authorization_path=authorization_artifact.path,
                canonical_snapshot_after_path=auth["current_canonical_snapshot"]["path"],
                canonical_snapshot_after_kind=auth["current_canonical_snapshot"]["kind"],
                outcome="rejected",
                decision_reasons=["Native mesh nonpass; same-session correction reserved."],
                allow_disabled_experimental=True,
            )
        evidence = artifact_for_v2(
            root, marker_path, artifact_id=f"mesh-rejection-{state.sequence}", kind=KIND
        )
        next_state = transition_state(
            state,
            event="authoring_candidate_rejected",
            evidence=evidence,
            budget_usage=used,
            created_at=datetime.now(UTC),
            reason="Rejected candidate; continue with the reserved geometry correction.",
        )
        next_artifact = write_immutable_v2_model(
            root, session / "states" / f"{next_state.sequence:04d}.json", next_state
        )
    return {
        "advanced": True,
        "outcome": "candidate_correction_required",
        "state": next_state.model_dump(mode="json"),
        "state_artifact": next_artifact.model_dump(mode="json"),
        "routine_user_approval_wait": False,
    }


def resume_rejection(job_id, session_id, state):
    """Finish a known rejection at its safe boundary without repeating native work."""
    from ..autonomy_v2.approval_models import ApprovalArtifact
    from ..autonomy_v2.controller_bridge import _session_bundle

    root, session, _, _, current, _ = _session_bundle(job_id, session_id)
    path = session / "authoring_rejections" / f"{state.sequence:04d}.json"
    if current != state or session_mandate(root, session_id) is None or not path.is_file():
        return None
    value = json.loads(path.read_bytes())["policy_authorization"]
    authority = root / value["path"]
    return reject_native_candidate(
        job_id,
        session_id,
        state,
        ApprovalArtifact(
            path=value["path"],
            sha256=value["sha256"],
            byte_size=authority.stat().st_size,
            artifact_id=json.loads(authority.read_bytes())["authorization_id"],
            kind="aqv2-routine-policy-authorization",
        ),
    )
