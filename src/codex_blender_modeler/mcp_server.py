from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from mcp.server.fastmcp import FastMCP

from .analysis import (
    analyze_job_reference,
    load_camera_solution,
    load_reference_analysis,
    validate_job_surface_details,
)
from .architecture import (
    get_interior_scope_status as get_interior_scope_status_internal,
)
from .architecture import (
    initialize_interior_scope as initialize_interior_scope_internal,
)
from .architecture import validate_job_interior_scope
from .auto_revision import (
    ConvergencePathLimit,
    apply_job_approved_revision,
    approve_job_qa_revision,
    approve_job_visual_convergence,
    cancel_job_visual_convergence,
    compile_job_qa_revision,
    get_job_visual_convergence_status,
    plan_job_visual_convergence,
    run_job_visual_convergence,
)
from .auto_revision.candidate_review_service import (
    approve_candidate_review as approve_candidate_review_internal,
)
from .auto_revision.candidate_review_service import (
    get_candidate_review_status as get_candidate_review_status_internal,
)
from .auto_revision.candidate_review_service import (
    recover_failed_candidate_review_promotion as recover_failed_candidate_review_promotion_internal,
)
from .autonomy.planner import (
    plan_autonomous_static_prop as plan_autonomous_static_prop_internal,
)
from .autonomy.profiles import (
    get_autonomy_profile_status as get_autonomy_profile_status_internal,
)
from .autonomy_v2 import (
    AQV2Artifact,
    AutonomyBudgetV2,
    AutonomyPlanV2,
    AutonomyStateV2,
    parse_autonomy_budget,
)
from .autonomy_v2 import (
    advance_autonomy_v2 as advance_autonomy_v2_internal,
)
from .autonomy_v2 import (
    authorize_routine_gate as authorize_routine_gate_internal,
)
from .autonomy_v2 import (
    autonomy_v2_profile_status as autonomy_v2_profile_status_internal,
)
from .autonomy_v2 import cancel_autonomy_v2 as cancel_autonomy_v2_internal
from .autonomy_v2 import cancel_one_prompt as cancel_one_prompt_internal
from .autonomy_v2 import delivery_profile_catalog as delivery_profile_catalog_internal
from .autonomy_v2 import (
    evaluate_routine_gate_eligibility as evaluate_routine_gate_eligibility_internal,
)
from .autonomy_v2 import (
    get_approval_envelope_status as get_approval_envelope_status_internal,
)
from .autonomy_v2 import get_approval_telemetry as get_approval_telemetry_internal
from .autonomy_v2 import get_autonomy_v2_status as get_autonomy_v2_status_internal
from .autonomy_v2 import get_escalation_status as get_escalation_status_internal
from .autonomy_v2 import get_one_prompt_status as get_one_prompt_status_internal
from .autonomy_v2 import plan_approval_envelope as plan_approval_envelope_internal
from .autonomy_v2 import (
    plan_autonomous_static_prop_v2 as plan_autonomous_static_prop_v2_internal,
)
from .autonomy_v2 import plan_one_prompt_run as plan_one_prompt_run_internal
from .autonomy_v2 import resume_one_prompt as resume_one_prompt_internal
from .autonomy_v2 import run_autonomy_v2 as run_autonomy_v2_internal
from .autonomy_v2 import run_one_prompt as run_one_prompt_internal
from .autonomy_v2.codex_image_material_loop_service import (
    ExactCodexImageMaterialAdoptionController,
)
from .autonomy_v2.codex_image_material_loop_service import (
    execute_codex_image_material_loop_controller as execute_material_loop_controller,
)
from .autonomy_v2.codex_image_material_loop_service import (
    finalize_codex_image_material_loop_promotion as finalize_material_loop_promotion,
)
from .autonomy_v2.codex_image_material_loop_service import (
    get_codex_image_material_loop_status as get_material_loop_status,
)
from .autonomy_v2.codex_image_material_loop_service import (
    promote_codex_image_material_loop as promote_material_loop,
)
from .autonomy_v2.codex_image_material_loop_service import (
    publish_codex_image_material_loop_bridge as publish_material_loop_bridge,
)
from .autonomy_v2.codex_image_material_loop_service import (
    publish_codex_image_v05_exact_adoption_preflight as publish_material_loop_preflight,
)
from .autonomy_v2.codex_image_material_preview_service import (
    render_promoted_codex_image_material_preview as render_material_loop_preview,
)
from .autonomy_v2.codex_image_material_quality_service import (
    advance_codex_image_material_loop_quality as advance_material_loop_quality,
)
from .autonomy_v2.codex_image_planner import (
    plan_autonomous_static_prop_v2_codex_imagegen as plan_codex_imagegen_internal,
)
from .autonomy_v2.fidelity_budget_service import load_fidelity_budget_proposal
from .baking import bake_job_materials
from .blender_artifact_runner import (
    inspect_job_materials,
    render_job_material_swatches,
)
from .blender_artifacts import native_io_path
from .blender_runner import run_blender
from .codex_imagegen.artifacts import (
    artifact_for_codex_image,
    ensure_contained_codex_image_path,
    load_codex_image_model,
    write_immutable_codex_image_model,
)
from .codex_imagegen.command_service import (
    adopt_codex_imagegen_material_phase as adopt_codex_imagegen_internal,
)
from .codex_imagegen.command_service import (
    adopt_codex_imagegen_native_output_phase as adopt_native_output_internal,
)
from .codex_imagegen.command_service import (
    get_codex_imagegen_public_status as get_codex_imagegen_status_internal,
)
from .codex_imagegen.command_service import (
    prepare_codex_imagegen_material_adoption as prepare_codex_imagegen_adoption_internal,
)
from .codex_imagegen.command_service import (
    prepare_codex_imagegen_native_output_phase as prepare_native_output_internal,
)
from .codex_imagegen.command_service import (
    run_codex_imagegen_controller_phase as run_codex_imagegen_internal,
)
from .codex_imagegen.command_service import (
    select_codex_imagegen_phase as select_codex_imagegen_internal,
)
from .codex_imagegen.material_loop_models import (
    CodexImageSemanticReview,
    ImageGeneratedMaterialBridgePlan,
    ImageGenNativeNormalizationPlan,
    ImageGenNativeNormalizationReceipt,
    imagegen_native_normalization_receipt_path,
)
from .codex_imagegen.material_loop_normalization import (
    execute_native_image_normalization as execute_native_image_normalization_internal,
)
from .codex_imagegen.material_loop_normalization import (
    validate_native_normalization_receipt,
)
from .codex_imagegen.material_loop_semantic import (
    validate_codex_image_semantic_review,
)
from .codex_imagegen.models import CodexImageArtifact
from .config import get_settings, load_feature_config
from .constraints import evaluate_job_constraints, initialize_constraints
from .external_intake import (
    approve_external_static_asset_intake as approve_external_static_asset_intake_internal,
)
from .external_intake import (
    get_external_static_asset_intake_status as get_external_static_asset_intake_status_internal,
)
from .external_intake import (
    normalize_external_static_asset as normalize_external_static_asset_internal,
)
from .external_intake import (
    plan_external_static_asset_intake as plan_external_static_asset_intake_internal,
)
from .external_intake import (
    validate_external_static_asset_intake as validate_external_static_asset_intake_internal,
)
from .handoff import (
    generate_destination_handoff as generate_destination_handoff_internal,
)
from .handoff import (
    get_destination_handoff_status as get_destination_handoff_status_internal,
)
from .handoff import plan_destination_handoff as plan_destination_handoff_internal
from .handoff import (
    validate_destination_handoff as validate_destination_handoff_internal,
)
from .integrated_quality import (
    get_integrated_quality_status as get_integrated_quality_status_internal,
)
from .integrated_quality import run_integrated_quality as run_integrated_quality_internal
from .interior_qa import (
    approve_job_interior_qa_plan,
    get_job_interior_qa_status,
    plan_job_interior_qa,
    run_job_interior_qa,
)
from .material_authoring.codex_image_v05_bridge import CodexImageV05BridgeReceipt
from .material_closure_public import (
    approve_material_appearance as approve_material_appearance_internal,
)
from .material_closure_public import (
    get_material_closure_status as get_material_closure_status_internal,
)
from .material_closure_public import (
    get_material_framework_failure_status as get_material_framework_failure_status_internal,
)
from .material_closure_public import (
    get_material_preflight_status as get_material_preflight_status_internal,
)
from .material_closure_public import (
    get_material_state_consistency as get_material_state_consistency_internal,
)
from .material_closure_public import (
    plan_material_closure as plan_material_closure_internal,
)
from .material_closure_public import (
    plan_material_repair_session as plan_material_repair_session_internal,
)
from .material_closure_public import rebind_material_graph as rebind_material_graph_internal
from .material_closure_public import (
    run_material_preflight as run_material_preflight_internal,
)
from .material_closure_public import (
    run_material_repair_session as run_material_repair_session_internal,
)
from .material_closure_public import (
    run_material_shadow_compile as run_material_shadow_compile_internal,
)
from .material_closure_public import (
    supersede_material_retry as supersede_material_retry_internal,
)
from .material_identity_split import authored_public
from .material_identity_split_public import (
    apply_material_identity_split_public as apply_material_identity_split_internal,
)
from .material_identity_split_public import (
    approve_material_identity_split as approve_material_identity_split_internal,
)
from .material_identity_split_public import (
    get_material_identity_split_approval_request as get_identity_split_approval_request_internal,
)
from .material_identity_split_public import (
    get_material_identity_split_status as get_material_identity_split_status_internal,
)
from .material_identity_split_public import (
    plan_material_identity_split as plan_material_identity_split_internal,
)
from .material_identity_split_public import (
    recover_material_identity_split_public as recover_material_identity_split_internal,
)
from .material_identity_split_public import (
    run_material_identity_split_preapproval as run_material_identity_split_preapproval_internal,
)
from .materials import (
    create_material_scaffold,
    validate_job_material_contracts,
    validate_job_material_fidelity,
)
from .optimization import (
    approve_asset_optimization as approve_asset_optimization_internal,
)
from .optimization import (
    asset_status as get_asset_status_internal,
)
from .optimization import (
    initialize_asset_profile as initialize_asset_profile_internal,
)
from .optimization import (
    optimize_asset as optimize_asset_internal,
)
from .optimization import (
    plan_asset_optimization as plan_asset_optimization_internal,
)
from .optimization import (
    preflight_asset as preflight_asset_internal,
)
from .optimization.delegated import (
    authorize_delegated_asset_optimization,
    create_delegated_optimization_scope,
)
from .optimization.delegated_workflow import bind_delegated_optimization_workflow
from .orchestration import (
    approve_workflow_gate as approve_workflow_gate_internal,
)
from .orchestration import cancel_workflow as cancel_workflow_internal
from .orchestration import complete_workflow_step as complete_workflow_step_internal
from .orchestration import destination_adapters as destination_adapters_internal
from .orchestration import get_workflow_status as get_workflow_status_internal
from .orchestration import plan_workflow as plan_workflow_internal
from .orchestration import reconcile_workflow as reconcile_workflow_internal
from .orchestration import (
    recover_paired_workflow_revision as recover_paired_workflow_revision_internal,
)
from .orchestration import resume_workflow as resume_workflow_internal
from .orchestration.models import WorkflowBudgets
from .packaging import (
    accept_portable_package as accept_portable_package_internal,
)
from .packaging import (
    package_asset as package_asset_internal,
)
from .packaging import (
    validate_asset_package as validate_asset_package_internal,
)
from .packaging.material_conversion import (
    convert_portable_materials as convert_portable_materials_internal,
)
from .production import (
    advance_delegated_production_controller as advance_production_controller_internal,
)
from .production import bind_asset_production_task as bind_production_task_internal
from .production import (
    create_asset_production_dispatch as create_production_dispatch_internal,
)
from .production import (
    get_asset_production_dispatch_status as get_production_dispatch_status_internal,
)
from .production import (
    publish_local_activation_profile_from_path as publish_local_aq_profile_internal,
)
from .production import (
    record_delegated_production_step as record_production_step_internal,
)
from .production.controller_executor import (
    DesktopInSessionController,
    controller_capability_catalog,
)
from .qa import (
    ExistingFileQATargetProvider,
    get_job_semantic_reference_mask_status,
    plan_job_assembly_multiview_sanity,
    register_job_semantic_reference_masks,
    run_job_assembly_multiview_sanity,
    run_job_visual_diagnostics,
    run_job_visual_qa,
)
from .reporting import generate_job_pdf_report, report_output_dir
from .revision import apply_revision_plan as apply_guarded_revision
from .skill_orchestration import (
    cancel_aq_one_prompt_skill as cancel_aq_one_prompt_skill_internal,
)
from .skill_orchestration import (
    cancel_standard_asset_cycle as cancel_standard_asset_cycle_internal,
)
from .skill_orchestration import (
    get_aq_one_prompt_skill_status as get_aq_one_prompt_skill_status_internal,
)
from .skill_orchestration import get_skill_catalog as get_skill_catalog_internal
from .skill_orchestration import (
    get_skill_execution_trace as get_skill_execution_trace_internal,
)
from .skill_orchestration import (
    get_standard_asset_cycle_status as get_standard_asset_cycle_status_internal,
)
from .skill_orchestration import (
    plan_aq_one_prompt_skill as plan_aq_one_prompt_skill_internal,
)
from .skill_orchestration import (
    plan_standard_asset_cycle as plan_standard_asset_cycle_internal,
)
from .skill_orchestration import (
    reconcile_aq_one_prompt_skill_terminal as reconcile_aq_one_prompt_skill_terminal_internal,
)
from .skill_orchestration import (
    resume_aq_one_prompt_skill as resume_aq_one_prompt_skill_internal,
)
from .skill_orchestration import (
    resume_standard_asset_cycle as resume_standard_asset_cycle_internal,
)
from .skill_orchestration import (
    run_aq_one_prompt_skill as run_aq_one_prompt_skill_internal,
)
from .skill_orchestration import (
    run_standard_asset_cycle as run_standard_asset_cycle_internal,
)
from .stabilization import (
    audit_workspace_state as audit_workspace_state_internal,
)
from .stabilization import (
    cancel_local_workflow_queue_entry as cancel_local_queue_entry_internal,
)
from .stabilization import enqueue_short_workflow as enqueue_short_workflow_internal
from .stabilization import (
    generate_stability_pdf_report as generate_stability_pdf_report_internal,
)
from .stabilization import get_local_workflow_queue as get_local_workflow_queue_internal
from .stabilization import probe_release_environment as probe_release_environment_internal
from .stabilization import requeue_local_workflow as requeue_local_workflow_internal
from .stabilization import run_local_workflow_queue as run_local_workflow_queue_internal
from .structural_geometry.migration_service import (
    apply_scene_spec_v03_migration as apply_scene_spec_v03_migration_internal,
)
from .structural_geometry.migration_service import (
    plan_scene_spec_v03_migration as plan_scene_spec_v03_migration_internal,
)
from .texturing import (
    attach_texture_manifest_to_plan,
    generate_job_procedural_textures,
    get_material_family_presets,
)
from .validation import load_scene_spec
from .versioning import (
    CONSTRAINT_SCHEMA_VERSION,
    DESTINATION_HANDOFF_SCHEMA_VERSION,
    EXTERNAL_STATIC_ASSET_SCHEMA_VERSION,
    INTERIOR_SCOPE_SCHEMA_VERSION,
    MATERIAL_CLOSURE_SCHEMA_VERSION,
    MATERIAL_IDENTITY_SPLIT_SCHEMA_VERSION,
    MATERIAL_SCHEMA_VERSION,
    PORTABLE_ASSET_SCHEMA_VERSION,
    PRODUCTION_DISPATCH_SCHEMA_VERSION,
    PROJECT_VERSION,
    REFERENCE_SCHEMA_VERSION,
    SCENE_SPEC_VERSION,
    SKILL_ORCHESTRATION_SCHEMA_VERSION,
    STABILIZATION_SCHEMA_VERSION,
    VISUAL_QA_SCHEMA_VERSION,
    WORKFLOW_SCHEMA_VERSION,
)
from .workspace import (
    add_job_view,
    canonical_scene_spec_write_lock,
    ensure_job_dirs,
    job_dir,
    load_job,
    replace_scene_spec_if_current,
    sha256_file,
)
from .workspace import create_job as create_job_internal

mcp = FastMCP(
    "codex-blender-modeler",
    instructions=(
        "Project v0.9.0 adds release evidence, read-only workspace audits, and a bounded "
        "single-worker local queue while preserving V0.8 deterministic short-request "
        "routing, artifact freshness, "
        "resumable host steps, job write locks, and exact workflow approvals on top of "
        "the V0.7.4 LOD/collider review and hash-bound approval gate. It preserves "
        "semantic-preserving batching and static-asset cost evidence, "
        "the explicit opt-in InteriorScope safety boundary, "
        "run-owned portable material conversion and engine-neutral "
        "static-asset optimization and immutable portable "
        "packages while keeping "
        "SceneSpec v0.2 as the geometry contract. New assets require unique lowercase job IDs. "
        "Analyze references before SceneSpec authoring, preserve immutable inputs and stable IDs, "
        "then build, render, inspect, validate, and evaluate constraints. V0.7 derives LOD, "
        "collision, UV, texture, and interchange artifacts without replacing the canonical "
        "Blender scene. Generated QA targets remain advisory. Workflow orchestration never "
        "infers Unity, Unreal, or another destination engine."
    ),
)


def _require_codex_image_material_loop_opt_in(
    *,
    enable_v2: bool,
    enable_imagegen: bool,
) -> None:
    """Require both disabled-profile opt-ins before any material-loop mutation."""

    if not enable_v2 or not enable_imagegen:
        raise PermissionError("both enable_v2 and enable_imagegen are required for this action")


def _contained_material_loop_json_path(job_id: str, supplied_path: str) -> Path:
    """Resolve one MCP path as job-relative unless it is already absolute."""

    root = job_dir(job_id)
    candidate = Path(supplied_path)
    if not candidate.is_absolute():
        candidate = root / candidate
    return ensure_contained_codex_image_path(root, candidate, must_exist=True)


def _read_material_bridge_plan(
    job_id: str,
    supplied_path: str,
) -> ImageGeneratedMaterialBridgePlan:
    """Strict-parse one contained bridge plan and require its exact job identity."""

    path = _contained_material_loop_json_path(job_id, supplied_path)
    with open(native_io_path(path), "rb") as handle:
        plan = ImageGeneratedMaterialBridgePlan.model_validate_json(handle.read())
    if plan.job_id != job_id:
        raise ValueError("material bridge plan belongs to another job")
    return plan


def _load_material_promotion_inputs(
    job_id: str,
    session_id: str,
) -> tuple[Path, AutonomyPlanV2, AutonomyBudgetV2, AutonomyStateV2, AQV2Artifact]:
    """Load current strict AQ evidence and recover the formal controller result tail."""

    root = job_dir(job_id)
    plan_path = ensure_contained_codex_image_path(
        root,
        root / "production" / "autonomy_v2" / session_id / "plan.json",
        must_exist=True,
    )
    with open(native_io_path(plan_path), "rb") as handle:
        plan = AutonomyPlanV2.model_validate_json(handle.read())
    base_status = get_autonomy_v2_status_internal(job_id, session_id)
    budget = parse_autonomy_budget(base_status["budget"])
    state = AutonomyStateV2.model_validate(base_status["state"])
    if not state.provenance:
        raise ValueError("AQ v2 state has no formal controller or material receipt tail")
    result_artifact = state.provenance[-1]
    if (
        state.phase,
        state.status,
        state.next_action,
    ) == ("quality", "running", "run_integrated_quality"):
        from .autonomy_v2.material_phase_service import (
            validate_material_phase_receipt_v2,
        )

        recovered = validate_material_phase_receipt_v2(
            root,
            result_artifact,
            require_current=True,
        )
        result_artifact = recovered.controller_result
    return root, plan, budget, state, result_artifact


