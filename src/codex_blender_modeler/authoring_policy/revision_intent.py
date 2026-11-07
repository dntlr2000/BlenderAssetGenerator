"""Exact correction intent over the existing request, workflow and reservation chain."""

import json
from pathlib import Path
from types import SimpleNamespace

from ..workspace import sha256_file
from .models import AuthoringArtifactV01, AuthoringFindingV01, AuthoringRevisionIntentV01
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


def validate_revision_intent(root: Path, request, *, require_current: bool = True):
    """Rehash a declared correction and reject another source, defect, or semantic scope."""
    reference = getattr(request, "authoring_revision_intent", None)
    if reference is None:
        return None
    path = verify_artifact(root, AuthoringArtifactV01(path=reference.path, sha256=reference.sha256))
    intent = AuthoringRevisionIntentV01.model_validate_json(path.read_bytes())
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
        if "finding" in payload and review_path.name == "authoring_rejection.json":
            from .service import parse_decision
            from .workflow import binding

            bound = binding(root, review_path.parent)
            if bound is None:
                raise AuthoringBoundaryError("mesh rejection has no authoring reservation")
            decision = parse_decision(
                contained(root, bound["reservation"]).read_bytes()
            )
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


def load_workflow_intent(root: Path, workflow_id: str):
    """Read the immutable request-owned intent without requiring historical canonical equality."""
    from ..orchestration.models import WorkflowRequest

    path = contained(root, f"workflows/{workflow_id}/request.json")
    if not path.exists():
        return None
    request = WorkflowRequest.model_validate_json(path.read_bytes())
    return validate_revision_intent(root, request, require_current=False)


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
        ) and finding.strategy != intent.proposed_strategy:
            raise AuthoringBoundaryError("actual finding differs from reserved modeling strategy")
    return True
