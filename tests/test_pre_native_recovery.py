"""Exact pre-native prefix recovery, with synthetic paid policy and no native execution."""

# ruff: noqa: F811
import json
from datetime import UTC, datetime
from types import SimpleNamespace as NS

import pytest
from test_uv_candidate_equivalence import pair  # noqa: F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.auto_revision import pre_native_recovery as recovery
from codex_blender_modeler.models import SceneSpec
from codex_blender_modeler.orchestration.models import (
    ArtifactFreshness,
    DestinationRequest,
    DestinationResolution,
    WorkflowAttempt,
    WorkflowPlan,
    WorkflowRequest,
    WorkflowState,
    WorkflowStep,
    WorkflowStepState,
)
from codex_blender_modeler.revision import RevisionOperation, RevisionPlan, apply_revision_plan
from codex_blender_modeler.workspace import sha256_file


@pytest.fixture
def prefix(pair, monkeypatch):
    """Publish strictly modeled synthetic failed state and its two unchanged staged scenes."""
    root = pair.root
    wf = "wf-recovery"
    trialid = "cr-recovery"
    stamp = datetime.now(UTC)

    def write(path, model):
        """Write temporary test fixtures, never production evidence."""
        p = root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            model.model_dump_json(indent=2) if hasattr(model, "model_dump") else json.dumps(model)
        )
        return p

    before = SceneSpec.model_validate(pair.before).model_copy(update={"job_id": root.name})
    canonical = write("analysis/scene_spec.json", before)
    revision = RevisionPlan(
        job_id=root.name,
        base_spec_sha256=sha256_file(canonical),
        request="Synthetic exterior revision",
        acceptance_criteria=["check"],
        operations=[
            RevisionOperation(
                op="set",
                target_type="object",
                target_id=before.objects[0].id,
                path=["geometry"],
                value=pair.after["objects"][0]["geometry"],
                reason="synthetic",
            )
        ],
    )
    rev = write(f"workflows/{wf}/artifacts/revision.json", revision)
    request = WorkflowRequest(
        workflow_id=wf,
        job_id=root.name,
        raw_request="synthetic",
        requested_scope="geometry_only",
        revision_strategy="candidate_review",
        created_at=stamp,
    )
    rp = write(f"workflows/{wf}/request.json", request)
    step = WorkflowStep(
        step_id="revision.evaluate",
        title="Evaluate",
        phase="geometry",
        execution_mode="host",
        tool_name="evaluate_candidate_revision",
        parameters={"trial_id": trialid, "revision_plan_path": rev.relative_to(root).as_posix()},
    )
    plan = WorkflowPlan(
        workflow_id=wf,
        job_id=root.name,
        request_sha256=sha256_file(rp),
        routing_sha256="a" * 64,
        intent="revise_asset",
        scope="geometry_only",
        destination=DestinationResolution(
            requested=DestinationRequest(), status="not_requested", reason="none"
        ),
        steps=[step],
        terminal_step_id=step.step_id,
        created_at=stamp,
    )
    pp = write(f"workflows/{wf}/plan.json", plan)
    state = WorkflowState(
        workflow_id=wf,
        job_id=root.name,
        plan_sha256=sha256_file(pp),
        request_sha256=sha256_file(rp),
        status="failed",
        milestone="created",
        current_step_id=step.step_id,
        created_at=stamp,
        updated_at=stamp,
        steps=[
            WorkflowStepState(
                step_id="revision.author",
                status="complete",
                artifacts=[
                    ArtifactFreshness(
                        artifact_id="revision.candidate_plan",
                        path=rev.relative_to(root).as_posix(),
                        sha256=sha256_file(rev),
                        integrity="valid",
                        currency="current",
                        verification="partially_verified",
                        reason="synthetic",
                    )
                ],
            ),
            WorkflowStepState(
                step_id=step.step_id, status="failed", attempt_count=1, input_fingerprint="b" * 64
            ),
        ],
    )
    sp = write(f"workflows/{wf}/state.json", state)
    trial = root / f"qa/candidate_reviews/{trialid}"
    (trial / "baseline").mkdir(parents=True)
    (trial / "baseline/scene_spec.json").write_bytes(canonical.read_bytes())
    apply_revision_plan(
        scene_spec_path=trial / "baseline/scene_spec.json",
        plan_path=rev,
        output_path=trial / "candidate/scene_spec.json",
    )
    missing = root / pair.payload["source_hashes"][0]["path"]
    attempt = WorkflowAttempt(
        attempt_id="attempt-0001-synthetic",
        workflow_id=wf,
        job_id=root.name,
        step_id=step.step_id,
        plan_sha256=sha256_file(pp),
        input_fingerprint="b" * 64,
        status="failed",
        error_type="FileNotFoundError",
        error_message=f"[Errno 2] No such file or directory: {str(missing)!r}",
        reason_code="host_failure",
        started_at=stamp,
        completed_at=stamp,
    )
    ap = write(f"workflows/{wf}/attempts/revision.evaluate/{attempt.attempt_id}.json", attempt)
    reserved = write("authoring_policy/decisions/0030.json", {"synthetic": True})
    write(
        f"workflows/{wf}/authoring_binding.json",
        dict(
            reservation=reserved.relative_to(root).as_posix(),
            reservation_sha256=sha256_file(reserved),
            plan_sha256=sha256_file(pp),
            human_approval=False,
        ),
    )
    policy = NS(
        schema_version="0.6.0",
        action="revise_structure",
        epoch_role="structural_detail",
        operation_id=wf,
        target_sha256=sha256_file(pp),
        sequence=30,
        job_id=root.name,
        human_approval=False,
        cost=NS(native_calls=16),
        current_source_sha256=sha256_file(canonical),
    )
    monkeypatch.setattr(service, "parse_decision", lambda _: policy)
    return NS(
        root=root,
        wf=wf,
        trialid=trialid,
        trial=trial,
        rev=rev,
        step=step,
        write=write,
        attempt=attempt,
        attempt_path=ap,
        state_path=sp,
        policy=policy,
        missing=missing,
    )