def _promote_and_finalize_codex_image_material_internal(
    job_id: str,
    session_id: str,
    *,
    preview_size: int,
) -> dict[str, object]:
    """Delegate canonical promotion, fixed preview, and finalization to host services."""

    if preview_size < 64 or preview_size > 2048:
        raise ValueError("preview_size must be between 64 and 2048")
    root, plan, budget, state, result_artifact = _load_material_promotion_inputs(
        job_id,
        session_id,
    )
    receipt, receipt_artifact = promote_material_loop(
        root,
        plan=plan,
        budget=budget,
        state=state,
        result_artifact=result_artifact,
        allow_disabled_experimental=True,
    )
    receipt_path = ensure_contained_codex_image_path(
        root,
        root / receipt_artifact.path,
        must_exist=True,
    )
    codex_receipt = artifact_for_codex_image(
        root,
        receipt_path,
        artifact_id=receipt.contract_id,
        kind="material-phase-receipt",
        media_type="application/json",
    )
    status = get_material_loop_status(root, session_id)
    bridge_plan = ImageGeneratedMaterialBridgePlan.model_validate(status["bridge_plan"])
    preview, preview_artifact = render_material_loop_preview(
        root,
        material_phase_receipt=codex_receipt,
        preview_id=f"material-preview-{session_id}",
        material_id=bridge_plan.target_material_ids[0],
        size=preview_size,
    )
    finalized = finalize_material_loop_promotion(
        root,
        material_phase_receipt_artifact=receipt_artifact,
        neutral_preview_artifact=preview_artifact,
    )
    return {
        "material_phase_receipt": receipt.model_dump(mode="json"),
        "material_phase_receipt_artifact": receipt_artifact.model_dump(mode="json"),
        "neutral_preview": preview.model_dump(mode="json"),
        "neutral_preview_artifact": preview_artifact.model_dump(mode="json"),
        **finalized,
    }


def _normalize_codex_image_native_output_internal(
    job_id: str,
    normalization_plan_path: str,
) -> dict[str, object]:
    """Execute or adopt one contained deterministic normalization receipt."""

    root = job_dir(job_id)
    plan_path = _contained_material_loop_json_path(job_id, normalization_plan_path)
    with open(native_io_path(plan_path), "rb") as handle:
        plan = ImageGenNativeNormalizationPlan.model_validate_json(handle.read())
    if plan.job_id != job_id:
        raise ValueError("native normalization plan belongs to another job")
    plan_artifact = artifact_for_codex_image(
        root,
        plan_path,
        artifact_id=plan.contract_id,
        kind="imagegen-native-normalization-plan",
        media_type="application/json",
    )
    receipt_path = root / imagegen_native_normalization_receipt_path(
        plan.session_id,
        plan.contract_id,
    )
    if Path(native_io_path(receipt_path)).is_file():
        receipt_artifact = artifact_for_codex_image(
            root,
            receipt_path,
            artifact_id=f"{plan.contract_id}-receipt",
            kind="imagegen-native-normalization-receipt",
            media_type="application/json",
        )
        receipt = load_codex_image_model(
            root,
            receipt_artifact,
            ImageGenNativeNormalizationReceipt,
        )
        validate_native_normalization_receipt(root, plan, receipt)
        recovered = True
    else:
        receipt = execute_native_image_normalization_internal(
            root,
            plan,
            plan_artifact,
            receipt_contract_id=f"{plan.contract_id}-receipt",
        )
        receipt_artifact = write_immutable_codex_image_model(
            root,
            receipt_path,
            receipt,
            kind="imagegen-native-normalization-receipt",
        )
        recovered = False
    return {
        "normalization_receipt": receipt.model_dump(mode="json"),
        "normalization_receipt_artifact": receipt_artifact.model_dump(mode="json"),
        "recovered": recovered,
        "human_reviewed": False,
    }


def _codex_image_semantic_review_status_internal(
    job_id: str,
    session_id: str,
) -> dict[str, object]:
    """Rehash and report the bridge-bound non-human semantic review."""

    root = job_dir(job_id)
    status = get_material_loop_status(root, session_id)
    plan = ImageGeneratedMaterialBridgePlan.model_validate(status["bridge_plan"])
    review = load_codex_image_model(
        root,
        plan.semantic_review,
        CodexImageSemanticReview,
    )
    validate_codex_image_semantic_review(
        root,
        review,
        expected_job_id=plan.job_id,
        expected_workflow_id=plan.workflow_id,
        expected_dispatch_id=plan.dispatch_id,
        expected_candidate_id=plan.selected_candidate_id,
        expected_session_id=session_id,
    )
    return {
        "semantic_review": review.model_dump(mode="json"),
        "outcome": review.outcome,
        "current": True,
        "human_reviewed": False,
    }


def _material_promotion_artifact_internal(
    job_id: str,
    session_id: str,
) -> CodexImageArtifact:
    """Extract the exact promotion receipt artifact from the current companion state."""

    status = get_material_loop_status(job_dir(job_id), session_id)
    state = status.get("state")
    if not isinstance(state, dict) or state.get("promotion_receipt") is None:
        raise ValueError("material-loop state has no finalized promotion receipt")
    return CodexImageArtifact.model_validate(state["promotion_receipt"])


@mcp.tool()
def create_job(
    job_id: str,
    reference_path: str,
    mode: str = "concept",
    reference_content_scope: str = "full_reference",
    target_subject: str | None = None,
    scale_anchors: list[str] | None = None,
    additional_views: dict[str, str] | None = None,
) -> dict:
    """Create a job with immutable source files and one explicit content boundary."""
    if mode not in {"concept", "measured"}:
        raise ValueError("mode must be concept or measured")
    views = {kind: Path(path) for kind, path in (additional_views or {}).items()}
    return create_job_internal(
        job_id,
        Path(reference_path),
        mode,
        scale_anchors or [],
        views,
        reference_content_scope=reference_content_scope,
        target_subject=target_subject,
    )


@mcp.tool()
def add_view(
    job_id: str,
    kind: str,
    image_path: str,
    replace: bool = False,
    scale_anchors: list[str] | None = None,
) -> dict:
    """Safely add one front/right/top/blueprint/CAD view without recreating the job."""
    return add_job_view(
        job_id,
        kind.strip().lower(),
        Path(image_path),
        replace=replace,
        scale_anchors=scale_anchors or [],
    )


@mcp.tool()
def get_job_status(job_id: str) -> dict:
    """Return job metadata, artifact presence, and the read-only interior policy state."""
    root = job_dir(job_id)
    metadata = load_job(job_id)
    pdf_root = report_output_dir(job_id)
    files = {
        "reference_analysis": (root / "analysis" / "reference_analysis.json").exists(),
        "camera_solution": (root / "analysis" / "camera_solution.json").exists(),
        "modeling_plan": (root / "analysis" / "modeling_plan.json").exists(),
        "scene_spec": (root / "analysis" / "scene_spec.json").exists(),
        "interior_scope": (root / "architecture" / "interior_scope.json").exists(),
        "interior_scope_approval": (
            root / "architecture" / "interior_scope.approval.json"
        ).exists(),
        "constraints": (root / "constraints" / "constraints.json").exists(),
        "blend": (root / "blender" / "scene.blend").exists(),
        "preview": (root / "renders" / "preview.png").exists(),
        "inventory": (root / "reports" / "scene_inventory.json").exists(),
        "validation": (root / "reports" / "validation.json").exists(),
        "constraint_solution": (root / "reports" / "constraint_solution.json").exists(),
        "material_plan": (root / "analysis" / "material_plan.json").exists(),
        "material_contract_validation": (
            root / "reports" / "material_contract_validation.json"
        ).exists(),
        "material_validation": (root / "reports" / "material_validation.json").exists(),
        "material_bakes": (root / "reports" / "material_bakes.json").exists(),
        "surface_detail_validation": (root / "reports" / "surface_detail_validation.json").exists(),
        "interior_scope_validation": (root / "reports" / "interior_scope_validation.json").exists(),
        "qa_latest": (root / "qa" / "latest.json").exists(),
        "interior_qa_latest": (root / "qa" / "interior" / "latest.json").exists(),
        "optimization_latest": (root / "optimization" / "latest.json").exists(),
        "workflow_latest": (root / "workflows" / "latest.json").exists(),
        "external_asset_manifest": (root / "intake" / "external_asset_manifest.json").exists(),
        "external_intake_validation": (root / "intake" / "validation.json").exists(),
        "build_pdf": (pdf_root / "build_report.pdf").exists(),
        "material_pdf": (pdf_root / "material_report.pdf").exists(),
        "qa_pdf": (pdf_root / "qa_report.pdf").exists(),
        "export_pdf": (pdf_root / "export_report.pdf").exists(),
        "full_pdf": (pdf_root / "full_report.pdf").exists(),
        "glb": (root / "exports" / "scene.glb").exists(),
    }
    return {
        "metadata": metadata,
        "files": files,
        "interior_scope": get_interior_scope_status_internal(job_id),
    }


@mcp.tool()
def get_modeling_capabilities() -> dict:
    """Return supported contracts, recipes, safety boundaries, and feature flags."""
    feature_config = load_feature_config()
    return {
        "project_version": PROJECT_VERSION,
        "scene_spec_version": SCENE_SPEC_VERSION,
        "analysis_schema_version": REFERENCE_SCHEMA_VERSION,
        "constraint_schema_version": CONSTRAINT_SCHEMA_VERSION,
        "material_schema_version": MATERIAL_SCHEMA_VERSION,
        "material_closure_schema_version": MATERIAL_CLOSURE_SCHEMA_VERSION,
        "material_identity_split_schema_version": MATERIAL_IDENTITY_SPLIT_SCHEMA_VERSION,
        "visual_qa_schema_version": VISUAL_QA_SCHEMA_VERSION,
        "portable_asset_schema_version": PORTABLE_ASSET_SCHEMA_VERSION,
        "interior_scope_schema_version": INTERIOR_SCOPE_SCHEMA_VERSION,
        "workflow_schema_version": WORKFLOW_SCHEMA_VERSION,
        "skill_orchestration_schema_version": SKILL_ORCHESTRATION_SCHEMA_VERSION,
        "stabilization_schema_version": STABILIZATION_SCHEMA_VERSION,
        "destination_handoff_schema_version": DESTINATION_HANDOFF_SCHEMA_VERSION,
        "external_static_asset_schema_version": EXTERNAL_STATIC_ASSET_SCHEMA_VERSION,
        "experimental_contract_versions": {
            "autonomy": "0.1.0",
            "integrated_quality": "0.1.0",
        },
        "material_closure": {
            "contract_version": MATERIAL_CLOSURE_SCHEMA_VERSION,
            "status": "additive_pre_controller_companion",
            "canonical_writer": "existing_host_material_promotion_only",
            "approval": "caller-authored exact user decision after current preflight replay",
            "shadow_scope": "complete_preflight_with_shadow_compile",
            "repair_stop_boundary": "approval_pending",
            "automatic_migration": False,
            "destination_writes": False,
        },
        "material_identity_split": {
            "contract_version": MATERIAL_IDENTITY_SPLIT_SCHEMA_VERSION,
            "status": "additive_guarded_scope_change_companion",
            "approval": "caller-authored exact specialized root-scope decision only",
            "preapproval_stop_boundary": "framework_ready_for_explicit_scope_approval",
            "canonical_writer": "host_owned_paired_transaction_only",
            "material_plan_promotion": False,
            "automatic_migration": False,
            "destination_writes": False,
        },
        "authored_material_identity_split": {
            "contract_version": "0.2.0",
            "profile": "authored_material_registered_solid_root_user_only",
            "profiles": [
                "authored_material_registered_solid_root_user_only",
                "authored_material_registered_solid_root_delegated_technical",
            ],
            "approval": "exact specialized USER decision bytes only",
            "canonical_writer": "host_owned_four_file_cas",
            "material_plan_preserved": True,
            "material_closure_status": "pending_native_material_workflow",
            "automatic_migration": False,
            "delegated_authority": "explicit_source_bound_specialized_technical_profile_only",
            "appearance_or_human_acceptance": False,
        },
        "feature_flags": {
            "material_core": feature_config.features.material_core,
            "shader_core": feature_config.features.shader_core,
            "texture_provider": feature_config.features.texture_provider,
            "visual_qa": feature_config.features.visual_qa,
            "image_model_qa": feature_config.features.image_model_qa,
            "automatic_revision": feature_config.features.automatic_revision,
            "portable_asset_core": feature_config.features.portable_asset_core,
            "workflow_orchestration": (feature_config.features.workflow_orchestration),
            "stabilization_core": feature_config.features.stabilization_core,
            "destination_handoff": feature_config.features.destination_handoff,
            "revision_mode": feature_config.qa.revision_mode,
            "max_revision_iterations": feature_config.qa.max_revision_iterations,
        },
        "blender_compatibility": {
            "designed_target": "Blender 5.0.1",
            "integration_verification": "run blender_compatibility_probe on each install",
            "render_engine_probe_order": ["BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"],
            "subprocess_stdin": "DEVNULL",
            "python_exit_code": 1,
        },
        "portable_asset_profiles": [
            "portable_gltf",
            "fbx_interchange",
            "obj_legacy",
        ],
        "external_static_asset_intake": {
            "source_formats": ["blend", "fbx", "glb"],
            "scope": "static mesh and evaluated curve geometry only",
            "approval": "exact plan SHA-256, explicit, single-use",
            "multi_material_policy": "derived single-material semantic submeshes",
            "portable_shader_policy": "preserve master blend and bake raw PBR in V0.7",
            "excluded": ["rig", "skinning", "animation", "gameplay"],
        },
        "surface_detail_routing": {
            "modeling_contract": "optional ModelingPlan 0.4.0 fields",
            "representations": ["texture_channels", "baked_decal", "omit"],
            "geometry_required_for": [
                "silhouette",
                "structural",
                "gameplay",
                "physical_transparency",
            ],
            "portable_material_requirement": (
                "exact TextureManifest surface_detail_ids, UVMap, and PBR channels"
            ),
            "qa_behavior": (
                "coverage is reported separately and never treated as geometry similarity"
            ),
        },
        "portable_cost_optimization": {
            "consolidation_modes": [
                "none",
                "by_semantic_group",
                "by_spatial_cell",
            ],
            "exact_instance_detection": "advisory",
            "overlap_detection": "positive-volume AABB candidates",
            "internal_face_removal": "not automatic",
            "runtime_draw_calls": "estimated until a destination adapter is tested",
            "pre_execution_review": "required for exact LOD and collider settings",
            "approval": "hash-bound, explicit, single-use user approval",
            "profile_change_after_review": "rejected; start a new run",
        },
        "workflow_orchestration": {
            "intents": [
                "new_asset",
                "revise_asset",
                "add_measured_view",
                "interior_scope",
                "interior_visual_qa",
                "material_authoring",
                "visual_qa",
                "portable_package",
            ],
            "default_new_asset_scope": "proxy_only",
            "reference_content_scopes": [
                "primary_object_only",
                "full_reference",
            ],
            "primary_object_only_requires": "explicit target_subject",
            "execution_policies": ["standard", "background_exterior"],
            "standard_revision_strategies": [
                "candidate_review",
                "manual_guarded",
            ],
            "default_standard_revision_strategy": "candidate_review",
            "delivery_scopes": ["preview_only", "portable_package"],
            "background_exterior": {
                "opt_in_only": True,
                "eligible_assets": (
                    "new concept static exterior background assets, plus package-only "
                    "extension of an eligible existing job"
                ),
                "delivery_scope_behavior": (
                    "background_exterior selects preview/package explicitly; standard may "
                    "stop at preview_only when a later exact-approved V0.6 convergence "
                    "phase owns the terminal boundary"
                ),
                "generic_reviews_skipped": [
                    "proxy_geometry",
                    "detailed_geometry",
                    "material_swatches",
                    "qa_review",
                    "final_package",
                ],
                "specialized_approvals_preserved": ["optimization_plan"],
                "direct_qa_runs": 1,
                "generated_target": False,
                "automatic_revision": False,
                "automatic_revision_iterations": 0,
                "texture_resolution_cap": 512,
                "external_provider_budget": 0,
                "package_continuation_binding": (
                    "exact preview plan, terminal completion, QA run, "
                    "canonical source, and embedded build fingerprints"
                ),
                "disqualification_outcome": (
                    "blocked requires_standard_workflow; create a new standard workflow"
                ),
            },
            "resume": "ready deterministic host steps only",
            "agent_completion": "exact hash-bound completion marker",
            "generic_approval": "exact gate and artifact fingerprint only",
            "specialized_approvals": [
                "interior_scope",
                "interior_qa_plan",
                "visual_revision",
                "visual_convergence_plan",
                "optimization_plan",
            ],
            "destination_default": "unspecified",
            "engine_adapters": "not installed; stop at V0.7 portable package",
        },
        "skill_orchestration": {
            "contract_version": SKILL_ORCHESTRATION_SCHEMA_VERSION,
            "entry_skills": [
                "standard-asset-cycle",
                "aq-one-prompt-orchestrator",
            ],
            "standard_goals": [
                "new_asset_to_qa",
                "polish_existing_to_qa",
                "material_refresh_to_qa",
                "qa_repair_cycle",
                "full_cycle_to_package",
            ],
            "stage_policies": ["smart", "force_all"],
            "current_route_projection": True,
            "guarded_revision_continuation": "exact consumed V0.6 evidence required",
            "v09_audit_and_archive_boundary": True,
            "aq_profile_status": "disabled_experimental",
            "snapshot_resume": True,
            "canonical_write_authority": False,
            "approval_authority": False,
        },
        "stabilization": {
            "environment_probe": "reuses hash-bound Blender evidence without rerunning it",
            "workspace_audit": "bounded and read-only for canonical job data",
            "local_queue": "single worker; existing workflows only",
            "failed_retry": "explicit requeue authorization required",
            "approval_behavior": "never synthesized or bypassed",
        },
        "asset_production_dispatch": {
            "controller_execution_modes": [
                "client_mediated",
                "desktop_in_session",
            ],
            "default_controller_execution_mode": "client_mediated",
            "desktop_approval_isolation": "workflow_contract_only",
            "desktop_requires_external_task_binding": False,
            "repository_creates_task": False,
            "controller_writer_policy": "controller_only",
            "subagent_policy": "read_only_advisory",
            "default_execution_policy": "standard",
            "host_execution": "existing V0.8 resume_workflow",
            "postflight": "read-only V0.9 job audit",
            "optional_bounded_convergence": {
                "policy": "standard_only",
                "initial_boundary": "completed V0.6 preview_only workflow",
                "approval": "one exact visual-convergence plan SHA-256",
                "iteration_execution": "at most one full iteration per controller call",
                "spatial_v1_non_regression": "fresh exact five-view evidence per iteration",
                "terminal_boundary": "approved_v06_convergence_terminal",
                "package_afterward": "new immutable standard package workflow",
            },
            "approval_behavior": (
                "all generic and specialized exact-hash boundaries remain active"
            ),
            "runtime_parity": False,
            "contract_version": PRODUCTION_DISPATCH_SCHEMA_VERSION,
        },
        "autonomous_quality": {
            "status": "experimental_overlay",
            "underlying_execution_policy": "standard",
            "profiles": get_autonomy_profile_status_internal()["profiles"],
            "verified_active_profile": "autonomous_static_prop_v1",
            "verified_active_profile_ids": ["autonomous_static_prop_v1"],
            "parallel_profile_contracts": {
                "autonomous_static_prop_v1": "0.1.0",
                "autonomous_static_prop_v2": "0.2.0",
            },
            "reference_content_scope": "primary_object_only",
            "output_profile": "portable_gltf",
            "v2_delivery_profiles": [
                "review_only",
                "portable_gltf",
                "portable_fbx",
            ],
            "policy_authorization": (
                "routine exact gate authorization; never synthesized user approval"
            ),
            "bounded_supervisor": True,
            "advance_actions_per_call": 1,
            "runtime_parity": False,
        },
        "interior_capabilities": {
            "default_policy": "disabled",
            "policies": ["disabled", "visible_only", "proxy", "measured", "authored"],
            "approval": "manual interactive CLI approval bound to exact scope SHA-256",
            "scene_spec_contract_unchanged": True,
            "multi_view_qa": {
                "profiles": ["minimal", "standard", "thorough"],
                "approval": "exact plan SHA-256, explicit, single-use",
                "passes_per_view": 7,
                "canonical_blend_mutated": False,
                "reference_score_without_mapped_views": False,
            },
        },
        "geometry_kinds": [
            "primitive",
            "custom_mesh",
            "profile_extrude",
            "revolve",
            "curve",
            "terrain",
        ],
        "modifier_kinds": [
            "bevel",
            "mirror",
            "subdivision",
            "solidify",
            "array",
            "decimate",
            "remesh",
            "boolean",
        ],
        "assembly_consistency": {
            "policy": "spatial_v1",
            "relationship_kinds": [
                "center_plane",
                "coaxial",
                "bbox_containment",
                "bbox_overlap",
                "surface_contact",
                "side_specific",
                "bilateral_pair",
                "axis_alignment",
                "axis_clearance",
            ],
            "required_check_kinds": [
                "position",
                "axis",
                "orientation",
                "clearance",
            ],
            "legacy_behavior": "readable but spatially unverified",
        },
        "material_capabilities": {
            "presets": sorted(get_material_family_presets()),
            "source_channels": [
                "base_color",
                "roughness",
                "metallic",
                "normal",
                "height",
                "emission",
            ],
            "bake_channels": [
                "base_color",
                "roughness",
                "metallic",
                "normal",
                "emission",
            ],
            "mapping_modes": ["uv", "object", "generated", "triplanar"],
            "implemented_bake_profiles": [
                "blender_eevee",
                "blender_cycles",
                "gltf_pbr",
            ],
        },
        "human_reports": {
            "format": "pdf",
            "scopes": ["build", "material", "qa", "full"],
            "canonical_source": "machine-readable JSON remains authoritative",
        },
        "visual_qa_passes": [
            "beauty",
            "silhouette",
            "object_id",
            "material_id",
            "normal",
            "depth",
            "wireframe",
        ],
        "visual_qa_companion_diagnostics": {
            "canonical_score_unchanged": True,
            "bounded_camera_attribution": True,
            "camera_probe_budget": {
                "nonbaseline_deltas": 12,
                "neutral_baseline_additional": True,
                "total_probe_records_at_default": 13,
            },
            "semantic_shape_masks": "explicit evidence only",
            "semantic_mask_registry": {
                "register_tool": "register_semantic_reference_masks",
                "status_tool": "get_semantic_reference_mask_status",
                "promotion": "exact candidate SHA-256 bound",
                "status_values": [
                    "absent",
                    "current",
                    "legacy_current",
                    "stale",
                    "invalid",
                ],
                "diagnostic_evidence": "run-owned manifest and mask snapshots",
            },
            "semantic_shape_metrics": [
                "mask_iou",
                "centroid_error_norm",
                "area_ratio",
                "boundary_f_score",
                "symmetric_contour_distance_norm",
                "undirected_pca_axis_error_deg",
            ],
            "assembly_multiview_views": [
                "front",
                "right",
                "top",
                "rear",
                "oblique",
            ],
            "assembly_multiview_reference_similarity": False,
            "advisory_only": True,
            "machine_json_authoritative": True,
        },
        "revision_mode": "ID-addressed guarded operations",
        "notes": [
            "Keep large mesh payloads in workspace geometry files instead of inline JSON.",
            "Use profile/revolve/curve/terrain recipes before custom vertex arrays.",
            "Single-view concept reconstruction remains approximate without scale/camera anchors.",
        ],
    }


