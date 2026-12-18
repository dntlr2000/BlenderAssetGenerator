"""Finite native diagnostics and source-bound assistant review, never human acceptance."""

import json
from pathlib import Path
from typing import Literal

from pydantic import Field

from ..blender_artifacts import publish_bytes_create_once
from ..blender_runner import run_blender
from ..workspace import sha256_file
from .models import AuthoringArtifactV01, AuthoringFindingV01, Digest, StrictModel
from .service import artifact, contained, publish, verify_artifact


class AuthoringGeometryReviewV01(StrictModel):
    """Bind actual diagnostic pixels and current geometry to explicit assistant findings."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    reviewer: Literal["assistant_visual_review"] = "assistant_visual_review"
    scene_sha256: Digest
    render_manifest: AuthoringArtifactV01
    reference: AuthoringArtifactV01
    observations: list[str] = Field(min_length=1)
    findings: list[AuthoringFindingV01]
    human_acceptance: Literal[False] = False


class AuthoringQAReviewV01(StrictModel):
    """Require actual QA and a source-bound visual reading before delivery discussion."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    reviewer: Literal["assistant_visual_review"] = "assistant_visual_review"
    scene_sha256: Digest
    qa_request: AuthoringArtifactV01
    render_manifest: AuthoringArtifactV01
    qa_report: AuthoringArtifactV01
    observations: list[str] = Field(min_length=1)
    findings: list[AuthoringFindingV01] = Field(min_length=1)
    human_acceptance: Literal[False] = False


