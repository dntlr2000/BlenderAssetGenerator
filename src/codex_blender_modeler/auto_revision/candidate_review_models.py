"""Hash-bound contracts for isolated standard revision candidate review."""

from __future__ import annotations

from datetime import datetime
from pathlib import PurePosixPath
from typing import Literal

from pydantic import Field, field_validator, model_validator

from ..models import StrictModel

SHA256_PATTERN = r"^[0-9a-f]{64}$"
TRIAL_ID_PATTERN = r"^[a-z0-9][a-z0-9._-]{0,95}$"


def _validate_relative_path(value: str) -> str:
    """Require one normalized job-relative path without traversal or drive syntax."""

    if not value or "\x00" in value or "\\" in value or ":" in value or value.startswith("/"):
        raise ValueError("candidate-review paths must be normalized job-relative POSIX paths")
    parts = PurePosixPath(value).parts
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError("candidate-review paths must not escape the owning job")
    return value


class CandidateReviewArtifact(StrictModel):
    """Bind one immutable candidate-review artifact to its job-relative path and hash."""

    path: str
    sha256: str = Field(pattern=SHA256_PATTERN)

    @field_validator("path")
    @classmethod
    def validate_path(cls, value: str) -> str:
        """Keep artifact references portable and contained by the owning job."""

        return _validate_relative_path(value)


class CandidateReviewScore(StrictModel):
    """Record the comparable direct-reference scores used for one review decision."""

    baseline_direct_score: float = Field(ge=0, le=1)
    candidate_direct_score: float = Field(ge=0, le=1)
    direct_score_delta: float
    baseline_silhouette_iou: float = Field(ge=0, le=1)
    candidate_silhouette_iou: float = Field(ge=0, le=1)
    silhouette_delta: float
    minimum_direct_improvement: float = Field(ge=0, le=1)


class CandidateReviewDecision(StrictModel):
    """Freeze an isolated before/after evaluation before canonical promotion approval."""

    schema_version: Literal["0.6.0"] = "0.6.0"
    review_kind: Literal["standard_candidate_review_v1"] = "standard_candidate_review_v1"
    job_id: str
    trial_id: str = Field(pattern=TRIAL_ID_PATTERN)
    workflow_id: str | None = None
    input_fingerprint: str = Field(pattern=SHA256_PATTERN)
    source_hashes: dict[str, str]
    revision_plan: CandidateReviewArtifact
    baseline_scene_spec: CandidateReviewArtifact
    candidate_scene_spec: CandidateReviewArtifact
    revision_diff: CandidateReviewArtifact
    baseline_blend: CandidateReviewArtifact
    candidate_blend: CandidateReviewArtifact
    baseline_inventory: CandidateReviewArtifact
    candidate_inventory: CandidateReviewArtifact
    baseline_validation: CandidateReviewArtifact
    candidate_validation: CandidateReviewArtifact
    baseline_qa_report: CandidateReviewArtifact
    candidate_qa_report: CandidateReviewArtifact
    baseline_qa_request: CandidateReviewArtifact
    candidate_qa_request: CandidateReviewArtifact
    baseline_qa_manifest: CandidateReviewArtifact
    candidate_qa_manifest: CandidateReviewArtifact
    baseline_constraints: CandidateReviewArtifact | None = None
    candidate_constraints: CandidateReviewArtifact | None = None
    structural_comparison: CandidateReviewArtifact | None = None
    changed_ids: list[str] = Field(default_factory=list)
    preserved_ids: list[str] = Field(default_factory=list)
    changed_paths: list[list[str | int]] = Field(default_factory=list)
    scores: CandidateReviewScore
    status: Literal["promotable", "not_improved", "regressed", "unscorable"]
    promotable: bool
    approval_required: Literal[True] = True
    blockers: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    evaluated_at: datetime

    @field_validator("source_hashes")
    @classmethod
    def validate_source_hashes(cls, value: dict[str, str]) -> dict[str, str]:
        """Require non-empty normalized source keys and exact lowercase SHA-256 values."""

        if not value:
            raise ValueError("candidate review requires exact source hashes")
        for path, digest in value.items():
            _validate_relative_path(path)
            if len(digest) != 64 or any(
                character not in "0123456789abcdef" for character in digest
            ):
                raise ValueError(f"invalid source SHA-256 for {path}")
        return dict(sorted(value.items()))

    @model_validator(mode="after")
    def validate_decision(self) -> CandidateReviewDecision:
        """Keep promotion eligibility, status, and changed-ID membership consistent."""

        if self.promotable != (self.status == "promotable"):
            raise ValueError("candidate-review promotable flag must match status")
        if self.promotable and self.blockers:
            raise ValueError("promotable candidate review cannot contain blockers")
        if len(self.changed_ids) != len(set(self.changed_ids)):
            raise ValueError("candidate-review changed IDs must be unique")
        if len(self.preserved_ids) != len(set(self.preserved_ids)):
            raise ValueError("candidate-review preserved IDs must be unique")
        if set(self.changed_ids).intersection(self.preserved_ids):
            raise ValueError("changed and preserved candidate-review IDs must be disjoint")
        return self


