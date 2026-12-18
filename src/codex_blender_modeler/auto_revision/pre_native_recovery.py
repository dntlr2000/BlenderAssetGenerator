"""Read-only proof for an exact missing-dependency failure before candidate native execution."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from ..authoring_policy import service
from ..models import SceneSpec
from ..orchestration.models import WorkflowAttempt, WorkflowPlan, WorkflowRequest, WorkflowState
from ..revision import preview_revision_plan
from ..structural_geometry.mesh_payload_v02 import MeshPayloadV02
from ..workspace import sha256_file


def _artifact(root, path):
    """Bind one contained nonlinked file to its actual bytes."""
    return service.artifact(
        root, service.contained(root, path.relative_to(root).as_posix())
    ).model_dump()


def _missing_path(message):
    """Decode Python's quoted FileNotFoundError filename without evaluating executable text."""
    try:
        value = ast.literal_eval(message.split(": ", 1)[1])
    except (ValueError, SyntaxError, IndexError) as exc:
        raise ValueError("pre-native failure has no exact quoted missing filename") from exc
    if not isinstance(value, str):
        raise ValueError("pre-native missing filename is not a string")
    if value.startswith("\\\\?\\"):
        value = value[4:]
    return Path(value).resolve()


def validate_pre_native_trial(
    root,
    workflow_id,
    trial_id,
    input_fingerprint,
    revision_plan_path,
    *,
    allow_running_attempt=False,
):
    """Prove one preserved paid attempt stopped at an exact source dependency before native IO."""
    root = root.resolve()
    wr = service.contained(root, f"workflows/{workflow_id}")
    trial = service.contained(root, f"qa/candidate_reviews/{trial_id}")
    expected_files = {"baseline/scene_spec.json", "candidate/scene_spec.json"}
    expected_dirs = {"baseline", "candidate"}
    files, directories = set(), set()
    for path in trial.rglob("*"):
        service.contained(root, path.relative_to(root).as_posix())
        if path.is_symlink() or path.is_junction():
            raise ValueError("pre-native trial contains linked evidence")
        (directories if path.is_dir() else files).add(path.relative_to(trial).as_posix())
    if files != expected_files or directories != expected_dirs:
        raise ValueError(
            "pre-native recovery requires exactly two SceneSpecs and no native outputs"
        )
    state_path, plan_path, request_path = (
        wr / name for name in ("state.json", "plan.json", "request.json")
    )
    state = WorkflowState.model_validate_json(state_path.read_bytes())
    plan = WorkflowPlan.model_validate_json(plan_path.read_bytes())
    request = WorkflowRequest.model_validate_json(request_path.read_bytes())
    if (
        state.status != "failed"
        or state.current_step_id != "revision.evaluate"
        or state.workflow_id != workflow_id
        or state.job_id != root.name
        or plan.workflow_id != workflow_id
        or plan.job_id != root.name
        or request.workflow_id != workflow_id
        or request.job_id != root.name
        or state.plan_sha256 != sha256_file(plan_path)
        or state.request_sha256 != sha256_file(request_path)
        or plan.request_sha256 != state.request_sha256
        or request.execution_policy != "standard"
        or request.revision_strategy != "candidate_review"
    ):
        raise ValueError("pre-native workflow/state/request identity changed")
    states = {s.step_id: s for s in state.steps}
    current = states["revision.evaluate"]
    if (
        current.status != "failed"
        or current.attempt_count != 1
        or current.input_fingerprint != input_fingerprint
        or states["revision.author"].status != "complete"
        or any(
            s.status != "pending"
            for s in state.steps
            if s.step_id not in {"revision.author", "revision.evaluate"}
        )
    ):
        raise ValueError("pre-native recovery requires exactly the first failed evaluate attempt")
    steps = [s for s in plan.steps if s.step_id == "revision.evaluate"]
    revision_path = Path(revision_plan_path)
    if not revision_path.is_absolute():
        revision_path = service.contained(root, str(revision_path))
    revision_path = service.contained(root, revision_path.relative_to(root).as_posix())
    if (
        len(steps) != 1
        or steps[0].tool_name != "evaluate_candidate_revision"
        or steps[0].parameters.get("trial_id") != trial_id
        or service.contained(root, steps[0].parameters["revision_plan_path"]) != revision_path
    ):
        raise ValueError("pre-native trial/plan binding changed")
    authored = [
        a for a in states["revision.author"].artifacts if a.artifact_id == "revision.candidate_plan"
    ]
    if (
        len(authored) != 1
        or service.contained(root, authored[0].path) != revision_path
        or authored[0].sha256 != sha256_file(revision_path)
    ):
        raise ValueError("pre-native authored revision plan changed")
    attempt_paths = sorted((wr / "attempts/revision.evaluate").glob("*.json"))
    if set((wr / "attempts").rglob("*.json")) != set(attempt_paths):
        raise ValueError("pre-native workflow contains another host attempt")
    for path in attempt_paths:
        service.contained(root, path.relative_to(root).as_posix())
    attempts = [WorkflowAttempt.model_validate_json(p.read_bytes()) for p in attempt_paths]
    failed = [(p, a) for p, a in zip(attempt_paths, attempts, strict=True) if a.status == "failed"]
    if len(failed) != 1 or len(attempts) not in ({1, 2} if allow_running_attempt else {1}):
        raise ValueError("pre-native evaluate attempts are ambiguous")
    failed_path, attempt = failed[0]
    for item in attempts:
        if (
            item.workflow_id != workflow_id
            or item.job_id != root.name
            or item.step_id != "revision.evaluate"
            or item.plan_sha256 != state.plan_sha256
            or item.input_fingerprint != input_fingerprint
            or item.outputs
        ):
            raise ValueError("pre-native attempt identity/output changed")
    if (
        not attempt.attempt_id.startswith("attempt-0001-")
        or attempt.error_type != "FileNotFoundError"
        or attempt.reason_code != "host_failure"
        or attempt.output_fingerprint is not None
        or attempt.completed_at is None
    ):
        raise ValueError("pre-native attempt is not an exact missing-dependency failure")
    for item in attempts:
        if item is not attempt and (
            item.status != "running"
            or not item.attempt_id.startswith("attempt-0002-")
            or item.completed_at is not None
        ):
            raise ValueError("pre-native retry is not the exact second running attempt")
    binding_path = wr / "authoring_binding.json"
    binding = json.loads(binding_path.read_bytes())
    reserved_path = service.contained(root, binding["reservation"])
    reservation = service.parse_decision(reserved_path.read_bytes())
    if (
        reservation.schema_version != "0.6.0"
        or reservation.action != "revise_structure"
        or reservation.epoch_role != "structural_detail"
        or reservation.operation_id != workflow_id
        or reservation.job_id != root.name
        or reservation.human_approval is not False
        or reservation.cost.native_calls != 16
        or reservation.current_source_sha256 != sha256_file(root / "analysis/scene_spec.json")
        or reservation.target_sha256 != state.plan_sha256
        or binding.get("reservation_sha256") != sha256_file(reserved_path)
        or binding.get("human_approval") is not False
        or binding.get("plan_sha256") != state.plan_sha256
        or (root / f"authoring_policy/results/{reservation.sequence:04d}.json").exists()
    ):
        raise ValueError("pre-native pending paid reservation changed or closed")
    baseline = trial / "baseline/scene_spec.json"
    candidate = trial / "candidate/scene_spec.json"
    if sha256_file(baseline) != sha256_file(root / "analysis/scene_spec.json"):
        raise ValueError("pre-native baseline changed")
    derived, diff = preview_revision_plan(scene_spec_path=baseline, plan_path=revision_path)
    if derived != SceneSpec.model_validate_json(candidate.read_bytes()):
        raise ValueError("pre-native candidate no longer matches exact revision preview")
    missing = _missing_path(attempt.error_message)
    dependencies = {}
    for obj in derived.objects:
        geometry = obj.geometry.model_dump(mode="json")
        if geometry.get("kind") == "custom_mesh" and geometry.get("path"):
            payload_path = service.contained(root, geometry["path"])
            payload = MeshPayloadV02.model_validate_json(payload_path.read_bytes())
            for item in payload.source_hashes:
                path = service.contained(root, item.path)
                if sha256_file(path) != item.sha256:
                    raise ValueError("pre-native repaired dependency differs from declared digest")
                dependencies[path.resolve()] = _artifact(root, path)
    if missing not in dependencies:
        raise ValueError("pre-native failure is not a declared repaired source dependency")
    return dict(
        schema_version="0.1.0",
        workflow_id=workflow_id,
        trial_id=trial_id,
        input_fingerprint=input_fingerprint,
        state=_artifact(root, state_path),
        plan=_artifact(root, plan_path),
        request=_artifact(root, request_path),
        binding=_artifact(root, binding_path),
        reservation=_artifact(root, reserved_path),
        failed_attempt=_artifact(root, failed_path),
        revision_plan=_artifact(root, revision_path),
        baseline=_artifact(root, baseline),
        candidate=_artifact(root, candidate),
        repaired_dependency=dependencies[missing],
        native_execution_observed=False,
        original_reservation_retained=True,
        refund_granted=False,
        human_approval=False,
    )


