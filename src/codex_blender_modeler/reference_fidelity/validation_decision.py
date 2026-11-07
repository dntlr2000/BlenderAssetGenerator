"""Opt-in dual-review validation selection, never promotion or human acceptance authority."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from .models import (
    FidelityArtifact,
    FidelityComparisonV01,
    FidelityEvaluationV01,
    FidelityModel,
    ModelingHypothesisV01,
    VisualFindingSetV01,
)
from .service import (
    _comparison_conditions,
    artifact_at,
    compare_evaluations,
    evaluate_review,
    publish,
    read_artifact,
    validate_review_evidence,
)


class QAConcernAssessment(FidelityModel):
    """Require an explicit nonhuman explanation for every high-severity direct QA finding."""

    finding_id: str = Field(min_length=1)
    outcome: Literal["defect", "metric_limitation"]
    explanation: str = Field(min_length=40, max_length=2048)


class ValidationReviewer(FidelityModel):
    """Identify a separately supplied review and its direct-QA concern assessment."""

    context_id: str = Field(min_length=3, max_length=256)
    review: FidelityArtifact
    evaluation: FidelityArtifact
    qa_concerns: list[QAConcernAssessment] = Field(default_factory=list, max_length=128)


class ValidationReviewPair(FidelityModel):
    """Bind author and independent reviewer without claiming human review or model diversity."""

    author: ValidationReviewer
    independent: ValidationReviewer

    @model_validator(mode="after")
    def separate_reviewers(self):
        """Reject reused context identities or the same review artifact in both roles."""
        if (
            self.author.context_id == self.independent.context_id
            or self.author.review == self.independent.review
        ):
            raise ValueError("independent review requires a separate context and artifact")
        return self


class ReferenceValidationRequestV01(FidelityModel):
    """Freeze the exact source, two reviews, comparison anchors and native technical evidence."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    contract_kind: Literal["reference_validation_request"] = "reference_validation_request"
    candidate_scene: FidelityArtifact
    blend: FidelityArtifact
    diagnostics: FidelityArtifact
    reviews: ValidationReviewPair
    baselines: list[ValidationReviewPair] = Field(default_factory=list, max_length=2)
    comparison_required: bool
    minimum_quad_ratio: float = Field(default=0.8, ge=0.8, le=1)
    purpose: Literal["candidate", "final"] = "candidate"
    glb: FidelityArtifact | None = None
    roundtrip: FidelityArtifact | None = None
    human_acceptance: Literal["not_recorded"] = "not_recorded"


