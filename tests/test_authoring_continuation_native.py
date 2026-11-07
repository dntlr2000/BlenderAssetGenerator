"""Bounded opt-in Blender continuation/CAS checks, never production or human acceptance."""

import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_authoring_continuation_boundary import (
    fixture_source_archive,
    write_baseline_reading,
    write_continuation_contract,
    write_structural_intent,
)
from test_authoring_flow_native import complete_current_agent, prepare_native_job

from codex_blender_modeler.authoring_policy import diagnostics
from codex_blender_modeler.authoring_policy import service as policy
from codex_blender_modeler.authoring_policy.continuation import _snapshot_digest
from codex_blender_modeler.authoring_policy.diagnostics import AuthoringQAReviewV01
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01, AuthoringFindingV01
from codex_blender_modeler.auto_revision import candidate_review_service as candidate
from codex_blender_modeler.orchestration import service as workflow
from codex_blender_modeler.qa import service as qa
from codex_blender_modeler.revision import RevisionOperation, RevisionPlan
from codex_blender_modeler.workspace import job_dir, sha256_file

SCENARIO_RESERVED_NATIVE = 21
GLOBAL_RESERVED_NATIVE = 72


def claim_native_allocation(scenario: str) -> Path:
    """Claim a nonrefundable test allocation before native work, sharing the global 72 cap."""
    raw = os.environ.get("CBM_CONTINUATION_NATIVE_LEDGER")
    if not raw:
        raise AssertionError("native fixture requires an explicit task-owned allocation directory")
    directory = Path(raw).absolute()
    if directory.drive.upper() != "E:" or "CodexValidation" not in directory.parts:
        raise AssertionError("native allocation must be under the external E: evidence root")
    directory.mkdir(parents=True, exist_ok=True)
    previous = [json.loads(path.read_bytes()) for path in directory.glob("*.json")]
    assert all(item.get("fixture_only") is True for item in previous)
    ordinal = 1 + sum(item["scenario"] == scenario for item in previous)
    assert ordinal <= 2, "each scenario permits at most one failure-based corrected rerun"
    used = sum(item["reserved_native_cap"] for item in previous)
    assert used + SCENARIO_RESERVED_NATIVE <= GLOBAL_RESERVED_NATIVE
    path = directory / f"{scenario}-{ordinal:02d}.json"
    policy.publish(path, {
        "fixture_only": True, "scenario": scenario, "ordinal": ordinal,
        "reserved_native_cap": SCENARIO_RESERVED_NATIVE,
        "global_reserved_native_cap": GLOBAL_RESERVED_NATIVE,
        "source_after": policy.source_digest(), "human_acceptance": False,
        "formula": "baseline build/inspect/validate3 + baselineQA1 + paired16 + finalQA1",
        "refund_permitted": False,
    })
    return path


def record_native_calls(tmp_path: Path, monkeypatch):
    """Record actual unchanged Blender subprocess calls and enforce the per-case reserved cap."""
    from codex_blender_modeler import blender_runner

    actual_run = blender_runner.subprocess.run
    calls = []
    evidence_root = os.environ.get("CBM_CONTINUATION_NATIVE_EVIDENCE_ROOT")
    folder = Path(evidence_root) if evidence_root else tmp_path / "native-call-evidence"
    if folder.drive.upper() != "E:":
        raise AssertionError("native subprocess evidence must remain on E:")
    folder.mkdir(parents=True, exist_ok=False)
    source_after = policy.source_digest()

    def run(command, *args, **kwargs):
        """Observe the supported native command without changing execution or returned results."""
        if Path(str(command[0])).name.lower() != "blender.exe":
            return actual_run(command, *args, **kwargs)
        assert len(calls) < SCENARIO_RESERVED_NATIVE, "native fixture reserved cap reached"
        number = len(calls) + 1
        calls.append({"ordinal": number, "command": command})
        policy.publish(folder / f"{number:03d}-request.json", {
            "fixture_only": True, "source_after": source_after,
            "command": command, "cwd": str(kwargs.get("cwd")),
        })
        result = actual_run(command, *args, **kwargs)
        (folder / f"{number:03d}.stdout.log").write_text(result.stdout, encoding="utf-8")
        (folder / f"{number:03d}.stderr.log").write_text(result.stderr, encoding="utf-8")
        calls[-1]["returncode"] = result.returncode
        return result

    monkeypatch.setattr(blender_runner.subprocess, "run", run)
    return calls, source_after, folder


