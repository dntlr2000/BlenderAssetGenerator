"""Bounded native regression fixtures, never production or human visual acceptance."""

import json
import os
import re
from pathlib import Path

import pytest
from test_authoring_continuation_boundary import write_baseline_reading
from test_authoring_flow_native import (
    complete_current_agent,
    prepare_native_job,
    record_planned_native_cost,
)

from codex_blender_modeler.authoring_policy import diagnostics
from codex_blender_modeler.authoring_policy import service as policy
from codex_blender_modeler.authoring_policy.models import (
    AuthoringCostV01,
    AuthoringFindingV01,
    AuthoringRevisionIntentV01,
)
from codex_blender_modeler.orchestration import service as workflow
from codex_blender_modeler.qa import service as qa
from codex_blender_modeler.revision import RevisionOperation, RevisionPlan
from codex_blender_modeler.workspace import sha256_file

SCENARIO_PLANNED_NATIVE = {"last_revision_qa": 18, "visual_rejection": 14}
SCENARIO_NATIVE_CAP = {"last_revision_qa": 21, "visual_rejection": 14}


def _external_evidence_path(variable: str) -> Path:
    """Require a dedicated external E: evidence location before any native operation."""
    path = Path(os.environ[variable]).absolute()
    if path.drive.upper() != "E:" or "CodexValidation" not in path.parts:
        raise AssertionError("native evidence must remain under E:/CodexValidation")
    return path


def _prepare_native_evidence(scenario: str) -> Path:
    """Create fresh scenario evidence under an explicit source-bound native invocation."""
    evidence = _external_evidence_path("CBM_REEVALUATION_NATIVE_EVIDENCE") / scenario
    source = policy.source_digest()
    assert source == os.environ["CBM_REEVALUATION_EXPECTED_SOURCE"]
    evidence.mkdir(parents=True, exist_ok=False)
    policy.publish(evidence / "invocation.json", {
        "fixture_only": True, "scenario": scenario, "source_sha256": source,
        "fixture_sha256": sha256_file(Path(__file__)), "evidence_root": str(evidence),
        "planned_actual_native_calls": SCENARIO_PLANNED_NATIVE[scenario],
        "scenario_maximum_actual_native_calls": SCENARIO_NATIVE_CAP[scenario],
        "host_reservation_native_calls": 21 if scenario == "last_revision_qa" else 20,
        "formula": "baseline build/inspect/validate3 + baseline QA1 + paired10"
        + (" + successful promotion3 + final canonical QA1" if scenario == "last_revision_qa"
           else "; visual rejection before any promotion"),
        "human_acceptance": False, "automatic_retry": False,
    })
    return evidence


def _record_native_calls(monkeypatch, scenario: str, evidence: Path):
    """Observe unchanged Blender commands while enforcing the per-scenario actual cap."""
    from codex_blender_modeler import blender_runner

    actual_run = blender_runner.subprocess.run
    calls = []

    def run(command, *args, **kwargs):
        """Persist the exact request and native logs without changing Blender results."""
        if Path(str(command[0])).name.lower() != "blender.exe":
            return actual_run(command, *args, **kwargs)
        assert len(calls) < SCENARIO_NATIVE_CAP[scenario], "scenario native cap exhausted"
        entry = {"ordinal": len(calls) + 1, "command": list(command)}
        calls.append(entry)
        policy.publish(evidence / f"{entry['ordinal']:03d}-request.json", {
            **entry, "fixture_only": True, "cwd": str(kwargs.get("cwd")),
            "source_sha256": policy.source_digest(),
        })
        result = actual_run(command, *args, **kwargs)
        (evidence / f"{entry['ordinal']:03d}.stdout.log").write_text(
            result.stdout, encoding="utf-8"
        )
        (evidence / f"{entry['ordinal']:03d}.stderr.log").write_text(
            result.stderr, encoding="utf-8"
        )
        entry["returncode"] = result.returncode
        if result.returncode == 0:
            assert re.search(r"\bBlender 5\.0\.1\b", result.stdout + result.stderr), (
                "native verification requires the supported Blender 5.0.1 banner"
            )
        return result

    monkeypatch.setattr(blender_runner.subprocess, "run", run)
    return calls


