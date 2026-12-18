"""Exact correction intent over the existing request, workflow and reservation chain."""

import json
from pathlib import Path
from types import SimpleNamespace

from ..workspace import sha256_file
from .models import (
    AuthoringArtifactV01,
    AuthoringFindingV01,
    AuthoringRevisionIntentV01,
    parse_authoring_revision_intent,
)
from .service import AuthoringBoundaryError, contained, verify_artifact


def operation_routing_enabled(root: Path) -> bool:
    """Select corrected routing only for explicitly marked new workflow bindings."""
    selected = False
    for path in (root / "workflows").glob("*/authoring_binding.json"):
        value = json.loads(contained(root, path.relative_to(root).as_posix()).read_bytes())
        version = value.get("routing_version")
        if version not in {None, "operation_v1"}:
            raise AuthoringBoundaryError("unknown authoring routing version")
        if version == "operation_v1":
            selected = True
    return selected


def validate_revision_intent(
    root: Path, request, *, require_current: bool = True, _historical_read: bool = False
):
    """Rehash a declared correction and reject another source, defect, or semantic scope."""
    reference = getattr(request, "authoring_revision_intent", None)
    if reference is None:
        return None
    path = verify_artifact(root, AuthoringArtifactV01(path=reference.path, sha256=reference.sha256))
    intent = parse_authoring_revision_intent(path.read_bytes())
    if intent.job_id != root.name:
        raise AuthoringBoundaryError("revision intent belongs to another job")
    if intent.baseline_scene.path == "analysis/scene_spec.json":
        raise AuthoringBoundaryError("revision intent requires a frozen baseline snapshot")
    baseline = verify_artifact(root, intent.baseline_scene)
    if (
        require_current
        and sha256_file(root / "analysis/scene_spec.json") != intent.baseline_scene.sha256
    ):
        raise AuthoringBoundaryError("revision intent baseline is stale")
    scene = json.loads(baseline.read_bytes())
    identifiers = {item["id"] for item in scene.get("objects", [])}
    if not set(intent.target_ids).issubset(identifiers):
        raise AuthoringBoundaryError("revision intent targets unknown semantic IDs")
    if intent.basis_review is not None:
        review_path = verify_artifact(root, intent.basis_review)
        from .diagnostics import (
            validate_candidate_visual_review,
            validate_qa_review,
            validate_review,
        )

        payload = json.loads(review_path.read_bytes())
        if payload.get("kind") == "quality_rejected_candidate_basis":
            _validate_rejected_intent(root, request, intent, require_current=require_current)
            return intent
        if payload.get("kind") == "quality_native_failure_basis":
            _validate_native_failure_intent(root, request, intent, require_current=require_current)
            return intent

        if "finding" in payload and review_path.name == "authoring_rejection.json":
            from .service import parse_decision
            from .workflow import binding

            bound = binding(root, review_path.parent)
            if bound is None:
                raise AuthoringBoundaryError("mesh rejection has no authoring reservation")
            decision = parse_decision(contained(root, bound["reservation"]).read_bytes())
            result = json.loads(
                (root / "authoring_policy/results" / f"{decision.sequence:04d}.json").read_bytes()
            )
            if result["result_sha256"] != sha256_file(review_path):
                raise AuthoringBoundaryError("mesh rejection result changed")
            review = SimpleNamespace(
                findings=[AuthoringFindingV01.model_validate(payload["finding"])]
            )
        elif "decision" in payload:
            review = validate_candidate_visual_review(
                root, review_path.parent.name, require_current=False
            )
        elif "qa_request" in payload:
            review = validate_qa_review(root, review_path, require_current=False)
        else:
            review = validate_review(root, review_path)
        if intent.purpose == "uv_authoring":
            workflow_id = getattr(request, "workflow_id", None)
            bound = (
                workflow_id and (root / f"workflows/{workflow_id}/authoring_binding.json").is_file()
            )
            historical_model = (
                _historical_uv_epoch(root, request)
                if not require_current and (_historical_read or bound)
                else None
            )
            _validate_uv_need(root, intent, review, payload, historical_model=historical_model)
        if intent.purpose in {"structural", "local_material", "camera"}:
            kinds = {
                "structural": {"structural", "mesh_defect"},
                "local_material": {"local_material", "review_disagreement"},
                "camera": {"camera_assumption"},
            }[intent.purpose]
            matches = [
                finding
                for finding in review.findings
                if finding.defect == intent.defect
                and finding.strategy == intent.previous_strategy
                and finding.kind in kinds
            ]
            if not matches:
                raise AuthoringBoundaryError("revision intent does not match its actual finding")
            # Unpromoted failed candidates can remain the basis for the next correction.
            for finding in matches:
                for evidence in finding.evidence:
                    verify_artifact(root, evidence)
    return intent