def prepare_continuation_fixture(tmp_path, monkeypatch, *, archive: Path):
    """Create clearly synthetic old ledger data over a genuine source archive, without Blender."""
    old_source = _snapshot_digest(archive)
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "workspaces"))
    with monkeypatch.context() as original_source:
        original_source.setattr(policy, "source_digest", lambda: old_source)
        root, spec = prepare_native_job(
            tmp_path, original_source, name="native_continuation",
        )
        raw = spec.model_dump(mode="json")
        raw["camera"].update(
            location=[0.0, -7.0, 0.475], target=[0.0, 0.0, 0.475],
            ortho_scale=1.5, resolution=[128, 128],
        )
        raw["objects"][0]["geometry"]["dimensions"] = [0.55, 0.5, 1.0]
        raw["objects"][0]["transform"]["location"] = [0.0, 0.0, 0.5]
        raw["objects"][0]["modifiers"] = []
        raw["assumptions"] = [
            "Synthetic fixed-front box benchmark with a known rectangular width target; "
            "not an artistic reference-fidelity or human-acceptance claim."
        ]
        (root / "analysis/scene_spec.json").write_text(json.dumps(raw))
        mandate = policy.load_mandate(root)
        for operation, action, cost in [
            ("historical-initial", "author_initial", AuthoringCostV01(
                build=1, inventory=1, qa_sets=1, qa_evaluations=1, native_calls=4,
            )),
            ("historical-reserved-1", "revise_structure", AuthoringCostV01()),
            ("historical-reserved-2", "revise_structure", AuthoringCostV01()),
        ]:
            policy.reserve(
                root, operation_id=operation, action=action,
                target_sha256=sha256_file(root / "analysis/scene_spec.json"),
                current_source_sha256=sha256_file(root / "analysis/scene_spec.json"),
                reason="Synthetic prior ledger fixture; no previous production execution claimed",
                cost=cost,
            )
        prefix = policy.decisions(root, mandate)
    assert policy.source_digest() != old_source
    return root, mandate, prefix


def final_reading(root: Path, workflow_id: str) -> None:
    """Bind real final QA outputs to the completed synthetic width mechanism, not human quality."""
    plan = json.loads((root / "workflows" / workflow_id / "plan.json").read_bytes())
    run_id = next(
        step["parameters"]["run_id"] for step in plan["steps"] if step["step_id"] == "qa.run"
    )
    run = root / "qa/runs" / run_id
    request = json.loads((run / "request.json").read_bytes())
    finding = AuthoringFindingV01(
        candidate_sha256=sha256_file(root / "analysis/scene_spec.json"),
        evidence=[policy.artifact(root, run / "passes/beauty.png")],
        strategy="fixture_target_width", defect="fixture_width_mismatch",
        kind="quality_satisfied", improved=True,
        comparison_conditions_sha256=request["camera_fingerprint"],
    )
    policy.publish(root / "workflows" / workflow_id / "artifacts/authoring/qa_review.json", {
        **AuthoringQAReviewV01(
            scene_sha256=finding.candidate_sha256,
            qa_request=policy.artifact(root, run / "request.json"),
            render_manifest=policy.artifact(root, run / "render_pass_manifest.json"),
            qa_report=policy.artifact(root, run / "visual_qa_report.json"),
            observations=["Synthetic width transaction completed; no asset/human acceptance."],
            findings=[finding],
        ).model_dump(mode="json"),
    })