def _prepare_normal_mandate(tmp_path: Path, monkeypatch, scenario: str):
    """Seed a clearly synthetic counter prefix under the unchanged current normal mandate."""
    root, _ = prepare_native_job(tmp_path, monkeypatch, name=f"native_{scenario}")
    canonical = root / "analysis/scene_spec.json"
    scene = json.loads(canonical.read_bytes())
    scene["camera"].update(
        location=[0.0, -7.0, 0.475], target=[0.0, 0.0, 0.475],
        ortho_scale=1.5, resolution=[128, 128],
    )
    scene["objects"][0]["geometry"]["dimensions"] = [0.55, 0.5, 1.0]
    scene["objects"][0]["transform"]["location"] = [0.0, 0.0, 0.5]
    scene["objects"][0]["modifiers"] = []
    scene["assumptions"] = [
        "Synthetic fixed-front width target; this fixture tests workflow boundaries, "
        "not artistic fidelity, production success, or human acceptance."
    ]
    canonical.write_text(json.dumps(scene), encoding="utf-8")
    for operation, action, cost in [
        ("historical-initial", "author_initial", AuthoringCostV01(
            build=1, inventory=1, qa_sets=1, qa_evaluations=1, native_calls=4,
        )),
        ("synthetic-prior-revision-1", "revise_structure", AuthoringCostV01()),
        ("synthetic-prior-revision-2", "revise_structure", AuthoringCostV01()),
    ]:
        policy.reserve(
            root, operation_id=operation, action=action,
            target_sha256=sha256_file(canonical), current_source_sha256=sha256_file(canonical),
            reason="Synthetic counter seed; no historical production execution is claimed",
            cost=cost,
        )
    policy.publish(root / "fixture/scenario-price.json", {
        "fixture_only": True, "scenario": scenario,
        "planned_actual_native_calls": SCENARIO_PLANNED_NATIVE[scenario],
        "maximum_actual_native_calls": SCENARIO_NATIVE_CAP[scenario],
        "host_reservation_native_calls": 21 if scenario == "last_revision_qa" else 20,
        "no_continuation": True, "human_acceptance": False,
    })
    return root


def _final_partial_reading(root: Path, workflow_id: str) -> None:
    """Keep a residual synthetic structural finding while recording real final QA evidence."""
    wr = root / "workflows" / workflow_id
    plan = json.loads((wr / "plan.json").read_bytes())
    qa_step = next(step for step in plan["steps"] if step["step_id"] == "qa.run")
    run = root / "qa/runs" / qa_step["parameters"]["run_id"]
    request = json.loads((run / "request.json").read_bytes())
    finding = AuthoringFindingV01(
        candidate_sha256=sha256_file(root / "analysis/scene_spec.json"),
        evidence=[policy.artifact(root, run / "passes/beauty.png")],
        strategy="fixture_target_width", defect="fixture_width_mismatch",
        kind="structural", improved=True,
        comparison_conditions_sha256=request["camera_fingerprint"],
    )
    policy.publish(wr / "artifacts/authoring/qa_review.json", diagnostics.AuthoringQAReviewV01(
        scene_sha256=finding.candidate_sha256,
        qa_request=policy.artifact(root, run / "request.json"),
        render_manifest=policy.artifact(root, run / "render_pass_manifest.json"),
        qa_report=policy.artifact(root, run / "visual_qa_report.json"),
        observations=["Synthetic width is closer but a residual structural finding remains; "
                      "this final QA must not create another revision or human acceptance."],
        findings=[finding],
    ))