def proof(p, **kwargs):
    """Use the production read-only prefix validator against fixture bytes."""
    return recovery.validate_pre_native_trial(p.root, p.wf, p.trialid, "b" * 64, p.rev, **kwargs)


def test_exact_repaired_prefix_preserves_reserved_failure(prefix):
    """A repaired dependency does not change the paid reservation, failed receipt or SceneSpecs."""
    p = prefix
    before = {f: sha256_file(f) for f in p.root.rglob("*") if f.is_file()}
    result = proof(p)
    assert result["original_reservation_retained"] and not result["refund_granted"]
    assert result["repaired_dependency"]["sha256"] == sha256_file(p.missing)
    assert before == {f: sha256_file(f) for f in p.root.rglob("*") if f.is_file()}


@pytest.mark.parametrize(
    "tamper", ["native", "directory", "candidate", "dependency", "plan", "closed", "secondfailed"]
)
def test_ambiguous_or_changed_prefix_is_rejected(prefix, tamper):
    """Reject native outputs, altered inputs, and later failures as ambiguous used work."""
    p = prefix
    if tamper == "native":
        (p.trial / "candidate/scene.blend").write_bytes(b"native")
    elif tamper == "directory":
        (p.trial / "candidate/build").mkdir()
    elif tamper == "candidate":
        path = p.trial / "candidate/scene_spec.json"
        raw = json.loads(path.read_bytes())
        raw["camera"]["ortho_scale"] *= 1.2
        path.write_text(json.dumps(raw))
    elif tamper == "dependency":
        p.missing.write_bytes(b"tamper")
    elif tamper == "plan":
        p.rev.write_text("{}")
    elif tamper == "closed":
        p.write("authoring_policy/results/0030.json", {})
    else:
        later = p.attempt.model_copy(update={"attempt_id": "attempt-0002-synthetic"})
        p.write(f"workflows/{p.wf}/attempts/revision.evaluate/{later.attempt_id}.json", later)
    with pytest.raises(ValueError):
        proof(p)


