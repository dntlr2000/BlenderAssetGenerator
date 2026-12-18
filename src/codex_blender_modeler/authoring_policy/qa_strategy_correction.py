"""Exact append-only correction of a descriptive QA strategy label, not authority."""

import json
from pathlib import Path
from typing import Literal

from pydantic import Field

from ..blender_artifacts import stable_json_digest
from . import service
from .models import AuthoringArtifactV01, Digest, StrictModel
from .supplement import SupplementSourceValidationV01


class QAReviewStrategyCorrectionV01(StrictModel):
    """Bind one known metadata mismatch to its immutable execution and tested reader."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    kind: Literal["qa_review_strategy_metadata_correction"] = (
        "qa_review_strategy_metadata_correction"
    )
    profile: Literal["targeted_face_normal_hypothesis_label_v1"]
    job_id: str
    workflow_id: str
    intent: AuthoringArtifactV01
    review: AuthoringArtifactV01
    state: AuthoringArtifactV01
    binding: AuthoringArtifactV01
    decision: AuthoringArtifactV01
    result: AuthoringArtifactV01
    source_validation: AuthoringArtifactV01
    source_after: Digest
    finding_index: int = Field(ge=0)
    finding_sha256: Digest
    hypothesis_quote: Literal["using targeted face-normal texture projection"]
    recorded_strategy: Literal["targeted_geometric_face_normal_projection"]
    comparison_strategy: Literal["normal_weighted_uv_atlas_surface_projection"]
    atlas_report: AuthoringArtifactV01
    authored_plan: AuthoringArtifactV01
    author_completion: AuthoringArtifactV01
    qa_completion: AuthoringArtifactV01
    promotion_receipt: AuthoringArtifactV01
    author_args: AuthoringArtifactV01
    material_manifests: list[AuthoringArtifactV01] = Field(min_length=3, max_length=3)
    evidence: list[AuthoringArtifactV01] = Field(min_length=1)
    human_approval: Literal[False] = False
    budget_change: Literal[0] = 0
    native_execution: Literal[False] = False


def correction_path(workflow_id: str) -> str:
    """Use one fixed create-once companion for the exact review owner."""
    return f"workflows/{workflow_id}/artifacts/authoring/qa_strategy_correction.json"


def _read(root, ref):
    """Read only hash-verified contained JSON."""
    return json.loads(service.verify_artifact(root, ref).read_bytes())


def _validate_historical_source(root, model):
    """Admit a frozen correction only through the exact validated prebinding successor."""
    from .detail_epoch_runtime import active_context
    from .postpromotion_reconciliation import (
        SuccessPromotionSourceAmendmentV01,
        source_amendment,
        validate_postpromotion_amendment,
    )
    from .prebinding_source_successor import load_successor, validate_successor

    current = active_context(root)
    if (
        current is None
        or not current.validated
        or current.model.schema_version != "0.5.0"
        or current.model.job_id != root.name
    ):
        raise service.AuthoringBoundaryError("QA correction lacks validated successor context")
    epoch = current.model
    item = load_successor(root, epoch)
    if item is None:
        raise service.AuthoringBoundaryError("QA correction source successor missing")
    if validate_successor(root, epoch, item) != service.source_digest():
        raise service.AuthoringBoundaryError("QA correction successor runtime differs")
    correction = service.artifact(root, service.contained(root, correction_path(model.workflow_id)))
    if (
        item.qa_correction != correction
        or item.qa_source_validation != model.source_validation
        or _read(root, correction) != model.model_dump(mode="json")
        or epoch.basis_review != model.review
        or epoch.parent_material_workflow_state != model.state
        or any(
            epoch.history.files.get(ref.path) != ref
            for ref in (model.state, model.decision, model.result)
        )
    ):
        raise service.AuthoringBoundaryError("QA correction successor historical owner differs")
    terminal = source_amendment(root, epoch)
    if (
        not isinstance(terminal, SuccessPromotionSourceAmendmentV01)
        or terminal.source_before != model.source_after
        or terminal.source_after != item.source_before
        or validate_postpromotion_amendment(root, epoch, terminal) != item.source_before
    ):
        raise service.AuthoringBoundaryError("QA correction source succession chain differs")


def validate_correction(
    root: Path, model: QAReviewStrategyCorrectionV01, *, allow_successor: bool = False
):
    """Keep creation source-exact; permit only explicitly proved historical reads."""
    if model.source_after != service.source_digest():
        if not allow_successor:
            raise service.AuthoringBoundaryError("QA correction tested source differs")
        _validate_historical_source(root, model)
    return _validate_correction_evidence(root, model)


def _validate_correction_evidence(root: Path, model: QAReviewStrategyCorrectionV01):
    """Verify frozen execution and method evidence without granting runtime source authority."""
    from .models import parse_authoring_revision_intent

    owner = f"workflows/{model.workflow_id}"
    expected = {
        "intent": f"{owner}/inputs/authoring_revision_intent.json",
        "review": f"{owner}/artifacts/authoring/qa_review.json",
        "state": f"{owner}/state.json",
        "binding": f"{owner}/authoring_binding.json",
    }
    if model.job_id != root.name or any(getattr(model, k).path != v for k, v in expected.items()):
        raise service.AuthoringBoundaryError("QA correction owner or path differs")
    proof = SupplementSourceValidationV01.model_validate(_read(root, model.source_validation))
    if proof.source_after != model.source_after:
        raise service.AuthoringBoundaryError("QA correction tested source differs")
    for ref in [
        *proof.evidence,
        *model.evidence,
        model.authored_plan,
        model.author_completion,
        model.promotion_receipt,
        model.author_args,
    ]:
        service.verify_artifact(root, ref)
    intent = parse_authoring_revision_intent(
        service.verify_artifact(root, model.intent).read_bytes()
    )
    review, state, bound = (_read(root, getattr(model, k)) for k in ("review", "state", "binding"))
    decision, result = (_read(root, getattr(model, k)) for k in ("decision", "result"))
    request = json.loads(service.contained(root, f"{owner}/request.json").read_bytes())
    plan = service.contained(root, f"{owner}/plan.json")
    plan_value = json.loads(plan.read_bytes())
    request_path = service.contained(root, f"{owner}/request.json")
    if (
        plan_value.get("request_sha256") != service.sha256_file(request_path)
        or plan_value.get("workflow_id") != model.workflow_id
        or request.get("workflow_id") != model.workflow_id
        or plan_value.get("job_id") != root.name
        or request.get("job_id") != root.name
        or intent.job_id != root.name
        or request.get("authoring_revision_intent", {}).get("path") != model.intent.path
    ):
        raise service.AuthoringBoundaryError("QA correction paid request chain differs")
    sequence = decision.get("sequence")
    if (
        decision.get("operation_id") != model.workflow_id
        or decision.get("action") != "revise_local_material"
        or decision.get("strategy_switch") is not False
        or decision.get("source_sha256") != proof.source_before
        or model.decision.path != f"authoring_policy/decisions/{sequence:04d}.json"
        or model.result.path != f"authoring_policy/results/{sequence:04d}.json"
        or bound.get("reservation") != model.decision.path
        or bound.get("reservation_sha256") != model.decision.sha256
        or bound.get("plan_sha256") != service.sha256_file(plan)
        or decision.get("target_sha256") != service.sha256_file(plan)
        or request.get("authoring_revision_intent", {}).get("sha256") != model.intent.sha256
        or state.get("workflow_id") != model.workflow_id
        or state.get("status") != "completed"
        or result.get("outcome") != "succeeded"
        or result.get("decision_sha256") != model.decision.sha256
        or result.get("result_sha256") != stable_json_digest(state)
    ):
        raise service.AuthoringBoundaryError("QA correction lacks exact completed paid owner")
    if (
        intent.purpose != "local_material"
        or intent.proposed_strategy != model.comparison_strategy
        or intent.previous_strategy != model.comparison_strategy
        or model.hypothesis_quote not in intent.hypothesis
        or "narrow iron stock rails and grip caps" not in intent.hypothesis
    ):
        raise service.AuthoringBoundaryError("QA correction would alter the reserved method")
    qa_completion = _read(root, model.qa_completion)
    if (
        model.qa_completion.path != f"{owner}/completions/qa.visual_reading.json"
        or qa_completion.get("workflow_id") != model.workflow_id
        or qa_completion.get("step_id") != "qa.visual_reading"
        or qa_completion.get("plan_sha256") != bound.get("plan_sha256")
        or not any(
            a.get("path") == model.review.path and a.get("sha256") == model.review.sha256
            for a in qa_completion.get("output_artifacts", [])
        )
    ):
        raise service.AuthoringBoundaryError("QA correction review is not the completed reading")
    findings = review.get("findings", [])
    if model.finding_index >= len(findings):
        raise service.AuthoringBoundaryError("QA correction finding missing")
    finding = findings[model.finding_index]
    if (
        stable_json_digest(finding) != model.finding_sha256
        or finding.get("strategy") != model.recorded_strategy
        or finding.get("defect") != intent.defect
        or finding.get("kind") != "local_material"
        or finding.get("candidate_sha256") != review.get("scene_sha256")
    ):
        raise service.AuthoringBoundaryError("QA correction immutable finding differs")
    authored, completion, promotion = (
        _read(root, getattr(model, name))
        for name in ("authored_plan", "author_completion", "promotion_receipt")
    )
    if (
        model.authored_plan.path != f"{owner}/artifacts/m/authored/material_plan.json"
        or model.author_completion.path != f"{owner}/completions/material.author.json"
        or model.promotion_receipt.path != f"{owner}/artifacts/m/promotion.json"
        or completion.get("workflow_id") != model.workflow_id
        or completion.get("step_id") != "material.author"
        or completion.get("plan_sha256") != bound.get("plan_sha256")
        or "targeted31 narrow iron faces geometric-normal albedo atlas"
        not in completion.get("note", "")
        or promotion.get("workflow_id") != model.workflow_id
        or promotion.get("status") != "promoted"
        or promotion.get("ok") is not True
        or promotion.get("candidate_plan_path") != model.authored_plan.path
        or promotion.get("candidate_plan_sha256") != model.authored_plan.sha256
        or promotion.get("scene_spec_sha256") != review.get("scene_sha256")
        or not all(
            any(
                "Targeted31 narrow iron faces use geometric-face-normal" in n
                for n in m.get("notes", [])
            )
            for m in authored.get("materials", [])
        )
        or len(authored.get("materials", [])) != 3
    ):
        raise service.AuthoringBoundaryError("QA correction actual paid material method differs")
    atlas = _read(root, model.atlas_report)
    if (
        atlas.get("provider") != "imagegen_albedo15_targeted_iron_face_projection_uv12"
        or set(atlas.get("target_projection_faces", {})) != {"stock", "supports"}
        or not set(atlas["target_projection_faces"]).issubset(intent.target_ids)
        or sum(len(v) for v in atlas["target_projection_faces"].values()) != 31
        or any(
            len(set(v)) != len(v) or any(type(n) is not int or n < 0 for n in v)
            for v in atlas["target_projection_faces"].values()
        )
        or atlas.get("unchanged_channels")
        != (
            "All roughness/height and bronze/leather preserved; "
            "only selected iron base color projection changes"
        )
    ):
        raise service.AuthoringBoundaryError("QA correction actual atlas method differs")
    args = _read(root, model.author_args)
    if not isinstance(args, list) or args[args.index("--workflow-id") + 1] != model.workflow_id:
        raise service.AuthoringBoundaryError("QA correction author arguments differ")
    materials = set()
    for ref in model.material_manifests:
        manifest = _read(root, ref)
        material = manifest.get("material_id")
        if material in materials or material not in {"bronze", "iron", "leather"}:
            raise service.AuthoringBoundaryError("QA correction material set differs")
        materials.add(material)
        if promotion.get("dependency_sha256", {}).get(ref.path) != ref.sha256:
            raise service.AuthoringBoundaryError("QA correction manifest not promoted")
        if ref.path != f"{owner}/artifacts/m/authored/{material}/manifest.json":
            raise service.AuthoringBoundaryError("QA correction material owner differs")
        for channel in ("base_color", "roughness", "height"):
            item = manifest["channels"][channel]
            path = (Path(ref.path).parent / item["path"]).as_posix()
            if (
                promotion.get("dependency_sha256", {}).get(path)
                != atlas["materials"][material]["channels"][channel]
            ):
                raise service.AuthoringBoundaryError("QA correction channel not promoted")
            service.verify_artifact(
                root,
                AuthoringArtifactV01(
                    path=path, sha256=atlas["materials"][material]["channels"][channel]
                ),
            )
    return finding


def effective_strategy(root, workflow_id, intent, finding):
    """Resolve only an exact recorded finding; no global alias or mutated review object."""
    path = service.contained(root, correction_path(workflow_id))
    if not path.exists():
        return finding.strategy
    model = QAReviewStrategyCorrectionV01.model_validate_json(path.read_bytes())
    original = validate_correction(root, model, allow_successor=True)
    if model.workflow_id != workflow_id:
        raise service.AuthoringBoundaryError("QA correction names another workflow")
    if stable_json_digest(finding.model_dump(mode="json")) != stable_json_digest(original):
        return finding.strategy
    if intent.proposed_strategy != model.comparison_strategy:
        raise service.AuthoringBoundaryError("QA correction current comparison differs")
    return model.comparison_strategy


def append_correction(root: Path, model: QAReviewStrategyCorrectionV01):
    """Validate then publish one immutable companion; never amend review or result bytes."""
    from ..orchestration.locks import _lock_transition_guard

    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        validate_correction(root, model)
        path = service.contained(root, correction_path(model.workflow_id))
        if path.exists():
            existing = QAReviewStrategyCorrectionV01.model_validate_json(path.read_bytes())
            if existing != model:
                raise service.AuthoringBoundaryError(
                    "QA correction already exists with different bytes"
                )
            return service.artifact(root, path)
        service.publish(path, model)
        return service.artifact(root, path)
