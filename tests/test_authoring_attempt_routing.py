"""Test operation-owned correction routing without Blender or historical evidence mutation."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from codex_blender_modeler.authoring_policy import attempt_routing, revision_intent, service
from codex_blender_modeler.authoring_policy.models import (
    AuthoringCostV01,
    AuthoringFindingV01,
    AuthoringRevisionIntentV01,
)
from codex_blender_modeler.authoring_policy.workflow import HOST_COSTS, adapt_plan
from codex_blender_modeler.orchestration.models import WorkflowPlan
from codex_blender_modeler.orchestration.planner import _step


@pytest.fixture
def task(tmp_path, monkeypatch):
    """Create a real isolated mandate and empty immutable reservation chain."""
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    root = tmp_path / "asset"
    (root / "input").mkdir(parents=True)
    (root / "input/reference.png").write_bytes(b"reference")
    service.create_mandate(
        root, request="Create this asset", reference=root / "input/reference.png"
    )
    monkeypatch.setattr(attempt_routing, "load_workflow_intent", lambda *_: None)
    monkeypatch.setattr(revision_intent, "load_workflow_intent", lambda *_: None)
    return root


def paid(root, operation, *, switching=False):
    """Reserve one bounded correction with its own stable operation identity."""
    return service.reserve(
        root,
        operation_id=operation,
        action="revise_structure",
        target_sha256="b" * 64,
        current_source_sha256="c" * 64,
        reason="Correct actual structural finding",
        cost=AuthoringCostV01(),
        strategy_switch=switching,
    )


def paid_qa(root, operation):
    """Reserve only one finite QA observation, without adding an authored version."""
    return service.reserve(
        root,
        operation_id=operation,
        action="qa",
        target_sha256="b" * 64,
        current_source_sha256="c" * 64,
        reason="Observe existing candidate",
        cost=AuthoringCostV01(qa_sets=1),
    )


def finding(root, *, candidate="b", strategy="sections", defect="end_shape", kind="structural"):
    """Supply a fixture finding whose actual evidence remains hash-bound."""
    return AuthoringFindingV01(
        candidate_sha256=candidate * 64,
        evidence=[service.artifact(root, root / "input/reference.png")],
        strategy=strategy,
        defect=defect,
        kind=kind,
        improved=False,
        comparison_conditions_sha256="d" * 64,
    )


def test_same_hash_distinct_noop_attempts_still_stagnate(task):
    """Two real paid but ineffective corrections count even when source geometry is identical."""
    paid(task, "first")
    paid(task, "second")
    result = attempt_routing.route_operations(
        task, [("first", [finding(task)]), ("second", [finding(task)])]
    )
    assert result["strategy_switch"]
    assert result["evaluated_operation_ids"] == ["first", "second"]


def test_standalone_qa_rereads_keep_one_actual_authoring_attempt(task):
    """Separate paid QA operations keep their candidate's author identity and role."""
    paid(task, "author")
    paid_qa(task, "qa1")
    paid_qa(task, "qa2")
    result = attempt_routing.route_operations(
        task, [(name, [finding(task)]) for name in ("author", "qa1", "qa2")]
    )
    assert not result["strategy_switch"]
    assert result["evaluated_operation_ids"] == ["author"]
    assert result["latest_observation_operation_id"] == "qa2"


def test_qa_reread_cannot_erase_two_actual_stalled_attempts(task):
    """A later reading governs the current defect without rewriting prior attempt outcomes."""
    paid(task, "first")
    paid(task, "second")
    paid_qa(task, "qa")
    result = attempt_routing.route_operations(
        task,
        [
            ("first", [finding(task)]),
            ("second", [finding(task)]),
            ("qa", [finding(task).model_copy(update={"improved": True})]),
        ],
    )
    assert result["strategy_switch"]
    assert result["evaluated_operation_ids"] == ["first", "second"]


def test_latest_actual_qa_can_govern_current_disposition(task):
    """Explicit QA findings select current quality without inventing another version."""
    paid(task, "author")
    paid_qa(task, "qa")
    result = attempt_routing.route_operations(
        task,
        [
            ("author", [finding(task)]),
            ("qa", [finding(task, kind="quality_satisfied")]),
        ],
    )
    assert result["status"] == "waiting_for_delivery_decision"
    assert result["human_acceptance"] is False