def test_single_exact_second_attempt_adopts_without_refund(prefix, monkeypatch):
    """Synthetic source authority permits one exact adoption and retains paid evidence."""
    from codex_blender_modeler.authoring_policy import detail_epoch_prenative_repair as repair
    from codex_blender_modeler.authoring_policy import detail_epoch_runtime as runtime

    p = prefix
    model = NS(schema_version="0.5.0", epoch_id="synthetic")
    current = NS(validated=True, model=model, role="structural_detail", workflow_id=p.wf)
    monkeypatch.setattr(runtime, "active_context", lambda _: current)
    monkeypatch.setattr(repair, "validated_pre_native_repair", lambda *a: None)
    p.write(
        "authoring_policy/detail_epochs/synthetic/pre_native_source_repair.json",
        {"synthetic": True},
    )
    protected = {
        path: sha256_file(path)
        for path in [
            p.state_path,
            p.attempt_path,
            p.rev,
            p.root / "authoring_policy/decisions/0030.json",
        ]
    }
    assert recovery.prepare_pre_native_retry(p.root, p.root / f"workflows/{p.wf}", p.step, "b" * 64)
    assert recovery.prepare_pre_native_retry(p.root, p.root / f"workflows/{p.wf}", p.step, "b" * 64)
    with pytest.raises(ValueError, match="second running"):
        recovery.adopt_pre_native_trial(p.root, p.wf, p.trialid, "b" * 64, p.rev)
    running = p.attempt.model_copy(
        update=dict(
            attempt_id="attempt-0002-synthetic",
            status="running",
            completed_at=None,
            error_type=None,
            error_message=None,
            reason_code=None,
        )
    )
    p.write(f"workflows/{p.wf}/attempts/revision.evaluate/{running.attempt_id}.json", running)
    scene, diff = recovery.adopt_pre_native_trial(p.root, p.wf, p.trialid, "b" * 64, p.rev)
    assert scene == SceneSpec.model_validate_json(
        (p.trial / "candidate/scene_spec.json").read_bytes()
    )
    assert diff["result_spec_sha256"] == sha256_file(p.trial / "candidate/scene_spec.json")
    assert protected == {path: sha256_file(path) for path in protected}
    with pytest.raises(ValueError, match="consumed"):
        recovery.adopt_pre_native_trial(p.root, p.wf, p.trialid, "b" * 64, p.rev)


def test_legacy_or_missing_repair_keeps_retry_guard(prefix, monkeypatch):
    """Without explicit current quality repair, existing priced retry behavior is untouched."""
    from codex_blender_modeler.authoring_policy import detail_epoch_runtime as runtime

    p = prefix
    monkeypatch.setattr(runtime, "active_context", lambda _: None)
    assert not recovery.prepare_pre_native_retry(
        p.root, p.root / f"workflows/{p.wf}", p.step, "b" * 64
    )
    monkeypatch.setattr(
        runtime, "active_context", lambda _: NS(model=NS(schema_version="0.5.0", epoch_id="none"))
    )
    assert not recovery.prepare_pre_native_retry(
        p.root, p.root / f"workflows/{p.wf}", p.step, "b" * 64
    )


def test_host_guard_uses_exact_pre_native_permit_not_retry_budget(prefix, monkeypatch):
    """Synthetic authority surrounds the real narrow guard; no additional reservation is issued."""
    from codex_blender_modeler.authoring_policy import (
        detail_epoch_prenative_repair as repair,
    )
    from codex_blender_modeler.authoring_policy import (
        detail_epoch_runtime as runtime,
    )
    from codex_blender_modeler.authoring_policy import (
        operation_recovery,
        revision_intent,
        workflow,
    )

    p = prefix
    current = NS(
        validated=True,
        model=NS(schema_version="0.5.0", epoch_id="synthetic"),
        role="structural_detail",
        workflow_id=p.wf,
    )
    monkeypatch.setattr(runtime, "active_context", lambda _: current)
    monkeypatch.setattr(repair, "validated_pre_native_repair", lambda *a: None)
    monkeypatch.setattr(workflow, "binding", lambda *a: {"synthetic": True})
    monkeypatch.setattr(operation_recovery, "validate_current_operation", lambda *a: p.policy)
    monkeypatch.setattr(revision_intent, "operation_routing_enabled", lambda *a: False)

    def forbidden(*args, **kwargs):
        """Any fresh native-retry reservation would violate this recovery test."""
        pytest.fail("pre-native resume must retain existing reservation without new cost")

    monkeypatch.setattr(workflow, "reserve", forbidden)
    p.write(
        "authoring_policy/detail_epochs/synthetic/pre_native_source_repair.json",
        {"synthetic": True},
    )
    assert (
        workflow.guard_host_step(
            p.root,
            p.root / f"workflows/{p.wf}",
            p.step,
            attempt_count=1,
            input_fingerprint="b" * 64,
        )
        is None
    )
    assert recovery._permit_path(p.root, p.wf).is_file()
