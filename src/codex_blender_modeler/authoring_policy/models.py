"""Additive authoring authority; these records are never human approvals."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Profile = Literal["improvement_first_v1", "legacy_interactive"]


class StrictModel(BaseModel):
    """Reject undeclared authority and implicit type coercion in policy evidence."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class AuthoringCostV01(StrictModel):
    """Count actual native operations, separating renders from IQ evaluations."""

    materialize: int = Field(default=0, ge=0)
    build: int = Field(default=0, ge=0)
    inventory: int = Field(default=0, ge=0)
    closure: int = Field(default=0, ge=0)
    qa_sets: int = Field(default=0, ge=0)
    qa_evaluations: int = Field(default=0, ge=0)
    diagnostic_images: int = Field(default=0, ge=0)
    promotion: int = Field(default=0, ge=0)
    recovery: int = Field(default=0, ge=0)
    native_calls: int = Field(default=0, ge=0)


class AuthoringLimitsV01(StrictModel):
    """Bound a single lifetime mandate; switching strategies does not add versions."""

    initial_versions: int = Field(default=1, ge=0, le=1)
    structural_revisions: int = Field(default=3, ge=0, le=3)
    local_material_revisions: int = Field(default=2, ge=0, le=2)
    total_versions: int = Field(default=6, ge=1, le=6)
    strategy_switches: int = Field(default=1, ge=0, le=1)
    camera_changes: int = Field(default=1, ge=0, le=1)
    technical_retries: int = Field(default=1, ge=0, le=1)
    resources: AuthoringCostV01 = Field(
        default_factory=lambda: AuthoringCostV01(
            materialize=6,
            build=24,
            inventory=18,
            closure=6,
            qa_sets=7,
            qa_evaluations=18,
            diagnostic_images=28,
            promotion=12,
            recovery=1,
            native_calls=115,
        )
    )


class AuthoringArtifactV01(StrictModel):
    """Bind an immutable job-relative input by exact file bytes."""

    path: str = Field(min_length=1)
    sha256: Digest


class AuthoringSourceValidationV01(StrictModel):
    """Bind the archived old runtime and actual new-source verification evidence."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    source_before: Digest
    source_after: Digest
    previous_source_snapshot: AuthoringArtifactV01
    passed: Literal[True]
    evidence: list[AuthoringArtifactV01] = Field(min_length=1)
    human_acceptance: Literal[False] = False


class AuthoringContinuationV01(StrictModel):
    """Authorize one source-bound structural continuation without replacing its mandate."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    job_id: str = Field(min_length=1)
    request: str = Field(min_length=1)
    request_sha256: Digest
    mandate: AuthoringArtifactV01
    reference: AuthoringArtifactV01
    baseline_scene: AuthoringArtifactV01
    baseline_dependencies: dict[str, Digest]
    ledger_sequence: int = Field(ge=1)
    ledger_head_sha256: Digest
    prior_usage: dict[str, int]
    source_before: Digest
    source_after: Digest
    validation: AuthoringArtifactV01
    resource_delta: AuthoringCostV01 = Field(
        default_factory=lambda: AuthoringCostV01(qa_sets=2, diagnostic_images=2)
    )
    end_boundary: Literal["before_delivery_preparation"] = "before_delivery_preparation"
    human_acceptance: Literal[False] = False
    created_at: str

    @model_validator(mode="after")
    def validate_exact_extension(self):
        """Reject broader budgets, unchanged runtime or a rewritten production request."""
        import hashlib

        if self.resource_delta != AuthoringCostV01(qa_sets=2, diagnostic_images=2):
            raise ValueError("continuation permits only QA +2 and diagnostic images +2")
        if self.source_before == self.source_after:
            raise ValueError("continuation requires an explicit old-to-new source transition")
        if hashlib.sha256(self.request.encode("utf-8")).hexdigest() != self.request_sha256:
            raise ValueError("continuation request digest changed")
        if any(value < 0 for value in self.prior_usage.values()):
            raise ValueError("continuation cannot refund prior consumption")
        return self


class AuthoringMandateV01(StrictModel):
    """Record one real production request through QA, excluding all delivery work."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    profile: Literal["improvement_first_v1"] = "improvement_first_v1"
    job_id: str = Field(min_length=1)
    request: str = Field(min_length=1)
    request_sha256: Digest
    request_kind: Literal["production"] = "production"
    authority_source: Literal["actual_user_request"] = "actual_user_request"
    source_sha256: Digest
    reference: AuthoringArtifactV01
    limits: AuthoringLimitsV01 = Field(default_factory=AuthoringLimitsV01)
    previous_consumption: dict[str, int] = Field(default_factory=dict)
    prior_evidence: list[AuthoringArtifactV01] = Field(default_factory=list)
    end_boundary: Literal["before_delivery_preparation"] = "before_delivery_preparation"
    human_acceptance: Literal[False] = False
    created_at: str

    @model_validator(mode="after")
    def validate_consumption(self):
        """Reject negative historical counts rather than refunding prior work."""
        if any(value < 0 for value in self.previous_consumption.values()):
            raise ValueError("historical consumption cannot be negative")
        return self


class AuthoringPolicyDecisionV01(StrictModel):
    """Reserve exact host work once, with chain-bound nonrefundable costs."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    authority_kind: Literal["host_authoring_policy"] = "host_authoring_policy"
    human_approval: Literal[False] = False
    job_id: str
    mandate_sha256: Digest
    source_sha256: Digest
    sequence: int = Field(ge=1)
    previous_sha256: Digest | None
    operation_id: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,160}$")
    action: Literal[
        "author_initial",
        "revise_structure",
        "revise_local_material",
        "change_camera",
        "build",
        "materialize",
        "inventory",
        "closure",
        "qa",
        "diagnostics",
        "routine_gate",
        "promote",
        "technical_retry",
        "rollback",
    ]
    target_sha256: Digest
    current_source_sha256: Digest
    reason: str = Field(min_length=1)
    cost: AuthoringCostV01
    strategy_switch: bool = False
    created_at: str