def run_continuation_case(tmp_path, monkeypatch, *, rollback: bool, archive: Path, native: bool):
    """Execute one priced source bridge and native promotion or rollback through public workflow."""
    allocation = claim_native_allocation("rollback" if rollback else "success") if native else None
    root, mandate, prefix = prepare_continuation_fixture(tmp_path, monkeypatch, archive=archive)
    original_bytes = {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in (root / "authoring_policy").rglob("*.json")
    }
    canonical = root / "analysis/scene_spec.json"
    baseline_sha = sha256_file(canonical)
    # These four calls prepare synthetic baseline evidence under the actual current executable.
    workflow._build_scene(root.name, material_plan_mode="current")
    workflow._inspect_scene(root.name)
    workflow._validate_scene(root.name)
    qa_root = root / "qa/runs/fixture-baseline"
    qa.run_scene_spec_visual_qa_snapshot(
        root.name, scene_spec_path=canonical, blend_path=root / "blender/scene.blend",
        run_dir=qa_root, run_id="fixture-baseline",
    )
    basis = write_baseline_reading(root, qa_root)
    contract = write_continuation_contract(root, archive, mandate, prefix)
    intent = write_structural_intent(root, basis)
    for directory in (qa_root, root / "workflows/historical-initial", root / "fixture"):
        original_bytes.update({
            path.relative_to(root).as_posix(): path.read_bytes()
            for path in directory.rglob("*") if path.is_file()
        })
    state = workflow.plan_workflow(
        "Correct the synthetic known width once under exact source continuation",
        job_id=root.name, intent="revise_asset", scope="geometry_only",
        revision_strategy="candidate_review", authoring_revision_intent_path=intent,
        authoring_continuation_path=contract,
    )
    wr = root / "workflows" / state.workflow_id
    plan = json.loads((wr / "plan.json").read_bytes())
    from codex_blender_modeler.authoring_policy.workflow import HOST_COSTS

    planned = {}
    for step in plan["steps"]:
        if step["execution_mode"] == "host":
            for key, count in HOST_COSTS[step["tool_name"]].items():
                planned[key] = planned.get(key, 0) + count
    assert planned["native_calls"] == 16
    assert planned["qa_sets"] == 2 and planned["diagnostic_images"] == 8
    policy.publish(root / "fixture/priced-native-plan.json", {
        "fixture_only": True, "native_allocation": str(allocation) if allocation else None,
        "current_runtime": policy.source_digest(), "old_mandate_source": mandate.source_sha256,
        "actual_plan_cost": planned, "total_reserved_cap": 4 + planned["native_calls"] + 1,
        "baseline_calls_run_current_source": True,
        "old_ledger_is_synthetic_fixture_not_production": True,
        "human_acceptance": False,
    })
    author = next(step for step in plan["steps"] if step["step_id"] == "revision.author")
    policy.publish(root / author["outputs"][0]["path"], RevisionPlan(
        job_id=root.name, base_spec_sha256=baseline_sha,
        request="Increase synthetic width from 0.55 to known target 0.95 under unchanged camera",
        operations=[RevisionOperation(
            op="set", target_type="object", target_id="asset.box",
            path=["geometry", "dimensions", 0], value=0.95,
            reason="Match the fixed synthetic rectangle width without changing camera/material",
        )], acceptance_criteria=["Paired same-camera silhouette matches known width more closely"],
    ))
    complete_current_agent(root, state.workflow_id, note="Known-width fixture revision data")
    evaluated = workflow.resume_workflow(root.name, state.workflow_id, max_host_steps=16)
    assert evaluated.current_step_id == "revision.visual_reading", evaluated.model_dump(mode="json")
    gate = next(step for step in plan["steps"] if step["step_id"] == "revision.promotion_approval")
    trial = root / "qa/candidate_reviews" / gate["parameters"]["trial_id"]
    decision = json.loads((trial / "decision_manifest.json").read_bytes())
    assert decision["promotable"] and decision["comparison_kind"] == "geometry"
    assert sha256_file(canonical) == baseline_sha
    request_a = json.loads((trial / "baseline/qa/request.json").read_bytes())
    request_b = json.loads((trial / "candidate/qa/request.json").read_bytes())
    assert request_a["camera_fingerprint"] == request_b["camera_fingerprint"]
    assert request_a["reference_mask_sha256"] == request_b["reference_mask_sha256"]
    finding = AuthoringFindingV01(
        candidate_sha256=decision["candidate_scene_spec"]["sha256"],
        evidence=[policy.artifact(root, trial / "candidate/qa/passes/beauty.png")],
        strategy="fixture_target_width", defect="fixture_width_mismatch",
        kind="quality_satisfied", improved=True,
        comparison_conditions_sha256=request_b["camera_fingerprint"],
    )
    policy.publish(trial / "visual_review.json", diagnostics.AuthoringCandidateVisualReviewV01(
        decision=policy.artifact(root, trial / "decision_manifest.json"),
        candidate_sha256=finding.candidate_sha256, comparison="improved",
        observations=["Synthetic known-width correction has matching fixed comparison conditions."],
        findings=[finding],
    ))
    complete_current_agent(root, state.workflow_id, note="Synthetic width mechanism evidence")
    actual_rebuild = candidate._rebuild_canonical
    rebuild_calls = 0

    def injected_rebuild(job_root, job_id):
        """Fail once after CAS and before native work, then execute the real rollback rebuild."""
        nonlocal rebuild_calls
        rebuild_calls += 1
        if rollback and rebuild_calls == 1:
            raise RuntimeError("explicit continuation fixture promotion failure")
        return actual_rebuild(job_root, job_id)

    monkeypatch.setattr(candidate, "_rebuild_canonical", injected_rebuild)
    finished = workflow.resume_workflow(root.name, state.workflow_id, max_host_steps=16)
    receipt = json.loads((trial / "promotion_receipt.json").read_bytes())
    assert rebuild_calls == (2 if rollback else 1)
    assert receipt["human_approval"] is False
    assert receipt["status"] == ("rolled_back" if rollback else "promoted")
    assert sha256_file(canonical) == (baseline_sha if rollback else finding.candidate_sha256)
    if rollback:
        assert finished.status == "failed"
        with pytest.raises((ValueError, policy.AuthoringBoundaryError)):
            workflow.plan_workflow(
                "Final QA is forbidden after rollback", job_id=root.name, intent="visual_qa",
                scope="qa_only", authoring_continuation_path=contract,
            )
    else:
        assert finished.status == "completed", finished.model_dump(mode="json")
        final = workflow.plan_workflow(
            "Verify the promoted synthetic width under the same continuation",
            job_id=root.name, intent="visual_qa", scope="qa_only",
            authoring_continuation_path=contract,
        )
        final = workflow.resume_workflow(root.name, final.workflow_id, max_host_steps=16)
        assert final.current_step_id == "qa.visual_reading"
        final_reading(root, final.workflow_id)
        complete_current_agent(root, final.workflow_id, note="Fixture transaction complete")
        final = workflow.resume_workflow(root.name, final.workflow_id, max_host_steps=16)
        assert final.status == "completed"
    for relative, original in original_bytes.items():
        assert (root / relative).read_bytes() == original
    assert not (trial / "promotion_approval.json").exists()
    assert not list((root / "workflows").glob("*/approvals/*.json"))
    with pytest.raises((ValueError, policy.AuthoringBoundaryError)):
        workflow.plan_workflow(
            "Do not authorize delivery from the fixture", job_id=root.name,
            intent="portable_package", scope="portable_only",
            authoring_continuation_path=contract,
        )
    policy.publish(root / "fixture/continuation-result.json", {
        "fixture_only": True, "source_after": policy.source_digest(),
        "allocation": str(allocation) if allocation else None,
        "receipt": policy.artifact(root, trial / "promotion_receipt.json").model_dump(),
        "status": receipt["status"], "old_prefix_unchanged": True,
        "human_acceptance": False, "delivery_executed": False,
        "actual_asset_visual_quality": "not assessed by this synthetic mechanism fixture",
    })