def _validate_native_failure_intent(root, request, intent, *, require_current):
    """Bind structural correction to actual closed native failure, never fabricated QA."""
    from .detail_epoch import parse_detail_epoch
    from .detail_epoch_runtime import active_context
    from .quality_native_failure import parse_native_failure_basis, validate_failed_native_parent

    current = active_context(root)
    workflow_id = getattr(request, "workflow_id", None)
    bound = workflow_id and (root / f"workflows/{workflow_id}/authoring_binding.json").is_file()
    historical = bool(bound)
    model = (
        _historical_uv_epoch(root, request, quality_failure=True)
        if historical
        else current.model
        if current
        else None
    )
    selected = getattr(request, "authoring_detail_epoch", None)
    if (
        current is None
        or model is None
        or model.schema_version != "0.5.0"
        or ((require_current or not historical) and current.role != "structural_detail")
        or selected is None
        or (not historical and selected.sha256 != current.artifact.sha256)
        or intent.purpose != "structural"
        or intent.basis_review != model.basis_review
        or intent.baseline_scene.sha256 != model.baseline_scene.sha256
        or set(intent.target_ids) != set(model.scope.structural_targets)
        or intent.defect != "evaluated_bevel_degeneracy"
        or model.limits.structural_detail != 1
    ):
        raise AuthoringBoundaryError("native failure intent exceeds exact structural epoch")
    parent = parse_detail_epoch(verify_artifact(root, model.parent_proposal).read_bytes())
    if not historical:
        validate_failed_native_parent(root, model, parent)
    basis = parse_native_failure_basis(verify_artifact(root, model.basis_review).read_bytes())
    for field in type(basis).model_fields:
        ref = getattr(basis, field)
        if isinstance(ref, AuthoringArtifactV01):
            if historical and field in {"canonical_scene", "canonical_modeling_plan"}:
                _verify_historical_failure_baseline(root, model, ref)
            else:
                verify_artifact(root, ref)
    if historical:
        failures = [(basis.base_decision, basis.base_result, basis.failed_attempt)]
        if basis.schema_version == "0.1.0":
            failures.append(
                (basis.inspection_decision, basis.inspection_result, basis.inspection_receipt)
            )
        for decision_ref, result_ref, output_ref in failures:
            result = json.loads(verify_artifact(root, result_ref).read_bytes())
            inherited = model.history.files.get(decision_ref.path)
            closed = model.history.files.get(result_ref.path)
            if (
                inherited is None
                or inherited.sha256 != decision_ref.sha256
                or closed is None
                or closed.sha256 != result_ref.sha256
                or result.get("outcome") != "failed"
                or result.get("decision_sha256") != decision_ref.sha256
                or result.get("result_sha256") != output_ref.sha256
            ):
                raise AuthoringBoundaryError("native failure history lacks exact closed parent")
    state = json.loads(verify_artifact(root, basis.workflow_state).read_bytes())
    owner = state["workflow_id"]
    old_request = json.loads(contained(root, f"workflows/{owner}/request.json").read_bytes())
    old_ref = AuthoringArtifactV01.model_validate(
        {k: old_request["authoring_revision_intent"][k] for k in ("path", "sha256")}
    )
    old_intent = parse_authoring_revision_intent(verify_artifact(root, old_ref).read_bytes())
    if (
        intent.previous_strategy != old_intent.proposed_strategy
        or intent.proposed_strategy != old_intent.proposed_strategy
    ):
        raise AuthoringBoundaryError("native failure correction cannot silently switch strategy")