class AuthoringPolicyDecisionV02(AuthoringPolicyDecisionV01):
    """Append an exact continuation decision to the unchanged original reservation chain."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    continuation: AuthoringArtifactV01
    continuation_role: Literal["materialize", "revision", "final_qa"]


class AuthoringOperationResultV01(StrictModel):
    """Close a reservation without refunding failure or assigning human acceptance."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    decision_sha256: Digest
    outcome: Literal["succeeded", "candidate_rejected", "failed", "rolled_back"]
    result_sha256: Digest
    created_at: str


class AuthoringFindingV01(StrictModel):
    """Separate revisable visual hypotheses from hard integrity/scope boundaries."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    candidate_sha256: Digest
    evidence: list[AuthoringArtifactV01] = Field(min_length=1)
    strategy: str = Field(min_length=1)
    defect: str = Field(min_length=1)
    kind: Literal[
        "structural",
        "local_material",
        "camera_assumption",
        "review_disagreement",
        "mesh_defect",
        "quality_satisfied",
        "integrity",
        "authority",
        "recovery_failed",
    ]
    explicit_requirement: bool = False
    improved: bool
    regression: bool = False
    comparison_conditions_sha256: Digest


class AuthoringRevisionIntentV01(StrictModel):
    """Declare a bounded correction hypothesis before reserving its existing workflow."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    job_id: str = Field(min_length=1)
    baseline_scene: AuthoringArtifactV01
    basis_review: AuthoringArtifactV01 | None = None
    purpose: Literal[
        "structural", "local_material", "camera", "technical_metadata", "material_initial"
    ]
    defect: str | None = Field(default=None, min_length=1)
    target_ids: list[str] = Field(default_factory=list)
    previous_strategy: str | None = Field(default=None, min_length=1)
    proposed_strategy: str = Field(min_length=1)
    hypothesis: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_correction(self):
        """Require exact prior findings for visual correction and unique semantic targets."""
        if len(self.target_ids) != len(set(self.target_ids)):
            raise ValueError("revision intent target IDs must be unique")
        if self.purpose in {"structural", "local_material", "camera"} and not self.target_ids:
            raise ValueError("visual correction requires explicit target IDs")
        if self.purpose in {"structural", "local_material", "camera"} and (
            self.basis_review is None or self.defect is None or self.previous_strategy is None
        ):
            raise ValueError("visual correction requires its exact prior finding and strategy")
        if self.purpose in {"technical_metadata", "material_initial"} and self.previous_strategy:
            raise ValueError("technical preparation cannot declare a visual strategy switch")
        return self


class AuthoringSourceTransitionV02(AuthoringContinuationV01):
    """Resume only remaining camera/material/QA authority after a verified source repair."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    resource_delta: AuthoringCostV01 = Field(default_factory=AuthoringCostV01)
    purpose: Literal["source_repair"] = "source_repair"

    @model_validator(mode="after")
    def validate_exact_extension(self):
        """Keep the original lifetime caps and bind the unchanged actual request."""
        import hashlib

        if self.resource_delta != AuthoringCostV01():
            raise ValueError("source repair cannot add or refund resources")
        if self.source_before == self.source_after:
            raise ValueError("source repair requires a changed runtime")
        if hashlib.sha256(self.request.encode("utf-8")).hexdigest() != self.request_sha256:
            raise ValueError("source repair request digest changed")
        if any(value < 0 for value in self.prior_usage.values()):
            raise ValueError("source repair cannot refund prior consumption")
        return self


class AuthoringPolicyDecisionV03(AuthoringPolicyDecisionV01):
    """Append zero-budget-extension source repair decisions without rewriting history."""

    schema_version: Literal["0.3.0"] = "0.3.0"
    continuation: AuthoringArtifactV01
    continuation_role: Literal["revision", "material", "final_qa"]


def parse_authoring_continuation(raw: bytes):
    """Select an explicit companion version, never silently migrate old contracts."""
    import json

    version = json.loads(raw).get("schema_version")
    if version == "0.1.0":
        return AuthoringContinuationV01.model_validate_json(raw)
    if version == "0.2.0":
        return AuthoringSourceTransitionV02.model_validate_json(raw)
    raise ValueError("unknown authoring continuation version")


class AuthoringUVRevisionIntentV02(AuthoringRevisionIntentV01):
    """Explicit UV-only correction, not a structural improvement or material-only edit."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    purpose: Literal["uv_authoring"] = "uv_authoring"

    @model_validator(mode="after")
    def require_uv_evidence(self):
        """Bind actual finding, current geometry, and exact UV target IDs."""
        if (
            not self.target_ids
            or self.basis_review is None
            or self.defect is None
            or self.previous_strategy is None
        ):
            raise ValueError("UV intent requires exact prior finding and targets")
        return self


def parse_authoring_revision_intent(raw):
    """Dispatch exact versions without widening V01 purpose or historical interpretation."""
    import json

    version = json.loads(raw).get("schema_version")
    if version == "0.1.0":
        return AuthoringRevisionIntentV01.model_validate_json(raw)
    if version == "0.2.0":
        return AuthoringUVRevisionIntentV02.model_validate_json(raw)
    raise ValueError("unknown authoring revision intent version")
