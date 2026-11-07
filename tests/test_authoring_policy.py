"""Exercise finite authoring authority independently of historical user approvals."""

import json

import pytest
from PIL import Image

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.models import (
    AuthoringCostV01,
    AuthoringFindingV01,
    AuthoringLimitsV01,
)
from codex_blender_modeler.authoring_policy.workflow import authorize_gate, load_gate
from codex_blender_modeler.orchestration.models import WorkflowPlan
from codex_blender_modeler.orchestration.service import plan_workflow


@pytest.fixture
def root(tmp_path, monkeypatch):
    """Create an isolated job and stable executable source identity."""
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    job = tmp_path / "asset"
    (job / "input").mkdir(parents=True)
    (job / "input/reference.png").write_bytes(b"reference")
    return job


def mandate(root, **kwargs):
    """Bind a genuine production request to the test job without human artifact approval."""
    return service.create_mandate(
        root, request="Create this wooden beam", reference=root / "input/reference.png", **kwargs
    )


def reserve(root, operation="op1", **kwargs):
    """Reserve an exact target with a caller-selected bounded native operation."""
    return service.reserve(
        root,
        operation_id=operation,
        action="revise_structure",
        target_sha256="b" * 64,
        current_source_sha256="c" * 64,
        reason="Correct the observed end section",
        cost=AuthoringCostV01(build=1),
        **kwargs,
    )


def test_failed_and_interrupted_work_remains_charged(root):
    """Failures and crashes cannot refund candidates, builds or operation identities."""
    mandate(root, limits=AuthoringLimitsV01(structural_revisions=2, total_versions=2))
    first = reserve(root)
    service.close(root, first, outcome="failed", result_sha256="d" * 64)
    reserve(root, "op2")
    with pytest.raises(service.AuthoringBoundaryError, match="already reserved"):
        reserve(root, "op2")
    with pytest.raises(service.AuthoringBoundaryError, match="budget exhausted"):
        reserve(root, "op3")
    result = service.status(root)
    assert result["used"]["build"] == 2
    assert result["used"]["total_versions"] == 2
    assert result["status"] == "technical_recovery"
    assert result["human_acceptance"] is False


def test_stale_source_and_reference_fail_closed(root, monkeypatch):
    """Both source upgrades and modified user input invalidate new authority."""
    mandate(root)
    monkeypatch.setattr(service, "source_digest", lambda: "b" * 64)
    with pytest.raises(service.AuthoringBoundaryError, match="source/job"):
        reserve(root)
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    (root / "input/reference.png").write_bytes(b"tampered")
    with pytest.raises(service.AuthoringBoundaryError, match="stale"):
        reserve(root)


def test_mixed_chain_and_duplicate_close_rejected(root):
    """Receipts from different rounds cannot silently close or replace reservations."""
    value = mandate(root)
    item = reserve(root)
    service.close(root, item, outcome="succeeded", result_sha256="d" * 64)
    with pytest.raises(FileExistsError):
        service.close(root, item, outcome="failed", result_sha256="e" * 64)
    path = root / "authoring_policy/decisions/0001.json"
    payload = json.loads(path.read_bytes())
    payload["previous_sha256"] = "e" * 64
    path.write_text(json.dumps(payload))
    with pytest.raises(service.AuthoringBoundaryError, match="chain"):
        service.decisions(root, value)


def test_legacy_is_read_only_and_analysis_does_not_mint_authority(root):
    """Absent companions and analysis requests never inherit new production permissions."""
    assert service.status(root)["profile"] == "legacy_interactive"
    assert not (root / "authoring_policy").exists()
    for purpose, request in [
        ("analysis", "Create a beam"),
        ("planning", "Create a beam"),
        ("production", "아직 작업하지 말고 조사만 해"),
    ]:
        assert (
            service.select_profile(
                "improvement_first_v1", request=request, purpose=purpose, scope="auto"
            )
            == "legacy_interactive"
        )