def _run_normal_case(tmp_path: Path, monkeypatch, scenario: str):
    """Exercise the normal funded last revision and safe rejection through public host paths."""
    root = _prepare_normal_mandate(tmp_path, monkeypatch, scenario)
    canonical = root / "analysis/scene_spec.json"
    before_sha = sha256_file(canonical)
    prefix = {path: path.read_bytes() for path in (root / "authoring_policy").rglob("*.json")}
    workflow._build_scene(root.name, material_plan_mode="current")
    workflow._inspect_scene(root.name)
    workflow._validate_scene(root.name)
    baseline_qa = root / "qa/runs/fixture-baseline"
    qa.run_scene_spec_visual_qa_snapshot(
        root.name, scene_spec_path=canonical, blend_path=root / "blender/scene.blend",
        run_dir=baseline_qa, run_id="fixture-baseline",
    )
    basis = write_baseline_reading(root, baseline_qa)
    baseline = root / "fixture/baseline.json"
    baseline.write_bytes(canonical.read_bytes())
    intent = root / "fixture/revision-intent.json"
    policy.publish(intent, AuthoringRevisionIntentV01(
        job_id=root.name, baseline_scene=policy.artifact(root, baseline),
        basis_review=policy.artifact(root, basis), purpose="structural",
        defect="fixture_width_mismatch", target_ids=["asset.box"],
        previous_strategy="fixture_narrow_width", proposed_strategy="fixture_target_width",
        hypothesis="Change only known width under the fixed camera; the negative case "
        "intentionally narrows this synthetic test box to exercise safe rejection.",
    ))
    state = workflow.plan_workflow(
        "Exercise the last bounded synthetic width revision without a source continuation",
        job_id=root.name, intent="revise_asset", scope="geometry_only",
        revision_strategy="candidate_review",
        authoring_revision_intent_path=intent.relative_to(root).as_posix(),
    )
    plan = record_planned_native_cost(root, state.workflow_id)
    assert policy.usage(policy.decisions(root, policy.load_mandate(root)))[
        "structural_revisions"
    ] == 3
    author = next(step for step in plan["steps"] if step["step_id"] == "revision.author")
    policy.publish(root / author["outputs"][0]["path"], RevisionPlan(
        job_id=root.name, base_spec_sha256=before_sha,
        request="Controlled synthetic width change for boundary verification",
        operations=[RevisionOperation(
            op="set", target_type="object", target_id="asset.box",
            path=["geometry", "dimensions", 0],
            value=0.90 if scenario == "last_revision_qa" else 0.35,
            reason="Change one synthetic dimension under unchanged camera and material",
        )], acceptance_criteria=["Preserve canonical source until the actual paired review"],
    ))
    complete_current_agent(root, state.workflow_id, note="Synthetic single-dimension fixture")
    reviewed = workflow.resume_workflow(root.name, state.workflow_id, max_host_steps=16)
    assert reviewed.current_step_id == "revision.visual_reading", reviewed.model_dump(mode="json")
    gate = next(step for step in plan["steps"] if step["step_id"] == "revision.promotion_approval")
    trial = root / "qa/candidate_reviews" / gate["parameters"]["trial_id"]
    decision = json.loads((trial / "decision_manifest.json").read_bytes())
    is_positive = scenario == "last_revision_qa"
    assert decision["promotable"] is is_positive
    before = json.loads((trial / "baseline/qa/request.json").read_bytes())
    after = json.loads((trial / "candidate/qa/request.json").read_bytes())
    assert before["camera_fingerprint"] == after["camera_fingerprint"]
    assert before["reference_mask_sha256"] == after["reference_mask_sha256"]
    assert sha256_file(canonical) == before_sha
    finding = AuthoringFindingV01(
        candidate_sha256=decision["candidate_scene_spec"]["sha256"],
        evidence=[policy.artifact(root, trial / "candidate/qa/passes/beauty.png")],
        strategy="fixture_target_width", defect="fixture_width_mismatch", kind="structural",
        improved=is_positive, regression=not is_positive,
        comparison_conditions_sha256=after["camera_fingerprint"],
    )
    policy.publish(trial / "visual_review.json", diagnostics.AuthoringCandidateVisualReviewV01(
        decision=policy.artifact(root, trial / "decision_manifest.json"),
        candidate_sha256=finding.candidate_sha256,
        comparison="improved" if is_positive else "regressed",
        observations=["Synthetic known-width comparison exercises policy routing only; "
                      "real rendered evidence is bound, and no artistic acceptance is asserted."],
        findings=[finding],
    ))
    reading_state = workflow.get_workflow_status(root.name, state.workflow_id)["state"]
    reading_fingerprint = next(
        item["input_fingerprint"] for item in reading_state["steps"]
        if item["step_id"] == "revision.visual_reading"
    )
    completed = complete_current_agent(
        root, state.workflow_id, note="Synthetic source-bound paired boundary observation"
    )
    wr = root / "workflows" / state.workflow_id
    binding = json.loads((wr / "authoring_binding.json").read_bytes())
    reservation = policy.parse_decision((root / binding["reservation"]).read_bytes())
    result_path = root / "authoring_policy/results" / f"{reservation.sequence:04d}.json"
    if not is_positive:
        assert completed.status == "cancelled", completed.model_dump(mode="json")
        assert json.loads(result_path.read_bytes())["outcome"] == "candidate_rejected"
        assert sha256_file(canonical) == before_sha
        assert not (trial / "promotion_receipt.json").exists()
        replay = workflow.resume_workflow(root.name, state.workflow_id, max_host_steps=16)
        assert replay.status == "cancelled", replay.model_dump(mode="json")
    else:
        promoted = workflow.resume_workflow(root.name, state.workflow_id, max_host_steps=16)
        assert promoted.status == "completed", promoted.model_dump(mode="json")
        receipt = json.loads((trial / "promotion_receipt.json").read_bytes())
        assert receipt["status"] == "promoted" and receipt["human_approval"] is False
        assert sha256_file(canonical) == finding.candidate_sha256
        replay = workflow.complete_workflow_step(
            root.name, state.workflow_id, "revision.visual_reading",
            input_fingerprint=reading_fingerprint, note="Repeat exact completed fixture reading",
        )
        assert replay.status == "completed", replay.model_dump(mode="json")
        replay = workflow.resume_workflow(root.name, state.workflow_id, max_host_steps=16)
        assert replay.status == "completed", replay.model_dump(mode="json")
        final = workflow.plan_workflow(
            "Finalize current promoted source QA without granting another structural revision",
            job_id=root.name, intent="visual_qa", scope="qa_only",
        )
        final_plan = record_planned_native_cost(root, final.workflow_id)
        assert sum(step["tool_name"] == "run_visual_qa" for step in final_plan["steps"]) == 1
        final = workflow.resume_workflow(root.name, final.workflow_id, max_host_steps=16)
        assert final.current_step_id == "qa.visual_reading", final.model_dump(mode="json")
        _final_partial_reading(root, final.workflow_id)
        complete_current_agent(root, final.workflow_id, note="Residual fixture finding retained")
        final = workflow.resume_workflow(root.name, final.workflow_id, max_host_steps=16)
        assert final.status == "completed", final.model_dump(mode="json")
        with pytest.raises((ValueError, policy.AuthoringBoundaryError)):
            workflow.plan_workflow(
                "Do not repeat final QA without new authority", job_id=root.name,
                intent="visual_qa", scope="qa_only",
            )
    for path, payload in prefix.items():
        assert path.read_bytes() == payload
    assert not (root / "authoring_policy/continuation.json").exists()
    assert not list((root / "workflows").glob("*/approvals/*.json"))
    assert not (trial / "promotion_approval.json").exists()
    assert policy.usage(policy.decisions(root, policy.load_mandate(root)))[
        "structural_revisions"
    ] == 3
    policy.publish(root / "fixture/reevaluation-result.json", {
        "fixture_only": True, "scenario": scenario, "source_sha256": policy.source_digest(),
        "canonical_sha256": sha256_file(canonical), "candidate": decision["candidate_scene_spec"],
        "normal_mandate_no_continuation": True, "original_prefix_unchanged": True,
        "result": "final_qa_with_residual_finding" if is_positive else "safe_candidate_rejection",
        "human_acceptance": False, "delivery_executed": False,
        "asset_visual_quality": "not assessed by this synthetic mechanism fixture",
    })