def _verify_historical_failure_baseline(root, model, reference):
    """Verify an old canonical reference only through its exact paid-epoch history snapshot."""
    from .detail_epoch_runtime import epoch_paths

    if model.schema_version != "0.5.0" or reference.path not in {
        "analysis/scene_spec.json",
        "analysis/modeling_plan.json",
    }:
        raise AuthoringBoundaryError("unsupported native failure historical baseline")
    from .epoch_history import verify_declared_history_artifact

    return verify_declared_history_artifact(root, reference, model.history, epoch_paths(model)[2])


def load_workflow_intent(root: Path, workflow_id: str):
    """Read the immutable request-owned intent without requiring historical canonical equality."""
    from ..orchestration.models import WorkflowRequest

    path = contained(root, f"workflows/{workflow_id}/request.json")
    if not path.exists():
        return None
    request = WorkflowRequest.model_validate_json(path.read_bytes())
    return validate_revision_intent(root, request, require_current=False, _historical_read=True)


def metadata_only_change(baseline: dict, candidate: dict) -> bool:
    """Allow only observed evidence and revision notes while preserving every modeling input."""

    def strip(value):
        """Remove the explicitly allowed metadata fields from an isolated SceneSpec copy."""
        result = dict(value)
        result.pop("revision_notes", None)
        result["objects"] = [
            {key: item for key, item in obj.items() if key != "evidence"}
            for obj in value.get("objects", [])
        ]
        return result

    return strip(baseline) == strip(candidate)


def intent_action(intent: AuthoringRevisionIntentV01, plan, route: dict) -> tuple[str, bool]:
    """Map a correction to the right finite counter without inheriting unrelated switches."""
    if plan.intent == "material_authoring" and intent.purpose not in {
        "local_material",
        "material_initial",
    }:
        raise AuthoringBoundaryError("material workflow cannot perform a structural correction")
    if intent.purpose == "uv_authoring":
        if plan.intent != "revise_asset":
            raise AuthoringBoundaryError("UV authoring requires exact paired candidate workflow")
        return "author_uv", False
    if intent.purpose == "material_initial":
        return "revise_local_material", False
    if intent.purpose == "technical_metadata":
        if plan.intent != "revise_asset":
            raise AuthoringBoundaryError("metadata repair requires a guarded revision workflow")
        return "revise_structure", False
    counter = (
        "structural_revisions" if intent.purpose == "structural" else "local_material_revisions"
    )
    if route.get("route") != counter or route.get("defect") != intent.defect:
        raise AuthoringBoundaryError("correction intent does not address the active finding")
    switching = intent.previous_strategy != intent.proposed_strategy
    if route.get("strategy_switch") and not switching:
        raise AuthoringBoundaryError("stalled correction requires the funded strategy change")
    if intent.purpose == "camera":
        switching = False
    return (
        "change_camera"
        if intent.purpose == "camera"
        else "revise_structure"
        if intent.purpose == "structural"
        else "revise_local_material",
        switching,
    )


def validate_observed_intent(root: Path, workflow_id: str, scene_path: Path, findings) -> bool:
    """Exclude verified metadata reads and bind actual findings to the reserved strategy."""
    intent = load_workflow_intent(root, workflow_id)
    if intent is None:
        return True
    if intent.purpose == "technical_metadata":
        before = json.loads(verify_artifact(root, intent.baseline_scene).read_bytes())
        after = json.loads(scene_path.read_bytes())
        if not metadata_only_change(before, after):
            raise AuthoringBoundaryError("technical metadata intent changed geometry or appearance")
        return False
    for finding in findings:
        AuthoringFindingV01.model_validate(finding)
        if (
            finding.defect == intent.defect or finding.kind == "mesh_defect"
        ) and _observed_comparison_strategy(
            root, workflow_id, intent, finding
        ) != intent.proposed_strategy:
            raise AuthoringBoundaryError("actual finding differs from reserved modeling strategy")
    return True


def _observed_comparison_strategy(root, workflow_id, intent, finding):
    """Keep immutable review wording and resolve only a validated owner-bound companion."""
    from .qa_strategy_correction import effective_strategy

    return effective_strategy(root, workflow_id, intent, finding)


