"""Additive Standard adapters around the existing workflow and promotion machinery."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from ..auto_revision.candidate_review_models import AuthoringCandidateDecisionV01
from ..auto_revision.uv_candidate import expected_visual_comparison
from ..blender_artifacts import stable_json_digest
from ..workspace import sha256_file
from .models import AuthoringCostV01
from .service import (
    POLICY_DIRECTORY,
    ROUTINE_GATES,
    AuthoringBoundaryError,
    close,
    contained,
    create_mandate,
    load_mandate,
    parse_decision,
    publish,
    reserve,
    route_findings,
)

# Prices describe the existing host calls, not seven passes as seven evaluations.
HOST_COSTS = {
    "create_job": {},
    "analyze_reference": {},
    "generate_pdf_report": {},
    "verify_geometry_prerequisite": {},
    "validate_scene": {"native_calls": 1},
    "build_scene": {"build": 1, "native_calls": 1},
    "render_preview": {"diagnostic_images": 1, "native_calls": 1},
    "inspect_scene": {"inventory": 1, "native_calls": 1},
    "run_visual_qa": {"qa_sets": 1, "qa_evaluations": 1, "native_calls": 1},
    "run_authoring_diagnostics": {"diagnostic_images": 4, "native_calls": 1},
    "material_scaffold": {},
    "material_scaffold_candidate": {},
    "promote_material_contracts": {"promotion": 1},
    "validate_material_contracts": {},
    "validate_material_fidelity": {},
    "inspect_materials": {"inventory": 1, "native_calls": 1},
    "render_material_swatches": {"native_calls": 1},
    "apply_revision_plan": {"promotion": 1},
    "evaluate_candidate_revision": {
        "build": 2,
        "inventory": 2,
        "qa_sets": 2,
        "qa_evaluations": 2,
        "diagnostic_images": 8,
        "native_calls": 10,
    },
    "promote_candidate_revision": {"build": 2, "inventory": 2, "promotion": 1, "native_calls": 6},
}


def adapt_plan(plan, *, analysis_only: bool = False):
    """Select bounded new diagnostics before publication, leaving legacy plans untouched."""
    from ..orchestration.models import WorkflowPlan
    from ..orchestration.planner import _append_qa_flow, _artifact, _bind_artifact_lifecycle, _step

    if analysis_only:
        steps = [step for step in plan.steps if step.phase in {"job", "analysis"}]
        return WorkflowPlan.model_validate_json(
            plan.model_copy(
                update={
                    "steps": steps,
                    "terminal_step_id": steps[-1].step_id,
                }
            ).model_dump_json()
        )
    if plan.intent in {"material_authoring", "revise_asset"} and not any(
        step.tool_name in {"run_visual_qa", "evaluate_candidate_revision"} for step in plan.steps
    ):
        appended = []
        terminal = _append_qa_flow(
            appended, plan.terminal_step_id, run_id=f"v08-{plan.workflow_id[-8:]}-qa"
        )
        plan = plan.model_copy(
            update={
                "steps": [*plan.steps, *_bind_artifact_lifecycle(appended, plan.workflow_id)],
                "terminal_step_id": terminal,
            }
        )
    # Canonical QA verifies current-mode provenance; geometry builds deliberately use
    # scene_spec_only. Preserve that geometry cycle and price the explicit bridge.
    bridged = []
    last_build_mode = None
    for step in plan.steps:
        if step.tool_name == "build_scene":
            last_build_mode = step.parameters.get("material_plan_mode", "current")
        if step.tool_name == "run_visual_qa" and last_build_mode == "scene_spec_only":
            bridge = [
                _step(
                    "qa.current_build",
                    "Build current material-mode scene for QA",
                    "qa",
                    "host",
                    tool="build_scene",
                    depends_on=step.depends_on,
                    parameters={"material_plan_mode": "current"},
                    outputs=[_artifact("qa.current_blend", "blender/scene.blend")],
                ),
                _step(
                    "qa.current_inspect",
                    "Inspect current QA scene",
                    "qa",
                    "host",
                    tool="inspect_scene",
                    depends_on=["qa.current_build"],
                    outputs=[
                        _artifact(
                            "qa.current_inventory",
                            "reports/scene_inventory.json",
                            acceptance="valid_json",
                        )
                    ],
                ),
                _step(
                    "qa.current_validate",
                    "Validate current QA scene",
                    "qa",
                    "host",
                    tool="validate_scene",
                    depends_on=["qa.current_inspect"],
                    outputs=[
                        _artifact(
                            "qa.current_validation", "reports/validation.json", acceptance="json_ok"
                        )
                    ],
                ),
            ]
            bridged.extend(_bind_artifact_lifecycle(bridge, plan.workflow_id))
            step = step.model_copy(update={"depends_on": ["qa.current_validate"]})
            last_build_mode = "current"
        bridged.append(step)
    plan = plan.model_copy(update={"steps": bridged})
    replacements = {}
    steps = []
    for step in plan.steps:
        if step.step_id.startswith("proxy.geometry_multiview") or step.step_id == "qa.diagnostics":
            replacements[step.step_id] = [
                replacements.get(dep, [dep])[0] for dep in step.depends_on
            ]
            continue
        dependencies = [
            replacement for dep in step.depends_on for replacement in replacements.get(dep, [dep])
        ]
        parameters = dict(step.parameters)
        parameters.pop("assembly_sanity_run_id", None)
        parameters.pop("diagnostic_policy", None)
        updated = {"depends_on": dependencies, "parameters": parameters}
        prefix = f"workflows/{plan.workflow_id}/artifacts/authoring"
        if step.step_id == "revision.author":
            updated["instructions"] = [
                "Follow the exact funded revision intent and preserve stable semantic IDs, "
                "assembly relationships and regions already matching the reference.",
                "Describe the target volume, section or fracture and the local geometry delta "
                "that should change it; preserve unrelated camera, material and geometry features.",
                "Use existing parametric recipes or the authorized StructuralGeometryCandidate "
                "to polygon_shell/MeshPayload path for data-only custom mesh changes. "
                "Do not execute arbitrary Blender code or write canonical SceneSpec directly.",
                "Only when an authorized isolated candidate preview exists, inspect it for lost "
                "volumes and unintended long straight boundaries before the paired comparison. "
                "Every preview consumes its budget; a canonical preview is not candidate evidence.",
                "Write only the declared workflow candidate outputs. A strategy name or quad "
                "ratio does not demonstrate reference shape improvement.",
            ]
            if any("exact V05 exterior" in line for line in step.instructions):
                updated["instructions"] = list(step.instructions) + updated["instructions"]
        elif step.tool_name == "run_geometry_multiview_review":
            updated.update(
                tool_name="run_authoring_diagnostics",
                title="Render four bounded neutral geometry views",
                parameters={"output_relative": prefix},
                outputs=[
                    _artifact(
                        "authoring.diagnostics",
                        f"{prefix}/manifest.json",
                        acceptance="valid_json",
                        lifecycle="immutable_run",
                    )
                ],
                instructions=[
                    "Four neutral views are diagnostic; canonical seven-pass QA remains required."
                ],
            )
        elif step.tool_name == "review_geometry_multiview":
            updated.update(
                tool_name="review_authoring_geometry",
                title="Inspect actual geometry views",
                outputs=[
                    _artifact(
                        "authoring.visual_review",
                        f"{prefix}/review.json",
                        acceptance="valid_json",
                        lifecycle="immutable_run",
                    )
                ],
                parameters={"render_manifest": f"{prefix}/manifest.json"},
                instructions=[
                    "Read the exact reference, canonical preview and all four diagnostic images.",
                    "Write AuthoringGeometryReviewV01 with exact source/manifest/reference hashes, "
                    "observations and findings.",
                    "A mesh defect or visual mismatch requires bounded correction; "
                    "never mark human acceptance.",
                    "Preserve inferred dimensions/cameras as hypotheses and "
                    "measured or explicit requirements as constraints.",
                ],
            )
        elif step.step_id == "revision.promotion_approval":
            trial = f"qa/candidate_reviews/{step.parameters['trial_id']}"
            steps.append(
                _step(
                    "revision.visual_reading",
                    "Inspect paired candidate renders",
                    "qa",
                    "agent",
                    tool="review_authoring_candidate",
                    depends_on=dependencies,
                    outputs=[
                        _artifact(
                            "authoring.candidate_visual_review",
                            f"{trial}/visual_review.json",
                            acceptance="valid_json",
                            lifecycle="immutable_run",
                        )
                    ],
                    parameters={"trial_id": str(step.parameters["trial_id"])},
                    instructions=[
                        "Read the exact reference, both actual QA renders "
                        "and all eight neutral views.",
                        "Write AuthoringCandidateVisualReviewV01 "
                        "with concrete paired observations.",
                        "Mark regressed, unchanged or incomparable truthfully; "
                        "a score alone cannot prove improvement.",
                        "Do not classify assistant judgment as human acceptance.",
                    ],
                )
            )
            updated.update(
                outputs=[
                    _artifact(
                        "authoring.policy_decision",
                        f"workflows/{plan.workflow_id}/authoring_gates/{step.step_id}.json",
                        acceptance="valid_json",
                        lifecycle="immutable_run",
                    )
                ],
                depends_on=["revision.visual_reading"],
                title="Validate exact candidate for authoring-policy promotion",
                instructions=[
                    "The host verifies the exact decision and actual paired visual reading; "
                    "routine in-budget promotion does not request human approval.",
                    "A verified nonpass closes this candidate_rejected reservation without "
                    "refund, retains the baseline and findings, and cancels pending promotion.",
                    "Integrity or authority failures remain hard stops. Automatic disposition "
                    "is not human beauty, package or Activation acceptance.",
                ],
            )
        elif step.step_id == "qa.review":
            review_path = f"{prefix}/qa_review.json"
            steps.append(
                _step(
                    "qa.visual_reading",
                    "Inspect actual QA and reference pixels",
                    "qa",
                    "agent",
                    tool="review_authoring_qa",
                    depends_on=dependencies,
                    outputs=[
                        _artifact(
                            "authoring.qa_review",
                            review_path,
                            acceptance="valid_json",
                            lifecycle="immutable_run",
                        )
                    ],
                    instructions=[
                        "Read the reference and actual canonical QA "
                        "beauty, silhouette and wireframe.",
                        "Write AuthoringQAReviewV01 binding request, "
                        "seven-pass manifest and QA report.",
                        "Record source-bound structural/local/material/camera findings "
                        "or quality_satisfied.",
                        "Scores do not prove visual likeness. Preserve the best candidate "
                        "and record regressions.",
                    ],
                )
            )
            updated["depends_on"] = ["qa.visual_reading"]
        steps.append(step.model_copy(update=updated))
    return WorkflowPlan.model_validate_json(
        plan.model_copy(update={"steps": steps}).model_dump_json()
    )


def bind_workflow(root: Path, workflow_root: Path, plan, request, *, new_job: bool) -> None:
    """Freeze complete planned costs before an authoring workflow can run."""
    if new_job:
        create_mandate(
            root,
            request=request.raw_request,
            reference=contained(root, request.primary_reference.path),
        )
    mandate = load_mandate(root)
    if mandate is None:
        return
    if request.execution_policy != "standard" or request.delivery_scope != "preview_only":
        raise AuthoringBoundaryError("production mandate ends before delivery preparation")
    costs = {key: 0 for key in AuthoringCostV01.model_fields}
    for step in plan.steps:
        if step.execution_mode != "host":
            continue
        if step.tool_name not in HOST_COSTS:
            raise AuthoringBoundaryError(f"unpriced authoring tool: {step.tool_name}")
        for name, count in HOST_COSTS[step.tool_name].items():
            costs[name] += count
    from .operation_recovery import recover_workflow_reservation
    from .revision_intent import intent_action, operation_routing_enabled, validate_revision_intent
    from .service import decisions

    corrected = (
        new_job
        or operation_routing_enabled(root)
        or getattr(request, "authoring_revision_intent", None) is not None
    )
    intent = validate_revision_intent(root, request)
    if corrected and plan.intent in {"revise_asset", "material_authoring"} and intent is None:
        raise AuthoringBoundaryError("new authoring correction requires an exact revision intent")
    existing = next(
        (item for item in decisions(root, mandate) if item.operation_id == plan.workflow_id), None
    )
    if existing is not None:
        decision = recover_workflow_reservation(
            root,
            workflow_root,
            plan,
            request,
            action=existing.action,
            cost=AuthoringCostV01(**costs),
            strategy_switch=existing.strategy_switch,
        )
        if (workflow_root / "authoring_binding.json").exists():
            return
    else:
        decision = None
    route = continuation(root)
    from .detail_epoch_routing import route_validated_intent

    route = route_validated_intent(root, intent, route)
    from .continuation import current_continuation
    from .detail_epoch_runtime import active_context as active_epoch
    from .supplement_runtime import active_context

    final_continuation_qa = (
        (current_continuation(root) is not None or active_context(root) is not None
         or active_epoch(root) is not None)
        and plan.intent == "visual_qa"
    )
    final_promoted_qa = (
        decision is None and route.get("status") == "budget_exhausted"
        and not final_continuation_qa
        and final_qa_for_promoted_source(root, plan, AuthoringCostV01(**costs))
    )
    if (
        decision is None and not new_job
        and (
            route.get("status") == "stopped"
            or (route.get("status") == "budget_exhausted"
                and not (final_continuation_qa or final_promoted_qa))
        )
    ):
        raise AuthoringBoundaryError("authoring stopped; preserve best candidate and findings")
    if plan.intent == "new_asset":
        action = "author_initial"
    elif plan.intent == "revise_asset":
        action = (
            "change_camera"
            if route.get("camera_change_required")
            else "revise_local_material"
            if route.get("route") == "local_material_revisions"
            else "revise_structure"
        )
    elif plan.intent == "material_authoring":
        action = "revise_local_material"
    else:
        action = "qa"
    switching = bool(route.get("strategy_switch", False)) and action in {
        "revise_structure",
        "revise_local_material",
    }
    if intent is not None and decision is None:
        action, switching = intent_action(intent, plan, route)
    if action == "change_camera" and request.revision_strategy != "candidate_review":
        raise AuthoringBoundaryError("camera correction requires the paired candidate-review path")
    decision = decision or reserve(
        root,
        operation_id=plan.workflow_id,
        action=action,
        target_sha256=sha256_file(workflow_root / "plan.json"),
        current_source_sha256=(
            sha256_file(root / "analysis/scene_spec.json")
            if (root / "analysis/scene_spec.json").is_file()
            else request.primary_reference.sha256
        ),
        reason="Reserve the exact complete authoring workflow before native execution.",
        cost=AuthoringCostV01(**costs),
        strategy_switch=switching,
    )
    publish(
        workflow_root / "authoring_binding.json",
        {
            "schema_version": "0.1.0",
            "mandate_sha256": sha256_file(root / POLICY_DIRECTORY / "mandate.json"),
            "plan_sha256": sha256_file(workflow_root / "plan.json"),
            "reservation": f"{POLICY_DIRECTORY}/decisions/{decision.sequence:04d}.json",
            "reservation_sha256": sha256_file(
                root / POLICY_DIRECTORY / "decisions" / f"{decision.sequence:04d}.json"
            ),
            "human_approval": False,
            **({"routing_version": "operation_v1"} if corrected else {}),
        },
    )


def final_qa_for_promoted_source(root: Path, plan, cost: AuthoringCostV01) -> bool:
    """Permit one paid QA-only check of an exact completed promotion after correction exhaustion."""
    if plan.intent != "visual_qa" or cost != AuthoringCostV01(
        qa_sets=1, qa_evaluations=1, native_calls=1
    ) or any(
        step.execution_mode == "host" and step.tool_name not in {
            "verify_geometry_prerequisite", "run_visual_qa", "generate_pdf_report"
        } for step in plan.steps
    ):
        return False
    from ..auto_revision.candidate_review_models import AuthoringCandidatePromotionReceiptV01
    from ..auto_revision.candidate_review_service import validate_candidate_review_decision
    from ..build_provenance import collect_build_provenance
    from ..orchestration.models import WorkflowPlan, WorkflowState
    from .diagnostics import validate_candidate_visual_review
    from .operation_recovery import _recorded_result, validate_current_operation
    from .service import decisions, verify_artifact

    current = sha256_file(root / "analysis/scene_spec.json")
    chain = decisions(root, load_mandate(root))
    if any(item.action == "qa" and item.current_source_sha256 == current for item in chain):
        return False
    revisions = [item for item in chain if item.action in {
        "revise_structure", "revise_local_material", "change_camera"
    }]
    if not revisions:
        return False
    revision = revisions[-1]
    prior_root = contained(root, f"workflows/{revision.operation_id}")
    if not (prior_root / "state.json").is_file():
        return False
    prior_state = WorkflowState.model_validate_json((prior_root / "state.json").read_bytes())
    if prior_state.status != "completed":
        return False
    validate_current_operation(root, prior_root, require_pending=False)
    prior_result = _recorded_result(root, revision)
    if prior_result is None or prior_result.outcome != "succeeded":
        return False
    prior_plan = WorkflowPlan.model_validate_json((prior_root / "plan.json").read_bytes())
    promote = next((item for item in prior_plan.steps
                    if item.tool_name == "promote_candidate_revision"), None)
    if promote is None:
        return False
    trial = contained(root, f"qa/candidate_reviews/{promote.parameters['trial_id']}")
    decision_path = trial / "decision_manifest.json"
    receipt_path = trial / "promotion_receipt.json"
    recorded_receipt = next((artifact for step in prior_state.steps
                             if step.step_id == promote.step_id and step.status == "complete"
                             for artifact in step.artifacts
                             if artifact.artifact_id == "revision.promotion_receipt"), None)
    if (
        recorded_receipt is None
        or recorded_receipt.path != receipt_path.relative_to(root).as_posix()
        or recorded_receipt.sha256 != sha256_file(receipt_path)
    ):
        raise AuthoringBoundaryError(
            "final QA promotion receipt differs from its completed artifact"
        )
    receipt = AuthoringCandidatePromotionReceiptV01.model_validate_json(receipt_path.read_bytes())
    candidate = validate_candidate_review_decision(
        root, decision_path, require_current_sources=False
    )
    review = validate_candidate_visual_review(root, trial.name, require_current=False)
    _validate_quality_visual_reading(root, candidate, review)
    authority = parse_decision(verify_artifact(root, receipt.policy_decision).read_bytes())
    result = _recorded_result(root, authority)
    if (
        receipt.job_id != root.name or receipt.trial_id != trial.name
        or receipt.workflow_id != revision.operation_id or receipt.status != "promoted"
        or receipt.decision_sha256 != sha256_file(decision_path)
        or receipt.final_canonical_sha256 != current
        or candidate.candidate_scene_spec.sha256 != current
        or candidate.baseline_scene_spec.sha256 != revision.current_source_sha256
        or receipt.previous_canonical_sha256 != revision.current_source_sha256
        or candidate.workflow_id != revision.operation_id or not candidate.promotable
        or authority not in chain or authority.action != "promote"
        or authority.operation_id != f"{revision.operation_id}.revision.promotion_approval"
        or authority.current_source_sha256 != revision.current_source_sha256
        or receipt.policy_decision.path
        != f"authoring_policy/decisions/{authority.sequence:04d}.json"
        or receipt.approval_identity_sha256 != receipt.policy_decision.sha256
        or result is None or result.outcome != "succeeded"
        # The existing promotion writer closes authority on final canonical bytes.
        or result.result_sha256 != current
        or review.comparison != (
            expected_visual_comparison(candidate)
        )
        or any(
            item.regression
            or item.kind in {"mesh_defect", "integrity", "authority", "recovery_failed"}
            for item in review.findings
        )
    ):
        raise AuthoringBoundaryError("final QA requires the exact successful current promotion")
    for artifact in (receipt.final_blend, receipt.final_inventory, receipt.final_validation):
        verify_artifact(root, artifact)
    if collect_build_provenance(root, root.name, scene_spec_path=root / "analysis/scene_spec.json")[
        "fingerprint"
    ] != receipt.final_build_fingerprint:
        raise AuthoringBoundaryError("final QA promoted build dependencies changed")
    # Resource capacity is still enforced atomically by the existing reserve call.
    return True


def binding(root: Path, workflow_root: Path) -> dict | None:
    """Validate only explicitly bound workflows; older workflows remain historical."""
    import json

    path = contained(root, (workflow_root / "authoring_binding.json").relative_to(root).as_posix())
    if not path.exists():
        return None
    load_mandate(root)
    value = json.loads(path.read_bytes())
    if (
        value["mandate_sha256"] != sha256_file(root / POLICY_DIRECTORY / "mandate.json")
        or value["plan_sha256"] != sha256_file(workflow_root / "plan.json")
        or value["reservation_sha256"] != sha256_file(contained(root, value["reservation"]))
    ):
        raise AuthoringBoundaryError("stale authoring workflow binding")
    return value


def load_gate(root: Path, workflow_root: Path, step, input_fingerprint: str):
    """Read a host decision independently of WorkflowApproval and human review evidence."""
    if binding(root, workflow_root) is None:
        return None
    path = workflow_root / "authoring_gates" / f"{step.step_id}.json"
    if not path.exists():
        return None
    decision = parse_decision(path.read_bytes())
    canonical_decision = root / POLICY_DIRECTORY / "decisions" / f"{decision.sequence:04d}.json"
    if (
        path.read_bytes() != canonical_decision.read_bytes()
        or decision.target_sha256 != input_fingerprint
        or decision.action not in {"routine_gate", "promote"}
    ):
        raise AuthoringBoundaryError("stale authoring gate decision")
    return SimpleNamespace(
        authorization_id=f"authoring-policy:{decision.sequence}",
        consumed_at=datetime.fromisoformat(decision.created_at),
    )


def authorize_gate(root: Path, workflow_root: Path, step, input_fingerprint: str) -> bool:
    """Issue in-scope policy decisions during resume; reads never create authority."""
    if binding(root, workflow_root) is None:
        return False
    if load_gate(root, workflow_root, step, input_fingerprint) is not None:
        return True
    promotion = step.approval_gate == "visual_revision" and "trial_id" in step.parameters
    if step.approval_gate not in ROUTINE_GATES and not promotion:
        return False
    source_hash = input_fingerprint
    if step.approval_gate == "detailed_geometry" and step.step_id != "revision.approval":
        review_path = workflow_root / "artifacts/authoring/review.json"
        if review_path.exists():
            from .diagnostics import validate_review

            review = validate_review(root, review_path)
            if any(
                item.kind in {"structural", "mesh_defect", "integrity", "authority"}
                or item.regression
                for item in review.findings
            ):
                return False
    if promotion:
        from ..auto_revision.candidate_review_service import validate_candidate_review_decision
        from .diagnostics import validate_candidate_visual_review

        trial = root / "qa/candidate_reviews" / str(step.parameters["trial_id"])
        candidate = validate_candidate_review_decision(
            root, trial / "decision_manifest.json", require_current_sources=True
        )
        review = validate_candidate_visual_review(root, str(step.parameters["trial_id"]))
        _validate_quality_visual_reading(root, candidate, review)
        if (
            not candidate.promotable
            or review.comparison
            != (expected_visual_comparison(candidate))
            or any(
                item.regression or item.kind in {"mesh_defect", "integrity", "authority"}
                for item in review.findings
            )
        ):
            return False
        source_hash = candidate.baseline_scene_spec.sha256
    decision = reserve(
        root,
        operation_id=f"{workflow_root.name}.{step.step_id}",
        action="promote" if promotion else "routine_gate",
        target_sha256=input_fingerprint,
        current_source_sha256=source_hash,
        reason=f"Routine {step.approval_gate} within authoring mandate; no human acceptance.",
        cost=AuthoringCostV01(),
    )
    publish(workflow_root / "authoring_gates" / f"{step.step_id}.json", decision)
    if not promotion:
        close(root, decision, outcome="succeeded", result_sha256=input_fingerprint)
    return True


def settle_reviewed_candidate(root: Path, workflow_root: Path, plan, state):
    """Close an explicitly completed exact visual nonpass without promoting or refunding it."""
    if state.status == "completed" or (
        state.status != "cancelled" and state.current_step_id != "revision.promotion_approval"
    ):
        return state
    if binding(root, workflow_root) is None:
        return state
    reading = next(
        (item for item in state.steps if item.step_id == "revision.visual_reading"), None
    )
    if reading is None or reading.status != "complete":
        return state
    gate = next(
        (item for item in plan.steps if item.step_id == "revision.promotion_approval"), None
    )
    if gate is None:
        return state
    from ..auto_revision.candidate_review_service import validate_candidate_review_decision
    from .diagnostics import validate_candidate_visual_review
    from .operation_recovery import _recorded_result, validate_current_operation

    trial = contained(root, f"qa/candidate_reviews/{gate.parameters['trial_id']}")
    candidate = validate_candidate_review_decision(
        root, trial / "decision_manifest.json", require_current_sources=True
    )
    review = validate_candidate_visual_review(root, trial.name)
    _validate_quality_visual_reading(root, candidate, review)
    if any(item.kind in {"integrity", "authority", "recovery_failed"} for item in review.findings):
        raise AuthoringBoundaryError(
            "candidate review has an integrity, authority or recovery stop"
        )
    if candidate.promotable and review.comparison == (
        expected_visual_comparison(candidate)
    ) and not any(item.regression or item.kind == "mesh_defect" for item in review.findings):
        return state.model_copy(update={"next_action": (
            "Resume this same workflow for exact host-policy promotion validation. "
            "No user quality approval is needed; this is not human acceptance."
        )})
    reservation = validate_current_operation(root, workflow_root, require_pending=False)
    if (
        not isinstance(candidate, AuthoringCandidateDecisionV01)
        or candidate.workflow_id != workflow_root.name
        or candidate.trial_id != trial.name
        or reservation.action not in {"revise_structure", "revise_local_material", "change_camera"}
        or reservation.current_source_sha256 != candidate.baseline_scene_spec.sha256
        or sha256_file(root / "analysis/scene_spec.json") != candidate.baseline_scene_spec.sha256
        or (trial / "promotion_receipt.json").exists()
        or (workflow_root / "authoring_gates/revision.promotion_approval.json").exists()
    ):
        raise AuthoringBoundaryError(
            "candidate rejection workflow, source or promotion binding changed"
        )
    digest = sha256_file(trial / "visual_review.json")
    result = _recorded_result(root, reservation)
    if result is not None:
        if result.outcome != "candidate_rejected" or result.result_sha256 != digest:
            raise AuthoringBoundaryError("candidate rejection has a different recorded result")
    else:
        # Publish the exact result first; a crash before state publication resumes this result.
        close(root, reservation, outcome="candidate_rejected", result_sha256=digest)
    if state.status == "cancelled":
        return state
    return state.model_copy(update={
        "status": "cancelled",
        "current_step_id": None,
        "steps": [
            item if item.status == "complete" else item.model_copy(update={"status": "cancelled"})
            for item in state.steps
        ],
        "waiting_gate": None,
        "next_action": None,
        "cancelled_reason": (
            "Authoring candidate rejected after exact visual review; baseline and consumed "
            "resources preserved. Remaining correction requires an affordable in-scope operation."
        ),
        "updated_at": datetime.now(UTC),
    })


def promotion_authority(root: Path, workflow_id: str | None, candidate, *, recovery: bool = False):
    """Resolve exact grants; recovery permits only the already-bound candidate or baseline."""
    if workflow_id is None:
        return None
    workflow_root = root / "workflows" / workflow_id
    if binding(root, workflow_root) is None:
        return None
    from ..orchestration.models import WorkflowPlan

    if not isinstance(candidate, AuthoringCandidateDecisionV01):
        raise AuthoringBoundaryError("legacy candidate evidence grants no new policy authority")
    plan = WorkflowPlan.model_validate_json((workflow_root / "plan.json").read_bytes())
    step = next(item for item in plan.steps if item.step_id == "revision.promotion_approval")
    if step.parameters.get("trial_id") != candidate.trial_id:
        raise AuthoringBoundaryError("policy promotion belongs to another trial")
    path = workflow_root / "authoring_gates/revision.promotion_approval.json"
    decision = parse_decision(path.read_bytes())
    load_gate(root, workflow_root, step, decision.target_sha256)
    if not recovery:
        from .diagnostics import validate_candidate_visual_review

        review = validate_candidate_visual_review(root, candidate.trial_id)
        _validate_quality_visual_reading(root, candidate, review)
        if review.comparison != (
            expected_visual_comparison(candidate)
        ):
            raise AuthoringBoundaryError("actual paired visual improvement is required")
    if (
        decision.action != "promote"
        or not candidate.promotable
        or decision.current_source_sha256 != candidate.baseline_scene_spec.sha256
        or sha256_file(root / "analysis/scene_spec.json")
        not in (
            {candidate.baseline_scene_spec.sha256, candidate.candidate_scene_spec.sha256}
            if recovery
            else {candidate.baseline_scene_spec.sha256}
        )
    ):
        raise AuthoringBoundaryError("policy promotion source or eligibility changed")
    if (
        not recovery
        and (root / POLICY_DIRECTORY / "results" / f"{decision.sequence:04d}.json").exists()
    ):
        raise AuthoringBoundaryError("policy promotion was already consumed")
    return decision


def guard_host_step(
    root: Path,
    workflow_root: Path,
    step,
    *,
    attempt_count: int,
    input_fingerprint: str | None = None,
):
    """Enforce priced native tools and charge a retry before repeating side effects."""
    if binding(root, workflow_root) is None:
        return
    if step.tool_name not in HOST_COSTS:
        raise AuthoringBoundaryError("user delivery decision required before this host tool")
    from .operation_recovery import (
        recover_retry_reservation,
        retry_target,
        validate_current_operation,
    )

    validate_current_operation(root, workflow_root)
    if step.step_id == "qa.current_build":
        from .material_readiness import current_material_readiness

        if current_material_readiness(root)["status"] == "material_authoring_required":
            raise AuthoringBoundaryError(
                "current material contract requires material_authoring before QA; "
                "preserve geometry and existing reservations"
            )
    from .revision_intent import operation_routing_enabled

    if operation_routing_enabled(root) and continuation(root).get("status") == "stopped":
        raise AuthoringBoundaryError("current operation has an integrity or authority stop")
    if attempt_count > 0:
        if input_fingerprint is None:
            raise AuthoringBoundaryError("retry requires the exact current input fingerprint")
        if attempt_count == 3:
            from ..auto_revision.native_alias_recovery import prepare_native_alias_retry

            if prepare_native_alias_retry(root, workflow_root, step, input_fingerprint):
                return None
        if attempt_count == 2:
            from ..auto_revision.native_stage_recovery import prepare_native_stage_retry

            if prepare_native_stage_retry(root, workflow_root, step, input_fingerprint):
                return None
        if attempt_count == 1:
            from ..auto_revision.pre_native_recovery import prepare_pre_native_retry

            if prepare_pre_native_retry(root, workflow_root, step, input_fingerprint):
                return None
        cost = AuthoringCostV01(**HOST_COSTS[step.tool_name])
        recovered = recover_retry_reservation(
            root, workflow_root, step.step_id, input_fingerprint, attempt_count, cost
        )
        if recovered is not None:
            return recovered
        target = retry_target(
            workflow_root.name,
            step.step_id,
            input_fingerprint,
            sha256_file(workflow_root / "plan.json"),
        )
        return reserve(
            root,
            operation_id=f"{workflow_root.name}.{step.step_id}.retry{attempt_count}",
            action="technical_retry",
            target_sha256=target,
            current_source_sha256=input_fingerprint,
            reason="Same-input native retry; failed reservations are retained.",
            cost=cost,
        )
    return None


def describe_state(root: Path, workflow_root: Path, state):
    """Keep legacy states intact and explain the new QA-to-delivery decision boundary."""
    if binding(root, workflow_root) is None:
        return state
    route = workflow_status(root, workflow_root, state)
    if route.get("status") == "material_authoring_required":
        return state.model_copy(
            update={
                "next_action": (
                    "Current material contract needs bounded material_authoring before QA. "
                    "Prepare a material_initial intent in this same job; preserve scene_spec_only "
                    "geometry, all existing reservations and the remaining native limits. "
                    "No Blender QA build or user quality approval has been issued."
                ),
            }
        )
    if route.get("status") in {"revision_required", "budget_exhausted", "stopped"}:
        return state.model_copy(
            update={
                "next_action": (
                    f"Authoring policy: {route}. Preserve the best candidate and findings. "
                    "Do not create additional work after a stop or budget boundary. "
                    "Routine correction needs no user quality approval."
                )
            }
        )
    if state.status == "completed":
        return state.model_copy(
            update={
                "next_action": (
                    "Authoring QA is complete. Present actual renders, remaining findings "
                    "and exact delivery scope; wait for the user's decision before optimization, "
                    "baking, export, package or clean import. "
                    "This is not human beauty/package/Activation acceptance."
                )
            }
        )
    return state


def workflow_status(root: Path, workflow_root: Path, state) -> dict:
    """Expose current technical state and future correction capacity from one shared decision."""
    from .revision_intent import operation_routing_enabled
    from .service import status

    if binding(root, workflow_root) is None:
        return {}
    route = continuation(root)
    if operation_routing_enabled(root):
        from .attempt_routing import current_operation_route

        route = current_operation_route(root, workflow_root, route, state)
    elif state.status in {"failed", "stale", "blocked"} and route["status"] not in {
        "revision_required",
        "budget_exhausted",
        "stopped",
    }:
        route = {**route, "status": "technical_recovery"}
    if state.status == "completed" and route["status"] == "continue_authoring":
        route = {**route, "status": "waiting_for_delivery_decision"}
    if operation_routing_enabled(root) and route.get("status") != "stopped":
        from .material_readiness import material_boundary_status

        material_route = material_boundary_status(root, state)
        if material_route is not None:
            route = {
                **route,
                **material_route,
                "remaining_visual_findings": route.get("next_correction"),
            }
    return {**status(root, strategy_switch_required=bool(route.get("strategy_switch"))), **route}


def continuation(root: Path, workflow_root: Path | None = None) -> dict[str, object]:
    """Route source-bound visual attempts into correction rather than routine approval waits."""
    from .diagnostics import validate_candidate_visual_review, validate_qa_review, validate_review

    reviews = []
    for directory in sorted((root / "workflows").glob("*/artifacts/authoring")):
        if (directory / "qa_review.json").exists():
            review = validate_qa_review(root, directory / "qa_review.json", require_current=False)
        elif (directory / "review.json").exists():
            review = validate_review(root, directory / "review.json")
        elif (directory.parent.parent / "authoring_rejection.json").exists():
            import json

            from .models import AuthoringFindingV01
            from .service import verify_artifact

            rejection_path = directory.parent.parent / "authoring_rejection.json"
            value = binding(root, directory.parent.parent)
            reservation = parse_decision(
                contained(root, value["reservation"]).read_bytes()
            )
            result = json.loads(
                (
                    root / POLICY_DIRECTORY / "results" / f"{reservation.sequence:04d}.json"
                ).read_bytes()
            )
            if result["result_sha256"] != sha256_file(rejection_path):
                raise AuthoringBoundaryError("candidate rejection evidence changed")
            rejected = json.loads(rejection_path.read_bytes())
            finding = AuthoringFindingV01.model_validate(rejected["finding"])
            for item in finding.evidence:
                verify_artifact(root, item)
            reviews.append((directory.parent.parent.name, [finding]))
            continue
        else:
            continue
        reviews.append((directory.parent.parent.name, review.findings))
    for directory in sorted((root / "qa/candidate_reviews").glob("*")):
        if (directory / "visual_review.json").exists():
            review = validate_candidate_visual_review(root, directory.name, require_current=False)
            # Candidate order is bound to its workflow reservation rather than file time.
            from ..auto_revision.candidate_review_models import parse_authoring_candidate_decision

            decision = parse_authoring_candidate_decision(
                (directory / "decision_manifest.json").read_bytes()
            )
            reviews.append((decision.workflow_id, review.findings))
    from .service import decisions

    mandate = load_mandate(root)
    if mandate is None:
        return {"status": "continue_authoring"}
    order = {item.operation_id: item.sequence for item in decisions(root, mandate)}
    reviews.sort(key=lambda item: order.get(item[0], -1))
    from .revision_intent import operation_routing_enabled

    if operation_routing_enabled(root):
        from .attempt_routing import current_operation_route, route_operations

        route = route_operations(root, reviews)
        return current_operation_route(root, workflow_root, route) if workflow_root else route
    findings = [finding for _, group in reviews for finding in group]
    if not findings:
        return {"status": "continue_authoring"}
    current = reviews[-1][1]
    unresolved = [item for item in current if item.kind != "quality_satisfied"]
    if not unresolved:
        return route_findings(root, current)
    priority = {
        "integrity": 0,
        "authority": 0,
        "recovery_failed": 0,
        "mesh_defect": 1,
        "structural": 2,
    }
    latest = min(unresolved, key=lambda item: priority.get(item.kind, 3))
    related = [item for item in findings if item.defect == latest.defect]
    # The current unresolved finding must govern, even when another item reports success.
    related = [item for item in related if item is not latest] + [latest]
    return route_findings(root, related)


def record_candidate_rejection(root: Path, workflow_id: str, scene: Path, validation: Path):
    """Retain exact native mesh nonpass as a correction route, leaving the failed attempt intact."""
    import json

    from .models import AuthoringFindingV01
    from .service import artifact

    workflow = root / "workflows" / workflow_id
    if binding(root, workflow) is None or not validation.is_file():
        return
    report = json.loads(validation.read_bytes())
    if report.get("ok") is not False or not report.get("errors"):
        return
    (workflow / "artifacts/authoring").mkdir(parents=True, exist_ok=True)
    from .revision_intent import load_workflow_intent, operation_routing_enabled

    strategy = "candidate_review_geometry"
    defect = "native_mesh_validation"
    if operation_routing_enabled(root):
        intent = load_workflow_intent(root, workflow_id)
        strategy = intent.proposed_strategy if intent else "initial_geometry"
        # Keep different native error/target sets distinct; exact full errors remain evidence.
        defect = "native_mesh_validation:" + stable_json_digest(sorted(report["errors"]))
    finding = AuthoringFindingV01(
        candidate_sha256=sha256_file(scene),
        evidence=[artifact(root, scene), artifact(root, validation)],
        strategy=strategy,
        defect=defect,
        kind="mesh_defect",
        improved=False,
        comparison_conditions_sha256=stable_json_digest({"validator": "validate_scene.py"}),
    )
    path = workflow / "authoring_rejection.json"
    publish(
        path,
        {
            "schema_version": "0.1.0",
            "finding": finding.model_dump(mode="json"),
            "canonical_unchanged": True,
            "human_acceptance": False,
        },
    )
    value = binding(root, workflow)
    reservation = parse_decision(
        contained(root, value["reservation"]).read_bytes()
    )
    close(root, reservation, outcome="candidate_rejected", result_sha256=sha256_file(path))


def finalize_reservation(root: Path, workflow_root: Path, state) -> None:
    """Close only a completed workflow's prepaid reservation, without refunding unused reserve."""
    value = binding(root, workflow_root)
    if value is None or state.status != "completed":
        return
    decision = parse_decision(
        contained(root, value["reservation"]).read_bytes()
    )
    if not (root / POLICY_DIRECTORY / "results" / f"{decision.sequence:04d}.json").exists():
        close(
            root,
            decision,
            outcome="succeeded",
            result_sha256=stable_json_digest(state.model_dump(mode="json")),
        )


def _validate_quality_visual_reading(root, candidate, review):
    """Require actual paired exterior-detail evidence before a new typed positive disposition."""
    if (
        getattr(candidate, "comparison_kind", None) == "exterior_detail_improved"
        and candidate.promotable
        and review.comparison == "improved"
        and not any(
            item.regression
            or item.kind in {"mesh_defect", "integrity", "authority", "recovery_failed"}
            for item in review.findings
        )
    ):
        from ..auto_revision.quality_candidate import validate_quality_visual_review

        validate_quality_visual_review(root, candidate, review)
