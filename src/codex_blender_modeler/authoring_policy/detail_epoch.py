"""Explicit finite UV/detail successor proposals, separate from immutable V01 supplements."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from ..models import SceneSpec
from . import service
from .epoch_history import EpochHistoryV01, make_epoch_history, validate_epoch_history
from .models import AuthoringArtifactV01, AuthoringCostV01, AuthoringMandateV01, Digest, StrictModel
from .supplement import StandardSupplementProposalV01, SupplementSourceValidationV01
from .supplement_runtime import SupplementActivationV01


class DetailEpochScopeV02(StrictModel):
    """Explicit roles forbid disguising topology/UV changes as local materials."""

    uv_targets: list[str] = Field(
        min_length=1, description="SceneSpec object IDs authorized for UV authoring"
    )
    uv_method: Literal["authored_per_loop_uv_payload"] = "authored_per_loop_uv_payload"
    surface_detail_targets: list[str] = Field(
        min_length=1, description="SceneSpec object IDs authorized as appearance-detail parents"
    )
    surface_detail_mode: Literal["atlas_shader_appearance"] = "atlas_shader_appearance"
    physical_engraving_claim: Literal[False] = False
    material_targets: list[str] = Field(
        min_length=1, description="SceneSpec material IDs authorized for material correction"
    )
    camera_changes: Literal[False] = False
    delivery_allowed: Literal[False] = False
    uv_requires_non_uv_equivalence: Literal[True] = True
    material_requires_geometry_uv_equivalence: Literal[True] = True

    @model_validator(mode="after")
    def unique_targets(self):
        """Require explicit unique semantic IDs independently for each actual scope."""
        for values in (self.uv_targets, self.surface_detail_targets, self.material_targets):
            if len(values) != len(set(values)) or any(not value for value in values):
                raise ValueError("epoch scope target IDs must be unique and nonempty")
        return self


class DetailEpochLimitsV02(StrictModel):
    """A finite priced successor, not a loop that renews itself after exhaustion."""

    uv_authoring: Literal[1] = 1
    structural_detail: Literal[0] = 0
    local_material: Literal[2] = 2
    final_qa: Literal[1] = 1
    strategy_switches: int = Field(default=1, ge=0, le=1)
    camera_changes: Literal[0] = 0
    technical_retries: Literal[0] = 0
    resources: AuthoringCostV01 = Field(
        default_factory=lambda: AuthoringCostV01(
            build=6,
            inventory=8,
            qa_sets=5,
            qa_evaluations=5,
            diagnostic_images=8,
            promotion=3,
            native_calls=27,
        )
    )

    @model_validator(mode="after")
    def exact_finite_ceiling(self):
        """Reject any silent closure, materialization, recovery or native expansion."""
        caps = dict(
            materialize=0,
            build=6,
            inventory=8,
            closure=0,
            qa_sets=5,
            qa_evaluations=5,
            diagnostic_images=8,
            promotion=3,
            recovery=0,
            native_calls=27,
        )
        if any(value > caps[name] for name, value in self.resources.model_dump().items()):
            raise ValueError("detail epoch finite resource ceiling exceeded")
        if self.resources.qa_sets < 1 or self.resources.native_calls < 1:
            raise ValueError("detail epoch must fund final QA")
        return self


class DetailEpochParentOutcomeV02(StrictModel):
    """Actual host closure observation; failed history is retained and residual is not reused."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    kind: Literal["standard_epoch_parent_outcome"] = "standard_epoch_parent_outcome"
    parent_proposal: AuthoringArtifactV01
    parent_activation: AuthoringArtifactV01
    ledger_sequence: int = Field(ge=1)
    ledger_head_sha256: Digest
    reserved_usage: dict[str, int]
    outcome: Literal["scope_inadequate_for_new_uv_evidence", "finite_reserve_exhausted"]
    findings: list[AuthoringArtifactV01] = Field(min_length=1)
    unspent_capacity_treatment: Literal["held_not_transferred"] = "held_not_transferred"
    human_approval: Literal[False] = False