class AuthoringCandidateDecisionV01(CandidateReviewDecision):
    """Select compact native diagnostics explicitly, retaining legacy five-view decisions."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    review_kind: Literal["authoring_candidate_review_v1"] = "authoring_candidate_review_v1"
    baseline_authoring_diagnostics: CandidateReviewArtifact
    candidate_authoring_diagnostics: CandidateReviewArtifact
    authoring_mandate_sha256: str = Field(pattern=SHA256_PATTERN)
    candidate_geometry_dependencies: dict[str, str]
    approval_required: Literal[False] = False
    policy_authorization_required: Literal[True] = True
    comparison_kind: Literal["geometry", "camera_only"] = "geometry"
    comparison_baseline_scene_spec: CandidateReviewArtifact | None = None


class AuthoringUVCandidateDecisionV02(AuthoringCandidateDecisionV01):
    """Bind UV-only equivalence and actual UV proof without claiming geometry improvement."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    review_kind: Literal["authoring_uv_candidate_review_v1"] = "authoring_uv_candidate_review_v1"
    comparison_kind: Literal["uv_only"] = "uv_only"
    uv_equivalence: CandidateReviewArtifact
    epoch_reservation: CandidateReviewArtifact
    geometry_improvement_claimed: Literal[False] = False

    @model_validator(mode="after")
    def validate_uv_semantics(self):
        """Forbid camera substitution and state that the UV gate is technical equivalence."""
        if self.comparison_baseline_scene_spec is not None:
            raise ValueError("UV-only comparison cannot replace the original camera baseline")
        if self.scores.minimum_direct_improvement != 0.0:
            raise ValueError(
                "UV-only gate records zero geometry-improvement requirement explicitly"
            )
        return self


class AuthoringQualityCandidateDecisionV03(AuthoringCandidateDecisionV01):
    """Separate exterior-detail eligibility from legacy score improvement and UV equivalence."""

    schema_version: Literal["0.3.0"] = "0.3.0"
    review_kind: Literal["authoring_exterior_detail_review_v1"] = (
        "authoring_exterior_detail_review_v1"
    )
    comparison_kind: Literal["exterior_detail_improved"] = "exterior_detail_improved"
    exterior_scope_proof: CandidateReviewArtifact
    comparison_conditions: CandidateReviewArtifact
    material_readiness: Literal[False] = False
    epoch_reservation: CandidateReviewArtifact
    paired_visual_review_required: Literal[True] = True
    hidden_interior_authorized: Literal[False] = False
    human_acceptance: Literal[False] = False

    @model_validator(mode="after")
    def validate_exterior_semantics(self):
        """Keep the fixed-camera nonregression gate explicit without changing legacy +.001."""
        if self.comparison_baseline_scene_spec is not None:
            raise ValueError("exterior detail cannot substitute its fixed camera baseline")
        if self.scores.minimum_direct_improvement != 0.0:
            raise ValueError("exterior detail records an explicit nonregression threshold")
        if self.promotable and (
            self.scores.direct_score_delta < -0.000001 or self.scores.silhouette_delta < -0.000001
        ):
            raise ValueError("exterior detail eligibility requires fixed-camera nonregression")
        return self


def parse_authoring_candidate_decision(raw):
    """Dispatch explicit UV decisions without reinterpreting legacy geometry records."""
    import json

    payload = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
    model = (
        AuthoringQualityCandidateDecisionV03
        if payload.get("review_kind") == "authoring_exterior_detail_review_v1"
        else AuthoringUVCandidateDecisionV02
        if payload.get("review_kind") == "authoring_uv_candidate_review_v1"
        else AuthoringCandidateDecisionV01
        if payload.get("review_kind") == "authoring_candidate_review_v1"
        else CandidateReviewDecision
    )
    return model.model_validate_json(json.dumps(payload))