def test_repeated_reading_is_not_another_attempt(task):
    """Multiple review passes belonging to one operation cannot create artificial stagnation."""
    paid(task, "first")
    result = attempt_routing.route_operations(
        task, [("first", [finding(task)]), ("first", [finding(task, candidate="e")])]
    )
    assert not result["strategy_switch"]
    assert result["evaluated_operation_ids"] == ["first"]


def test_unpromoted_candidate_counts_and_unreviewed_failure_does_not(task):
    """Reservations alone do not prove a visual failure, while reviewed rejected attempts count."""
    paid(task, "initial")
    paid(task, "unreviewed_failure")
    result = attempt_routing.route_operations(task, [("initial", [finding(task)])])
    assert result["evaluated_operation_ids"] == ["initial"]
    assert not result["strategy_switch"]
    result = attempt_routing.route_operations(
        task, [("initial", [finding(task)]), ("unreviewed_failure", [finding(task, candidate="e")])]
    )
    assert result["strategy_switch"]
    assert not (task / "blender/scene.blend").exists()


def test_different_native_defects_do_not_stagnate(task):
    """Different exact validator failures cannot be merged into a generic mesh plateau."""
    paid(task, "first")
    paid(task, "second")
    result = attempt_routing.route_operations(
        task,
        [
            ("first", [finding(task, defect="mesh:empty", kind="mesh_defect")]),
            ("second", [finding(task, defect="mesh:dimensions", kind="mesh_defect")]),
        ],
    )
    assert not result["strategy_switch"]


def test_regressed_quality_satisfied_is_not_accepted(task):
    """A contradictory regression flag cannot yield adoption or delivery readiness."""
    paid(task, "reading")
    item = finding(task, kind="quality_satisfied").model_copy(update={"regression": True})
    with pytest.raises(service.AuthoringBoundaryError, match="regressed finding"):
        attempt_routing.route_operations(task, [("reading", [item])])


def test_qa_reservation_never_inherits_a_modeling_switch(task, monkeypatch):
    """A finite diagnosis request does not consume an unrelated modeling strategy change."""
    from codex_blender_modeler.authoring_policy import workflow

    wr = task / "workflows/qa"
    wr.mkdir(parents=True)
    (wr / "plan.json").write_text("{}")
    monkeypatch.setattr(
        workflow,
        "continuation",
        lambda *_: {"status": "revision_required", "strategy_switch": True},
    )
    request = SimpleNamespace(
        execution_policy="standard",
        delivery_scope="preview_only",
        primary_reference=service.artifact(task, task / "input/reference.png"),
    )
    plan = SimpleNamespace(workflow_id="qa", intent="visual_qa", steps=[])
    workflow.bind_workflow(task, wr, plan, request, new_job=False)
    decision = service.decisions(task, service.load_mandate(task))[-1]
    assert decision.action == "qa" and not decision.strategy_switch


def test_same_defect_on_different_targets_does_not_stagnate(task, monkeypatch):
    """Matching prose defect IDs cannot merge separate semantic objects into a plateau."""
    paid(task, "left")
    paid(task, "right")
    monkeypatch.setattr(
        attempt_routing,
        "load_workflow_intent",
        lambda _, op: SimpleNamespace(target_ids=[op], purpose="structural"),
    )
    result = attempt_routing.route_operations(
        task, [("left", [finding(task)]), ("right", [finding(task)])]
    )
    assert not result["strategy_switch"]
    assert result["evaluated_operation_ids"] == ["right"]


@pytest.mark.parametrize("corrected", [False, True])
def test_empty_candidate_findings_remain_legacy_only(task, monkeypatch, corrected):
    """New candidate reviews require an explicit disposition without changing historical readers."""
    from codex_blender_modeler.authoring_policy.diagnostics import (
        AuthoringCandidateVisualReviewV01,
        validate_candidate_visual_review,
    )
    from codex_blender_modeler.auto_revision import candidate_review_service

    trial = task / "qa/candidate_reviews/trial"
    trial.mkdir(parents=True)
    decision = trial / "decision_manifest.json"
    decision.write_text("{}")
    review = AuthoringCandidateVisualReviewV01(
        decision=service.artifact(task, decision),
        candidate_sha256="b" * 64,
        comparison="improved",
        observations=["Actual fixture reading"],
        findings=[],
    )
    (trial / "visual_review.json").write_text(review.model_dump_json())
    monkeypatch.setattr(
        candidate_review_service,
        "validate_candidate_review_decision",
        lambda *_, **__: SimpleNamespace(candidate_scene_spec=SimpleNamespace(sha256="b" * 64)),
    )
    if corrected:
        binding = task / "workflows/new/authoring_binding.json"
        binding.parent.mkdir(parents=True)
        binding.write_text('{"routing_version":"operation_v1"}')
        with pytest.raises(ValueError, match="explicit findings"):
            validate_candidate_visual_review(task, "trial")
    else:
        assert validate_candidate_visual_review(task, "trial") == review