def test_visual_stagnation_switch_and_hard_integrity_boundary(root):
    """Visual misses allow one funded switch; integrity never becomes a visual exception."""
    mandate(root)
    evidence = service.artifact(root, root / "input/reference.png")
    finding = AuthoringFindingV01(
        candidate_sha256="b" * 64,
        evidence=[evidence],
        strategy="loft",
        defect="rounded-end",
        kind="structural",
        improved=False,
        comparison_conditions_sha256="d" * 64,
    )
    second = finding.model_copy(update={"candidate_sha256": "e" * 64})
    route = service.route_findings(root, [finding, second])
    assert route["status"] == "revision_required" and route["strategy_switch"]
    reserve(root, strategy_switch=True)
    assert service.route_findings(root, [finding, second])["status"] == "budget_exhausted"
    broken = finding.model_copy(update={"kind": "integrity"})
    assert service.route_findings(root, [broken])["status"] == "stopped"


@pytest.mark.parametrize(
    "request_text, expected",
    [
        ("이 레퍼런스로 만드는 계획을 세워줘", "legacy_interactive"),
        ("현재 모델의 문제 원인만 조사해줘", "legacy_interactive"),
        ("현재 모델을 분석해줘", "legacy_interactive"),
        ("Please propose an implementation plan", "legacy_interactive"),
        ("Plan a beam", "legacy_interactive"),
        ("Plan to build a beam", "legacy_interactive"),
        ("Please write a plan to create a beam", "legacy_interactive"),
        ("빔을 만들어 줄 계획을 세워줘", "legacy_interactive"),
        ("Analyze this reference", "legacy_interactive"),
        ("Analyze this reference and create a model", "improvement_first_v1"),
        ("계획을 세우고 구현해줘", "improvement_first_v1"),
        ("PLEASE IMPLEMENT THIS PLAN", "improvement_first_v1"),
    ],
)
def test_natural_planning_request_cannot_use_production_default(request_text, expected):
    """Keep planning-only phrasing inert while honoring an explicit implementation instruction."""
    assert (
        service.select_profile(
            "improvement_first_v1", request=request_text, purpose="production", scope="auto"
        )
        == expected
    )


def test_complete_cost_reserved_before_work(root):
    """An unaffordable complete cycle leaves no partially funded reservation."""
    mandate(root, limits=AuthoringLimitsV01(resources=AuthoringCostV01(build=0)))
    with pytest.raises(service.AuthoringBoundaryError, match="build"):
        reserve(root)
    assert not (root / "authoring_policy/decisions").exists()


def test_standard_default_and_exact_routine_gate(tmp_path, monkeypatch):
    """New Standard authoring reaches QA with distinct host grants and no delivery tools."""
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "w"))
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    reference = tmp_path / "reference.png"
    Image.new("RGB", (32, 32), "brown").save(reference)
    state = plan_workflow(
        "Create this wooden beam", job_id="policy_asset", reference_path=reference
    )
    root = tmp_path / "w/policy_asset"
    workflow = root / "workflows" / state.workflow_id
    plan = WorkflowPlan.model_validate_json((workflow / "plan.json").read_bytes())
    assert plan.scope == "full" and plan.delivery_scope == "preview_only"
    assert plan.terminal_step_id == "qa.review"
    assert not any(item.phase == "portable" for item in plan.steps)
    step = next(item for item in plan.steps if item.step_id == "qa.review")
    assert authorize_gate(root, workflow, step, "b" * 64)
    assert load_gate(root, workflow, step, "b" * 64).authorization_id.startswith(
        "authoring-policy:"
    )
    assert not (workflow / "approvals").exists()
    with pytest.raises(service.AuthoringBoundaryError, match="stale"):
        load_gate(root, workflow, step, "c" * 64)


def test_explicit_legacy_plan_keeps_proxy_boundary(tmp_path, monkeypatch):
    """Legacy opt-in preserves historical proxy-only scope and absence of mandate."""
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "w"))
    reference = tmp_path / "reference.png"
    Image.new("RGB", (32, 32)).save(reference)
    state = plan_workflow(
        "Create a beam",
        job_id="legacy_asset",
        reference_path=reference,
        authoring_policy="legacy_interactive",
    )
    root = tmp_path / "w/legacy_asset"
    plan = json.loads((root / "workflows" / state.workflow_id / "plan.json").read_bytes())
    assert plan["scope"] == "proxy_only"
    assert not (root / "authoring_policy").exists()