@pytest.mark.skipif(
    os.getenv("CBM_RUN_AUTHORING_REEVALUATION_NATIVE") != "1",
    reason="explicit bounded Blender 5.0.1 normal authoring boundary regression",
)
@pytest.mark.parametrize("scenario", list(SCENARIO_PLANNED_NATIVE))
def test_native_normal_authoring_boundary(tmp_path, monkeypatch, scenario):
    """Run each approved synthetic boundary once with exact command/source/cost evidence."""
    evidence = _prepare_native_evidence(scenario)
    source = policy.source_digest()
    calls = _record_native_calls(monkeypatch, scenario, evidence)
    completed = False
    try:
        _run_normal_case(tmp_path, monkeypatch, scenario)
        assert len(calls) == SCENARIO_PLANNED_NATIVE[scenario]
        completed = True
    finally:
        source_after = policy.source_digest()
        policy.publish(evidence / "native-consumption.json", {
            "fixture_only": True, "scenario": scenario, "completed": completed,
            "source_before": source, "source_after": source_after,
            "actual_native_calls": len(calls), "calls": calls,
            "scenario_maximum_actual_native_calls": SCENARIO_NATIVE_CAP[scenario],
            "workspace": str(tmp_path / "workspaces"), "human_acceptance": False,
        })
        assert source == source_after, "native fixture source changed during execution"


@pytest.mark.parametrize("scenario", list(SCENARIO_PLANNED_NATIVE))
def test_normal_boundary_preparation_without_blender(tmp_path, monkeypatch, scenario):
    """Exercise real revision planning and completion with explicit fake QA and no native work."""
    from test_candidate_review import _fake_candidate_qa

    class NativeBoundaryReached(Exception):
        """Indicate successful setup and revision planning before candidate native work."""

    def stop_at_candidate(*args, **kwargs):
        """Stop before paired execution after validating the real authored revision inputs."""
        raise NativeBoundaryReached

    def synthetic_setup(*args, **kwargs):
        """Omit native baseline work in this explicitly nonnative preparation fixture."""
        return None

    def forbidden_native(*args, **kwargs):
        """Fail if preparation accidentally reaches an unapproved native invocation."""
        pytest.fail("preparation checks cannot execute Blender")

    monkeypatch.setattr(workflow, "_build_scene", synthetic_setup)
    monkeypatch.setattr(workflow, "_inspect_scene", synthetic_setup)
    monkeypatch.setattr(workflow, "_validate_scene", synthetic_setup)
    monkeypatch.setattr(qa, "run_scene_spec_visual_qa_snapshot", _fake_candidate_qa)
    monkeypatch.setattr(workflow, "resume_workflow", stop_at_candidate)
    monkeypatch.setattr("codex_blender_modeler.blender_runner.run_blender", forbidden_native)
    with pytest.raises(NativeBoundaryReached):
        _run_normal_case(tmp_path, monkeypatch, scenario)