def _validate_uv_need(root, intent, review, payload, *, historical_model=None):
    """Require exact epoch QA finding and native successful inventory proving absent UVs."""
    from .detail_epoch_runtime import active_context

    current = active_context(root)
    model = (
        historical_model if historical_model is not None else (current.model if current else None)
    )
    if (
        current is None
        or (historical_model is None and current.role != "uv_only")
        or "qa_request" not in payload
        or intent.basis_review not in model.findings
        or not set(intent.target_ids).issubset(model.scope.uv_targets)
        or review.scene_sha256 != intent.baseline_scene.sha256
    ):
        raise AuthoringBoundaryError("UV need is not bound to the exact epoch QA baseline")
    if not any(
        f.defect == intent.defect
        and f.strategy == intent.previous_strategy
        and f.kind in {"local_material", "review_disagreement"}
        for f in review.findings
    ):
        raise AuthoringBoundaryError("UV need does not match an actual appearance finding")
    parts = intent.basis_review.path.split("/")
    if len(parts) < 3 or parts[0] != "workflows":
        raise AuthoringBoundaryError("UV need requires a native workflow QA review")
    workflow = "/".join(parts[:2])
    matches = []
    for artifact in model.findings:
        if not artifact.path.startswith(workflow + "/"):
            continue
        data = json.loads(verify_artifact(root, artifact).read_bytes())
        if data.get("job_id") != root.name or data.get("blender_version") != "5.0.1":
            continue
        objects = data.get("objects")
        if not isinstance(objects, list):
            continue
        target_objects = [o for o in objects if o.get("cbm_id") in intent.target_ids]
        if {o.get("cbm_id") for o in target_objects} != set(intent.target_ids) or any(
            o.get("uv_layers") != [] or o.get("active_uv") is not None for o in target_objects
        ):
            continue
        for attempt_path in (root / workflow / "attempts").rglob("*.json"):
            attempt = json.loads(attempt_path.read_bytes())
            if attempt.get("status") == "succeeded" and any(
                output.get("path") == artifact.path and output.get("sha256") == artifact.sha256
                for output in attempt.get("outputs", [])
            ):
                matches.append(artifact)
                break
    if len(matches) != 1:
        raise AuthoringBoundaryError("UV need lacks one exact successful native inventory")


def _historical_uv_epoch(root, request, *, quality_failure=False):
    """Read an exact paid UV or native-failure intent without granting current authoring scope."""
    from . import service
    from .detail_epoch import parse_detail_epoch
    from .detail_epoch_runtime import _activation, active_context, epoch_paths
    from .detail_epoch_source_repair import decision_source

    current = active_context(root)
    workflow = getattr(request, "workflow_id", None)
    if current is None or not workflow:
        raise AuthoringBoundaryError(
            "historical UV read requires an exact active epoch and workflow"
        )
    directory = contained(root, f"workflows/{workflow}")
    plan = json.loads((directory / "plan.json").read_bytes())
    frozen_request = json.loads((directory / "request.json").read_bytes())
    for field in ("authoring_revision_intent", "authoring_detail_epoch"):
        actual = getattr(request, field, None)
        frozen = frozen_request.get(field) or {}
        if actual is None or (actual.path, actual.sha256) != (
            frozen.get("path"),
            frozen.get("sha256"),
        ):
            raise AuthoringBoundaryError("historical UV request artifact changed")
    binding = json.loads((directory / "authoring_binding.json").read_bytes())
    decision_path = contained(root, binding["reservation"])
    decision = service.parse_decision(decision_path.read_bytes())
    reference = getattr(request, "authoring_detail_epoch", None)
    if (
        reference is None
        or decision.schema_version != ("0.6.0" if quality_failure else "0.5.0")
        or decision.action != ("revise_structure" if quality_failure else "author_uv")
        or decision.epoch_role != ("structural_detail" if quality_failure else "uv_only")
        or decision.operation_id != workflow
        or decision.epoch.sha256 != reference.sha256
        or binding["reservation_sha256"] != sha256_file(decision_path)
        or binding["plan_sha256"] != sha256_file(directory / "plan.json")
        or decision.target_sha256 != binding["plan_sha256"]
        or plan.get("request_sha256") != sha256_file(directory / "request.json")
        or plan.get("workflow_id") != workflow
        or plan.get("job_id") != root.name
    ):
        raise AuthoringBoundaryError("historical UV read is not bound to its paid request and plan")
    model = parse_detail_epoch(verify_artifact(root, reference).read_bytes())
    if decision.epoch != service.artifact(root, root / epoch_paths(model)[0]):
        raise AuthoringBoundaryError("historical UV epoch artifact differs")
    _activation(root, model)
    if decision.source_sha256 != decision_source(root, model, decision.sequence):
        raise AuthoringBoundaryError("historical UV source differs")
    if decision.epoch.sha256 != current.artifact.sha256:
        name = f"authoring_policy/decisions/{decision.sequence:04d}.json"
        prior = current.model.history.files.get(name)
        if prior is None or prior.sha256 != sha256_file(decision_path):
            raise AuthoringBoundaryError(
                "historical UV decision is outside inherited epoch history"
            )
    return model