@mcp.tool()
def get_skill_catalog() -> dict:
    """Read the strict project skill DAG without creating an execution bundle."""

    return get_skill_catalog_internal()


@mcp.tool()
def get_skill_execution_trace(job_id: str, run_id: str) -> dict:
    """Validate one immutable skill bundle, route set, and receipt chain."""

    return get_skill_execution_trace_internal(job_id, run_id)


@mcp.tool()
def plan_standard_asset_cycle(
    request: str,
    job_id: str,
    goal: str,
    reference_path: str | None = None,
    stage_policy: str = "smart",
    max_qa_revision_iterations: int = 1,
    profile_id: str = "portable_gltf",
    mode: str = "concept",
    reference_content_scope: str | None = None,
    target_subject: str | None = None,
    revision_strategy: str = "candidate_review",
    run_id: str | None = None,
    authoring_revision_intent_path: str | None = None,
    authoring_policy: str = "improvement_first_v1",
) -> dict:
    """Plan immutable Standard children with an optional exact authoring intent artifact."""

    return plan_standard_asset_cycle_internal(
        request,
        job_id=job_id,
        goal=goal,
        reference_path=reference_path,
        stage_policy=stage_policy,
        max_qa_revision_iterations=max_qa_revision_iterations,
        profile_id=profile_id,
        mode=mode,
        reference_content_scope=reference_content_scope,
        target_subject=target_subject,
        revision_strategy=revision_strategy,
        run_id=run_id,
        authoring_policy=authoring_policy,
        **({"authoring_revision_intent_path": authoring_revision_intent_path}
           if authoring_revision_intent_path is not None else {}),
    )


@mcp.tool()
def run_standard_asset_cycle(
    job_id: str,
    run_id: str,
    max_host_steps: int = 8,
    max_stage_transitions: int = 4,
    retry_failed: bool = False,
    authoring_revision_intent_path: str | None = None,
) -> dict:
    """Advance Standard children while requiring authored data before new correction work."""

    return run_standard_asset_cycle_internal(
        job_id,
        run_id,
        max_host_steps=max_host_steps,
        max_stage_transitions=max_stage_transitions,
        retry_failed=retry_failed,
        **({"authoring_revision_intent_path": authoring_revision_intent_path}
           if authoring_revision_intent_path is not None else {}),
    )


@mcp.tool()
def resume_standard_asset_cycle(
    job_id: str,
    run_id: str,
    max_host_steps: int = 8,
    max_stage_transitions: int = 4,
    retry_failed: bool = False,
    recover_failed_to_guarded_geometry: bool = False,
    failed_state_sha256: str | None = None,
    recovery_reason: str | None = None,
    reroute_candidate_to_manual_guarded: bool = False,
    candidate_state_sha256: str | None = None,
    reroute_reason: str | None = None,
    quality_disposition: str | None = None,
    quality_disposition_fingerprint: str | None = None,
    quality_disposition_note: str | None = None,
    authoring_revision_intent_path: str | None = None,
) -> dict:
    """Resume exact Standard children with caller-supplied intent, never invented approval."""

    return resume_standard_asset_cycle_internal(
        job_id,
        run_id,
        max_host_steps=max_host_steps,
        max_stage_transitions=max_stage_transitions,
        retry_failed=retry_failed,
        recover_failed_to_guarded_geometry=recover_failed_to_guarded_geometry,
        failed_state_sha256=failed_state_sha256,
        recovery_reason=recovery_reason,
        reroute_candidate_to_manual_guarded=reroute_candidate_to_manual_guarded,
        candidate_state_sha256=candidate_state_sha256,
        reroute_reason=reroute_reason,
        quality_disposition=quality_disposition,
        quality_disposition_fingerprint=quality_disposition_fingerprint,
        quality_disposition_note=quality_disposition_note,
        **({"authoring_revision_intent_path": authoring_revision_intent_path}
           if authoring_revision_intent_path is not None else {}),
    )


@mcp.tool()
def get_standard_asset_cycle_status(job_id: str, run_id: str) -> dict:
    """Read one Standard composite state without advancing a V0.8 workflow."""

    return get_standard_asset_cycle_status_internal(job_id, run_id)


@mcp.tool()
def cancel_standard_asset_cycle(job_id: str, run_id: str, reason: str) -> dict:
    """Cancel future Standard child work while preserving all evidence."""

    return cancel_standard_asset_cycle_internal(job_id, run_id, reason=reason)


@mcp.tool()
def plan_aq_one_prompt_skill(
    request: str,
    reference_path: str,
    target_subject: str,
    requested_delivery_profiles: list[str],
    approval_mode: str = "autonomous",
    explicit_autonomy_delegation_observed: bool = False,
    allowed_provider_scopes: list[str] | None = None,
    job_id: str | None = None,
    controller_execution_mode: str = "desktop_in_session",
    destination_hint: str = "engine_neutral",
    experimental_opt_in: bool = False,
    run_id: str | None = None,
    fidelity_budget_plan_path: str | None = None,
) -> dict:
    """Plan the disabled AQ adapter with explicit delegation and optional exact funding."""

    return plan_aq_one_prompt_skill_internal(
        request,
        reference_path=reference_path,
        target_subject=target_subject,
        requested_delivery_profiles=requested_delivery_profiles,
        approval_mode=approval_mode,
        explicit_autonomy_delegation_observed=(explicit_autonomy_delegation_observed),
        allowed_provider_scopes=allowed_provider_scopes,
        job_id=job_id,
        controller_execution_mode=controller_execution_mode,
        destination_hint=destination_hint,
        experimental_opt_in=experimental_opt_in,
        run_id=run_id,
        fidelity_budget_plan=load_fidelity_budget_proposal(fidelity_budget_plan_path),
    )


@mcp.tool()
def run_aq_one_prompt_skill(
    job_id: str,
    run_id: str,
    max_actions: int = 32,
    quality_submission: dict | None = None,
    experimental_opt_in: bool = False,
) -> dict:
    """Advance a bounded AQ stage-adapter slice through the One-Prompt host."""

    return run_aq_one_prompt_skill_internal(
        job_id,
        run_id,
        max_actions=max_actions,
        quality_submission=quality_submission,
        experimental_opt_in=experimental_opt_in,
    )


@mcp.tool()
def resume_aq_one_prompt_skill(
    job_id: str,
    run_id: str,
    max_actions: int = 32,
    quality_submission: dict | None = None,
    human_quality_disposition_path: str | None = None,
    experimental_opt_in: bool = False,
) -> dict:
    """Resume the exact AQ plan, budget, assignment, snapshots, and receipts."""

    return resume_aq_one_prompt_skill_internal(
        job_id,
        run_id,
        max_actions=max_actions,
        quality_submission=quality_submission,
        human_quality_disposition_path=human_quality_disposition_path,
        experimental_opt_in=experimental_opt_in,
    )


@mcp.tool()
def get_aq_one_prompt_skill_status(job_id: str, run_id: str) -> dict:
    """Read the AQ adapter and underlying One-Prompt state without execution."""

    return get_aq_one_prompt_skill_status_internal(job_id, run_id)


@mcp.tool()
def reconcile_aq_one_prompt_skill_terminal(
    job_id: str,
    run_id: str,
    recovery_package_acceptance_paths: list[str],
    experimental_opt_in: bool = False,
) -> dict:
    """Close a stale failed AQ adapter from exact append-only recovery evidence."""

    return reconcile_aq_one_prompt_skill_terminal_internal(
        job_id,
        run_id,
        recovery_package_acceptance_paths=recovery_package_acceptance_paths,
        experimental_opt_in=experimental_opt_in,
    )


@mcp.tool()
def cancel_aq_one_prompt_skill(
    job_id: str,
    run_id: str,
    reason: str,
    experimental_opt_in: bool = False,
) -> dict:
    """Cancel the underlying One-Prompt session without deleting adapter evidence."""

    return cancel_aq_one_prompt_skill_internal(
        job_id,
        run_id,
        reason=reason,
        experimental_opt_in=experimental_opt_in,
    )


@mcp.tool()
def plan_material_closure(
    job_id: str,
    source_binding_path: str,
    planned_outputs_path: str,
    closure_id: str | None = None,
) -> dict:
    """Collect and immutably publish one dependency closure and passed receipt."""

    return plan_material_closure_internal(
        job_id,
        source_binding_path=source_binding_path,
        planned_outputs_path=planned_outputs_path,
        closure_id=closure_id,
    )


@mcp.tool()
def get_material_closure_status(
    job_id: str,
    session_id: str,
    material_attempt_path: str | None = None,
    consistency_report_path: str | None = None,
    framework_failure_path: str | None = None,
    retry_supersession_path: str | None = None,
    session_supersession_path: str | None = None,
) -> dict:
    """Auto-discover current closure companions beside preserved raw AQ state."""

    return get_material_closure_status_internal(
        job_id,
        session_id,
        material_attempt_path=material_attempt_path,
        consistency_report_path=consistency_report_path,
        framework_failure_path=framework_failure_path,
        retry_supersession_path=retry_supersession_path,
        session_supersession_path=session_supersession_path,
    )


@mcp.tool()
def run_material_preflight(
    job_id: str,
    request_path: str,
    preview_size: int = 512,
) -> dict:
    """Run one isolated preflight without approval, controller, or canonical authority."""

    return run_material_preflight_internal(
        job_id,
        request_path=request_path,
        preview_size=preview_size,
    )


@mcp.tool()
def get_material_preflight_status(
    job_id: str,
    report_path: str,
    require_current: bool = False,
) -> dict:
    """Replay a published preflight historically or against current canonical bytes."""

    return get_material_preflight_status_internal(
        job_id,
        report_path=report_path,
        require_current=require_current,
    )


@mcp.tool()
def run_material_shadow_compile(
    job_id: str,
    request_path: str,
    preview_size: int = 512,
) -> dict:
    """Run shadow compilation only through the mandatory complete preflight."""

    return run_material_shadow_compile_internal(
        job_id,
        request_path=request_path,
        preview_size=preview_size,
    )


@mcp.tool()
def approve_material_appearance(
    job_id: str,
    report_path: str,
    approval_path: str,
    expected_uv_layout_fingerprint: str,
    explicit_user_decision_observed: bool,
) -> dict:
    """Publish one caller-authored decision only after an explicit user observation."""

    return approve_material_appearance_internal(
        job_id,
        report_path=report_path,
        approval_path=approval_path,
        expected_uv_layout_fingerprint=expected_uv_layout_fingerprint,
        explicit_user_decision_observed=explicit_user_decision_observed,
    )


@mcp.tool()
def rebind_material_graph(
    job_id: str,
    source_graph_path: str,
    plan_path: str,
) -> dict:
    """Publish one declared path/hash-only graph derivative and passed receipt."""

    return rebind_material_graph_internal(
        job_id,
        source_graph_path=source_graph_path,
        plan_path=plan_path,
    )


@mcp.tool()
def get_material_state_consistency(
    job_id: str,
    attempt_state_path: str,
    top_level_state_path: str,
    expected_snapshot_path: str,
    report_id: str | None = None,
) -> dict:
    """Host-observe current canonical bytes and publish their exact comparison."""

    return get_material_state_consistency_internal(
        job_id,
        attempt_state_path=attempt_state_path,
        top_level_state_path=top_level_state_path,
        expected_snapshot_path=expected_snapshot_path,
        report_id=report_id,
    )


@mcp.tool()
def get_material_framework_failure_status(job_id: str, report_path: str) -> dict:
    """Read one strict framework failure without executing its historical retry."""

    return get_material_framework_failure_status_internal(
        job_id,
        report_path=report_path,
    )


@mcp.tool()
def supersede_material_retry(
    job_id: str,
    retry_plan_path: str,
    current_state_path: str,
    framework_failure_report_path: str,
    supersession_reason: str,
    observation_context_sha256: str,
    retry_approval_path: str | None = None,
    expected_approval_path: str | None = None,
    receipt_id: str | None = None,
) -> dict:
    """Publish append-only supersession evidence without executing the retry."""

    return supersede_material_retry_internal(
        job_id,
        retry_plan_path=retry_plan_path,
        current_state_path=current_state_path,
        framework_failure_report_path=framework_failure_report_path,
        supersession_reason=supersession_reason,
        observation_context_sha256=observation_context_sha256,
        retry_approval_path=retry_approval_path,
        expected_approval_path=expected_approval_path,
        receipt_id=receipt_id,
    )


@mcp.tool()
def plan_material_repair_session(
    job_id: str,
    plan_path: str,
    source_binding_path: str,
) -> dict:
    """Validate and publish one material-only repair plan and geometry binding."""

    return plan_material_repair_session_internal(
        job_id,
        plan_path=plan_path,
        source_binding_path=source_binding_path,
    )


@mcp.tool()
def run_material_repair_session(
    job_id: str,
    plan_path: str,
    source_binding_path: str,
    preview_size: int = 512,
) -> dict:
    """Run one material-only repair through preflight and stop before approval."""

    return run_material_repair_session_internal(
        job_id,
        plan_path=plan_path,
        source_binding_path=source_binding_path,
        preview_size=preview_size,
    )



@mcp.tool()
def plan_authored_material_identity_split(
    job_id: str,
    run_id: str,
    clone_rules_path: str,
    source_material_plan_mode: str = "current",
    delegation_path: str | None = None,
) -> dict:
    """Prepare explicit 0.2 authored-material solid-root candidates without approval."""
    return authored_public.plan_authored_material_identity_split_public(
        job_id,
        run_id=run_id,
        clone_rules_path=clone_rules_path,
        source_material_plan_mode=source_material_plan_mode,
        delegation_path=delegation_path,
    )


@mcp.tool()
def run_authored_material_identity_split_preapproval(job_id: str, plan_path: str) -> dict:
    """Run exact isolated native preapproval and stop at the specialized user request."""
    return authored_public.run_authored_material_identity_split_preapproval_public(
        job_id, plan_path=plan_path
    )


@mcp.tool()
def get_authored_material_identity_split_status(job_id: str, run_id: str) -> dict:
    """Read one explicit authored specialized run without advancing authority."""
    return authored_public.get_authored_material_identity_split_status(job_id, run_id=run_id)


@mcp.tool()
def get_authored_material_identity_split_approval_request(
    job_id: str, approval_request_path: str
) -> dict:
    """Read an exact authored specialized request without treating it as approval."""
    return authored_public.get_authored_material_identity_split_approval_request(
        job_id, approval_request_path=approval_request_path
    )


@mcp.tool()
def approve_authored_material_identity_split(
    job_id: str,
    approval_request_path: str,
    approval_path: str,
    user_decision_path: str,
    explicit_user_decision_observed: bool,
) -> dict:
    """Publish caller-authored specialized approval and exact observed user-decision bytes."""
    return authored_public.approve_authored_material_identity_split(
        job_id,
        approval_request_path=approval_request_path,
        approval_path=approval_path,
        user_decision_path=user_decision_path,
        explicit_user_decision_observed=explicit_user_decision_observed,
    )