@pytest.mark.parametrize("changed_geometry", [False, True])
def test_technical_metadata_is_excluded_only_after_actual_diff(task, monkeypatch, changed_geometry):
    """Metadata labels cannot hide a geometry edit; genuine metadata review adds no attempt."""
    paid(task, "initial")
    paid(task, "metadata")
    before = {"objects": [{"id": "asset", "geometry": {"width": 1}, "evidence": {}}]}
    baseline = task / "baseline.json"
    baseline.write_text(json.dumps(before))
    intent = AuthoringRevisionIntentV01(
        job_id=task.name,
        baseline_scene=service.artifact(task, baseline),
        purpose="technical_metadata",
        proposed_strategy="metadata_only",
        hypothesis="Add observed bbox",
    )
    after = {
        "objects": [
            {
                "id": "asset",
                "geometry": {"width": 2 if changed_geometry else 1},
                "evidence": {"bbox": [0, 0, 1, 1]},
            }
        ]
    }
    directory = task / "workflows/metadata/artifacts/authoring"
    directory.mkdir(parents=True)
    scene = directory / "scene_spec.json"
    scene.write_text(json.dumps(after))
    (directory / "manifest.json").write_text(
        json.dumps({"scene": service.artifact(task, scene).model_dump()})
    )
    monkeypatch.setattr(
        attempt_routing, "load_workflow_intent", lambda _, op: intent if op == "metadata" else None
    )
    monkeypatch.setattr(
        revision_intent, "load_workflow_intent", lambda _, op: intent if op == "metadata" else None
    )
    item = finding(task).model_copy(update={"candidate_sha256": service.sha256_file(scene)})
    reviews = [("initial", [finding(task)]), ("metadata", [item])]
    if changed_geometry:
        with pytest.raises(service.AuthoringBoundaryError, match="changed geometry"):
            attempt_routing.route_operations(task, reviews)
    else:
        result = attempt_routing.route_operations(task, reviews)
        assert result["evaluated_operation_ids"] == ["initial"]
        assert not result["strategy_switch"]


def test_material_preparation_does_not_inherit_structural_switch(task):
    """A material preparation operation never spends the structural finding's strategy switch."""
    scene = task / "scene.json"
    scene.write_text("{}")
    intent = AuthoringRevisionIntentV01(
        job_id=task.name,
        baseline_scene=service.artifact(task, scene),
        purpose="material_initial",
        proposed_strategy="basic_matte",
        hypothesis="Initialize material",
    )
    assert revision_intent.intent_action(
        intent,
        SimpleNamespace(intent="material_authoring"),
        {
            "route": "structural_revisions",
            "strategy_switch": True,
        },
    ) == ("revise_local_material", False)


def test_pending_paid_last_switch_can_finish_but_not_reserve_another(task, monkeypatch):
    """Exhausted future capacity does not revoke the exact correction already paid for."""
    from codex_blender_modeler.authoring_policy import operation_recovery

    paid(task, "first")
    paid(task, "second")
    last = paid(task, "switch", switching=True)
    route = attempt_routing.route_operations(
        task, [("first", [finding(task)]), ("second", [finding(task)])]
    )
    assert route["status"] == "budget_exhausted"
    wr = task / "workflows/switch"
    wr.mkdir(parents=True)
    (wr / "state.json").write_text('{"status":"waiting_for_agent"}')
    monkeypatch.setattr(operation_recovery, "validate_current_operation", lambda *_, **__: last)
    result = attempt_routing.current_operation_route(task, wr, route)
    assert result["status"] == "continue_authoring"
    assert result["next_correction"]["status"] == "budget_exhausted"
    with pytest.raises(service.AuthoringBoundaryError, match="budget exhausted"):
        paid(task, "another", switching=True)


def test_technical_failure_takes_precedence_over_visual_history(task, monkeypatch):
    """An actual failed QA step remains technical recovery alongside prior visual findings."""
    from codex_blender_modeler.authoring_policy import operation_recovery

    decision = paid(task, "qa_failure")
    wr = task / "workflows/qa_failure"
    wr.mkdir(parents=True)
    (wr / "state.json").write_text('{"status":"failed"}')
    monkeypatch.setattr(operation_recovery, "validate_current_operation", lambda *_, **__: decision)
    result = attempt_routing.current_operation_route(task, wr, {"status": "revision_required"})
    assert result["status"] == "technical_recovery"
    assert result["next_correction"]["status"] == "revision_required"