def test_aq_delivery_native_guard(root):
    """The native API must reject delivery even if a caller bypasses the supervisor."""
    from codex_blender_modeler.authoring_policy.aq import guard_delivery

    mandate(root)
    artifact = service.artifact(root, root / "authoring_policy/mandate.json")
    path = root / "production/autonomy_v2/session/authoring_binding.json"
    service.publish(path, {"mandate": artifact.model_dump()})
    with pytest.raises(service.AuthoringBoundaryError, match="delivery decision"):
        guard_delivery(root, "session")
    guard_delivery(root, "historical-session")


def test_aq_production_request_uses_distinct_mandate(tmp_path, monkeypatch):
    """An ordinary AQ production request authorizes QA without claiming delegated user approval."""
    from codex_blender_modeler.autonomy_v2.approval_policy_service import (
        get_approval_envelope_status,
    )
    from codex_blender_modeler.autonomy_v2.approval_supervisor_service import plan_one_prompt_run

    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "w"))
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    reference = tmp_path / "ref.png"
    Image.new("RGB", (32, 32)).save(reference)
    result = plan_one_prompt_run(
        "Create this static beam",
        reference_path=reference,
        target_subject="wood beam",
        requested_delivery_profiles=["portable_gltf"],
        explicit_autonomy_delegation_observed=False,
        job_id="aq_policy_asset",
        authoring_policy="improvement_first_v1",
        allow_disabled_experimental=True,
    )
    envelope = result["approval_envelope"]
    assert envelope["schema_version"] == "0.4.0"
    assert envelope["explicit_autonomy_delegation_observed"] is False
    assert envelope["max_package_runs"] == 0
    assert "optimization_plan_authorization" not in envelope["allowed_routine_gate_kinds"]
    assert get_approval_envelope_status(result["job_id"], result["session_id"])["status"]


@pytest.mark.parametrize("explicit_purpose", [True, False])
def test_standard_planning_request_contains_no_build(tmp_path, monkeypatch, explicit_purpose):
    """An explicit planning request cannot be resumed into asset construction."""
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "w"))
    reference = tmp_path / "reference.png"
    Image.new("RGB", (32, 32)).save(reference)
    state = plan_workflow(
        "Plan a beam",
        job_id="planning_asset",
        reference_path=reference,
        **({"request_purpose": "planning"} if explicit_purpose else {}),
    )
    root = tmp_path / "w/planning_asset"
    plan = json.loads((root / "workflows" / state.workflow_id / "plan.json").read_bytes())
    assert not any(step["tool_name"] == "build_scene" for step in plan["steps"])
    assert not (root / "authoring_policy").exists()


def test_aq_planning_default_creates_no_job_or_authority(tmp_path, monkeypatch):
    """An AQ planning request exits before creating a job, session, mandate or envelope."""
    from codex_blender_modeler.autonomy_v2.approval_supervisor_service import plan_one_prompt_run

    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "w"))
    result = plan_one_prompt_run(
        "Please propose an implementation plan",
        reference_path=tmp_path / "not-needed.png",
        target_subject="wood",
        requested_delivery_profiles=["portable_gltf"],
        explicit_autonomy_delegation_observed=False,
        job_id="planning_only",
    )
    assert result["status"] == "analysis_only"
    assert result["authoring_authority_created"] is False
    assert not (tmp_path / "w/planning_only").exists()


def test_camera_revision_and_rerender_share_the_local_budget(root):
    """A camera adjustment consumes a local version and both before/after render sets."""
    mandate(root)
    kwargs = dict(
        action="change_camera",
        target_sha256="b" * 64,
        current_source_sha256="c" * 64,
        reason="Recheck both sources at one camera",
        cost=AuthoringCostV01(qa_sets=2, diagnostic_images=8),
    )
    service.reserve(root, operation_id="camera1", **kwargs)
    with pytest.raises(service.AuthoringBoundaryError, match="camera_changes"):
        service.reserve(root, operation_id="camera2", **kwargs)
    used = service.status(root)["used"]
    assert used["local_material_revisions"] == 1 and used["qa_sets"] == 2