class AppearanceMetadataAppendV02(StrictModel):
    """Exact optional appearance-only authored-plan append, never geometry scope expansion."""

    baseline_modeling_plan: AuthoringArtifactV01
    candidate_modeling_plan: AuthoringArtifactV01
    added_detail_ids: list[str] = Field(min_length=1)
    target_ids: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_ids(self):
        """Bind nonempty distinct IDs for both added decisions and existing geometry targets."""
        for values in (self.added_detail_ids, self.target_ids):
            if len(values) != len(set(values)) or any(not value for value in values):
                raise ValueError("metadata append IDs must be unique and nonempty")
        return self


class StandardDetailEpochProposalV02(StrictModel):
    """New epoch scope requires explicit evidence and a closed immutable predecessor."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    kind: Literal["standard_detail_epoch_proposal"] = "standard_detail_epoch_proposal"
    epoch_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")
    epoch_sequence: int = Field(ge=1)
    job_id: str
    original_request: str = Field(min_length=1)
    original_request_sha256: Digest
    continuation_authority_excerpt: str = Field(min_length=1)
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    human_approval: Literal[False] = False
    status: Literal["pending_activation"] = "pending_activation"
    executable: Literal[False] = False
    mandate: AuthoringArtifactV01
    reference: AuthoringArtifactV01
    parent_proposal: AuthoringArtifactV01
    parent_activation: AuthoringArtifactV01
    parent_outcome: AuthoringArtifactV01
    baseline_scene: AuthoringArtifactV01
    source_before: Digest
    proposed_source_sha256: Digest
    source_validation: AuthoringArtifactV01
    reason: str = Field(min_length=1)
    findings: list[AuthoringArtifactV01] = Field(min_length=1)
    history: EpochHistoryV01
    appearance_metadata_append: AppearanceMetadataAppendV02 | None = None
    scope: DetailEpochScopeV02
    limits: DetailEpochLimitsV02

    @model_validator(mode="after")
    def exact_request(self):
        """Bind exact request wording and literal evidence, never synthesize approval."""
        if (
            hashlib.sha256(self.original_request.encode()).hexdigest()
            != self.original_request_sha256
        ):
            raise ValueError("epoch request hash differs")
        if self.continuation_authority_excerpt not in self.original_request:
            raise ValueError("epoch authority excerpt is not literal original request")
        if self.job_id != self.history.job_id:
            raise ValueError("epoch history belongs to another job")
        return self


class DetailEpochParentOutcomeV03(DetailEpochParentOutcomeV02):
    """Retain exact terminal native failure as a reason for a new finite request scope."""

    schema_version: Literal["0.3.0"] = "0.3.0"
    outcome: Literal["native_authoring_failed"] = "native_authoring_failed"


class StandardDetailEpochProposalV03(StandardDetailEpochProposalV02):
    """Explicit failed-epoch successor; never an automatic retry or budget refund."""

    schema_version: Literal["0.3.0"] = "0.3.0"
    epoch_sequence: int = Field(ge=2)
    failed_workflow_state: AuthoringArtifactV01
    failed_attempt: AuthoringArtifactV01
    corrected_candidate: AuthoringArtifactV01


class MaterialFinishLimitsV01(StrictModel):
    """One material correction and final QA, with no geometry or retry reserve."""

    uv_authoring: Literal[0] = 0
    structural_detail: Literal[0] = 0
    local_material: Literal[1] = 1
    final_qa: Literal[1] = 1
    strategy_switches: int = Field(default=1, ge=0, le=1)
    camera_changes: Literal[0] = 0
    technical_retries: Literal[0] = 0
    resources: AuthoringCostV01 = Field(
        default_factory=lambda: AuthoringCostV01(
            build=1, inventory=2, qa_sets=2, qa_evaluations=2, promotion=1, native_calls=6
        )
    )

    @model_validator(mode="after")
    def exact_finite_ceiling(self):
        """Reject extra resource allowance instead of borrowing old unused reserve."""
        expected = AuthoringCostV01(
            build=1, inventory=2, qa_sets=2, qa_evaluations=2, promotion=1, native_calls=6
        )
        if self.resources != expected:
            raise ValueError("material finish requires exactly the finite six-call reserve")
        return self


class DetailEpochParentOutcomeV04(DetailEpochParentOutcomeV02):
    """A completed native material review demonstrates an unresolved visual regression."""

    schema_version: Literal["0.4.0"] = "0.4.0"
    outcome: Literal["material_visual_regression"] = "material_visual_regression"


class StandardMaterialEpochProposalV04(StandardDetailEpochProposalV02):
    """Explicit material-only successor retains current UV and applied modeling metadata."""

    schema_version: Literal["0.4.0"] = "0.4.0"
    epoch_sequence: int = Field(ge=2)
    limits: MaterialFinishLimitsV01 = Field(default_factory=MaterialFinishLimitsV01)
    appearance_metadata_append: Literal[None] = None
    retained_modeling_plan: AuthoringArtifactV01
    basis_review: AuthoringArtifactV01
    parent_material_workflow_state: AuthoringArtifactV01


class QualityEpochScopeV05(DetailEpochScopeV02):
    """Reference-visible exterior topology; never hidden chamber/interior authority."""

    structural_targets: list[str] = Field(min_length=1)
    added_object_ids: list[str] = Field(default_factory=list)
    visible_features: list[Literal["plates", "bolts", "layered_decoration", "muzzle_rim"]] = Field(
        min_length=1
    )
    hidden_interior_allowed: Literal[False] = False
    uv_requires_non_uv_equivalence: Literal[False] = False
    surface_detail_mode: Literal["exterior_geometry_and_atlas"] = "exterior_geometry_and_atlas"

    bevel_width_reductions: dict[str, float] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def exact_exterior_scope(self):
        """Reject duplicate/new-ID collisions and preserve explicit existing target ownership."""
        for values in (self.structural_targets, self.added_object_ids, self.visible_features):
            if len(values) != len(set(values)) or any(not value for value in values):
                raise ValueError("quality scope IDs/features must be unique")
        if set(self.added_object_ids) & set(self.structural_targets):
            raise ValueError("quality added IDs collide with existing targets")
        if not set(self.structural_targets).issubset(self.surface_detail_targets):
            raise ValueError("quality structural targets exceed visible surface targets")
        if not set(self.bevel_width_reductions).issubset(self.structural_targets) or any(
            not 0 < value < float("inf") for value in self.bevel_width_reductions.values()
        ):
            raise ValueError("bevel width reductions must be finite positive declared targets")
        return self


class QualityEpochLimitsV05(DetailEpochLimitsV02):
    """One topology+UV candidate, two material candidates, one final QA; no automatic renewal."""

    uv_authoring: Literal[0] = 0
    structural_detail: int = Field(default=1, ge=0, le=1)
    local_material: int = Field(default=2, ge=0, le=2)

    @model_validator(mode="after")
    def exact_finite_ceiling(self):
        """Price explicit bounded roles exactly; no empty QA-only renewal or unused surplus."""
        structure, material = self.structural_detail, self.local_material
        if structure + material == 0:
            raise ValueError("quality successor needs an evidenced correction, not QA-only renewal")
        expected = AuthoringCostV01(
            build=4 * structure + material,
            inventory=4 * structure + 2 * material,
            qa_sets=2 * structure + material + 1,
            qa_evaluations=2 * structure + material + 1,
            diagnostic_images=8 * structure,
            promotion=structure + material,
            native_calls=16 * structure + 5 * material + 1,
        )
        if self.resources != expected:
            raise ValueError("quality resource reserve must match exact finite role pricing")
        return self


class QualityEpochParentOutcomeV05(DetailEpochParentOutcomeV02):
    """Actual unresolved exterior quality observation, not a fabricated failed operation."""

    schema_version: Literal["0.5.0"] = "0.5.0"
    outcome: Literal["unresolved_reference_visible_quality"] = (
        "unresolved_reference_visible_quality"
    )


class StandardQualityEpochProposalV05(StandardDetailEpochProposalV02):
    """Reusable explicit finite exterior correction, each issuance bound to fresh real QA."""

    schema_version: Literal["0.5.0"] = "0.5.0"
    epoch_sequence: int = Field(ge=2)
    scope: QualityEpochScopeV05
    limits: QualityEpochLimitsV05
    appearance_metadata_append: Literal[None] = None
    retained_modeling_plan: AuthoringArtifactV01
    paired_modeling_plan: AuthoringArtifactV01 | None = None
    geometry_appearance_decisions: AuthoringArtifactV01 | None = None
    superseded_surface_detail_ids: list[str] = Field(default_factory=list)
    basis_review: AuthoringArtifactV01
    parent_material_workflow_state: AuthoringArtifactV01

    @model_validator(mode="after")
    def exact_paired_declaration(self):
        """Bind exact paired geometry evidence without granting generic metadata rights."""
        if (self.paired_modeling_plan is None) != (self.geometry_appearance_decisions is None):
            raise ValueError("quality paired plan requires exact geometry appearance evidence")
        if self.limits.structural_detail == 0 and (
            self.paired_modeling_plan is not None or self.scope.added_object_ids
        ):
            raise ValueError("material-only quality epoch cannot change geometry or paired plan")
        if self.superseded_surface_detail_ids and self.paired_modeling_plan is None:
            raise ValueError("quality detail supersession requires paired plan")
        if len(set(self.superseded_surface_detail_ids)) != len(self.superseded_surface_detail_ids):
            raise ValueError("quality superseded detail IDs repeat")
        return self


def parse_detail_epoch(raw):
    """Dispatch known companion versions without changing legacy V02 serialization."""
    value = json.loads(raw)
    version = value.get("schema_version")
    if version == "0.2.0":
        return StandardDetailEpochProposalV02.model_validate(value)
    if version == "0.3.0":
        return StandardDetailEpochProposalV03.model_validate(value)
    if version == "0.4.0":
        return StandardMaterialEpochProposalV04.model_validate(value)
    if version == "0.5.0":
        return StandardQualityEpochProposalV05.model_validate(value)
    raise ValueError("unsupported detail epoch proposal version")


def validate_detail_epoch_proposal(repo: Path, root: Path, model: StandardDetailEpochProposalV02):
    """Validate a first successor over V01+V04 without publishing or granting execution."""
    # Later epoch versions require their own explicit implemented parser; never guess recursion.
    successor = isinstance(model, StandardDetailEpochProposalV03)
    material_successor = isinstance(model, StandardMaterialEpochProposalV04)
    quality_successor = isinstance(model, StandardQualityEpochProposalV05)
    if not (successor or material_successor or quality_successor) and model.epoch_sequence != 1:
        raise ValueError("later detail epoch runtime is not implemented")
    if model.job_id != root.name or model.proposed_source_sha256 != service.source_digest():
        raise ValueError("detail epoch job/runtime differs")
    if (
        model.mandate.path != "authoring_policy/mandate.json"
        or model.baseline_scene.path != "analysis/scene_spec.json"
    ):
        raise ValueError("detail epoch must bind original mandate/current canonical")
    mandate = AuthoringMandateV01.model_validate_json(
        service.verify_artifact(root, model.mandate).read_bytes()
    )
    if (
        mandate.request != model.original_request
        or mandate.request_sha256 != model.original_request_sha256
        or mandate.reference != model.reference
    ):
        raise ValueError("detail epoch original request/reference differs")
    service.verify_artifact(root, model.reference)
    if quality_successor:
        from .quality_epoch_successor import validate_quality_parent

        parent = validate_quality_parent(root, model)
        for artifact in (model.paired_modeling_plan, model.geometry_appearance_decisions):
            if artifact is not None:
                service.verify_artifact(root, artifact)
        if model.paired_modeling_plan is not None:
            from .quality_paired import validate_quality_modeling_pair

            validate_quality_modeling_pair(root, model)
    elif material_successor:
        from .material_epoch_successor import validate_material_parent

        parent = validate_material_parent(root, model)
    elif successor:
        from .detail_epoch_successor import validate_failed_parent

        parent = validate_failed_parent(root, model)
    else:
        parent = StandardSupplementProposalV01.model_validate_json(
            service.verify_artifact(root, model.parent_proposal).read_bytes()
        )
        activation = SupplementActivationV01.model_validate_json(
            service.verify_artifact(root, model.parent_activation).read_bytes()
        )
        if (
            model.parent_proposal.path != "authoring_policy/supplement.json"
            or model.parent_activation.path != "authoring_policy/supplement_activation.json"
            or activation.proposal != model.parent_proposal
            or activation.job_id != root.name
            or activation.source_sha256 != parent.proposed_source_sha256
            or model.source_before != parent.proposed_source_sha256
            or parent.mandate != model.mandate
        ):
            raise ValueError("detail epoch predecessor chain differs")
    scene = SceneSpec.model_validate_json(
        service.verify_artifact(root, model.baseline_scene).read_bytes()
    )
    targets = set(model.scope.uv_targets + model.scope.surface_detail_targets)
    if scene.job_id != root.name or not targets.issubset({obj.id for obj in scene.objects}):
        raise ValueError("detail epoch semantic target is absent")
    if not set(model.scope.material_targets).issubset(
        {material.id for material in scene.materials}
    ):
        raise ValueError("detail epoch material target is absent from scene materials")
    if model.appearance_metadata_append is not None:
        patch = model.appearance_metadata_append
        if not set(patch.target_ids).issubset(set(model.scope.surface_detail_targets)):
            raise ValueError("metadata append targets exceed appearance scope")
        assignments = {obj.id: obj.material_id for obj in scene.objects}
        if any(
            assignments[target] not in model.scope.material_targets for target in patch.target_ids
        ):
            raise ValueError("metadata append object uses a material outside appearance scope")
        service.verify_artifact(root, patch.baseline_modeling_plan)
        service.verify_artifact(root, patch.candidate_modeling_plan)
    items = validate_epoch_history(root, model.history)
    if make_epoch_history(repo, root) != model.history:
        raise ValueError("detail epoch full live history changed")
    if quality_successor:
        existing = {obj.id for obj in scene.objects}
        if (
            not set(model.scope.structural_targets).issubset(existing)
            or set(model.scope.added_object_ids) & existing
        ):
            raise ValueError("quality structural/new object IDs differ from baseline")
    outcome_type = (
        QualityEpochParentOutcomeV05
        if quality_successor
        else DetailEpochParentOutcomeV04
        if material_successor
        else DetailEpochParentOutcomeV03
        if successor
        else DetailEpochParentOutcomeV02
    )
    outcome = outcome_type.model_validate_json(
        service.verify_artifact(root, model.parent_outcome).read_bytes()
    )
    if (
        outcome.parent_proposal != model.parent_proposal
        or outcome.parent_activation != model.parent_activation
        or outcome.ledger_sequence != model.history.ledger_sequence
        or outcome.ledger_head_sha256 != model.history.ledger_head_sha256
        or outcome.reserved_usage != model.history.reserved_usage
    ):
        raise ValueError("detail epoch closure does not bind full cumulative prefix")
    # Inherited old incomplete records stay incomplete; every parent V04 operation must close.
    for item in items[parent.history.ledger_sequence :]:
        result = root / f"authoring_policy/results/{item.sequence:04d}.json"
        if not result.is_file():
            raise ValueError("detail epoch predecessor still has an unclosed operation")
        workflow = item.operation_id.split(".")[0]
        state = root / f"workflows/{workflow}/state.json"
        if state.is_file() and json.loads(state.read_bytes()).get("status") not in {
            "completed",
            "cancelled",
            "failed",
        }:
            raise ValueError("detail epoch predecessor workflow is still active")
    validation = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, model.source_validation).read_bytes()
    )
    if (validation.source_before, validation.source_after) != (
        model.source_before,
        model.proposed_source_sha256,
    ):
        raise ValueError("detail epoch source validation differs")
    for artifact in [*model.findings, *outcome.findings, *validation.evidence]:
        service.verify_artifact(root, artifact)
    return {
        "status": "detail_epoch_proposal_valid_not_activated",
        "executable": False,
        "human_approval": False,
        "cumulative_reserved_usage": model.history.reserved_usage,
        "new_epoch_reserve": model.limits.resources.model_dump(),
    }