@mcp.tool()
def approve_authored_material_identity_split_technical(
    job_id: str,
    approval_request_path: str,
    technical_approval_path: str,
    technical_decision_path: str,
    explicit_technical_decision_observed: bool,
) -> dict:
    """Publish distinct bounded delegated technical authority, never user or AQ approval."""
    return authored_public.approve_authored_material_identity_split_technical(
        job_id,
        approval_request_path=approval_request_path,
        technical_approval_path=technical_approval_path,
        technical_decision_path=technical_decision_path,
        explicit_technical_decision_observed=explicit_technical_decision_observed,
    )


@mcp.tool()
def apply_authored_material_identity_split(job_id: str, apply_intent_path: str) -> dict:
    """Consume one exact specialized user-only four-file CAS intent."""
    return authored_public.apply_authored_material_identity_split_public(
        job_id, apply_intent_path=apply_intent_path
    )


@mcp.tool()
def recover_authored_material_identity_split(
    job_id: str, run_id: str, apply_intent_sha256: str
) -> dict:
    """Recover an exact partial four-file journal without creating another authority."""
    return authored_public.recover_authored_material_identity_split_public(
        job_id, run_id=run_id, apply_intent_sha256=apply_intent_sha256
    )


@mcp.tool()
def plan_material_identity_split(
    job_id: str,
    planning_root: str,
    run_id: str,
    material_plan_absence_path: str,
) -> dict:
    """Replay one immutable scope-change plan into strict paired candidates."""

    return plan_material_identity_split_internal(
        job_id,
        planning_root=planning_root,
        run_id=run_id,
        material_plan_absence_path=material_plan_absence_path,
    )


@mcp.tool()
def get_material_identity_split_status(job_id: str, run_id: str) -> dict:
    """Project one append-only identity-split run without advancing it."""

    return get_material_identity_split_status_internal(job_id, run_id=run_id)


@mcp.tool()
def run_material_identity_split_preapproval(
    job_id: str,
    plan_path: str,
    modeling_plan_diff_path: str,
    canonical_scene_inventory_path: str,
) -> dict:
    """Run isolated paired Blender validation and stop before user approval."""

    return run_material_identity_split_preapproval_internal(
        job_id,
        plan_path=plan_path,
        modeling_plan_diff_path=modeling_plan_diff_path,
        canonical_scene_inventory_path=canonical_scene_inventory_path,
    )


@mcp.tool()
def get_material_identity_split_approval_request(
    job_id: str,
    approval_request_path: str,
) -> dict:
    """Read one eligible exact request without treating it as user approval."""

    return get_identity_split_approval_request_internal(
        job_id,
        approval_request_path=approval_request_path,
    )


@mcp.tool()
def approve_material_identity_split(
    job_id: str,
    approval_request_path: str,
    approval_path: str,
    user_decision_path: str,
    explicit_user_decision_observed: bool,
) -> dict:
    """Publish one complete caller-authored specialized user decision."""

    return approve_material_identity_split_internal(
        job_id,
        approval_request_path=approval_request_path,
        approval_path=approval_path,
        user_decision_path=user_decision_path,
        explicit_user_decision_observed=explicit_user_decision_observed,
    )


@mcp.tool()
def apply_material_identity_split(
    job_id: str,
    apply_intent_path: str,
    canonical_scene_inventory_path: str,
) -> dict:
    """Apply one caller-authored intent through the host-owned paired transaction."""

    return apply_material_identity_split_internal(
        job_id,
        apply_intent_path=apply_intent_path,
        canonical_scene_inventory_path=canonical_scene_inventory_path,
    )


@mcp.tool()
def recover_material_identity_split(job_id: str, run_id: str) -> dict:
    """Recover one partial approved transaction without minting new authority."""

    return recover_material_identity_split_internal(job_id, run_id=run_id)


@mcp.tool()
def get_autonomy_profile_status(profile_id: str | None = None) -> dict:
    """List the verified autonomy profile without activating experimental entries."""

    return get_autonomy_profile_status_internal(profile_id)


@mcp.tool()
def plan_scene_spec_v03_migration(job_id: str, migration_id: str) -> dict:
    """Publish one derived-only SceneSpec 0.3 migration plan and exact candidate."""

    return plan_scene_spec_v03_migration_internal(job_id, migration_id)


@mcp.tool()
def apply_scene_spec_v03_migration(
    job_id: str,
    migration_id: str,
    exact_plan_sha256: str,
) -> dict:
    """Apply an exact plan only to run-owned derived SceneSpec 0.3 evidence."""

    return apply_scene_spec_v03_migration_internal(
        job_id,
        migration_id,
        exact_plan_sha256=exact_plan_sha256,
    )


@mcp.tool()
def plan_autonomous_quality(
    request: str,
    reference_path: str,
    target_subject: str,
    job_id: str | None = None,
    controller_execution_mode: str = "desktop_in_session",
    include_destination_handoff_envelope: bool = False,
) -> dict:
    """Plan one bounded static-prop autonomy overlay over a standard workflow."""

    return plan_autonomous_static_prop_internal(
        request,
        reference_path=reference_path,
        target_subject=target_subject,
        job_id=job_id,
        controller_execution_mode=controller_execution_mode,
        include_destination_handoff_envelope=(include_destination_handoff_envelope),
    )


@mcp.tool()
def get_autonomy_v2_profile_status() -> dict:
    """Report AQ v2 without accepting an uncommitted local publication."""

    return autonomy_v2_profile_status_internal()


@mcp.tool()
def publish_local_aq_profile(
    readiness_report_path: str,
    exact_readiness_sha256: str,
) -> dict:
    """Create one fixed source publication from exact accepted readiness evidence."""

    repository = Path.cwd().resolve(strict=True)
    publication, artifact = publish_local_aq_profile_internal(
        repository,
        readiness_report_path=repository / readiness_report_path,
        exact_readiness_sha256=exact_readiness_sha256,
    )
    return {
        "publication": publication.model_dump(mode="json"),
        "artifact": artifact.model_dump(mode="json"),
        "profile_status": "disabled_experimental",
        "next_action": "commit_source_publication_then_revalidate",
    }


@mcp.tool()
def list_autonomy_v2_delivery_profiles() -> list[dict]:
    """List review-only, direct GLB, and direct FBX delivery mappings."""

    return delivery_profile_catalog_internal()


@mcp.tool()
def get_codex_imagegen_status(
    job_id: str | None = None,
    session_id: str | None = None,
) -> dict:
    """Report static capability or one persisted overlay without exposing prompts."""

    return get_codex_imagegen_status_internal(
        job_id=job_id,
        session_id=session_id,
    )


@mcp.tool()
def plan_codex_imagegen(
    request: str,
    reference_path: str,
    target_subject: str,
    requested_delivery_profiles: list[str],
    target_material_ids: list[str],
    semantic_roles: list[str],
    allowed_output_roles: list[str],
    generation_intent: str,
    prompt_template_id: str,
    requested_candidate_count: int = 1,
    quality_level: str = "low",
    image_width: int = 1024,
    image_height: int = 1024,
    aspect_ratio: str = "square",
    fallback: str = "local_procedural_fallback",
    job_id: str | None = None,
    controller_execution_mode: str = "desktop_in_session",
    destination_hint: str = "engine_neutral",
    enable_v2: bool = False,
    allow_disabled_experimental: bool = False,
) -> dict:
    """Plan the disabled companion only after two explicit false-by-default opt-ins."""

    return plan_codex_imagegen_internal(
        request,
        reference_path=reference_path,
        target_subject=target_subject,
        requested_delivery_profiles=requested_delivery_profiles,  # type: ignore[arg-type]
        target_material_ids=target_material_ids,
        semantic_roles=semantic_roles,
        allowed_output_roles=allowed_output_roles,  # type: ignore[arg-type]
        generation_intent=generation_intent,  # type: ignore[arg-type]
        prompt_template_id=prompt_template_id,
        requested_candidate_count=requested_candidate_count,
        quality_level=quality_level,  # type: ignore[arg-type]
        image_width=image_width,
        image_height=image_height,
        aspect_ratio=aspect_ratio,  # type: ignore[arg-type]
        fallback=fallback,
        job_id=job_id,
        controller_execution_mode=controller_execution_mode,
        destination_hint=destination_hint,
        codex_imagegen_allowed=enable_v2,
        allow_disabled_experimental=allow_disabled_experimental,
    )


