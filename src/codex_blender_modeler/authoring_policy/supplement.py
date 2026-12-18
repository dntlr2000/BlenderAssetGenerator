"""Finite Standard supplement proposals: validation alone creates no execution authority."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from ..autonomy_v2.delegation_models import StandardHistoryBindingV01
from ..autonomy_v2.standard_history import make_standard_history_binding, validate_standard_binding
from ..models import SceneSpec
from . import service
from .models import (
    AuthoringArtifactV01,
    AuthoringCostV01,
    AuthoringMandateV01,
    AuthoringSourceTransitionV02,
    Digest,
    StrictModel,
)


class StandardSupplementLimitsV01(StrictModel):
    """One finite extra correction cycle; neither camera nor delivery is included."""

    structural_revisions: int = Field(default=1, ge=0, le=1)
    local_material_revisions: int = Field(default=2, ge=0, le=2)
    total_versions: int = Field(default=3, ge=1, le=3)
    strategy_switches: int = Field(default=1, ge=0, le=1)
    camera_changes: Literal[0] = 0
    initial_versions: Literal[0] = 0
    technical_retries: Literal[0] = 0
    final_qa_runs: Literal[1] = 1
    resources: AuthoringCostV01

    @model_validator(mode="after")
    def finite_resources(self):
        """Reject unbounded or inconsistent additive reserves before any host activation."""
        if self.total_versions != self.structural_revisions + self.local_material_revisions:
            raise ValueError("supplement versions must equal its explicit corrections")
        ceilings = dict(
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
        if any(v > ceilings[k] for k, v in self.resources.model_dump().items()):
            raise ValueError("supplement resource ceiling exceeded")
        if self.resources.qa_sets < 1 or self.resources.native_calls < 1:
            raise ValueError("supplement must reserve final QA")
        return self


class SupplementSourceValidationV01(StrictModel):
    """Bind executed source checks as evidence, not human or Activation acceptance."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    source_before: Digest
    source_after: Digest
    passed: Literal[True]
    evidence: list[AuthoringArtifactV01] = Field(min_length=1)
    human_approval: Literal[False] = False
    activation_certified: Literal[False] = False


class StandardSupplementProposalV01(StrictModel):
    """Exact request-bound proposal, never human approval or an activated budget."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    kind: Literal["standard_supplement_proposal"] = "standard_supplement_proposal"
    status: Literal["pending_activation"] = "pending_activation"
    intended_authority: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    human_approval: Literal[False] = False
    executable: Literal[False] = False
    delivery_allowed: Literal[False] = False
    job_id: str = Field(min_length=1)
    original_request: str = Field(min_length=1)
    original_request_sha256: Digest
    continuation_authority_excerpt: str = Field(min_length=1)
    authority_basis: Literal["explicit_original_request_to_continue_and_repair_harness"] = (
        "explicit_original_request_to_continue_and_repair_harness"
    )
    mandate: AuthoringArtifactV01
    prior_transition: AuthoringArtifactV01
    source_validation: AuthoringArtifactV01
    reference: AuthoringArtifactV01
    baseline_scene: AuthoringArtifactV01
    history: StandardHistoryBindingV01
    proposed_source_sha256: Digest
    source_before: Digest
    limits: StandardSupplementLimitsV01
    target_ids: list[str] = Field(min_length=1)
    defect: str = Field(min_length=1)

    @model_validator(mode="after")
    def coherent_identity(self):
        """Bind the actual original request and disallow duplicated or foreign targets."""
        if (
            hashlib.sha256(self.original_request.encode()).hexdigest()
            != self.original_request_sha256
        ):
            raise ValueError("supplement request hash differs")
        if (
            self.job_id != self.history.job_id
            or self.reference.sha256 != self.history.reference_sha256
        ):
            raise ValueError("supplement job/reference differs")
        if self.continuation_authority_excerpt not in self.original_request:
            raise ValueError("supplement authority excerpt is not literal original request")
        if len(set(self.target_ids)) != len(self.target_ids):
            raise ValueError("supplement targets must be unique")
        return self


def validate_supplement_proposal(
    repo_root: Path, job_root: Path, proposal: StandardSupplementProposalV01
) -> dict:
    """Read and rehash live evidence; never publish, activate, reserve or invoke Blender."""
    root = job_root.resolve()
    if root.name != proposal.job_id:
        raise ValueError("supplement job differs")
    if proposal.proposed_source_sha256 != service.source_digest():
        raise ValueError("supplement proposed runtime differs")
    if proposal.mandate.path != "authoring_policy/mandate.json":
        raise ValueError("supplement must retain original mandate")
    if proposal.prior_transition.path != "authoring_policy/continuation.json":
        raise ValueError("supplement must retain original transition")
    if proposal.baseline_scene.path != "analysis/scene_spec.json":
        raise ValueError("supplement must bind current canonical scene")
    mandate = AuthoringMandateV01.model_validate_json(
        service.verify_artifact(root, proposal.mandate).read_bytes()
    )
    prior = AuthoringSourceTransitionV02.model_validate_json(
        service.verify_artifact(root, proposal.prior_transition).read_bytes()
    )
    scene = SceneSpec.model_validate_json(
        service.verify_artifact(root, proposal.baseline_scene).read_bytes()
    )
    service.verify_artifact(root, proposal.reference)
    if (
        mandate.request != proposal.original_request
        or mandate.request_sha256 != proposal.original_request_sha256
        or mandate.reference != proposal.reference
        or scene.job_id != root.name
        or prior.mandate != proposal.mandate
        or prior.reference != proposal.reference
        or prior.source_before != mandate.source_sha256
        or prior.source_after != proposal.source_before
    ):
        raise ValueError("supplement original authority/source identity differs")
    validation = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, proposal.source_validation).read_bytes()
    )
    if (validation.source_before, validation.source_after) != (
        proposal.source_before,
        proposal.proposed_source_sha256,
    ):
        raise ValueError("supplement validation source binding differs")
    for evidence in validation.evidence:
        service.verify_artifact(root, evidence)
    validate_standard_binding(repo_root, proposal.history)
    live = make_standard_history_binding(repo_root, root)
    if live != proposal.history:
        raise ValueError("supplement history changed or reservation prefix differs")
    if not set(proposal.target_ids).issubset({obj.id for obj in scene.objects}):
        raise ValueError("supplement target is absent from canonical scene")
    return {
        "schema_version": "0.1.0",
        "status": "proposal_valid_not_activated",
        "executable": False,
        "human_approval": False,
        "preserved_usage": dict(live.reserved_usage),
        "proposed_additional_limits": proposal.limits.model_dump(mode="json"),
    }