class ReferenceValidationDecisionV01(FidelityModel):
    """Separate operational success, visual satisfaction, paired improvement and selection."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    contract_kind: Literal["reference_validation_decision"] = "reference_validation_decision"
    request: FidelityArtifact
    technical_status: Literal["passed", "failed", "incomplete"]
    visual_status: Literal["satisfied", "needs_revision", "unscorable", "disagreement"]
    comparison_status: Literal["improved", "not_required", "not_proven"]
    selection_status: Literal["eligible", "blocked"]
    evaluations: list[FidelityEvaluationV01]
    comparisons: list[FidelityComparisonV01]
    reasons: list[str]
    human_beauty_acceptance: Literal["not_recorded"] = "not_recorded"
    human_package_acceptance: Literal["not_recorded"] = "not_recorded"
    human_activation_acceptance: Literal["not_recorded"] = "not_recorded"
    canonical_write_authority: Literal[False] = False
    production_package: Literal[False] = False


def _load_review(root, submission):
    """Rehash every review dependency and recompute fidelity rather than trust an outcome."""
    review = VisualFindingSetV01.model_validate_json(read_artifact(root, submission.review))
    hypothesis = ModelingHypothesisV01.model_validate_json(read_artifact(root, review.hypothesis))
    qa = validate_review_evidence(root, hypothesis, review)
    high = {item.id for item in qa.findings if item.severity == "high"}
    concerns = {item.finding_id: item for item in submission.qa_concerns}
    reasons = []
    if len(concerns) != len(submission.qa_concerns) or set(concerns) != high:
        reasons.append("high direct QA findings lack exact, unique reviewer attribution")
    if any(item.outcome == "defect" for item in concerns.values()):
        reasons.append("reviewer confirms an unresolved high direct QA defect")
    evaluation = evaluate_review(
        hypothesis,
        review,
        review_artifact=submission.review,
        legacy_direct_score=qa.direct_metrics.overall_direct_score,
    )
    recorded = FidelityEvaluationV01.model_validate_json(read_artifact(root, submission.evaluation))
    if evaluation != recorded:
        raise ValueError("review evaluation was not derived from the exact evidence")
    return review, evaluation, reasons


def _technical_status(root, request, evidence):
    """Check native reopen/topology/editability and, for final selection, independent import."""
    read_artifact(root, request.candidate_scene)
    read_artifact(root, request.blend)
    report = json.loads(read_artifact(root, request.diagnostics))
    reasons = []
    if (
        request.candidate_scene.sha256 != evidence.scene_spec.sha256
        or report.get("source_blend_sha256") != request.blend.sha256
        or report.get("scene_spec_sha256") != request.candidate_scene.sha256
        or report.get("build_fingerprint") != evidence.build_fingerprint
        or report.get("source_unchanged") is not True
        or report.get("blender_version") != "5.0.1"
    ):
        raise ValueError("native diagnostics differ from the rendered source")
    topology = report.get("topology", [])
    if not topology:
        reasons.append("native topology is missing")
    for item in topology:
        for domain in ("authored", "evaluated"):
            stats = item.get(domain, {})
            if not stats.get("closed_outward_orientation") or any(
                stats.get(key, 1) != 0
                for key in (
                    "degenerate_faces",
                    "non_manifold_edges",
                    "edge_winding_conflicts",
                    "boundary_edges",
                )
            ):
                reasons.append(f"invalid {domain} topology")
        if any(
            item["authored"].get(key, 0) < request.minimum_quad_ratio
            for key in ("quad_face_ratio", "quad_area_ratio")
        ):
            reasons.append("authored quad count or area ratio is below the frozen minimum")
    for field in ("self_intersection", "editability"):
        rows = report.get(field, [])
        if len(rows) != len(topology) or not rows:
            reasons.append(f"missing {field} evidence")
        for row in rows:
            if field == "self_intersection" and row.get("passed") is not True:
                reasons.append("self-intersection check did not pass")
            if field == "editability" and not (
                row.get("restored_exactly") is True
                and row.get("original_untouched") is True
                and row.get("moved_vertices", 0) > 0
            ):
                reasons.append("native edit/restore diagnostic did not pass")
    views = report.get("views", [])
    if len(views) != 4 or len({v["name"] for v in views}) != 4:
        reasons.append("four distinct neutral views are required")
    for view in views:
        path = (root / request.diagnostics.path).parent / f"{view['name']}.png"
        if artifact_at(root, path).sha256 != view["sha256"]:
            raise ValueError("native diagnostic view changed")
    if request.purpose == "final":
        if request.glb is None or request.roundtrip is None:
            return "incomplete", reasons + ["final selection needs GLB and independent import"]
        read_artifact(root, request.glb)
        imported = json.loads(read_artifact(root, request.roundtrip))
        if (
            imported.get("glb_sha256") != request.glb.sha256
            or imported.get("source_blend_sha256") != request.blend.sha256
        ):
            raise ValueError("clean import belongs to another source or GLB")
        if not (
            imported.get("status") == "passed"
            and imported.get("independent_import") is True
            and imported.get("source_unchanged") is True
            and imported.get("blender_version") == "5.0.1"
        ):
            reasons.append("independent import did not pass")
    return ("failed" if reasons else "passed"), reasons


def derive_validation_decision(root: Path, request_artifact: FidelityArtifact):
    """Recompute an opt-in decision from both reviewers, exact actual renders and native proof."""
    request = ReferenceValidationRequestV01.model_validate_json(
        read_artifact(root, request_artifact)
    )
    submissions = [request.reviews.author, request.reviews.independent]
    loaded = [_load_review(root, item) for item in submissions]
    reviews, evaluations = [r[0] for r in loaded], [r[1] for r in loaded]
    reasons = [reason for row in loaded for reason in row[2]]
    if reviews[0].evidence != reviews[1].evidence or reviews[0].hypothesis != reviews[1].hypothesis:
        raise ValueError("reviewers did not inspect the same source, views and requirements")
    ratings = [{a.feature_id: a.outcome for a in r.assessments} for r in reviews]
    visual = (
        "disagreement"
        if ratings[0] != ratings[1]
        else "unscorable"
        if any(e.outcome == "unscorable" for e in evaluations)
        else "needs_revision"
        if reasons or any(e.outcome != "visually_satisfied" for e in evaluations)
        else "satisfied"
    )
    comparisons = []
    for baseline in request.baselines:
        for index, submission in enumerate((baseline.author, baseline.independent)):
            before, previous, _ = _load_review(root, submission)
            result = compare_evaluations(
                previous,
                evaluations[index],
                before_artifact=submission.evaluation,
                after_artifact=submissions[index].evaluation,
                before_review=before,
                after_review=reviews[index],
            )
            if _comparison_conditions(root, before) != _comparison_conditions(root, reviews[index]):
                result = result.model_copy(update={"outcome": "incomparable"})
            comparisons.append(result)
    comparison = (
        "not_required"
        if not request.comparison_required
        else "improved"
        if comparisons and all(c.outcome == "improved" for c in comparisons)
        else "not_proven"
    )
    technical, technical_reasons = _technical_status(root, request, reviews[0].evidence)
    reasons.extend(technical_reasons)
    if visual != "satisfied":
        reasons.append(f"visual review: {visual}")
    if comparison == "not_proven":
        reasons.append("same-condition improvement is not proven against every frozen anchor")
    return ReferenceValidationDecisionV01(
        request=request_artifact,
        technical_status=technical,
        visual_status=visual,
        comparison_status=comparison,
        selection_status="eligible" if technical == "passed" and not reasons else "blocked",
        evaluations=evaluations,
        comparisons=comparisons,
        reasons=sorted(set(reasons)),
    )


def publish_validation_decision(root: Path, request_path: Path, output: Path):
    """Publish a derived decision without rewriting the request or historical quality records."""
    return publish(root, output, derive_validation_decision(root, artifact_at(root, request_path)))


def require_validated_selection(
    root: Path,
    decision_artifact: FidelityArtifact,
    scene_artifact: FidelityArtifact,
    *,
    final=False,
):
    """Reject forged/stale/failed decisions before validated export or final-result selection."""
    recorded = ReferenceValidationDecisionV01.model_validate_json(
        read_artifact(root, decision_artifact)
    )
    actual = derive_validation_decision(root, recorded.request)
    request = ReferenceValidationRequestV01.model_validate_json(read_artifact(root, actual.request))
    if recorded != actual or request.candidate_scene != scene_artifact:
        raise ValueError("decision changed or belongs to another candidate")
    if actual.selection_status != "eligible" or (final and request.purpose != "final"):
        raise ValueError("visual/technical validation blocks final selection")
    return actual