def _permit_path(root, workflow_id):
    """Locate one immutable first-evaluate recovery permit, never a reusable budget grant."""
    return service.contained(
        root, f"workflows/{workflow_id}/authoring_recovery/pre_native_evaluate.json"
    )


def _proof_with_repair(root, workflow_id, trial_id, fingerprint, revision_path, *, running):
    """Bind a live zero-native prefix to the explicitly validated source-repair artifact."""
    from ..authoring_policy.detail_epoch_prenative_repair import validated_pre_native_repair
    from ..authoring_policy.detail_epoch_runtime import active_context

    current = active_context(root)
    if (
        current is None
        or not current.validated
        or current.model.schema_version != "0.5.0"
        or current.role != "structural_detail"
        or current.workflow_id != workflow_id
    ):
        raise ValueError("pre-native recovery requires exact active quality role")
    validated_pre_native_repair(root, current.model, workflow_id)
    repair = service.contained(
        root,
        f"authoring_policy/detail_epochs/{current.model.epoch_id}/pre_native_source_repair.json",
    )
    proof = validate_pre_native_trial(
        root, workflow_id, trial_id, fingerprint, revision_path, allow_running_attempt=running
    )
    return dict(
        schema_version="0.1.0",
        kind="exact_pre_native_evaluate_resume",
        proof=proof,
        source_repair=_artifact(root, repair),
        expected_attempt_ordinal=2,
        existing_reservation_retained=True,
        new_reservation=False,
        refund_granted=False,
        human_approval=False,
    )