@mcp.tool()
def run_codex_imagegen(
    job_id: str,
    session_id: str,
    rendered_prompt_text: str | None = None,
    plan_item_id: str | None = None,
    exact_text_value: str | None = None,
    timeout_seconds: int = 900,
) -> dict:
    """Publish or resume one desktop assignment without calling an image service."""

    return run_codex_imagegen_internal(
        job_id=job_id,
        session_id=session_id,
        rendered_prompt_text=rendered_prompt_text,
        plan_item_id=plan_item_id,
        exact_text_value=exact_text_value,
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
def select_codex_imagegen(job_id: str, session_id: str) -> dict:
    """Evaluate staged image evidence locally and select at most one candidate."""

    return select_codex_imagegen_internal(job_id=job_id, session_id=session_id)


@mcp.tool()
def adopt_codex_imagegen(
    job_id: str,
    session_id: str,
    material_request_path: str | None = None,
    material_strategy: str | None = None,
    direct_channels: list[str] | None = None,
    exact_text_evidence_path: str | None = None,
) -> dict:
    """Prepare adoption or finalize one contained local-authoring request, never both."""

    if material_request_path is not None:
        if (
            material_strategy is not None
            or direct_channels is not None
            or exact_text_evidence_path is not None
        ):
            raise ValueError(
                "material_strategy, direct_channels, and exact_text_evidence_path "
                "are prepare-only inputs"
            )
        return adopt_codex_imagegen_internal(
            job_id=job_id,
            session_id=session_id,
            material_request_path=Path(material_request_path),
        )
    return prepare_codex_imagegen_adoption_internal(
        job_id=job_id,
        session_id=session_id,
        material_strategy=material_strategy,
        direct_channels=direct_channels,
        exact_text_evidence_path=(
            None if exact_text_evidence_path is None else Path(exact_text_evidence_path)
        ),
    )


@mcp.tool()
def plan_codex_imagegen_material_bridge(
    job_id: str,
    bridge_plan_path: str,
    enable_v2: bool = False,
    enable_imagegen: bool = False,
) -> dict:
    """Publish one contained strict bridge plan after both experimental opt-ins."""

    _require_codex_image_material_loop_opt_in(
        enable_v2=enable_v2,
        enable_imagegen=enable_imagegen,
    )
    plan = _read_material_bridge_plan(job_id, bridge_plan_path)
    return publish_material_loop_bridge(
        job_dir(job_id),
        bridge_plan=plan,
    )


@mcp.tool()
def preflight_codex_imagegen_material_exact_adoption(
    job_id: str,
    preflight_id: str,
    v05_bridge_receipt_path: str,
    enable_v2: bool = False,
    enable_imagegen: bool = False,
) -> dict:
    """Compile exact V0.5 staging bytes in Blender without a controller or canonical write."""

    _require_codex_image_material_loop_opt_in(
        enable_v2=enable_v2,
        enable_imagegen=enable_imagegen,
    )
    root = job_dir(job_id)
    path = _contained_material_loop_json_path(job_id, v05_bridge_receipt_path)
    with open(native_io_path(path), "rb") as handle:
        v05_receipt = CodexImageV05BridgeReceipt.model_validate_json(handle.read())
    artifact = artifact_for_codex_image(
        root,
        path,
        artifact_id=v05_receipt.receipt_id,
        kind="codex-image-v05-bridge-receipt",
        media_type="application/json",
    )
    receipt, receipt_artifact = publish_material_loop_preflight(
        root,
        preflight_id=preflight_id,
        v05_bridge_receipt_artifact=artifact,
    )
    return {
        "preflight": receipt.model_dump(mode="json"),
        "preflight_artifact": receipt_artifact.model_dump(mode="json"),
    }


@mcp.tool()
def get_codex_imagegen_material_bridge_status(
    job_id: str,
    session_id: str,
    enable_v2: bool = False,
    enable_imagegen: bool = False,
) -> dict:
    """Report exact companion and base AQ state without advancing either chain."""

    material_loop = get_material_loop_status(job_dir(job_id), session_id)
    return {
        "profile_status": "disabled_experimental",
        "current": material_loop["current"],
        "stale": material_loop["stale"],
        "unverified": material_loop["unverified"],
        "opt_in": {
            "enable_v2": enable_v2,
            "enable_imagegen": enable_imagegen,
        },
        "material_loop": material_loop,
        "base_aq": get_autonomy_v2_status_internal(job_id, session_id),
    }


@mcp.tool()
def run_codex_imagegen_material_bridge(
    job_id: str,
    session_id: str,
    timeout_seconds: int = 900,
    enable_v2: bool = False,
    enable_imagegen: bool = False,
) -> dict:
    """Run fixed exact adoption or resume only existing desktop-authored outputs."""

    _require_codex_image_material_loop_opt_in(
        enable_v2=enable_v2,
        enable_imagegen=enable_imagegen,
    )
    if timeout_seconds < 1 or timeout_seconds > 900:
        raise ValueError("timeout_seconds must be between 1 and 900")
    status = get_material_loop_status(job_dir(job_id), session_id)
    controller_input = status.get("controller_input")
    if not isinstance(controller_input, dict):
        raise ValueError("material-loop status omitted its strict controller input")
    execution_mode = controller_input.get("execution_mode")
    if execution_mode == "exact_adoption":
        controller = ExactCodexImageMaterialAdoptionController()
    elif execution_mode == "controller_authored_completion":
        controller = DesktopInSessionController()
    else:
        raise ValueError("material-loop controller input has an unknown execution mode")
    return execute_material_loop_controller(
        job_id,
        session_id,
        controller=controller,
        timeout_seconds=timeout_seconds,
        allow_disabled_experimental=True,
    )


@mcp.tool()
def promote_codex_imagegen_material(
    job_id: str,
    session_id: str,
    preview_size: int = 512,
    enable_v2: bool = False,
    enable_imagegen: bool = False,
) -> dict:
    """Use host promotion authority and bind one fixed neutral preview."""

    _require_codex_image_material_loop_opt_in(
        enable_v2=enable_v2,
        enable_imagegen=enable_imagegen,
    )
    return _promote_and_finalize_codex_image_material_internal(
        job_id,
        session_id,
        preview_size=preview_size,
    )


@mcp.tool()
def resume_codex_imagegen_material(
    job_id: str,
    session_id: str,
    preview_size: int = 512,
    enable_v2: bool = False,
    enable_imagegen: bool = False,
) -> dict:
    """Crash-resume the same idempotent promotion, preview, and finalization path."""

    _require_codex_image_material_loop_opt_in(
        enable_v2=enable_v2,
        enable_imagegen=enable_imagegen,
    )
    return _promote_and_finalize_codex_image_material_internal(
        job_id,
        session_id,
        preview_size=preview_size,
    )


@mcp.tool()
def normalize_codex_imagegen_native_output(
    job_id: str,
    normalization_plan_path: str | None = None,
    action: str = "execute",
    session_id: str | None = None,
    native_source_path: str | None = None,
    allowed_source_root: str | None = None,
    native_output_id: str | None = None,
    adoption_receipt_path: str | None = None,
    receipt_contract_id: str | None = None,
    ordinal: int = 0,
    output_role: str = "base_color",
    enable_v2: bool = False,
    enable_imagegen: bool = False,
) -> dict:
    """Adopt native bytes, prepare core input, or execute one normalization plan."""

    _require_codex_image_material_loop_opt_in(
        enable_v2=enable_v2,
        enable_imagegen=enable_imagegen,
    )
    if action == "adopt":
        if None in {
            session_id,
            native_source_path,
            allowed_source_root,
            native_output_id,
        }:
            raise ValueError("native adoption requires session/source/root/output ID")
        if output_role not in {"base_color", "decal_rgb", "emission", "opacity_source"}:
            raise ValueError("native output role is not a direct ImageGen role")
        return adopt_native_output_internal(
            job_id=job_id,
            session_id=str(session_id),
            allowed_source_root=Path(str(allowed_source_root)),
            native_source_path=Path(str(native_source_path)),
            native_output_id=str(native_output_id),
            ordinal=ordinal,
            output_role=output_role,  # type: ignore[arg-type]
            receipt_contract_id=(receipt_contract_id or f"{native_output_id}-native-adoption"),
        )
    if action == "prepare":
        if session_id is None or adoption_receipt_path is None or normalization_plan_path is None:
            raise ValueError("native preparation requires session, adoption, and plan")
        return prepare_native_output_internal(
            job_id=job_id,
            session_id=session_id,
            adoption_receipt_path=Path(adoption_receipt_path),
            normalization_plan_path=Path(normalization_plan_path),
            receipt_contract_id=(
                receipt_contract_id or f"{Path(normalization_plan_path).stem}-receipt"
            ),
        )
    if action != "execute" or normalization_plan_path is None:
        raise ValueError("native normalization action requires adopt, prepare, or execute")
    return _normalize_codex_image_native_output_internal(job_id, normalization_plan_path)


@mcp.tool()
def get_codex_imagegen_semantic_review_status(
    job_id: str,
    session_id: str,
    enable_v2: bool = False,
    enable_imagegen: bool = False,
) -> dict:
    """Validate and report existing non-human semantic evidence without authoring it."""

    result = _codex_image_semantic_review_status_internal(job_id, session_id)
    result["opt_in"] = {
        "enable_v2": enable_v2,
        "enable_imagegen": enable_imagegen,
    }
    return result


@mcp.tool()
def continue_autonomy_v2_codex_imagegen(
    job_id: str,
    session_id: str,
    quality_submission: dict[str, object],
    enable_v2: bool = False,
    enable_imagegen: bool = False,
) -> dict:
    """Validate the material closure before one existing AQ/IQ supervisor action."""

    _require_codex_image_material_loop_opt_in(
        enable_v2=enable_v2,
        enable_imagegen=enable_imagegen,
    )
    return advance_material_loop_quality(
        job_id,
        session_id,
        promotion_receipt_artifact=_material_promotion_artifact_internal(
            job_id,
            session_id,
        ),
        quality_submission=quality_submission,
        allow_disabled_experimental=True,
    )


@mcp.tool()
def plan_autonomous_quality_v2(
    request: str,
    reference_path: str,
    target_subject: str,
    requested_delivery_profiles: list[str],
    job_id: str | None = None,
    controller_execution_mode: str = "desktop_in_session",
    destination_hint: str = "engine_neutral",
    experimental_opt_in: bool = False,
) -> dict:
    """Plan AQ v2 only with an explicit experimental opt-in while the profile is disabled."""

    return plan_autonomous_static_prop_v2_internal(
        request,
        reference_path=reference_path,
        target_subject=target_subject,
        requested_delivery_profiles=requested_delivery_profiles,  # type: ignore[arg-type]
        job_id=job_id,
        controller_execution_mode=controller_execution_mode,
        destination_hint=destination_hint,
        allow_disabled_experimental=experimental_opt_in,
    )


@mcp.tool()
def get_autonomy_v2_state(job_id: str, session_id: str) -> dict:
    """Reconstruct one experimental AQ v2 session without executing an action."""

    return get_autonomy_v2_status_internal(job_id, session_id)


@mcp.tool()
def advance_autonomous_quality_v2(
    job_id: str,
    session_id: str,
    quality_submission: dict[str, object] | None = None,
    experimental_opt_in: bool = False,
) -> dict:
    """Advance one AQ v2 host action without crossing controller or approval boundaries."""

    return advance_autonomy_v2_internal(
        job_id,
        session_id,
        quality_submission=quality_submission,
        allow_disabled_experimental=experimental_opt_in,
    )


@mcp.tool()
def run_autonomous_quality_v2(
    job_id: str,
    session_id: str,
    max_actions: int = 8,
    quality_submission: dict[str, object] | None = None,
    experimental_opt_in: bool = False,
) -> dict:
    """Run bounded AQ v2 host actions and stop immediately at every external boundary."""

    return run_autonomy_v2_internal(
        job_id,
        session_id,
        max_actions=max_actions,
        quality_submission=quality_submission,
        allow_disabled_experimental=experimental_opt_in,
    )


@mcp.tool()
def cancel_autonomous_quality_v2(job_id: str, session_id: str, reason: str) -> dict:
    """Cancel future AQ v2 actions without deleting any accumulated evidence."""

    return cancel_autonomy_v2_internal(job_id, session_id, reason=reason)


@mcp.tool()
def preflight_aq_geometry_authoring(
    job_id: str,
    session_id: str,
    modeling_plan_path: str,
    scene_spec_v03_path: str,
    structure_authoring_path: str | None = None,
) -> dict:
    """Read exact staged geometry contracts and costs without executing or authorizing a phase."""

    from .autonomy_v2.geometry_preflight_service import (
        preflight_aq_geometry_authoring as preflight_internal,
    )

    return preflight_internal(
        job_id, session_id, modeling_plan_path=modeling_plan_path,
        scene_spec_v03_path=scene_spec_v03_path, structure_authoring_path=structure_authoring_path,
    ).model_dump(mode="json")


@mcp.tool()
def plan_aq_approval_envelope(
    job_id: str,
    session_id: str,
    initial_user_request_sha256: str,
    approval_mode: str = "autonomous",
    explicit_autonomy_delegation_observed: bool = False,
    allowed_provider_scopes: list[str] | None = None,
    max_identity_splits: int = 4,
    experimental_opt_in: bool = False,
) -> dict:
    """Plan one exact optional envelope without modifying base root authorization."""

    return plan_approval_envelope_internal(
        job_id,
        session_id,
        approval_mode=approval_mode,  # type: ignore[arg-type]
        initial_user_request_sha256=initial_user_request_sha256,
        explicit_autonomy_delegation_observed=(explicit_autonomy_delegation_observed),
        allowed_provider_scopes=allowed_provider_scopes,  # type: ignore[arg-type]
        max_identity_splits=max_identity_splits,
        allow_disabled_experimental=experimental_opt_in,
    )


@mcp.tool()
def get_aq_approval_envelope_status(job_id: str, session_id: str) -> dict:
    """Replay an envelope or report legacy absence without automatic migration."""

    return get_approval_envelope_status_internal(job_id, session_id)


@mcp.tool()
def evaluate_aq_policy_eligibility(
    job_id: str,
    session_id: str,
    gate_kind: str,
    exact_target_path: str,
    exact_target_kind: str,
    current_canonical_snapshot_path: str,
    current_canonical_snapshot_kind: str,
    dependency_paths: list[str] | None = None,
    dependency_kinds: list[str] | None = None,
    experimental_opt_in: bool = False,
) -> dict:
    """Publish a host-recomputed eligibility report without creating user approval."""

    return evaluate_routine_gate_eligibility_internal(
        job_id,
        session_id,
        gate_kind=gate_kind,  # type: ignore[arg-type]
        exact_target_path=exact_target_path,
        exact_target_kind=exact_target_kind,
        current_canonical_snapshot_path=current_canonical_snapshot_path,
        current_canonical_snapshot_kind=current_canonical_snapshot_kind,
        dependency_paths=dependency_paths,
        dependency_kinds=dependency_kinds,
        allow_disabled_experimental=experimental_opt_in,
    )


@mcp.tool()
def authorize_aq_policy_gate(
    job_id: str,
    session_id: str,
    eligibility_report_path: str,
    experimental_opt_in: bool = False,
) -> dict:
    """Issue one exact single-use non-user authority from passed host eligibility."""

    return authorize_routine_gate_internal(
        job_id,
        session_id,
        eligibility_report_path=eligibility_report_path,
        allow_disabled_experimental=experimental_opt_in,
    )


@mcp.tool()
def get_aq_escalation_status(job_id: str, session_id: str) -> dict:
    """Read the sole consolidated genuine-decision boundary for a session."""

    return get_escalation_status_internal(job_id, session_id)


@mcp.tool()
def get_aq_approval_telemetry(job_id: str, session_id: str) -> dict:
    """Read immutable approval-minimization KPI evidence without advancing work."""

    return get_approval_telemetry_internal(job_id, session_id)


@mcp.tool()
def plan_autonomy_v2_one_prompt(
    request: str,
    reference_path: str,
    target_subject: str,
    requested_delivery_profiles: list[str],
    approval_mode: str = "autonomous",
    explicit_autonomy_delegation_observed: bool = False,
    allowed_provider_scopes: list[str] | None = None,
    job_id: str | None = None,
    controller_execution_mode: str = "desktop_in_session",
    destination_hint: str = "engine_neutral",
    experimental_opt_in: bool = False,
    authoring_policy: str = "improvement_first_v1",
    request_purpose: str = "production",
    authoring_object_limit: int = 7,
) -> dict:
    """Plan bounded QA-only production authority or an explicit legacy AQ delegation."""

    return plan_one_prompt_run_internal(
        request,
        authoring_policy=authoring_policy,
        request_purpose=request_purpose,
        authoring_object_limit=authoring_object_limit,
        reference_path=reference_path,
        target_subject=target_subject,
        requested_delivery_profiles=requested_delivery_profiles,
        approval_mode=approval_mode,  # type: ignore[arg-type]
        explicit_autonomy_delegation_observed=(explicit_autonomy_delegation_observed),
        allowed_provider_scopes=allowed_provider_scopes,  # type: ignore[arg-type]
        job_id=job_id,
        controller_execution_mode=controller_execution_mode,
        destination_hint=destination_hint,
        allow_disabled_experimental=experimental_opt_in,
    )


@mcp.tool()
def run_autonomy_v2_one_prompt(
    job_id: str,
    session_id: str,
    max_actions: int = 32,
    quality_submission: dict[str, object] | None = None,
    experimental_opt_in: bool = False,
) -> dict:
    """Run bounded in-session actions until controller work or one safe terminal."""

    return run_one_prompt_internal(
        job_id,
        session_id,
        max_actions=max_actions,
        quality_submission=quality_submission,
        allow_disabled_experimental=experimental_opt_in,
    )


@mcp.tool()
def resume_autonomy_v2_one_prompt(
    job_id: str,
    session_id: str,
    max_actions: int = 32,
    quality_submission: dict[str, object] | None = None,
    experimental_opt_in: bool = False,
) -> dict:
    """Resume the same immutable one-prompt state, budget, and assignment."""

    return resume_one_prompt_internal(
        job_id,
        session_id,
        max_actions=max_actions,
        quality_submission=quality_submission,
        allow_disabled_experimental=experimental_opt_in,
    )


@mcp.tool()
def get_autonomy_v2_one_prompt_status(job_id: str, session_id: str) -> dict:
    """Read one-prompt state without spawning, executing, or migrating work."""

    return get_one_prompt_status_internal(job_id, session_id)


@mcp.tool()
def cancel_autonomy_v2_one_prompt(
    job_id: str,
    session_id: str,
    reason: str,
    experimental_opt_in: bool = False,
) -> dict:
    """Cancel future one-prompt actions while retaining immutable evidence."""

    return cancel_one_prompt_internal(
        job_id,
        session_id,
        reason=reason,
        allow_disabled_experimental=experimental_opt_in,
    )


@mcp.tool()
def get_controller_executor_status() -> dict:
    """Report controller adapter availability and phase-specific authority ceilings."""

    return controller_capability_catalog()


@mcp.tool()
def bind_autonomy_controller(
    job_id: str,
    session_id: str,
    external_task_id: str,
    external_host_id: str | None = None,
    enforced_controller_tool_profile_sha256: str | None = None,
) -> dict:
    """Bind one client-mediated session to exact external controller evidence."""

    from .autonomy.service import bind_autonomy_controller as bind_internal

    return bind_internal(
        job_id,
        session_id,
        external_task_id=external_task_id,
        external_host_id=external_host_id,
        enforced_controller_tool_profile_sha256=(enforced_controller_tool_profile_sha256),
    )


@mcp.tool()
def get_autonomy_state(job_id: str, session_id: str) -> dict:
    """Verify and return one autonomy state without executing any transition."""

    from .autonomy.service import get_autonomy_status

    return get_autonomy_status(job_id, session_id)


@mcp.tool()
def advance_autonomous_quality(job_id: str, session_id: str) -> dict:
    """Execute at most one locked autonomy action and preserve its receipt boundary."""

    from .autonomy.service import advance_autonomy

    return advance_autonomy(job_id, session_id)


@mcp.tool()
def run_autonomous_quality(
    job_id: str,
    session_id: str,
    max_actions: int = 8,
) -> dict:
    """Supervise a bounded count of individually locked state-machine actions."""

    from .autonomy.service import run_autonomy

    return run_autonomy(job_id, session_id, max_actions=max_actions)


@mcp.tool()
def resume_autonomous_quality(
    job_id: str,
    session_id: str,
    max_actions: int = 8,
) -> dict:
    """Resume a non-terminal autonomy session without adding retry authority."""

    from .autonomy.service import resume_autonomy

    return resume_autonomy(job_id, session_id, max_actions=max_actions)


@mcp.tool()
def cancel_autonomous_quality(job_id: str, session_id: str, reason: str) -> dict:
    """Cancel future autonomy actions without deleting any accumulated evidence."""

    from .autonomy.service import cancel_autonomy

    return cancel_autonomy(job_id, session_id, reason=reason)


@mcp.tool()
def run_integrated_quality(
    job_id: str,
    run_id: str | None = None,
    quality_profile_path: str | None = None,
    qa_report_path: str | None = None,
    validation_path: str | None = None,
    material_validation_path: str | None = None,
    material_fidelity_path: str | None = None,
    mesh_preflight_path: str | None = None,
    roundtrip_path: str | None = None,
) -> dict:
    """Create one immutable four-axis report from explicit job-local evidence."""

    return run_integrated_quality_internal(
        job_id,
        run_id=run_id,
        quality_profile_path=quality_profile_path,
        qa_report_path=qa_report_path,
        validation_path=validation_path,
        material_validation_path=material_validation_path,
        material_fidelity_path=material_fidelity_path,
        mesh_preflight_path=mesh_preflight_path,
        roundtrip_path=roundtrip_path,
    )


@mcp.tool()
def get_integrated_quality_status(
    job_id: str,
    run_id: str | None = None,
) -> dict:
    """Verify one exact integrated report while treating latest as a selector only."""

    return get_integrated_quality_status_internal(job_id, run_id)


@mcp.tool()
def append_detail_epoch_metadata(job_id: str, epoch_path: str) -> dict:
    """Apply the exact bounded metadata host action, never a generic paired approval."""
    from .authoring_policy.appearance_metadata import append_appearance_metadata

    receipt = append_appearance_metadata(job_id, epoch_path)
    return receipt.model_dump(mode="json") if hasattr(receipt, "model_dump") else receipt


@mcp.tool()
def plan_short_workflow(
    request: str,
    job_id: str | None = None,
    reference_path: str | None = None,
    intent: str = "auto",
    scope: str = "auto",
    reference_content_scope: str | None = None,
    target_subject: str | None = None,
    execution_policy: str = "standard",
    revision_strategy: str = "candidate_review",
    geometry_review_policy: str = "exterior_geometry_review_v2",
    delivery_scope: str | None = None,
    mode: str = "concept",
    view_kind: str | None = None,
    replace_view: bool = False,
    scale_anchors: list[str] | None = None,
    profile_id: str = "portable_gltf",
    destination_kind: str = "unspecified",
    destination_name: str | None = None,
    destination_version: str | None = None,
    max_host_steps_per_resume: int = 8,
    max_qa_iterations: int = 1,
    max_texture_resolution: int = 2048,
    max_lod0_triangles: int | None = None,
    external_provider_budget: int = 0,
    include_destination_handoff: bool = False,
    reference_mask_seed_path: str | None = None,
    reference_mask_seed_sha256: str | None = None,
    paired_modeling_plan_path: str | None = None,
    paired_modeling_plan_sha256: str | None = None,
    attachment_intent_path: str | None = None,
    attachment_intent_sha256: str | None = None,
    authoring_policy: str = "improvement_first_v1",
    request_purpose: str = "production",
    authoring_revision_intent_path: str | None = None,
    authoring_continuation_path: str | None = None,
    authoring_supplement_path: str | None = None,
    authoring_detail_epoch_path: str | None = None,
) -> dict:
    """Plan exact correction/continuation inputs while retaining omitted legacy behavior."""

    state = plan_workflow_internal(
        request,
        **({"authoring_detail_epoch_path": authoring_detail_epoch_path}
           if authoring_detail_epoch_path is not None else {}),
        **({"authoring_supplement_path": authoring_supplement_path}
           if authoring_supplement_path is not None else {}),
        **({"authoring_continuation_path": authoring_continuation_path}
           if authoring_continuation_path is not None else {}),
        **({"authoring_revision_intent_path": authoring_revision_intent_path}
           if authoring_revision_intent_path is not None else {}),
        authoring_policy=authoring_policy,
        request_purpose=request_purpose,
        job_id=job_id,
        reference_path=reference_path,
        **(
            {
                "reference_mask_seed_path": reference_mask_seed_path,
                "reference_mask_seed_sha256": reference_mask_seed_sha256,
            }
            if reference_mask_seed_path is not None or reference_mask_seed_sha256 is not None
            else {}
        ),
        **(
            {
                "attachment_intent_path": attachment_intent_path,
                "attachment_intent_sha256": attachment_intent_sha256,
            }
            if attachment_intent_path is not None or attachment_intent_sha256 is not None
            else {}
        ),
        **(
            {
                "paired_modeling_plan_path": paired_modeling_plan_path,
                "paired_modeling_plan_sha256": paired_modeling_plan_sha256,
            }
            if paired_modeling_plan_path is not None or paired_modeling_plan_sha256 is not None
            else {}
        ),
        intent=intent,
        scope=scope,
        reference_content_scope=reference_content_scope,
        target_subject=target_subject,
        execution_policy=execution_policy,
        **(
            {"geometry_review_policy": geometry_review_policy}
            if geometry_review_policy != "exterior_geometry_review_v2"
            else {}
        ),
        revision_strategy=revision_strategy,
        delivery_scope=delivery_scope,
        mode=mode,
        view_kind=view_kind,
        replace_view=replace_view,
        scale_anchors=scale_anchors or [],
        profile_id=profile_id,
        destination_kind=destination_kind,
        destination_name=destination_name,
        destination_version=destination_version,
        include_destination_handoff=include_destination_handoff,
        budgets=WorkflowBudgets(
            max_host_steps_per_resume=max_host_steps_per_resume,
            max_qa_iterations=max_qa_iterations,
            max_texture_resolution=max_texture_resolution,
            max_lod0_triangles=max_lod0_triangles,
            external_provider_budget=external_provider_budget,
        ),
    )
    return state.model_dump(mode="json")


@mcp.tool()
def create_asset_production_dispatch(
    request: str,
    reference_path: str,
    purpose: str,
    job_id: str | None = None,
    mode: str = "concept",
    reference_content_scope: str = "full_reference",
    target_subject: str | None = None,
    execution_policy: str = "standard",
    controller_execution_mode: str = "client_mediated",
    profile_id: str = "portable_gltf",
    destination_kind: str = "unspecified",
    destination_name: str | None = None,
    destination_version: str | None = None,
    destination_render_pipeline: str | None = None,
    include_destination_handoff: bool = False,
    max_host_steps_per_resume: int = 8,
    max_qa_iterations: int = 1,
    max_texture_resolution: int = 2048,
    max_lod0_triangles: int | None = None,
    external_provider_budget: int = 0,
    convergence_mode: str = "disabled",
    convergence_target_direct_score: float | None = None,
    convergence_target_silhouette_iou: float | None = None,
    convergence_minimum_iteration_gain: float = 0.001,
    convergence_minimum_candidate_confidence: float = 0.8,
    convergence_max_iterations: int = 3,
) -> dict:
    """Prepare a new workflow and an explicit production-controller bundle."""

    return create_production_dispatch_internal(
        request,
        reference_path=reference_path,
        purpose=purpose,
        job_id=job_id,
        mode=mode,
        reference_content_scope=reference_content_scope,
        target_subject=target_subject,
        execution_policy=execution_policy,
        controller_execution_mode=controller_execution_mode,
        profile_id=profile_id,
        destination_kind=destination_kind,
        destination_name=destination_name,
        destination_version=destination_version,
        destination_render_pipeline=destination_render_pipeline,
        include_destination_handoff=include_destination_handoff,
        max_host_steps_per_resume=max_host_steps_per_resume,
        max_qa_iterations=max_qa_iterations,
        max_texture_resolution=max_texture_resolution,
        max_lod0_triangles=max_lod0_triangles,
        external_provider_budget=external_provider_budget,
        convergence_mode=convergence_mode,
        convergence_target_direct_score=convergence_target_direct_score,
        convergence_target_silhouette_iou=convergence_target_silhouette_iou,
        convergence_minimum_iteration_gain=convergence_minimum_iteration_gain,
        convergence_minimum_candidate_confidence=(convergence_minimum_candidate_confidence),
        convergence_max_iterations=convergence_max_iterations,
    )


@mcp.tool()
def bind_asset_production_task(
    job_id: str,
    dispatch_id: str,
    controller_id: str,
    external_task_id: str,
    external_host_id: str | None = None,
    client_tool_policy_enforced: bool = False,
    enforced_controller_tool_profile_sha256: str = "",
) -> dict:
    """Bind a client task after its restricted controller tool profile is attested."""

    return bind_production_task_internal(
        job_id,
        dispatch_id,
        controller_id,
        external_task_id=external_task_id,
        external_host_id=external_host_id,
        client_tool_policy_enforced=client_tool_policy_enforced,
        enforced_controller_tool_profile_sha256=(enforced_controller_tool_profile_sha256),
    ).model_dump(mode="json")


@mcp.tool()
def get_asset_production_dispatch_status(job_id: str, dispatch_id: str) -> dict:
    """Read exact production and launch state without advancing any work."""

    return get_production_dispatch_status_internal(job_id, dispatch_id)


@mcp.tool()
def advance_delegated_production_controller(
    job_id: str,
    dispatch_id: str,
    controller_id: str,
    max_host_steps: int | None = None,
) -> dict:
    """Advance one safe controller action and stop at every existing approval boundary."""

    return advance_production_controller_internal(
        job_id,
        dispatch_id,
        controller_id,
        max_host_steps=max_host_steps,
    )


@mcp.tool()
def record_delegated_production_step(
    job_id: str,
    dispatch_id: str,
    controller_id: str,
    step_id: str,
    input_fingerprint: str,
    note: str,
) -> dict:
    """Record a controller-authored agent step against its exact issued assignment."""

    return record_production_step_internal(
        job_id,
        dispatch_id,
        controller_id,
        step_id=step_id,
        input_fingerprint=input_fingerprint,
        note=note,
    )


@mcp.tool()
def approve_candidate_review_promotion(
    job_id: str,
    trial_id: str,
    decision_sha256: str,
    approval_note: str | None = None,
) -> dict:
    """Approve one exact isolated before/after decision for single-use promotion."""

    return approve_candidate_review_internal(
        job_id,
        trial_id,
        decision_sha256=decision_sha256,
        approval_note=approval_note,
    ).model_dump(mode="json")


@mcp.tool()
def get_candidate_review_state(job_id: str, trial_id: str) -> dict:
    """Read candidate-review evidence without approving or changing canonical geometry."""

    return get_candidate_review_status_internal(job_id, trial_id)


@mcp.tool()
def recover_candidate_review_promotion_failure(
    job_id: str,
    trial_id: str,
    decision_sha256: str,
    workflow_id: str | None = None,
) -> dict:
    """Rollback one consumed receipt-less candidate promotion to its exact baseline."""

    return recover_failed_candidate_review_promotion_internal(
        job_id,
        trial_id,
        decision_sha256=decision_sha256,
        workflow_id=workflow_id,
    ).model_dump(mode="json")


@mcp.tool()
def get_workflow_state(job_id: str, workflow_id: str | None = None) -> dict:
    """Read one persisted V0.8 workflow state without executing any work."""

    return get_workflow_status_internal(job_id, workflow_id)


@mcp.tool()
def reconcile_short_workflow(job_id: str, workflow_id: str) -> dict:
    """Recover exact bound or explicitly proved partial plans without native execution."""

    return reconcile_workflow_internal(job_id, workflow_id).model_dump(mode="json")


@mcp.tool()
def resume_short_workflow(
    job_id: str,
    workflow_id: str,
    max_host_steps: int | None = None,
    retry_failed: bool = False,
    material_swatch_backend: str | None = None,
    material_swatch_input_fingerprint: str | None = None,
    material_swatch_failed_attempt_sha256: str | None = None,
    authoring_continuation_path: str | None = None,
    authoring_supplement_path: str | None = None,
    authoring_detail_epoch_path: str | None = None,
) -> dict:
    """Resume the frozen source continuation or exact legacy swatch/retry binding."""

    return resume_workflow_internal(
        job_id,
        workflow_id,
        **({"authoring_detail_epoch_path": authoring_detail_epoch_path}
           if authoring_detail_epoch_path is not None else {}),
        **({"authoring_supplement_path": authoring_supplement_path}
           if authoring_supplement_path is not None else {}),
        **({"authoring_continuation_path": authoring_continuation_path}
           if authoring_continuation_path is not None else {}),
        max_host_steps=max_host_steps,
        retry_failed=retry_failed,
        **({
            "material_swatch_backend": material_swatch_backend,
            "material_swatch_input_fingerprint": material_swatch_input_fingerprint,
            "material_swatch_failed_attempt_sha256": material_swatch_failed_attempt_sha256,
        } if any(value is not None for value in (
            material_swatch_backend, material_swatch_input_fingerprint,
            material_swatch_failed_attempt_sha256,
        )) else {}),
    ).model_dump(mode="json")


@mcp.tool()
def record_workflow_step_completion(
    job_id: str,
    workflow_id: str,
    step_id: str,
    input_fingerprint: str,
    note: str,
) -> dict:
    """Record one exact agent-authored completion marker after output validation."""

    return complete_workflow_step_internal(
        job_id,
        workflow_id,
        step_id,
        input_fingerprint=input_fingerprint,
        note=note,
    ).model_dump(mode="json")


@mcp.tool()
def approve_workflow_checkpoint(
    job_id: str,
    workflow_id: str,
    step_id: str,
    artifact_fingerprint: str,
    approval_note: str,
) -> dict:
    """Approve one exact generic checkpoint without replacing specialized approvals."""

    return approve_workflow_gate_internal(
        job_id,
        workflow_id,
        step_id,
        artifact_fingerprint=artifact_fingerprint,
        approval_note=approval_note,
    ).model_dump(mode="json")


@mcp.tool()
def cancel_short_workflow(job_id: str, workflow_id: str, reason: str) -> dict:
    """Cancel future workflow execution while preserving every existing artifact."""

    return cancel_workflow_internal(
        job_id,
        workflow_id,
        reason=reason,
    ).model_dump(mode="json")


@mcp.tool()
def get_destination_adapters() -> dict:
    """List validated destination adapters and engine-neutral fallback behavior."""

    return destination_adapters_internal()


@mcp.tool()
def recover_paired_workflow_revision(
    job_id: str,
    workflow_id: str,
    intent_sha256: str,
) -> dict:
    """Roll back one interrupted paired transaction using its exact immutable intent SHA-256."""

    return recover_paired_workflow_revision_internal(
        job_id, workflow_id, intent_sha256=intent_sha256,
    )


@mcp.tool()
def probe_release_environment(probe_id: str | None = None) -> dict:
    """Persist a privacy-safe V0.9 host snapshot from existing compatibility evidence."""

    return probe_release_environment_internal(probe_id=probe_id).model_dump(mode="json")


@mcp.tool()
def audit_workspace_state(
    job_id: str | None = None,
    audit_id: str | None = None,
    scan_limit: int | None = None,
) -> dict:
    """Audit canonical workspace evidence without repairing or migrating it."""

    return audit_workspace_state_internal(
        job_id=job_id,
        audit_id=audit_id,
        scan_limit=scan_limit,
    ).model_dump(mode="json")


@mcp.tool()
def generate_stability_pdf_report(
    probe_id: str,
    audit_id: str,
    report_id: str,
) -> dict:
    """Project strict V0.9 JSON evidence into one immutable human-readable PDF."""

    return generate_stability_pdf_report_internal(
        probe_id,
        audit_id,
        report_id=report_id,
    )


@mcp.tool()
def enqueue_local_workflow(
    job_id: str,
    workflow_id: str,
    priority: int = 50,
    max_attempts: int = 3,
) -> dict:
    """Queue one existing V0.8 workflow without creating jobs or approvals."""

    return enqueue_short_workflow_internal(
        job_id,
        workflow_id,
        priority=priority,
        max_attempts=max_attempts,
    ).model_dump(mode="json")


@mcp.tool()
def get_local_workflow_queue() -> dict:
    """Read V0.9 local queue state without executing any workflow."""

    return get_local_workflow_queue_internal().model_dump(mode="json")


@mcp.tool()
def run_local_workflow_queue(
    max_entries: int = 1,
    max_host_steps: int | None = None,
) -> dict:
    """Run bounded existing host steps and stop at every agent or approval boundary."""

    return run_local_workflow_queue_internal(
        max_entries=max_entries,
        max_host_steps=max_host_steps,
    ).model_dump(mode="json")


@mcp.tool()
def requeue_local_workflow(entry_id: str, retry_failed: bool = False) -> dict:
    """Requeue one failed entry only with explicit failed-step retry authorization."""

    return requeue_local_workflow_internal(
        entry_id,
        retry_failed=retry_failed,
    ).model_dump(mode="json")


@mcp.tool()
def cancel_local_workflow_queue_entry(entry_id: str, reason: str) -> dict:
    """Cancel future queue dispatch without cancelling the underlying workflow."""

    return cancel_local_queue_entry_internal(entry_id, reason=reason).model_dump(mode="json")


@mcp.tool()
def blender_compatibility_probe(smoke_exports: bool = True) -> dict:
    """Probe the configured Blender build and optionally smoke-test GLB/OBJ/FBX exports."""
    settings = get_settings()
    report = settings.repo_root / "reports" / "blender_compatibility.json"
    export_dir = settings.repo_root / "reports" / "compat_exports"
    args = ["--output", str(report)]
    if smoke_exports:
        args.extend(["--smoke-exports", "--export-dir", str(export_dir)])
    run_blender("probe_compat.py", args)
    return json.loads(report.read_text(encoding="utf-8"))


@mcp.tool()
def analyze_reference(
    job_id: str,
    provider: str = "auto",
    projection: str = "auto",
    focal_length_mm: float | None = None,
    azimuth_deg: float | None = None,
    elevation_deg: float | None = None,
) -> dict:
    """Generate deterministic image diagnostics and a camera-solution scaffold."""
    if provider not in {"auto", "basic", "opencv"}:
        raise ValueError("provider must be auto, basic, or opencv")
    if projection not in {"auto", "persp", "ortho"}:
        raise ValueError("projection must be auto, persp, or ortho")
    return analyze_job_reference(
        job_id,
        provider=provider,
        projection_hint=projection,
        focal_length_mm=focal_length_mm,
        azimuth_deg=azimuth_deg,
        elevation_deg=elevation_deg,
    )


@mcp.tool()
def get_reference_analysis(job_id: str) -> dict:
    """Return the current deterministic reference analysis and camera scaffold."""
    return {
        "reference_analysis": load_reference_analysis(job_id).model_dump(mode="json"),
        "camera_solution": load_camera_solution(job_id).model_dump(mode="json"),
    }


@mcp.tool()
def initialize_interior_scope(
    job_id: str,
    policy: str = "disabled",
    request: str = "",
    allowed_semantic_prefixes: list[str] | None = None,
    excluded_semantic_prefixes: list[str] | None = None,
    levels: list[str] | None = None,
    spaces: list[str] | None = None,
    furnishing: str = "none",
    evidence_status: str | None = None,
    assumptions: list[str] | None = None,
    notes: list[str] | None = None,
    overwrite: bool = False,
) -> dict:
    """Create an interior scope draft; this operation never approves or changes geometry."""

    evidence_defaults = {
        "disabled": "not_applicable",
        "visible_only": "observed",
        "proxy": "inferred",
        "measured": "measured",
        "authored": "authored",
    }
    if policy not in evidence_defaults:
        raise ValueError("policy must be disabled, visible_only, proxy, measured, or authored")
    scope = initialize_interior_scope_internal(
        job_id,
        policy=policy,
        request=request,
        allowed_semantic_prefixes=allowed_semantic_prefixes or [],
        excluded_semantic_prefixes=excluded_semantic_prefixes or [],
        levels=levels or [],
        spaces=spaces or [],
        furnishing=furnishing,
        evidence_status=evidence_status or evidence_defaults[policy],
        assumptions=assumptions or [],
        notes=notes or [],
        overwrite=overwrite,
    )
    return {
        "scope": scope.model_dump(mode="json"),
        "status": get_interior_scope_status_internal(job_id),
    }


@mcp.tool()
def get_interior_scope_status(job_id: str) -> dict:
    """Return the effective default, draft, approval, or stale interior state."""

    return get_interior_scope_status_internal(job_id)


@mcp.tool()
def validate_interior_scope(job_id: str) -> dict:
    """Validate canonical interior objects and write a machine-readable safety report."""

    return validate_job_interior_scope(job_id, write_report=True).model_dump(mode="json")


@mcp.tool()
def plan_assembly_multiview_sanity(
    job_id: str,
    run_id: str | None = None,
    resolution: int = 384,
    review_policy: str = "exterior_geometry_review_v2",
) -> dict:
    """Plan structural assembly views without replacing any specialized approval."""

    if not load_feature_config().features.visual_qa:
        raise ValueError("visual_qa is disabled in cbm.toml")
    if resolution < 128 or resolution > 1024:
        raise ValueError("resolution must be within [128, 1024]")
    return plan_job_assembly_multiview_sanity(
        job_id,
        run_id=run_id,
        resolution=resolution,
        **({"review_policy": review_policy}
           if review_policy != "exterior_geometry_review_v2" else {}),
    )


@mcp.tool()
def register_semantic_reference_masks(
    job_id: str,
    registration_id: str,
    manifest_sha256: str,
) -> dict:
    """Promote one exact job-owned semantic-mask manifest without editing geometry."""

    if not load_feature_config().features.visual_qa:
        raise ValueError("visual_qa is disabled in cbm.toml")
    return register_job_semantic_reference_masks(
        job_id,
        registration_id,
        manifest_sha256=manifest_sha256,
    ).model_dump(mode="json")


@mcp.tool()
def get_semantic_reference_mask_status(job_id: str) -> dict:
    """Return read-only semantic-mask registration freshness and hash evidence."""

    return get_job_semantic_reference_mask_status(job_id).model_dump(mode="json")


@mcp.tool()
def run_visual_diagnostics(
    job_id: str,
    qa_run_id: str,
    diagnostic_id: str = "camera-geometry-v1",
    max_camera_probes: int = 12,
    include_multiview_sanity: bool = True,
    render_engine: str = "eevee",
    render_device: str = "auto",
) -> dict:
    """Run bounded companion evidence without altering canonical V0.6 scores."""

    if not load_feature_config().features.visual_qa:
        raise ValueError("visual_qa is disabled in cbm.toml")
    if max_camera_probes < 1 or max_camera_probes > 12:
        raise ValueError("max_camera_probes must be within [1, 12]")
    if render_engine not in {"eevee", "cycles"}:
        raise ValueError("render_engine must be eevee or cycles")
    if render_device not in {"auto", "cpu", "gpu"}:
        raise ValueError("render_device must be auto, cpu, or gpu")
    if render_engine == "eevee" and render_device != "auto":
        raise ValueError("render_device must be auto for EEVEE")
    return run_job_visual_diagnostics(
        job_id,
        qa_run_id,
        diagnostic_id=diagnostic_id,
        max_camera_probes=max_camera_probes,
        include_multiview_sanity=include_multiview_sanity,
        render_engine=render_engine,
        render_device=render_device,
    )


@mcp.tool()
def run_assembly_multiview_sanity(
    job_id: str,
    run_id: str,
    plan_sha256: str,
    render_engine: str = "eevee",
    render_device: str = "auto",
) -> dict:
    """Run a noncanonical diagnostic without bypassing V0.6 or interior approvals."""

    if not load_feature_config().features.visual_qa:
        raise ValueError("visual_qa is disabled in cbm.toml")
    if render_engine not in {"eevee", "cycles"}:
        raise ValueError("render_engine must be eevee or cycles")
    if render_device not in {"auto", "cpu", "gpu"}:
        raise ValueError("render_device must be auto, cpu, or gpu")
    if render_engine == "eevee" and render_device != "auto":
        raise ValueError("render_device must be auto for EEVEE")
    return run_job_assembly_multiview_sanity(
        job_id,
        run_id,
        plan_sha256=plan_sha256,
        render_engine=render_engine,
        render_device=render_device,
    )


@mcp.tool()
def plan_interior_qa(
    job_id: str,
    profile: str = "standard",
    resolution: int = 512,
    max_views: int = 24,
    eye_height_m: float = 1.6,
    run_id: str | None = None,
) -> dict:
    """Plan bounded multi-view interior cameras and stop for exact user approval."""

    if not load_feature_config().features.visual_qa:
        raise ValueError("visual_qa is disabled in cbm.toml")
    return plan_job_interior_qa(
        job_id,
        profile=profile,
        resolution=resolution,
        max_views=max_views,
        eye_height_m=eye_height_m,
        run_id=run_id,
    )


@mcp.tool()
def approve_interior_qa_plan(
    job_id: str,
    run_id: str,
    plan_sha256: str,
    approval_note: str,
    approved_view_ids: list[str] | None = None,
) -> dict:
    """Record approval only after the user accepts the exact interior camera-plan hash."""

    return approve_job_interior_qa_plan(
        job_id,
        run_id,
        plan_sha256=plan_sha256,
        approval_note=approval_note,
        approved_view_ids=approved_view_ids,
    ).model_dump(mode="json")


@mcp.tool()
def run_interior_qa(
    job_id: str,
    run_id: str,
    approved_plan_sha256: str,
    render_engine: str = "eevee",
    render_device: str = "auto",
) -> dict:
    """Consume one exact approval and render seven passes for each interior view."""

    if not load_feature_config().features.visual_qa:
        raise ValueError("visual_qa is disabled in cbm.toml")
    return run_job_interior_qa(
        job_id,
        run_id,
        approved_plan_sha256=approved_plan_sha256,
        render_engine=render_engine,
        render_device=render_device,
    )


@mcp.tool()
def get_interior_qa_status(job_id: str, run_id: str | None = None) -> dict:
    """Return current plan, approval, render, report, and stale-source status."""

    return get_job_interior_qa_status(job_id, run_id=run_id)


@mcp.tool()
def init_constraints(job_id: str, overwrite: bool = False) -> dict:
    """Create the measured-mode constraints contract without changing SceneSpec."""
    path = initialize_constraints(job_id, overwrite=overwrite)
    return {"ok": True, "path": str(path)}


@mcp.tool()
def evaluate_constraints(job_id: str) -> dict:
    """Evaluate measured constraints against reports/scene_inventory.json."""
    return evaluate_job_constraints(job_id).model_dump(mode="json")


@mcp.tool()
def initialize_materials(job_id: str, overwrite: bool = False) -> dict:
    """Create the V0.5 material plan and shader-recipe scaffold without changing SceneSpec."""

    features = load_feature_config().features
    if not features.material_core or not features.shader_core:
        raise ValueError("material_core and shader_core must be enabled in cbm.toml")
    plan = create_material_scaffold(job_id, overwrite=overwrite)
    return plan.model_dump(mode="json")


@mcp.tool()
def validate_material_contracts(job_id: str) -> dict:
    """Validate material IDs, recipes, texture manifests, paths, and color-space contracts."""

    return validate_job_material_contracts(job_id)


@mcp.tool()
def validate_material_fidelity(job_id: str) -> dict:
    """Measure V0.5 raster fidelity and shared-detail leakage without editing materials."""

    return validate_job_material_fidelity(job_id)


@mcp.tool()
def validate_surface_details(job_id: str) -> dict:
    """Validate non-mesh detail routing and exact V0.5 texture-manifest coverage."""

    return validate_job_surface_details(
        job_id,
        require_materials=None,
        write_report=True,
    ).model_dump(mode="json")


@mcp.tool()
def get_surface_detail_status(job_id: str) -> dict:
    """Return current surface-detail coverage without changing canonical or report files."""

    return validate_job_surface_details(
        job_id,
        require_materials=None,
        write_report=False,
    ).model_dump(mode="json")


@mcp.tool()
def get_material_presets() -> dict:
    """List deterministic offline PBR material-family presets."""

    return get_material_family_presets()


@mcp.tool()
def generate_procedural_textures(
    job_id: str,
    material_id: str,
    preset: str = "standard_pbr",
    channels: list[str] | None = None,
    resolution: int = 512,
    seed: int = 0,
    intended_scale_m: float = 1.0,
    prompt: str = "",
    uv_set: str = "Object",
    surface_detail_ids: list[str] | None = None,
    surface_detail_bindings: list[dict] | None = None,
    detail_pattern: str = "none",
    output_relative_dir: str | None = None,
    overwrite: bool = False,
    attach: bool = True,
) -> dict:
    """Generate deterministic local PBR maps and optionally attach their manifest."""

    config = load_feature_config()
    if config.features.texture_provider != "procedural":
        raise ValueError("features.texture_provider must be procedural")
    if resolution < 16 or resolution > 8192:
        raise ValueError("resolution must be within [16, 8192]")
    if seed < 0:
        raise ValueError("seed must be non-negative")
    return generate_job_procedural_textures(
        job_id,
        material_id,
        preset=preset,
        channels=channels
        or [
            "base_color",
            "roughness",
            "metallic",
            "normal",
            "height",
            "emission",
        ],
        resolution=(resolution, resolution),
        seed=seed,
        intended_scale_m=intended_scale_m,
        prompt=prompt,
        uv_set=uv_set,
        surface_detail_ids=surface_detail_ids or [],
        surface_detail_bindings=surface_detail_bindings or [],
        detail_pattern=detail_pattern,
        output_relative_dir=output_relative_dir,
        overwrite=overwrite,
        attach=attach,
    )


@mcp.tool()
def attach_texture_manifest(
    job_id: str,
    material_id: str,
    manifest_path: str,
) -> dict:
    """Attach one validated job-local texture manifest to a stable material ID."""

    return attach_texture_manifest_to_plan(
        job_id,
        material_id,
        manifest_path,
    ).model_dump(mode="json")


@mcp.tool()
def bake_materials(
    job_id: str,
    profile: str = "gltf_pbr",
    resolution: int = 1024,
    margin_px: int = 16,
    render_device: str = "auto",
    material_ids: list[str] | None = None,
    strict: bool = True,
) -> dict:
    """Bake bounded portable PBR channels from the latest approved Blender scene."""

    if profile not in {"blender_eevee", "blender_cycles", "gltf_pbr"}:
        raise ValueError("profile must be blender_eevee, blender_cycles, or gltf_pbr")
    if render_device not in {"auto", "cpu", "gpu"}:
        raise ValueError("render_device must be auto, cpu, or gpu")
    return bake_job_materials(
        job_id,
        profile=profile,  # type: ignore[arg-type]
        resolution=resolution,
        margin_px=margin_px,
        render_device=render_device,  # type: ignore[arg-type]
        material_ids=material_ids,
        strict=strict,
    )


@mcp.tool()
def inspect_materials(job_id: str) -> dict:
    """Inspect applied Blender shader graphs, images, UVs, and texel-density estimates."""

    return inspect_job_materials(job_id)


@mcp.tool()
def render_material_swatches(
    job_id: str,
    render_engine: str = "eevee",
    render_device: str = "auto",
    size: int = 512,
    material_ids: list[str] | None = None,
) -> dict:
    """Render fixed sphere and plane previews for stable material IDs."""

    if render_engine not in {"eevee", "cycles"}:
        raise ValueError("render_engine must be eevee or cycles")
    if render_device not in {"auto", "cpu", "gpu"}:
        raise ValueError("render_device must be auto, cpu, or gpu")
    if render_engine == "eevee" and render_device != "auto":
        raise ValueError("render_device must be auto when render_engine is eevee")
    if size < 128 or size > 2048:
        raise ValueError("size must be within [128, 2048]")
    return render_job_material_swatches(
        job_id,
        render_engine=render_engine,
        render_device=render_device,
        size=size,
        material_ids=material_ids,
    )


@mcp.tool()
def generate_pdf_report(
    job_id: str,
    scope: str = "full",
    qa_run_id: str = "latest",
    interior_qa_run_id: str = "latest",
    assembly_sanity_run_id: str | None = None,
    optimization_run_id: str = "latest",
    package_id: str = "latest",
) -> dict:
    """Generate a human-readable Korean PDF from canonical job reports and images."""

    if scope not in {"build", "material", "qa", "export", "full"}:
        raise ValueError("scope must be build, material, qa, export, or full")
    return generate_job_pdf_report(
        job_id,
        scope=scope,  # type: ignore[arg-type]
        qa_run_id=qa_run_id,
        interior_qa_run_id=interior_qa_run_id,
        assembly_sanity_run_id=assembly_sanity_run_id,
        optimization_run_id=optimization_run_id,
        package_id=package_id,
    )


@mcp.tool()
def run_visual_qa(
    job_id: str,
    render_engine: str = "eevee",
    render_device: str = "auto",
    run_id: str | None = None,
    include_generated_target: bool = False,
    target_image_path: str | None = None,
    target_model: str = "external-image-model",
    target_model_version: str | None = None,
    target_seed: int | None = None,
    target_allowed_root: str | None = None,
    target_prompt: str | None = None,
    reference_mask_seed_path: str | None = None,
    reference_mask_seed_sha256: str | None = None,
) -> dict:
    """Run direct QA with explicit hash-bound source-mask or advisory target opt-ins."""

    config = load_feature_config()
    include_target = include_generated_target or target_image_path is not None
    if not config.features.visual_qa:
        raise ValueError("visual_qa is disabled in cbm.toml")
    if include_target and not config.features.image_model_qa:
        raise ValueError("image_model_qa is disabled in cbm.toml")
    if include_generated_target and target_image_path is None:
        raise ValueError(
            "No bundled image generator is configured; provide target_image_path for the "
            "explicitly generated advisory image."
        )
    if target_seed is not None and target_seed < 0:
        raise ValueError("target_seed must be non-negative")
    if target_image_path is not None and not (target_prompt or "").strip():
        raise ValueError(
            "target_image_path requires the exact non-empty target_prompt used to create it"
        )
    provider = (
        ExistingFileQATargetProvider(
            Path(target_image_path),
            model=target_model,
            model_version=target_model_version,
            seed=target_seed,
            allowed_root=Path(target_allowed_root) if target_allowed_root else None,
        )
        if target_image_path is not None
        else None
    )
    return run_job_visual_qa(
        job_id,
        render_engine=render_engine,
        render_device=render_device,
        run_id=run_id,
        include_generated_target=include_target,
        provider=provider,
        target_prompt=target_prompt.strip() if target_prompt else None,
        **({"reference_mask_seed_path": reference_mask_seed_path,
            "reference_mask_seed_sha256": reference_mask_seed_sha256}
           if reference_mask_seed_path is not None or reference_mask_seed_sha256 is not None
           else {}),
    )


@mcp.tool()
def compile_visual_revision(
    job_id: str,
    run_id: str,
    selected_candidate_ids: list[str],
    request: str,
) -> dict:
    """Compile selected safe QA candidates while leaving them explicitly unapproved."""

    if load_feature_config().qa.revision_mode == "off":
        raise ValueError("qa.revision_mode is off in cbm.toml")
    return compile_job_qa_revision(
        job_id,
        run_id,
        selected_candidate_ids=selected_candidate_ids,
        request=request,
    )


@mcp.tool()
def approve_visual_revision(
    job_id: str,
    run_id: str,
    approved_candidate_ids: list[str],
) -> dict:
    """Record explicit user approval; callers must not invoke this without that approval."""

    if load_feature_config().qa.revision_mode not in {"approve", "auto"}:
        raise ValueError("qa.revision_mode must be approve or auto in cbm.toml")
    return approve_job_qa_revision(
        job_id,
        run_id,
        approved_candidate_ids=approved_candidate_ids,
    )


@mcp.tool()
def apply_approved_visual_revision(
    job_id: str,
    run_id: str,
    render_engine: str = "eevee",
    render_device: str = "auto",
    minimum_improvement: float = 0.001,
) -> dict:
    """Apply one explicit approval, verify once, and restore the baseline on regression."""

    config = load_feature_config()
    if config.qa.revision_mode not in {"approve", "auto"}:
        raise ValueError("qa.revision_mode must be approve or auto in cbm.toml")
    if config.qa.max_revision_iterations < 1:
        raise ValueError("qa.max_revision_iterations must allow one iteration")
    return apply_job_approved_revision(
        job_id,
        run_id,
        run_pipeline=True,
        render_engine=render_engine,
        render_device=render_device,
        minimum_improvement=minimum_improvement,
    )


@mcp.tool()
def plan_visual_convergence(
    job_id: str,
    initial_qa_run_id: str,
    target_direct_score: float,
    target_silhouette_iou: float,
    allowed_target_ids: list[str] | None = None,
    session_id: str | None = None,
    minimum_iteration_gain: float = 0.001,
    minimum_candidate_confidence: float = 0.8,
    max_iterations: int = 3,
    max_candidate_groups_per_iteration: int = 3,
    max_candidates_per_iteration: int = 12,
    max_changed_ids_per_iteration: int = 6,
    path_limits: list[dict] | None = None,
) -> dict:
    """Plan a standard-only exact-hash envelope; limits may only narrow host policy."""

    if not load_feature_config().features.visual_qa:
        raise ValueError("visual_qa is disabled in cbm.toml")
    strict_path_limits = (
        [ConvergencePathLimit.model_validate(item) for item in path_limits]
        if path_limits is not None
        else None
    )
    return plan_job_visual_convergence(
        job_id,
        initial_qa_run_id,
        target_direct_score=target_direct_score,
        target_silhouette_iou=target_silhouette_iou,
        allowed_target_ids=allowed_target_ids,
        session_id=session_id,
        minimum_iteration_gain=minimum_iteration_gain,
        minimum_candidate_confidence=minimum_candidate_confidence,
        max_iterations=max_iterations,
        max_candidate_groups_per_iteration=max_candidate_groups_per_iteration,
        max_candidates_per_iteration=max_candidates_per_iteration,
        max_changed_ids_per_iteration=max_changed_ids_per_iteration,
        path_limits=strict_path_limits,
    )


@mcp.tool()
def approve_visual_convergence(
    job_id: str,
    session_id: str,
    plan_sha256: str,
    approval_note: str,
) -> dict:
    """Record exact user approval; callers must not infer it from a general request."""

    return approve_job_visual_convergence(
        job_id,
        session_id,
        plan_sha256=plan_sha256,
        approval_note=approval_note,
    )


@mcp.tool()
def run_visual_convergence(
    job_id: str,
    session_id: str,
    render_engine: str = "eevee",
    render_device: str = "auto",
) -> dict:
    """Run or recover at most one full exact-plan-approved iteration per call."""

    if not load_feature_config().features.visual_qa:
        raise ValueError("visual_qa is disabled in cbm.toml")
    return run_job_visual_convergence(
        job_id,
        session_id,
        render_engine=render_engine,
        render_device=render_device,
    )


@mcp.tool()
def get_visual_convergence_status(
    job_id: str,
    session_id: str,
) -> dict:
    """Inspect one convergence session read-only even after feature deactivation."""

    return get_job_visual_convergence_status(job_id, session_id)


@mcp.tool()
def cancel_visual_convergence(
    job_id: str,
    session_id: str,
    reason: str,
) -> dict:
    """Cancel one approved active session without authorizing another revision."""

    return cancel_job_visual_convergence(
        job_id,
        session_id,
        reason=reason,
    )


@mcp.tool()
def apply_revision_plan(job_id: str) -> dict:
    """Apply analysis/revision_plan.json without allowing unrelated SceneSpec fields to change."""

    root = ensure_job_dirs(job_id)
    current = root / "analysis" / "scene_spec.json"
    plan = root / "analysis" / "revision_plan.json"
    temp = root / "analysis" / f".scene_spec.mcp-apply-revision-{uuid4().hex}.next.json"
    owner = f"mcp-apply-revision-{uuid4().hex[:12]}"
    with canonical_scene_spec_write_lock(job_id, owner):
        _validated, report = apply_guarded_revision(
            scene_spec_path=current,
            plan_path=plan,
            output_path=temp,
        )
        replacement = replace_scene_spec_if_current(
            job_id,
            temp,
            expected_current_sha256=report["base_spec_sha256"],
            expected_candidate_sha256=sha256_file(temp),
            lock_owner_id=owner,
        )
    temp.unlink(missing_ok=True)
    report_path = root / "reports" / "revision_diff.json"
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return {
        "ok": True,
        "scene_spec": str(current),
        "archived": replacement["archived_scene_spec"],
        "report": str(report_path),
        "changes": report["changes"],
    }


@mcp.tool()
def plan_external_static_asset_intake(
    job_id: str,
    source_path: str,
    plan_id: str | None = None,
) -> dict:
    """Inspect one external static asset, copy exact evidence, and await approval."""

    return plan_external_static_asset_intake_internal(
        job_id,
        Path(source_path),
        plan_id=plan_id,
    ).model_dump(mode="json")


@mcp.tool()
def approve_external_static_asset_intake(
    job_id: str,
    plan_id: str,
    plan_sha256: str,
    approval_note: str,
) -> dict:
    """Record one single-use user approval for an exact external-intake plan hash."""

    return approve_external_static_asset_intake_internal(
        job_id,
        plan_id,
        plan_sha256,
        approval_note=approval_note,
    ).model_dump(mode="json")


@mcp.tool()
def normalize_external_static_asset(
    job_id: str,
    plan_id: str,
    plan_sha256: str,
) -> dict:
    """Consume one exact approval and publish a normalized static authoring derivative."""

    return normalize_external_static_asset_internal(
        job_id,
        plan_id,
        plan_sha256,
    ).model_dump(mode="json")


@mcp.tool()
def validate_external_static_asset_intake(job_id: str) -> dict:
    """Verify intake hashes, dependencies, normalized blend, and V0.7 provenance."""

    return validate_external_static_asset_intake_internal(job_id).model_dump(mode="json")


@mcp.tool()
def get_external_static_asset_intake_status(job_id: str) -> dict:
    """Return approval, normalization, validation, and V0.7 readiness state."""

    return get_external_static_asset_intake_status_internal(job_id)


@mcp.tool()
def initialize_asset_profile(
    job_id: str,
    profile_id: str = "portable_gltf",
    asset_kind: str = "static_prop",
    consolidation_mode: str = "by_semantic_group",
    spatial_cell_size_m: float = 25.0,
    maximum_objects_per_batch: int = 64,
    lod_mode: str = "profile_default",
    generate_uv1: bool | None = None,
    pivot_policy: str = "keep",
    collision_strategy: str = "profile_default",
    max_collider_hulls_per_object: int = 8,
    max_collider_triangles_per_object: int = 256,
    budget_enforcement: str = "warning",
    max_lod0_render_objects: int | None = None,
    max_lod0_material_slots: int | None = None,
    max_lod0_estimated_draw_calls: int | None = None,
    max_lod0_triangles: int | None = None,
    max_collider_triangles: int | None = None,
    max_overlap_candidates: int | None = None,
    overwrite: bool = False,
) -> dict:
    """Initialize one profile with explicit LOD, collider, batching, and cost controls."""

    if asset_kind not in {"static_prop", "static_environment", "static_architecture"}:
        raise ValueError(
            "asset_kind must be static_prop, static_environment, or static_architecture"
        )
    if consolidation_mode not in {"none", "by_semantic_group", "by_spatial_cell"}:
        raise ValueError("consolidation_mode must be none, by_semantic_group, or by_spatial_cell")
    if lod_mode not in {"profile_default", "enabled", "disabled"}:
        raise ValueError("lod_mode must be profile_default, enabled, or disabled")
    if pivot_policy not in {"keep", "bounds_center", "base_center"}:
        raise ValueError("pivot_policy must be keep, bounds_center, or base_center")
    if collision_strategy not in {
        "profile_default",
        "none",
        "box",
        "sphere",
        "capsule",
        "convex_hull",
        "compound",
        "mesh_proxy",
    }:
        raise ValueError("Unsupported collision_strategy")
    result = initialize_asset_profile_internal(
        job_id,
        profile_id=profile_id,
        asset_kind=asset_kind,  # type: ignore[arg-type]
        consolidation_mode=consolidation_mode,  # type: ignore[arg-type]
        spatial_cell_size_m=spatial_cell_size_m,
        maximum_objects_per_batch=maximum_objects_per_batch,
        lod_mode=lod_mode,  # type: ignore[arg-type]
        generate_uv1=generate_uv1,
        pivot_policy=pivot_policy,  # type: ignore[arg-type]
        collision_strategy=collision_strategy,  # type: ignore[arg-type]
        max_collider_hulls_per_object=max_collider_hulls_per_object,
        max_collider_triangles_per_object=max_collider_triangles_per_object,
        budget_enforcement=budget_enforcement,
        max_lod0_render_objects=max_lod0_render_objects,
        max_lod0_material_slots=max_lod0_material_slots,
        max_lod0_estimated_draw_calls=max_lod0_estimated_draw_calls,
        max_lod0_triangles=max_lod0_triangles,
        max_collider_triangles=max_collider_triangles,
        max_overlap_candidates=max_overlap_candidates,
        overwrite=overwrite,
    )
    return result.model_dump(mode="json")


@mcp.tool()
def run_asset_preflight(
    job_id: str,
    profile_id: str = "portable_gltf",
    run_id: str | None = None,
) -> dict:
    """Run read-only topology and portability checks against the canonical Blender scene."""

    return preflight_asset_internal(
        job_id,
        profile_id=profile_id,
        run_id=run_id,
    ).model_dump(mode="json")


@mcp.tool()
def plan_portable_asset_optimization(
    job_id: str,
    profile_id: str = "portable_gltf",
    run_id: str | None = None,
) -> dict:
    """Return exact planned LOD and collider settings without running optimization."""

    return plan_asset_optimization_internal(
        job_id,
        profile_id=profile_id,
        run_id=run_id,
    ).model_dump(mode="json")


@mcp.tool()
def approve_portable_asset_optimization(
    job_id: str,
    run_id: str,
    plan_sha256: str,
    approval_note: str,
) -> dict:
    """Record approval only after the user accepts the exact reviewed plan hash."""

    return approve_asset_optimization_internal(
        job_id,
        run_id=run_id,
        plan_sha256=plan_sha256,
        approval_note=approval_note,
    ).model_dump(mode="json")


@mcp.tool()
def validate_portable_package_delegation(package_directory: str) -> dict:
    """Validate sealed relocated authority bytes only; never execute or accept an asset."""

    from .packaging.delegated import validate_delegated_package_authority

    return validate_delegated_package_authority(package_directory)


@mcp.tool()
def create_portable_asset_delegation(
    job_id: str,
    delegation_id: str,
    delegation_text_path: str,
    delegation_text_sha256: str,
    extension_confirmation_text_path: str,
    extension_confirmation_text_sha256: str,
    task_context_id: str,
    expires_at: str,
    allowed_assets_json: str,
    extension_confirmation: str,
    enable_delegated_authority: bool = False,
) -> dict:
    """Snapshot explicitly confirmed text and an expiring five-asset technical scope."""

    return create_delegated_optimization_scope(
        job_id,
        delegation_id=delegation_id,
        delegation_text_path=delegation_text_path,
        delegation_text_sha256=delegation_text_sha256,
        extension_confirmation_text_path=extension_confirmation_text_path,
        extension_confirmation_text_sha256=extension_confirmation_text_sha256,
        task_context_id=task_context_id,
        expires_at=expires_at,
        allowed_assets_json=allowed_assets_json,
        extension_confirmation=extension_confirmation,
        enable_delegated_authority=enable_delegated_authority,
    ).model_dump(mode="json")


@mcp.tool()
def delegate_portable_asset_optimization(
    job_id: str,
    run_id: str,
    plan_sha256: str,
    scope_path: str,
    scope_sha256: str,
    decision_note: str,
    enable_delegated_authority: bool = False,
) -> dict:
    """Issue an exact single-use delegated assistant grant, never user approval."""

    return authorize_delegated_asset_optimization(
        job_id,
        run_id=run_id,
        plan_sha256=plan_sha256,
        scope_path=scope_path,
        scope_sha256=scope_sha256,
        decision_note=decision_note,
        enable_delegated_authority=enable_delegated_authority,
    ).model_dump(mode="json")


@mcp.tool()
def bind_portable_asset_delegation_workflow(
    job_id: str,
    workflow_id: str,
    workflow_plan_sha256: str,
    workflow_input_fingerprint: str,
    run_id: str,
    authorization_sha256: str,
    enable_delegated_authority: bool = False,
) -> dict:
    """Select delegated authority for one exact waiting Standard optimization gate."""

    return bind_delegated_optimization_workflow(
        job_id,
        workflow_id=workflow_id,
        workflow_plan_sha256=workflow_plan_sha256,
        workflow_input_fingerprint=workflow_input_fingerprint,
        run_id=run_id,
        authorization_sha256=authorization_sha256,
        enable_delegated_authority=enable_delegated_authority,
    ).model_dump(mode="json")


@mcp.tool()
def optimize_portable_asset(
    job_id: str,
    approved_plan_sha256: str,
    profile_id: str = "portable_gltf",
    run_id: str | None = None,
    delegated_authorization_path: str | None = None,
    delegated_authorization_sha256: str | None = None,
    enable_delegated_authority: bool = False,
) -> dict:
    """Execute one reviewed, approved, hash-bound optimization run exactly once."""

    return optimize_asset_internal(
        job_id,
        profile_id=profile_id,
        run_id=run_id,
        approved_plan_sha256=approved_plan_sha256,
        delegated_authorization_path=delegated_authorization_path,
        delegated_authorization_sha256=delegated_authorization_sha256,
        enable_delegated_authority=enable_delegated_authority,
    ).model_dump(mode="json")


@mcp.tool()
def build_portable_package(
    job_id: str,
    profile_id: str = "portable_gltf",
    run_id: str | None = None,
    package_id: str | None = None,
    material_conversion_id: str | None = None,
    include_colliders: bool = True,
    content_mode: str = "full_evidence",
    primary_asset_stem: str | None = None,
    delegated_authorization_sha256: str | None = None,
) -> dict:
    """Build one immutable engine-neutral package from a complete optimization run."""

    return package_asset_internal(
        job_id,
        profile_id=profile_id,
        run_id=run_id,
        package_id=package_id,
        material_conversion_id=material_conversion_id,
        include_colliders=include_colliders,
        content_mode=content_mode,
        delegated_authorization_sha256=delegated_authorization_sha256,  # type: ignore[arg-type]
        primary_asset_stem=primary_asset_stem,
    ).model_dump(mode="json")


@mcp.tool()
def convert_portable_materials(
    job_id: str,
    run_id: str,
    conversion_id: str,
    profile_id: str = "portable_gltf",
    resolution: int = 1024,
    margin_px: int = 16,
    uv_method: str = "smart_project",
    render_device: str = "auto",
    tile_strategy: str = "deterministic_grid",
) -> dict:
    """Create a hash-bound run-owned PBR material conversion for portable packaging."""

    if resolution < 16:
        raise ValueError("resolution must be at least 16")
    if margin_px < 1:
        raise ValueError("margin_px must be positive")
    if uv_method not in {"smart_project", "validated_authored_uv_v1"}:
        raise ValueError("uv-method must be smart_project or validated_authored_uv_v1")
    if tile_strategy not in {"deterministic_grid", "area_weighted_rect_v1"}:
        raise ValueError("unknown portable atlas tile strategy")
    if tile_strategy == "area_weighted_rect_v1" and uv_method != "validated_authored_uv_v1":
        raise ValueError("area_weighted_rect_v1 requires validated_authored_uv_v1")
    if render_device not in {"auto", "cpu", "gpu"}:
        raise ValueError("render_device must be auto, cpu, or gpu")
    return convert_portable_materials_internal(
        job_id,
        profile_id=profile_id,
        run_id=run_id,
        conversion_id=conversion_id,
        resolution=resolution,
        margin_px=margin_px,
        render_device=render_device,
        uv_method=uv_method,
        **({"tile_strategy": tile_strategy} if tile_strategy != "deterministic_grid" else {}),
    ).model_dump(mode="json")


@mcp.tool()
def validate_portable_package(
    job_id: str,
    package_id: str,
    profile_id: str = "portable_gltf",
    bounds_tolerance_m: float = 0.0001,
) -> dict:
    """Clean-import an immutable package and validate IDs, materials, bounds, and paths."""

    if bounds_tolerance_m <= 0:
        raise ValueError("bounds_tolerance_m must be positive")
    return validate_asset_package_internal(
        job_id,
        package_id,
        profile_id=profile_id,
        bounds_tolerance_m=bounds_tolerance_m,
    ).model_dump(mode="json")


@mcp.tool()
def accept_portable_package(
    job_id: str,
    package_id: str,
    package_manifest_sha256: str,
    clean_import_sha256: str,
    approval_note: str,
    profile_id: str = "portable_gltf",
) -> dict:
    """Consume one exact user approval for a passed immutable portable package."""

    return accept_portable_package_internal(
        job_id,
        package_id,
        profile_id=profile_id,
        package_manifest_sha256=package_manifest_sha256,
        roundtrip_validation_sha256=clean_import_sha256,
        approval_note=approval_note,
    ).model_dump(mode="json")


@mcp.tool()
def get_portable_asset_status(job_id: str) -> dict:
    """Return profiles, runs, packages, and validation evidence for one job."""

    return get_asset_status_internal(job_id)


@mcp.tool()
def plan_destination_handoff(
    job_id: str,
    profile_id: str,
    package_id: str,
    handoff_id: str | None = None,
    destination_hint: str | None = None,
) -> dict:
    """Plan a hash-bound handoff without modifying a package or destination project."""

    return plan_destination_handoff_internal(
        job_id,
        profile_id=profile_id,
        package_id=package_id,
        handoff_id=handoff_id,
        destination_hint=destination_hint,
    ).model_dump(mode="json")


@mcp.tool()
def generate_destination_handoff(
    job_id: str,
    handoff_id: str,
    plan_sha256: str,
) -> dict:
    """Generate one immutable source-side handoff from the exact plan digest."""

    return generate_destination_handoff_internal(
        job_id,
        handoff_id,
        approved_plan_sha256=plan_sha256,
    ).model_dump(mode="json")


@mcp.tool()
def validate_destination_handoff(
    job_id: str,
    profile_id: str,
    package_id: str,
    handoff_id: str,
) -> dict:
    """Read-only verify handoff receipts, source binding, and reconstruction contracts."""

    return validate_destination_handoff_internal(
        job_id,
        profile_id=profile_id,
        package_id=package_id,
        handoff_id=handoff_id,
    ).model_dump(mode="json")


@mcp.tool()
def get_destination_handoff_status(job_id: str) -> dict:
    """Return planned, generated, valid, invalid, and stale handoff state."""

    return get_destination_handoff_status_internal(job_id)


@mcp.tool()
def build_scene(
    job_id: str,
    render_engine: str = "eevee",
    render_device: str = "auto",
) -> dict:
    """Build the Blender scene deterministically from the job SceneSpec."""
    if render_engine not in {"eevee", "cycles"}:
        raise ValueError("render_engine must be eevee or cycles")
    if render_device not in {"auto", "cpu", "gpu"}:
        raise ValueError("render_device must be auto, cpu, or gpu")
    if render_engine == "eevee" and render_device != "auto":
        raise ValueError("render_device must be auto when render_engine is eevee")
    root = ensure_job_dirs(job_id)
    spec = root / "analysis" / "scene_spec.json"
    parsed = load_scene_spec(spec)
    validate_job_surface_details(
        job_id,
        require_materials=None,
        write_report=True,
        raise_on_error=True,
    )
    output = root / "blender" / "scene.blend"
    result = run_blender(
        "build_scene.py",
        [
            "--spec",
            str(spec),
            "--output",
            str(output),
            "--render-engine",
            render_engine,
            "--render-device",
            render_device,
        ],
    )
    return {
        "ok": True,
        "objects_requested": len(parsed.objects),
        "blend": str(output),
        "log": result.stdout[-4000:],
    }


@mcp.tool()
def render_preview(
    job_id: str,
    render_engine: str = "eevee",
    render_device: str = "auto",
) -> dict:
    """Render the fixed comparison camera to renders/preview.png."""
    if render_engine not in {"eevee", "cycles"}:
        raise ValueError("render_engine must be eevee or cycles")
    if render_device not in {"auto", "cpu", "gpu"}:
        raise ValueError("render_device must be auto, cpu, or gpu")
    if render_engine == "eevee" and render_device != "auto":
        raise ValueError("render_device must be auto when render_engine is eevee")
    root = ensure_job_dirs(job_id)
    blend = root / "blender" / "scene.blend"
    output = root / "renders" / "preview.png"
    result = run_blender(
        "render_preview.py",
        [
            "--output",
            str(output),
            "--render-engine",
            render_engine,
            "--render-device",
            render_device,
        ],
        blend_file=blend,
    )
    return {"ok": True, "preview": str(output), "log": result.stdout[-4000:]}


@mcp.tool()
def inspect_scene(job_id: str) -> dict:
    """Write and return a machine-readable object/material inventory."""
    root = ensure_job_dirs(job_id)
    blend = root / "blender" / "scene.blend"
    output = root / "reports" / "scene_inventory.json"
    run_blender("inspect_scene.py", ["--output", str(output)], blend_file=blend)
    return json.loads(output.read_text(encoding="utf-8"))


@mcp.tool()
def validate_scene(job_id: str) -> dict:
    """Validate SceneSpec, InteriorScope, object links, transforms, and Blender output."""
    root = ensure_job_dirs(job_id)
    spec = root / "analysis" / "scene_spec.json"
    load_scene_spec(spec)
    validate_job_interior_scope(job_id, write_report=True)
    validate_job_surface_details(
        job_id,
        require_materials=None,
        write_report=True,
        raise_on_error=True,
    )
    blend = root / "blender" / "scene.blend"
    output = root / "reports" / "validation.json"
    run_blender(
        "validate_scene.py",
        ["--spec", str(spec), "--output", str(output)],
        blend_file=blend,
    )
    return json.loads(output.read_text(encoding="utf-8"))


@mcp.tool()
def export_scene(job_id: str, format: str = "glb") -> dict:
    """Raw-export glb/gltf/obj/fbx; shape-key glTF preserves morphs and omits mesh modifiers."""
    if format not in {"glb", "gltf", "obj", "fbx"}:
        raise ValueError("format must be glb, gltf, obj, or fbx")
    root = ensure_job_dirs(job_id)
    blend = root / "blender" / "scene.blend"
    suffix = ".glb" if format == "glb" else f".{format}"
    output = root / "exports" / f"scene{suffix}"
    result = run_blender(
        "export_scene.py", ["--format", format, "--output", str(output)], blend_file=blend
    )
    response = {"ok": True, "path": str(output)}
    warnings = [
        line for line in result.stdout.splitlines() if line.startswith("CBM_EXPORT_WARNING ")
    ]
    if warnings:
        response["warnings"] = warnings
    return response


def _preload_optional_vision_runtime() -> None:
    """Load optional native vision modules before MCP worker threads can race imports."""

    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
    except (ImportError, OSError):
        # Pillow reference-mask fallback remains valid without the optional vision extra.
        return


@mcp.tool()
def capture_reference_fidelity_evidence(
    job_id: str, qa_run_id: str, output_dir: str, scene_snapshot: str | None = None
) -> dict:
    """Capture exact current or historical seven-pass evidence without source mutation."""

    from .reference_fidelity.service import capture_render_evidence

    root = job_dir(job_id)
    return capture_render_evidence(
        root, qa_run_id=qa_run_id, output_dir=root / output_dir,
        scene_spec_path=root / scene_snapshot if scene_snapshot is not None else None,
    ).model_dump(mode="json")


@mcp.tool()
def evaluate_reference_fidelity(job_id: str, review_path: str, output: str) -> dict:
    """Rehash and route nonhuman visual findings; this is never human or promotion authority."""

    from .reference_fidelity.service import evaluate_review_file

    root = job_dir(job_id)
    return evaluate_review_file(root, root / review_path, root / output).model_dump(mode="json")


@mcp.tool()
def preflight_directional_material(
    job_id: str,
    image_path: str,
    mapping_evidence_path: str,
    expected_fibre_axis: str,
    coordinate_domain: str,
    sampled_tile_span: float,
    output: str,
) -> dict:
    """Publish local directional-tile checks without consuming a Blender or quality attempt."""

    from .reference_fidelity.material import publish_directional_material_preflight
    from .reference_fidelity.service import artifact_at

    root = job_dir(job_id)
    return publish_directional_material_preflight(
        root,
        output=root / output,
        job_id=job_id,
        preflight_id=Path(output).stem,
        image=artifact_at(root, root / image_path),
        mapping_evidence=artifact_at(root, root / mapping_evidence_path),
        expected_fibre_axis=expected_fibre_axis,
        coordinate_domain=coordinate_domain,
        sampled_tile_span=sampled_tile_span,
    ).model_dump(mode="json")


@mcp.tool()
def bind_aq_quality_revision_loop(job_id: str, session_id: str, plan_path: str) -> dict:
    """Bind one explicit new-loop companion before initial geometry, never reopen old terminals."""

    from .autonomy_v2.quality_revision_service import bind_quality_revision_loop

    return bind_quality_revision_loop(job_id, session_id, Path(plan_path)).model_dump(mode="json")


@mcp.tool()
def submit_aq_quality_attempt(job_id: str, session_id: str, review_path: str,
                              quality_submission_path: str) -> dict:
    """Record one nonterminal exact visual/IQ attempt without synthesizing quality acceptance."""

    from .autonomy_v2.quality_revision_service import submit_quality_attempt

    return submit_quality_attempt(job_id, session_id, review_path=Path(review_path),
                                  quality_submission_path=Path(quality_submission_path)).model_dump(mode="json")


@mcp.tool()
def begin_aq_structural_reentry(
    job_id: str, session_id: str, strategy: str, cost_path: str
) -> dict:
    """Reserve a bounded V0.4 correction; promotion still consumes its own exact host policy."""

    from .autonomy_v2.quality_revision_models import RevisionCostV01
    from .autonomy_v2.quality_revision_service import begin_structural_reentry
    from .reference_fidelity.service import artifact_at, read_artifact

    root = job_dir(job_id)
    cost = RevisionCostV01.model_validate_json(
        read_artifact(root, artifact_at(root, root / cost_path))
    )
    return begin_structural_reentry(job_id, session_id, strategy=strategy, cost=cost)


@mcp.tool()
def compare_reference_fidelity(job_id: str, before: str, after: str, output: str) -> dict:
    """Compare exact render-bound evaluations; no quality acceptance or canonical mutation."""

    from .reference_fidelity.service import compare_evaluation_files

    root = job_dir(job_id)
    return compare_evaluation_files(
        root, before_path=root / before, after_path=root / after, output=root / output
    ).model_dump(mode="json")


@mcp.tool()
def begin_aq_quality_reentry(job_id: str, session_id: str, strategy: str, cost_path: str) -> dict:
    """Reserve the current exact defect route and shared budget before controller execution."""

    from .autonomy_v2.quality_revision_models import RevisionCostV01
    from .autonomy_v2.quality_revision_service import begin_quality_reentry
    from .reference_fidelity.service import artifact_at, read_artifact

    root = job_dir(job_id)
    cost = RevisionCostV01.model_validate_json(
        read_artifact(root, artifact_at(root, root / cost_path))
    )
    return begin_quality_reentry(job_id, session_id, strategy=strategy, cost=cost)


@mcp.tool()
def render_aq_reference_fidelity(job_id: str, session_id: str, run_id: str) -> dict:
    """Render one budgeted seven-pass comparison before nonhuman quality assessment."""

    from .autonomy_v2.quality_revision_service import render_quality_evidence

    return render_quality_evidence(job_id, session_id, run_id=run_id)


@mcp.tool()
def supplement_aq_quality_evidence(job_id: str, session_id: str, review_path: str) -> dict:
    """Fill missing observations once; preserve original source, findings, IQ and shared budget."""

    from .autonomy_v2.quality_revision_service import supplement_quality_evidence

    return supplement_quality_evidence(
        job_id, session_id, review_path=Path(review_path)
    ).model_dump(mode="json")


@mcp.tool()
def plan_fidelity_campaign_delegation(proposal_path: str,
                                     experimental_opt_in: bool = False) -> dict:
    """Publish a reviewed parent contract; no candidate or future artifact is yet approved."""
    from .autonomy_v2.delegation_models import parse_fidelity_campaign
    from .autonomy_v2.delegation_service import plan_fidelity_delegation

    if not experimental_opt_in:
        raise PermissionError("campaign delegation remains disabled_experimental")
    return plan_fidelity_delegation(parse_fidelity_campaign(
        Path(proposal_path).read_bytes(),
    ))


@mcp.tool()
def record_fidelity_campaign_delegation_approval(
    delegation_id: str, contract_sha256: str, exact_user_text: str,
    experimental_opt_in: bool = False,
) -> dict:
    """Record a single exact user mandate, never future beauty/package/Activation acceptance."""
    from .autonomy_v2.delegation_service import approve_fidelity_delegation

    if not experimental_opt_in:
        raise PermissionError("campaign delegation remains disabled_experimental")
    return approve_fidelity_delegation(delegation_id, contract_sha256=contract_sha256,
                                       exact_user_text=exact_user_text)


@mcp.tool()
def issue_fidelity_campaign_scope(delegation_id: str, asset_id: str, job_id: str,
                                 strategy: str, experimental_opt_in: bool = False) -> dict:
    """Reserve an exact finite child scope through parent policy without another user question."""
    from .autonomy_v2.delegation_service import issue_fidelity_scope

    if not experimental_opt_in:
        raise PermissionError("campaign delegation remains disabled_experimental")
    return issue_fidelity_scope(delegation_id, asset_id=asset_id, job_id=job_id, strategy=strategy)


@mcp.tool()
def publish_fidelity_campaign_preparation(delegation_id: str, sequence: int, paths: list[str],
                                         experimental_opt_in: bool = False) -> dict:
    """Preserve one staged JSON/PNG candidate set and charge its bounded repair count."""
    from .autonomy_v2.delegation_service import (
        fidelity_scope_binding,
        publish_fidelity_preparation,
    )

    if not experimental_opt_in:
        raise PermissionError("campaign delegation remains disabled_experimental")
    return publish_fidelity_preparation(fidelity_scope_binding(delegation_id, sequence),
                                        [Path(path) for path in paths])


@mcp.tool()
def start_fidelity_campaign_scope(delegation_id: str, sequence: int,
                                 experimental_opt_in: bool = False) -> dict:
    """Admit exactly one native AQ skill session under its immutable aggregate reservation."""
    from .autonomy_v2.delegation_service import fidelity_scope_binding, start_fidelity_scope

    if not experimental_opt_in:
        raise PermissionError("campaign delegation remains disabled_experimental")
    return start_fidelity_scope(fidelity_scope_binding(delegation_id, sequence))


@mcp.tool()
def close_fidelity_campaign_scope(delegation_id: str, sequence: int, session_id: str,
                                 experimental_opt_in: bool = False) -> dict:
    """Recompute the terminal's technical and paired visual outcomes, retaining human zeroes."""
    from .autonomy_v2.delegation_service import close_fidelity_scope, fidelity_scope_binding

    if not experimental_opt_in:
        raise PermissionError("campaign delegation remains disabled_experimental")
    return close_fidelity_scope(
        fidelity_scope_binding(delegation_id, sequence), session_id=session_id,
    )


@mcp.tool()
def get_fidelity_campaign_delegation_status(delegation_id: str) -> dict:
    """Read campaign reservations and exact outcomes without renewing or expanding authority."""
    from .autonomy_v2.delegation_service import get_fidelity_delegation_status

    return get_fidelity_delegation_status(delegation_id)
















def main() -> None:
    """Start stdio MCP after optional native runtimes are initialized on the main thread."""

    _preload_optional_vision_runtime()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