@pytest.mark.skipif(
    os.getenv("CBM_RUN_AUTHORING_CONTINUATION_NATIVE") != "1",
    reason="explicit reserved-budget Blender 5.0.1 continuation checks only",
)
@pytest.mark.parametrize("rollback", [False, True], ids=["success", "rollback"])
def test_native_continuation_promotion_boundary(tmp_path, monkeypatch, rollback):
    """Use the approved previous source archive and real Blender without production authority."""
    archive = Path(os.environ["CBM_CONTINUATION_PREVIOUS_SOURCE_ZIP"])
    calls, source_after, evidence_folder = record_native_calls(tmp_path, monkeypatch)
    completed = False
    try:
        run_continuation_case(
            tmp_path, monkeypatch, rollback=rollback, archive=archive, native=True
        )
        completed = True
    finally:
        source_at_exit = policy.source_digest()
        policy.publish(evidence_folder / "native-consumption.json", {
            "fixture_only": True, "scenario": "rollback" if rollback else "success",
            "completed": completed, "source_before": _snapshot_digest(archive),
            "source_after_at_entry": source_after,
            "source_after_at_exit": source_at_exit,
            "reserved_native_cap": SCENARIO_RESERVED_NATIVE,
            "actual_native_calls": len(calls), "calls": calls,
            "human_acceptance": False, "refund_permitted": False,
        })
        assert source_at_exit == source_after, "native fixture source changed during execution"