def prepare_pre_native_retry(root, workflow_root, step, fingerprint):
    """Publish one narrow permit only when an explicit source repair covers this failed prefix."""
    from ..authoring_policy.detail_epoch_runtime import active_context

    current = active_context(root)
    if (
        current is None
        or current.model.schema_version != "0.5.0"
        or step.step_id != "revision.evaluate"
        or step.tool_name != "evaluate_candidate_revision"
    ):
        return False
    repair = service.contained(
        root,
        f"authoring_policy/detail_epochs/{current.model.epoch_id}/pre_native_source_repair.json",
    )
    if not repair.is_file():
        return False
    payload = _proof_with_repair(
        root,
        workflow_root.name,
        str(step.parameters["trial_id"]),
        fingerprint,
        step.parameters["revision_plan_path"],
        running=False,
    )
    destination = _permit_path(root, workflow_root.name)
    if destination.with_name("pre_native_evaluate_started.json").exists():
        raise ValueError("pre-native recovery was already consumed")
    service.publish(destination, payload)
    return True


def adopt_pre_native_trial(root, workflow_id, trial_id, fingerprint, revision_path):
    """Consume an exact first-resume permit before reusing only its two immutable SceneSpecs."""
    permit = _permit_path(root, workflow_id)
    payload = json.loads(permit.read_bytes())
    expected = _proof_with_repair(
        root, workflow_id, trial_id, fingerprint, revision_path, running=True
    )
    if payload != expected:
        raise ValueError("pre-native recovery permit changed or no longer matches evidence")
    attempts = list((root / f"workflows/{workflow_id}/attempts/revision.evaluate").glob("*.json"))
    running = [
        p
        for p in attempts
        if WorkflowAttempt.model_validate_json(p.read_bytes()).status == "running"
    ]
    if len(running) != 1:
        raise ValueError("pre-native adoption requires its recorded second running attempt")
    marker = permit.with_name("pre_native_evaluate_started.json")
    if marker.exists():
        raise ValueError("pre-native recovery was already consumed")
    service.publish(
        marker,
        dict(
            schema_version="0.1.0",
            permit=_artifact(root, permit),
            attempt=_artifact(root, running[0]),
            native_execution_started=False,
            no_further_pre_native_reuse=True,
            human_approval=False,
        ),
    )
    trial = root / f"qa/candidate_reviews/{trial_id}"
    candidate, diff = preview_revision_plan(
        scene_spec_path=trial / "baseline/scene_spec.json", plan_path=Path(revision_path)
    )
    diff["result_spec_sha256"] = sha256_file(trial / "candidate/scene_spec.json")
    return candidate, diff