def _validate_rejected_intent(root, request, intent, *, require_current):
    """Bind a paid visual rejection correction without relabeling it as failed native work."""
    from .detail_epoch import parse_detail_epoch
    from .detail_epoch_runtime import active_context
    from .quality_rejected_candidate import read_basis, validate_rejected_parent

    current = active_context(root)
    workflow_id = getattr(request, "workflow_id", None)
    bound = workflow_id and (root / f"workflows/{workflow_id}/authoring_binding.json").is_file()
    model = (
        _historical_uv_epoch(root, request, quality_failure=True)
        if bound
        else current.model
        if current
        else None
    )
    selected = getattr(request, "authoring_detail_epoch", None)
    if (
        current is None
        or model is None
        or model.schema_version != "0.5.0"
        or ((require_current or not bound) and current.role != "structural_detail")
        or selected is None
        or intent.purpose != "structural"
        or intent.basis_review != model.basis_review
        or intent.baseline_scene.sha256 != model.baseline_scene.sha256
        or set(intent.target_ids) != set(model.scope.structural_targets)
        or intent.defect != "rejected_candidate_silhouette_regression"
        or model.limits.structural_detail != 1
    ):
        raise AuthoringBoundaryError("rejected intent exceeds exact structural epoch")
    if not bound and selected.sha256 != current.artifact.sha256:
        raise AuthoringBoundaryError("rejected intent selected another epoch")
    basis = read_basis(root, model)
    if not bound:
        parent = parse_detail_epoch(verify_artifact(root, model.parent_proposal).read_bytes())
        validate_rejected_parent(root, model, parent)
    for field in type(basis).model_fields:
        ref = getattr(basis, field)
        if isinstance(ref, AuthoringArtifactV01):
            if bound and field in {"canonical_scene", "canonical_modeling_plan"}:
                _verify_historical_failure_baseline(root, model, ref)
            else:
                verify_artifact(root, ref)
    if bound:
        for ref in (basis.base_decision, basis.base_result):
            inherited = model.history.files.get(ref.path)
            if inherited is None or inherited.sha256 != ref.sha256:
                raise AuthoringBoundaryError("rejected intent parent outside paid history")
        result = json.loads(verify_artifact(root, basis.base_result).read_bytes())
        if (
            result.get("outcome") != "candidate_rejected"
            or result.get("decision_sha256") != basis.base_decision.sha256
            or result.get("result_sha256") != basis.visual_review.sha256
        ):
            raise AuthoringBoundaryError("rejected intent lacks settled visual rejection")
    state = json.loads(verify_artifact(root, basis.workflow_state).read_bytes())
    old = json.loads((root / f"workflows/{state['workflow_id']}/request.json").read_bytes())
    old_ref = AuthoringArtifactV01.model_validate(
        {k: old["authoring_revision_intent"][k] for k in ("path", "sha256")}
    )
    previous = parse_authoring_revision_intent(verify_artifact(root, old_ref).read_bytes())
    if (
        intent.previous_strategy != previous.proposed_strategy
        or intent.proposed_strategy != previous.proposed_strategy
    ):
        raise AuthoringBoundaryError("rejected correction cannot silently switch strategy")