@pytest.mark.parametrize("rollback", [False, True], ids=["success", "rollback"])
def test_continuation_fixture_preparation_without_blender(tmp_path, monkeypatch, rollback):
    """Check mocked seams using actual changed fixture bytes, without native or repo hash work."""
    from test_authoring_promotion import _native_diagnostics
    from test_candidate_review import _fake_candidate_build, _fake_candidate_qa

    source = tmp_path / "unit-old-source"
    (source / "src").mkdir(parents=True)
    (source / "src/fixture.py").write_text("old_fixture = True\n")
    for name in ["pyproject.toml", "uv.lock", "cbm.toml"]:
        (source / name).write_text("# synthetic nonnative preparation\n")
    archive = tmp_path / "old-fixture.zip"
    fixture_source_archive(source, archive)
    (source / "src/fixture.py").write_text("current_fixture = True\n")
    monkeypatch.setattr(policy, "REPO_ROOT", source)

    def forbidden_native(*args, **kwargs):
        """Fail on any unmocked Blender boundary during preparation."""
        pytest.fail("nonnative preparation must not execute Blender")

    def geometry_outputs(script, args, **kwargs):
        """Supply explicit synthetic build/inspection outputs while exercising real CAS logic."""
        output = Path(args[args.index("--output") + 1])
        output.parent.mkdir(parents=True, exist_ok=True)
        if script == "build_scene.py":
            output.write_bytes(b"synthetic-continuation-fixture-blend")
        elif script == "inspect_scene.py":
            output.write_text('{"families": [], "objects": []}')
        elif script == "validate_scene.py":
            output.write_text('{"ok": true}')
        else:
            pytest.fail(f"unexpected synthetic native boundary: {script}")
        return SimpleNamespace(returncode=0)

    def canonical_qa(job_id, *, run_id, **kwargs):
        """Create only a QA boundary fixture; all policy, reservation and plan checks stay real."""
        from codex_blender_modeler.auto_revision.candidate_builder import build_revision_candidates
        from codex_blender_modeler.qa.models import VisualQAReport

        root = job_dir(job_id)
        result = _fake_candidate_qa(
            job_id, scene_spec_path=root / "analysis/scene_spec.json",
            blend_path=root / "blender/scene.blend", run_dir=root / "qa/runs" / run_id,
            run_id=run_id,
        )
        run = root / "qa/runs" / run_id
        (run / "reference_mask_manifest.json").write_text('{"fixture_only": true}')
        report = run / "visual_qa_report.json"
        candidates = build_revision_candidates(
            VisualQAReport.model_validate_json(report.read_bytes()), report_path=report,
            scene_spec_path=root / "analysis/scene_spec.json",
        )
        (run / "revision_candidates.json").write_text(candidates.model_dump_json())
        return result

    monkeypatch.setattr("codex_blender_modeler.blender_runner.run_blender", forbidden_native)
    monkeypatch.setattr(workflow, "run_blender", geometry_outputs)
    monkeypatch.setattr(candidate, "run_blender", geometry_outputs)
    monkeypatch.setattr(candidate, "_build_candidate_scene", _fake_candidate_build)
    monkeypatch.setattr(candidate, "run_scene_spec_visual_qa_snapshot", _fake_candidate_qa)
    monkeypatch.setattr(qa, "run_scene_spec_visual_qa_snapshot", _fake_candidate_qa)
    monkeypatch.setattr(diagnostics, "run_blender", _native_diagnostics)
    monkeypatch.setattr(workflow, "run_job_visual_qa", canonical_qa)
    run_continuation_case(tmp_path, monkeypatch, rollback=rollback, archive=archive, native=False)