class CandidateReviewApproval(StrictModel):
    """Record one exact, user-authored, single-use candidate promotion approval."""

    schema_version: Literal["0.6.0"] = "0.6.0"
    approval_kind: Literal["candidate_review_promotion_v1"] = "candidate_review_promotion_v1"
    approval_id: str
    job_id: str
    trial_id: str = Field(pattern=TRIAL_ID_PATTERN)
    decision_sha256: str = Field(pattern=SHA256_PATTERN)
    baseline_scene_spec_sha256: str = Field(pattern=SHA256_PATTERN)
    candidate_scene_spec_sha256: str = Field(pattern=SHA256_PATTERN)
    approved_by: Literal["user"] = "user"
    approval_note: str | None = Field(default=None, max_length=1000)
    approved_at: datetime
    one_time: Literal[True] = True
    used: bool = False
    used_at: datetime | None = None

    @model_validator(mode="after")
    def validate_usage(self) -> CandidateReviewApproval:
        """Require one consumption timestamp exactly when the approval is used."""

        if self.used != (self.used_at is not None):
            raise ValueError("candidate-review used state and used_at must agree")
        return self


class CandidateReviewPromotionReceipt(StrictModel):
    """Bind canonical promotion and final rebuild evidence to one approved decision."""

    schema_version: Literal["0.6.0"] = "0.6.0"
    promotion_kind: Literal["candidate_review_promotion_v1"] = "candidate_review_promotion_v1"
    job_id: str
    trial_id: str = Field(pattern=TRIAL_ID_PATTERN)
    workflow_id: str | None = None
    decision_sha256: str = Field(pattern=SHA256_PATTERN)
    approval_identity_sha256: str = Field(pattern=SHA256_PATTERN)
    previous_canonical_sha256: str = Field(pattern=SHA256_PATTERN)
    candidate_scene_spec_sha256: str = Field(pattern=SHA256_PATTERN)
    final_canonical_sha256: str = Field(pattern=SHA256_PATTERN)
    archived_scene_spec: CandidateReviewArtifact | None = None
    final_blend: CandidateReviewArtifact
    final_inventory: CandidateReviewArtifact
    final_validation: CandidateReviewArtifact
    final_build_fingerprint: str = Field(pattern=SHA256_PATTERN)
    status: Literal["promoted", "rolled_back"]
    promoted_at: datetime
    notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_final_hash(self) -> CandidateReviewPromotionReceipt:
        """Require successful promotion to leave the candidate as the canonical SceneSpec."""

        if self.status == "promoted" and (
            self.final_canonical_sha256 != self.candidate_scene_spec_sha256
        ):
            raise ValueError("promoted receipt must preserve the exact candidate hash")
        if self.status == "rolled_back" and (
            self.final_canonical_sha256 != self.previous_canonical_sha256
        ):
            raise ValueError("rolled-back receipt must restore the previous canonical hash")
        return self


class AuthoringCandidatePromotionReceiptV01(CandidateReviewPromotionReceipt):
    """Keep native CAS/rebuild evidence while identifying host policy rather than user approval."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    promotion_kind: Literal["authoring_policy_promotion_v1"] = "authoring_policy_promotion_v1"
    authority_kind: Literal["host_authoring_policy"] = "host_authoring_policy"
    human_approval: Literal[False] = False
    policy_decision: CandidateReviewArtifact


def parse_candidate_promotion_receipt(payload: dict) -> CandidateReviewPromotionReceipt:
    """Dispatch explicit new policy receipts without changing historical receipt meaning."""
    model = (
        AuthoringCandidatePromotionReceiptV01
        if payload.get("promotion_kind") == "authoring_policy_promotion_v1"
        else CandidateReviewPromotionReceipt
    )
    import json

    return model.model_validate_json(json.dumps(payload))


class CandidateReviewReportManifest(StrictModel):
    """Bind one derived human review PDF to exact candidate decision evidence."""

    schema_version: Literal["0.6.0"] = "0.6.0"
    report_kind: Literal["candidate_review_v1"] = "candidate_review_v1"
    job_id: str
    trial_id: str = Field(pattern=TRIAL_ID_PATTERN)
    decision: CandidateReviewArtifact
    pdf: CandidateReviewArtifact
    sources: list[CandidateReviewArtifact] = Field(min_length=1)
    source_fingerprint: str = Field(pattern=SHA256_PATTERN)
    font: str
    generated_at: datetime
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_sources(self) -> CandidateReviewReportManifest:
        """Require the exact decision artifact to participate in the PDF source set."""

        identities = {(item.path, item.sha256) for item in self.sources}
        if (self.decision.path, self.decision.sha256) not in identities:
            raise ValueError("candidate-review PDF sources must include the exact decision")
        return self