class AuthoringCandidateVisualReviewV01(StrictModel):
    """Require actual paired visual observations before a policy-owned candidate promotion."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    reviewer: Literal["assistant_visual_review"] = "assistant_visual_review"
    decision: AuthoringArtifactV01
    candidate_sha256: Digest
    comparison: Literal["improved", "unchanged", "regressed", "incomparable", "camera_recalibrated"]
    observations: list[str] = Field(min_length=1)
    findings: list[AuthoringFindingV01]
    human_acceptance: Literal[False] = False


def validate_paired_diagnostics(
    job_id: str, manifests: tuple[Path, Path], *, expected_sources: tuple[str, str] | None = None
) -> None:
    """Verify two actual four-view sets under the exact new authoring mandate."""
    from ..workspace import job_dir
    from .service import load_mandate

    root = job_dir(job_id).resolve()
    if load_mandate(root) is None:
        raise PermissionError("compact comparison requires an explicit authoring mandate")
    for index, path in enumerate(manifests):
        checked = contained(root, path.relative_to(root).as_posix())
        value = json.loads(checked.read_bytes())
        if len(value["images"]) != 4 or value["command_succeeded"] is not True:
            raise ValueError("compact diagnostics require exactly four actual images")
        for payload in [value["scene"], value["blend"], value["views"], *value["images"]]:
            verify_artifact(root, AuthoringArtifactV01.model_validate(payload))
        if expected_sources is not None and value["scene"]["sha256"] != expected_sources[index]:
            raise ValueError("compact diagnostics name another candidate source")
        script = Path(__file__).parents[1] / "blender_scripts/render_authoring_diagnostics.py"
        if value["native_script_sha256"] != sha256_file(script):
            raise ValueError("compact diagnostics use another rendering implementation")
        if {Path(item["path"]).stem for item in value["images"]} != {
            "rear",
            "top",
            "end_left",
            "end_right",
        }:
            raise ValueError("compact diagnostic views are incomplete or duplicated")


def _qa_artifact(root: Path, value: str, digest: str) -> Path:
    """Read native absolute or relative QA paths only inside the same immutable job."""
    path = Path(value)
    relative = path.relative_to(root.resolve()).as_posix() if path.is_absolute() else value
    return verify_artifact(root, AuthoringArtifactV01(path=relative, sha256=digest))


def validate_candidate_visual_review(root: Path, trial_id: str, *, require_current: bool = True):
    """Bind a visual disposition to validated candidate pixels without changing numeric QA."""
    from ..auto_revision.candidate_review_service import validate_candidate_review_decision

    trial = contained(root, f"qa/candidate_reviews/{trial_id}")
    review = AuthoringCandidateVisualReviewV01.model_validate_json(
        (trial / "visual_review.json").read_bytes()
    )
    from .revision_intent import operation_routing_enabled

    if operation_routing_enabled(root) and not review.findings:
        raise ValueError("new candidate review requires explicit findings or quality_satisfied")
    if (
        operation_routing_enabled(root)
        and review.comparison in {"unchanged", "regressed", "incomparable"}
        and all(item.kind == "quality_satisfied" for item in review.findings)
    ):
        raise ValueError("candidate nonpass contradicts an all-satisfied visual reading")
    path = verify_artifact(root, review.decision)
    if path != trial / "decision_manifest.json":
        raise ValueError("candidate visual review names another trial")
    decision = validate_candidate_review_decision(
        root, path, require_current_sources=require_current
    )
    if review.candidate_sha256 != decision.candidate_scene_spec.sha256:
        raise ValueError("candidate visual review names another source")
    for finding in review.findings:
        if finding.candidate_sha256 != review.candidate_sha256:
            raise ValueError("candidate finding names another source")
        for evidence in finding.evidence:
            verify_artifact(root, evidence)
    if (
        getattr(decision, "comparison_kind", None) == "exterior_detail_improved"
        and review.comparison == "improved"
    ):
        from ..auto_revision.quality_candidate import validate_quality_visual_review

        validate_quality_visual_review(root, decision, review)
    return review


def validate_qa_review(root: Path, path: Path, *, require_current: bool = True):
    """Rehash seven actual images and their camera/reference/source binding before routing."""
    from ..qa.hashing import canonical_model_sha256
    from ..qa.models import RenderPassManifest, VisualQAReport, VisualQARequest

    review = AuthoringQAReviewV01.model_validate_json(path.read_bytes())
    manifest_path = verify_artifact(root, review.render_manifest)
    manifest = RenderPassManifest.model_validate_json(manifest_path.read_bytes())
    request = VisualQARequest.model_validate_json(
        verify_artifact(root, review.qa_request).read_bytes()
    )
    report = VisualQAReport.model_validate_json(
        verify_artifact(root, review.qa_report).read_bytes()
    )
    if (
        manifest.scene_spec_sha256 != review.scene_sha256
        or request.scene_spec_sha256 != review.scene_sha256
        or request.render_pass_manifest_sha256 != review.render_manifest.sha256
        or request.camera_fingerprint != manifest.camera_fingerprint
        or report.request_sha256 != canonical_model_sha256(request)
        or report.camera_fingerprint != request.camera_fingerprint
        or (report.job_id, report.run_id) != (request.job_id, request.run_id)
        or manifest.job_id != root.name
        or manifest.run_id != request.run_id
    ):
        raise ValueError("QA review mixes source, camera or render rounds")
    if require_current and sha256_file(root / "analysis/scene_spec.json") != review.scene_sha256:
        raise ValueError("QA review is stale relative to current source")
    _qa_artifact(root, request.reference_path, request.reference_sha256)
    _qa_artifact(root, request.reference_mask_path, request.reference_mask_sha256)
    _qa_artifact(root, request.preview_path, request.preview_sha256)
    if (
        _qa_artifact(root, request.render_pass_manifest_path, request.render_pass_manifest_sha256)
        != manifest_path
    ):
        raise ValueError("QA review names another render manifest")
    for item in manifest.passes:
        _qa_artifact(root, str(manifest_path.parent / item.path), item.sha256)
    for finding in review.findings:
        if finding.candidate_sha256 != review.scene_sha256:
            raise ValueError("QA finding names different geometry")
        for item in finding.evidence:
            if require_current:
                verify_artifact(root, item)
            else:
                from .service import AuthoringBoundaryError

                try:
                    verify_artifact(root, item)
                except AuthoringBoundaryError:
                    from .historical_qa_evidence import historical_qa_finding_evidence

                    historical_qa_finding_evidence(root, path, item)
    return review


def render(
    root: Path,
    *,
    output_relative: str,
    scene_relative: str = "analysis/scene_spec.json",
    blend_relative: str = "blender/scene.blend",
) -> None:
    """Execute four whitelisted views once and bind every output to unchanged sources."""
    output = contained(root, output_relative)
    scene = artifact(root, contained(root, scene_relative))
    blend = artifact(root, contained(root, blend_relative))
    if output.exists():
        raise FileExistsError("authoring diagnostics already reserved or rendered")
    output.mkdir(parents=True, exist_ok=False)
    publish_bytes_create_once(output / "scene_spec.json", (root / scene.path).read_bytes())
    publish_bytes_create_once(output / "scene.blend", (root / blend.path).read_bytes())
    result = run_blender(
        "render_authoring_diagnostics.py",
        ["--output-dir", str(output / "views")],
        blend_file=root / blend.path,
        factory_startup=True,
        disable_autoexec=True,
    )
    verify_artifact(root, scene)
    verify_artifact(root, blend)
    images = [
        artifact(root, output / "views" / f"{view}.png").model_dump()
        for view in ("rear", "top", "end_left", "end_right")
    ]
    publish(
        output / "manifest.json",
        {
            "schema_version": "0.1.0",
            "scene": artifact(root, output / "scene_spec.json").model_dump(),
            "blend": artifact(root, output / "scene.blend").model_dump(),
            "images": images,
            "views": artifact(root, output / "views/views.json").model_dump(),
            "native_script_sha256": sha256_file(
                Path(__file__).parents[1] / "blender_scripts/render_authoring_diagnostics.py"
            ),
            "command_succeeded": result.returncode == 0,
            "canonical_qa_replaced": False,
        },
    )


def validate_review(root: Path, review_path: Path) -> AuthoringGeometryReviewV01:
    """Validate actual render/source/reference bindings before allowing review completion."""
    review = AuthoringGeometryReviewV01.model_validate_json(review_path.read_bytes())
    from .service import load_mandate

    mandate = load_mandate(root)
    if mandate is None or review.reference != mandate.reference:
        raise ValueError("geometry review reference differs from the mandate")
    manifest_path = verify_artifact(root, review.render_manifest)
    validate_paired_diagnostics(
        root.name,
        (manifest_path, manifest_path),
        expected_sources=(review.scene_sha256, review.scene_sha256),
    )
    manifest = json.loads(verify_artifact(root, review.render_manifest).read_bytes())
    verify_artifact(root, review.reference)
    scene = AuthoringArtifactV01.model_validate(manifest["scene"])
    verify_artifact(root, scene)
    if review.scene_sha256 != scene.sha256:
        raise ValueError("visual review refers to different geometry")
    verify_artifact(root, AuthoringArtifactV01.model_validate(manifest["blend"]))
    for image in manifest["images"]:
        verify_artifact(root, AuthoringArtifactV01.model_validate(image))
    for finding in review.findings:
        if finding.candidate_sha256 != review.scene_sha256:
            raise ValueError("finding belongs to a different candidate")
        for item in finding.evidence:
            verify_artifact(root, item)
    return review