def test_duplicate_job_name_cannot_reset_same_request(root):
    """Renaming a job cannot reuse the exact same request/reference for fresh authority."""
    mandate(root)
    other = root.parent / "renamed"
    (other / "input").mkdir(parents=True)
    (other / "input/reference.png").write_bytes(b"reference")
    with pytest.raises(service.AuthoringBoundaryError, match="lifetime mandate"):
        mandate(other)


def test_aq_shared_funding_preserves_exact_two_local_revisions(tmp_path, monkeypatch):
    """Both local routes are available but the bound native loop has a shared limit of two."""
    from codex_blender_modeler.authoring_policy.aq import prepare_funding
    from codex_blender_modeler.autonomy_v2.quality_revision_models import (
        AuthoringQualityRevisionLoopV05,
        RevisionCostV01,
        parse_quality_revision_loop,
    )
    from codex_blender_modeler.reference_fidelity.models import FidelityArtifact

    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "w"))
    reference = tmp_path / "ref.png"
    Image.new("RGB", (32, 32)).save(reference)
    funding = prepare_funding(job_id="shared_budget", reference_path=reference)
    item = FidelityArtifact(path="source.json", sha256="a" * 64)
    loop = AuthoringQualityRevisionLoopV05(
        job_id="shared_budget",
        session_id="session",
        root_authorization=item,
        approval_envelope=item,
        hypothesis=item,
        initial_state=item,
        funding=funding,
        cost_limit=RevisionCostV01(**funding.revision_cost()),
        initial_pipeline_reserve=RevisionCostV01(**funding.initial_cost()),
        allow_disabled_experimental=True,
    )
    assert parse_quality_revision_loop(loop.model_dump_json().encode()) == loop
    assert loop.local_revision_limit == funding.shared_local_limit == 2
    assert funding.parametric_rounds == funding.material_corrections == 2
    assert funding.lifetime_limit().structural == 3
    assert funding.lifetime_limit().local == 2


def test_qa_review_rejects_mixed_round_and_pixel_tampering(tmp_path, monkeypatch):
    """Rehash absolute native QA paths and the canonical report/request relationship."""
    from test_candidate_review import _fake_candidate_qa, _scene

    from codex_blender_modeler.authoring_policy.diagnostics import (
        AuthoringQAReviewV01,
        validate_qa_review,
    )

    job = tmp_path / "qa_review_job"
    (job / "input").mkdir(parents=True)
    Image.new("RGB", (32, 32)).save(job / "input/reference.png")
    (job / "analysis").mkdir()
    _, scene = _scene(tmp_path)
    canonical = job / "analysis/scene_spec.json"
    canonical.write_text(scene.model_copy(update={"job_id": job.name}).model_dump_json())
    _fake_candidate_qa(
        job.name,
        scene_spec_path=canonical,
        blend_path=job / "unused.blend",
        run_dir=job / "qa/run",
        run_id="run",
    )
    findings = [
        AuthoringFindingV01(
            candidate_sha256=service.sha256_file(canonical),
            evidence=[service.artifact(job, job / "qa/run/passes/beauty.png")],
            strategy="fixture",
            defect="quality",
            kind="quality_satisfied",
            improved=True,
            comparison_conditions_sha256="b" * 64,
        )
    ]
    review = AuthoringQAReviewV01(
        scene_sha256=service.sha256_file(canonical),
        qa_request=service.artifact(job, job / "qa/run/request.json"),
        render_manifest=service.artifact(job, job / "qa/run/render_pass_manifest.json"),
        qa_report=service.artifact(job, job / "qa/run/visual_qa_report.json"),
        observations=["fixture"],
        findings=findings,
    )
    path = job / "review.json"
    path.write_text(review.model_dump_json())
    assert validate_qa_review(job, path) == review
    (job / "qa/run/passes/beauty.png").write_bytes(b"tampered")
    with pytest.raises(service.AuthoringBoundaryError, match="stale"):
        validate_qa_review(job, path)