def test_geometry_qa_bridge_prices_current_build_inventory_validation():
    """QA gets matching current-mode provenance through three explicitly priced native steps."""
    plan = WorkflowPlan(
        job_id="asset",
        workflow_id="wf-20261106t120000z-aabbccdd",
        request_sha256="a" * 64,
        routing_sha256="b" * 64,
        intent="revise_asset",
        scope="geometry_only",
        delivery_scope="preview_only",
        destination={"requested": {}, "status": "not_requested", "reason": "QA-only fixture"},
        steps=[
            _step(
                "geometry.build",
                "Geometry build",
                "geometry",
                "host",
                tool="build_scene",
                parameters={"material_plan_mode": "scene_spec_only"},
            )
        ],
        terminal_step_id="geometry.build",
        created_at=datetime.now(UTC),
    )
    adapted = adapt_plan(plan)
    bridge = [step for step in adapted.steps if step.step_id.startswith("qa.current_")]
    assert [step.tool_name for step in bridge] == ["build_scene", "inspect_scene", "validate_scene"]
    assert bridge[0].parameters["material_plan_mode"] == "current"
    assert sum(HOST_COSTS[step.tool_name]["native_calls"] for step in bridge) == 3
    assert next(step for step in adapted.steps if step.tool_name == "run_visual_qa").depends_on == [
        "qa.current_validate"
    ]


@pytest.mark.parametrize("fault", ["valid", "stale", "unknown_target", "wrong_job", "tamper"])
def test_exact_metadata_intent_rejects_stale_scope_and_tamper(task, fault):
    """Metadata intent binds its frozen current source and known semantic scope."""
    (task / "analysis").mkdir()
    scene = {"job_id": task.name, "objects": [{"id": "part"}]}
    baseline = task / "baseline.json"
    baseline.write_text(json.dumps(scene))
    (task / "analysis/scene_spec.json").write_bytes(baseline.read_bytes())
    intent = AuthoringRevisionIntentV01(
        job_id="another" if fault == "wrong_job" else task.name,
        baseline_scene=service.artifact(task, baseline),
        purpose="technical_metadata",
        target_ids=["missing" if fault == "unknown_target" else "part"],
        proposed_strategy="metadata",
        hypothesis="Correct observed bounds",
    )
    path = task / "intent.json"
    path.write_text(intent.model_dump_json())
    request = SimpleNamespace(authoring_revision_intent=service.artifact(task, path))
    if fault == "stale":
        (task / "analysis/scene_spec.json").write_text("{}")
    if fault == "tamper":
        path.write_text(intent.model_dump_json() + " ")
    if fault == "valid":
        assert revision_intent.validate_revision_intent(task, request) == intent
    else:
        with pytest.raises(service.AuthoringBoundaryError):
            revision_intent.validate_revision_intent(task, request)


def test_wrong_defect_and_unchanged_strategy_cannot_claim_switch(task):
    """A required switch addresses the same defect through a declared new modeling strategy."""
    artifact = service.artifact(task, task / "input/reference.png")
    intent = AuthoringRevisionIntentV01(
        job_id=task.name,
        baseline_scene=artifact,
        basis_review=artifact,
        purpose="structural",
        defect="end_shape",
        target_ids=["part"],
        previous_strategy="sections",
        proposed_strategy="sections",
        hypothesis="Adjust cross section",
    )
    route = {"route": "structural_revisions", "defect": "end_shape", "strategy_switch": True}
    with pytest.raises(service.AuthoringBoundaryError, match="strategy change"):
        revision_intent.intent_action(intent, SimpleNamespace(intent="revise_asset"), route)
    changed = intent.model_copy(update={"proposed_strategy": "facet_patches"})
    assert revision_intent.intent_action(
        changed, SimpleNamespace(intent="revise_asset"), route
    ) == ("revise_structure", True)
    with pytest.raises(service.AuthoringBoundaryError, match="active finding"):
        revision_intent.intent_action(
            changed, SimpleNamespace(intent="revise_asset"), {**route, "defect": "other"}
        )
    with pytest.raises(service.AuthoringBoundaryError, match="material workflow"):
        revision_intent.intent_action(changed, SimpleNamespace(intent="material_authoring"), route)
