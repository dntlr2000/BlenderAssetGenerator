"""Exact reuse of six completed native build calls after missing topology evidence."""

from __future__ import annotations

import json
from pathlib import Path

from ..authoring_policy import service
from ..models import SceneSpec
from ..orchestration.models import WorkflowAttempt, WorkflowPlan, WorkflowRequest, WorkflowState
from ..revision import preview_revision_plan
from ..workspace import sha256_file
from .pre_native_recovery import _artifact

TRIAL_FILES = {
    "revision_diff.json",
    "baseline/scene_spec.json",
    "candidate/scene_spec.json",
    "baseline/build/scene.blend",
    "baseline/build/scene_inventory.json",
    "baseline/build/validation.json",
    "candidate/build/scene.blend",
    "candidate/build/scene_inventory.json",
    "candidate/build/validation.json",
}
TRIAL_ARTIFACTS = {
    "diff": "revision_diff.json",
    "baseline": "baseline/scene_spec.json",
    "candidate": "candidate/scene_spec.json",
    **{
        f"{side}_{kind}": f"{side}/build/{name}"
        for side in ("baseline", "candidate")
        for kind, name in [
            ("blend", "scene.blend"),
            ("inventory", "scene_inventory.json"),
            ("validation", "validation.json"),
        ]
    },
}


def validate_recorded_native_stage_checkpoint(
    root, proof, *, workflow_id, trial_id, artifact_resolver=None
):
    """Validate immutable staged bytes independently of later live workflow/QA changes."""

    proof = {
        key: (value.model_dump(mode="json") if hasattr(value, "model_dump") else value)
        for key, value in proof.items()
    }

    def path(key):
        """Resolve and rehash each recorded source without guessing mutable aliases."""
        item = proof[key]
        resolved = (
            artifact_resolver(item) if artifact_resolver else service.contained(root, item["path"])
        )
        if sha256_file(resolved) != item["sha256"]:
            raise ValueError("native checkpoint recorded artifact changed")
        return resolved

    state = WorkflowState.model_validate_json(path("state").read_bytes())
    plan = WorkflowPlan.model_validate_json(path("plan").read_bytes())
    request = WorkflowRequest.model_validate_json(path("request").read_bytes())
    attempt = WorkflowAttempt.model_validate_json(path("failed_attempt").read_bytes())
    first = WorkflowAttempt.model_validate_json(path("first_failed_attempt").read_bytes())
    reserved = service.parse_decision(path("reservation").read_bytes())
    binding = json.loads(path("binding").read_bytes())
    if (
        state.status != "failed"
        or state.current_step_id != "revision.evaluate"
        or state.workflow_id != workflow_id
        or state.job_id != root.name
        or plan.workflow_id != workflow_id
        or plan.job_id != root.name
        or request.workflow_id != workflow_id
        or request.job_id != root.name
        or plan.request_sha256 != proof["request"]["sha256"]
        or state.request_sha256 != proof["request"]["sha256"]
        or state.plan_sha256 != proof["plan"]["sha256"]
    ):
        raise ValueError("native checkpoint state/plan/request identity differs")
    current = next(s for s in state.steps if s.step_id == "revision.evaluate")
    if current.status != "failed" or current.attempt_count != 2:
        raise ValueError("native checkpoint requires exactly failed evaluate attempt two")
    for item in (first, attempt):
        if (
            item.workflow_id != workflow_id
            or item.job_id != root.name
            or item.step_id != "revision.evaluate"
            or item.plan_sha256 != proof["plan"]["sha256"]
            or item.input_fingerprint != current.input_fingerprint
            or item.status != "failed"
            or item.outputs
            or item.output_fingerprint is not None
            or item.completed_at is None
        ):
            raise ValueError("native checkpoint failure provenance differs")
    if (
        not first.attempt_id.startswith("attempt-0001-")
        or first.error_type != "FileNotFoundError"
        or not attempt.attempt_id.startswith("attempt-0002-")
        or attempt.error_type != "ValueError"
        or attempt.error_message != "exterior detail native topology is missing or degenerate"
    ):
        raise ValueError("native checkpoint is not the exact missing-topology failure")
    if (
        reserved.schema_version != "0.6.0"
        or reserved.action != "revise_structure"
        or reserved.epoch_role != "structural_detail"
        or reserved.operation_id != workflow_id
        or reserved.job_id != root.name
        or reserved.human_approval is not False
        or reserved.cost.native_calls != 16
        or reserved.target_sha256 != proof["plan"]["sha256"]
        or binding.get("reservation_sha256") != proof["reservation"]["sha256"]
        or binding.get("plan_sha256") != proof["plan"]["sha256"]
        or binding.get("human_approval") is not False
    ):
        raise ValueError("native checkpoint paid reservation differs")
    steps = [s for s in plan.steps if s.step_id == "revision.evaluate"]
    if (
        len(steps) != 1
        or steps[0].tool_name != "evaluate_candidate_revision"
        or steps[0].parameters.get("trial_id") != trial_id
        or steps[0].parameters.get("revision_plan_path") != proof["revision_plan"]["path"]
    ):
        raise ValueError("native checkpoint trial/revision binding differs")
    before = SceneSpec.model_validate_json(path("baseline").read_bytes())
    after = SceneSpec.model_validate_json(path("candidate").read_bytes())
    if (
        proof["canonical"]["sha256"] != proof["baseline"]["sha256"]
        or reserved.current_source_sha256 != proof["baseline"]["sha256"]
    ):
        raise ValueError("native checkpoint canonical baseline differs")
    path("canonical")
    derived, diff = preview_revision_plan(
        scene_spec_path=path("baseline"), plan_path=path("revision_plan")
    )
    diff["result_spec_sha256"] = proof["candidate"]["sha256"]
    if derived != after or json.loads(path("diff").read_bytes()) != diff:
        raise ValueError("native checkpoint candidate/diff differs from exact preview")
    from ..authoring_policy.detail_epoch import parse_detail_epoch
    from .quality_candidate import prove_quality_scope
    from .uv_candidate import verify_uv_inventory

    epoch = parse_detail_epoch(path("epoch").read_bytes())
    scope = prove_quality_scope(root, before, after, epoch)
    for side in ("baseline", "candidate"):
        path(f"{side}_blend")
        validation = json.loads(path(f"{side}_validation").read_bytes())
        inventory = json.loads(path(f"{side}_inventory").read_bytes())
        if (
            validation.get("ok") is not True
            or validation.get("errors")
            or inventory.get("job_id") != root.name
            or inventory.get("blender_version") != "5.0.1"
        ):
            raise ValueError("native checkpoint build validation/runtime failed")
        expected_ids = {o.id for o in (before if side == "baseline" else after).objects}
        native = [o for o in inventory["objects"] if o.get("cbm_id")]
        if (
            len(native) != len(expected_ids)
            or {o["cbm_id"] for o in native} != expected_ids
            or any(o.get("polygon_topology") is not None for o in native)
        ):
            raise ValueError("native checkpoint is not uniformly missing topology inspection")
        if side == "candidate":
            for obj in native:
                expected = scope["objects"].get(obj["cbm_id"])
                if expected and (
                    obj.get("vertices") != expected["vertices"]
                    or obj.get("polygons") != expected["polygons"]
                    or obj.get("type") != "MESH"
                ):
                    raise ValueError("native checkpoint candidate mesh counts differ")
            verify_uv_inventory(scope, path("candidate_inventory"))
    return scope


def validate_native_stage_checkpoint(root, workflow_id, trial_id, *, allow_running_attempt=False):
    """Prove exactly six completed build calls and no later QA/native stage in the live trial."""
    root = root.resolve()
    wr = service.contained(root, f"workflows/{workflow_id}")
    failures = list((wr / "attempts/revision.evaluate").glob("attempt-0003-*.json"))
    if (
        len(failures) == 1
        and WorkflowAttempt.model_validate_json(failures[0].read_bytes()).status == "failed"
    ):
        from .native_alias_recovery import amended_stage_proof

        return amended_stage_proof(
            root, workflow_id, trial_id, allow_running_attempt=allow_running_attempt
        )
    trial = service.contained(root, f"qa/candidate_reviews/{trial_id}")
    files, dirs = set(), set()
    for p in trial.rglob("*"):
        service.contained(root, p.relative_to(root).as_posix())
        if p.is_symlink() or p.is_junction():
            raise ValueError("native checkpoint contains linked files")
        (dirs if p.is_dir() else files).add(p.relative_to(trial).as_posix())
    if files != TRIAL_FILES or dirs != {
        "baseline",
        "candidate",
        "baseline/build",
        "candidate/build",
    }:
        raise ValueError("native checkpoint contains unknown or later-stage outputs")
    plan = WorkflowPlan.model_validate_json((wr / "plan.json").read_bytes())
    step = next(s for s in plan.steps if s.step_id == "revision.evaluate")
    binding = json.loads((wr / "authoring_binding.json").read_bytes())
    reservation = service.parse_decision(
        service.contained(root, binding["reservation"]).read_bytes()
    )
    if (root / f"authoring_policy/results/{reservation.sequence:04d}.json").exists():
        raise ValueError("native checkpoint original reservation is closed")
    attempts = sorted((wr / "attempts/revision.evaluate").glob("*.json"))
    if set((wr / "attempts").rglob("*.json")) != set(attempts):
        raise ValueError("native checkpoint contains other host attempts")
    records = [WorkflowAttempt.model_validate_json(p.read_bytes()) for p in attempts]
    failed = [p for p, a in zip(attempts, records, strict=True) if a.status == "failed"]
    if len(failed) != 2 or len(attempts) not in ({2, 3} if allow_running_attempt else {2}):
        raise ValueError("native checkpoint evaluate attempts are ambiguous")
    for attempt in records:
        if attempt.status != "failed" and (
            not allow_running_attempt
            or attempt.status != "running"
            or not attempt.attempt_id.startswith("attempt-0003-")
            or attempt.outputs
            or attempt.workflow_id != workflow_id
            or attempt.plan_sha256 != sha256_file(wr / "plan.json")
        ):
            raise ValueError("native checkpoint requires exactly the third running attempt")
    proof = {key: _artifact(root, trial / relative) for key, relative in TRIAL_ARTIFACTS.items()}
    proof.update(
        {
            key: _artifact(root, path)
            for key, path in dict(
                state=wr / "state.json",
                plan=wr / "plan.json",
                request=wr / "request.json",
                binding=wr / "authoring_binding.json",
                reservation=service.contained(root, binding["reservation"]),
                first_failed_attempt=failed[0],
                failed_attempt=failed[1],
                canonical=root / "analysis/scene_spec.json",
                revision_plan=service.contained(root, step.parameters["revision_plan_path"]),
                epoch=service.contained(root, reservation.epoch.path),
            ).items()
        }
    )
    validate_recorded_native_stage_checkpoint(
        root, proof, workflow_id=workflow_id, trial_id=trial_id
    )
    return dict(
        schema_version="0.1.0",
        workflow_id=workflow_id,
        trial_id=trial_id,
        completed_native_calls=6,
        additional_topology_inspections=1,
        prepaid_remaining_native_calls=10,
        refund_granted=False,
        human_approval=False,
        **proof,
    )


def _active_repair(root, workflow_id):
    """Require the exact explicit post-native source transition and scoped operation."""
    from ..authoring_policy.detail_epoch_native_checkpoint import validated_native_stage_repair
    from ..authoring_policy.detail_epoch_runtime import active_context

    current = active_context(root)
    if (
        current is None
        or not current.validated
        or current.model.schema_version != "0.5.0"
        or current.role != "structural_detail"
        or current.workflow_id != workflow_id
    ):
        raise ValueError("native-stage recovery requires exact active structural context")
    repair = validated_native_stage_repair(root, current.model, workflow_id)
    return current, repair


def _permit(root, workflow_id):
    """Use a separate post-native permit, never the consumed pre-native mechanism."""
    return service.contained(
        root, f"workflows/{workflow_id}/authoring_recovery/native_stage_evaluate.json"
    )


def prepare_native_stage_retry(root, workflow_root, step, fingerprint):
    """Permit exactly third-attempt stage reuse with no native build or budget reset."""
    from ..authoring_policy.detail_epoch_native_checkpoint import native_stage_path
    from ..authoring_policy.detail_epoch_runtime import active_context

    current = active_context(root)
    if (
        current is None
        or current.model.schema_version != "0.5.0"
        or step.step_id != "revision.evaluate"
        or step.tool_name != "evaluate_candidate_revision"
        or not (root / native_stage_path(current.model)).is_file()
    ):
        return False
    _, repair = _active_repair(root, workflow_root.name)
    proof = validate_native_stage_checkpoint(root, workflow_root.name, repair.trial_id)
    state = WorkflowState.model_validate_json(
        service.contained(root, proof["state"]["path"]).read_bytes()
    )
    if (
        next(s for s in state.steps if s.step_id == "revision.evaluate").input_fingerprint
        != fingerprint
    ):
        raise ValueError("native-stage resume fingerprint changed")
    destination = _permit(root, workflow_root.name)
    if destination.with_name("native_stage_evaluate_started.json").exists():
        raise ValueError("native-stage permit already consumed")
    service.publish(
        destination,
        dict(
            schema_version="0.1.0",
            proof=proof,
            source_repair=_artifact(root, root / native_stage_path(current.model)),
            expected_attempt_ordinal=3,
            additional_native_calls=1,
            refund_granted=False,
            human_approval=False,
        ),
    )
    return True


def resume_native_stage(root, workflow_id, trial_id, fingerprint):
    """Inspect saved candidate topology once and reuse all six immutable build outputs."""
    from ..authoring_policy.detail_epoch_native_checkpoint import (
        native_stage_path,
        reserve_topology_reinspection,
    )
    from ..blender_runner import run_blender
    from .quality_candidate import verify_quality_inventory

    current, repair = _active_repair(root, workflow_id)
    if repair.trial_id != trial_id:
        raise ValueError("native-stage recovery selected another trial")
    proof = validate_native_stage_checkpoint(
        root, workflow_id, trial_id, allow_running_attempt=True
    )
    state = WorkflowState.model_validate_json(
        service.contained(root, proof["state"]["path"]).read_bytes()
    )
    if (
        next(s for s in state.steps if s.step_id == "revision.evaluate").input_fingerprint
        != fingerprint
    ):
        raise ValueError("native-stage recovery input fingerprint changed")
    permit = _permit(root, workflow_id)
    expected = dict(
        schema_version="0.1.0",
        proof=proof,
        source_repair=_artifact(root, root / native_stage_path(current.model)),
        expected_attempt_ordinal=3,
        additional_native_calls=1,
        refund_granted=False,
        human_approval=False,
    )
    alias_permit = permit.with_name("native_stage_alias_evaluate.json")
    if alias_permit.exists():
        from .native_alias_recovery import alias_permit_payload

        permit = alias_permit
        expected = alias_permit_payload(root, workflow_id, trial_id, allow_running_attempt=True)
    if json.loads(permit.read_bytes()) != expected:
        raise ValueError("native-stage permit changed")
    running = []
    for p in (root / f"workflows/{workflow_id}/attempts/revision.evaluate").glob("*.json"):
        if WorkflowAttempt.model_validate_json(p.read_bytes()).status == "running":
            running.append(p)
    if len(running) != 1:
        raise ValueError("native-stage recovery requires its recorded third running attempt")
    marker = permit.with_name("native_stage_evaluate_started.json")
    if marker.exists():
        raise ValueError("native-stage recovery already consumed")
    decision = reserve_topology_reinspection(root, current.model, workflow_id)
    service.publish(
        marker,
        dict(
            schema_version="0.1.0",
            permit=_artifact(root, permit),
            attempt=_artifact(root, running[0]),
            reservation=_artifact(
                root, root / f"authoring_policy/decisions/{decision.sequence:04d}.json"
            ),
            human_approval=False,
        ),
    )
    trial = root / f"qa/candidate_reviews/{trial_id}"
    blend = service.contained(root, proof["candidate_blend"]["path"])
    output = trial / "candidate/build/topology_inventory.json"
    receipt = trial / "candidate/build/topology_reinspection.json"
    if output.exists() or receipt.exists():
        raise ValueError("native-stage inspection outputs already exist")
    scope = validate_recorded_native_stage_checkpoint(
        root, proof, workflow_id=workflow_id, trial_id=trial_id
    )
    command = ["--output", str(output), "--include-topology"]
    try:
        result = run_blender("inspect_scene.py", command, blend_file=blend)
        if result.returncode != 0 or sha256_file(blend) != proof["candidate_blend"]["sha256"]:
            raise ValueError("native topology inspection failed or changed its source blend")
        inventory = json.loads(output.read_bytes())
        script = Path(__file__).parents[1] / "blender_scripts/inspect_scene.py"
        expected_metadata = dict(
            schema_version="0.1.0",
            scope="all_generated_meshes_authored_and_evaluated",
            source_blend_sha256=sha256_file(blend),
            inspector_sha256=sha256_file(script),
            scene_modified_or_saved=False,
        )
        if inventory.get("topology_inspection") != expected_metadata:
            raise ValueError("native topology evidence lacks actual source/script identity")
        original = json.loads(
            service.contained(root, proof["candidate_inventory"]["path"]).read_bytes()
        )
        stripped = json.loads(json.dumps(inventory))
        stripped.pop("topology_inspection", None)
        for obj in stripped["objects"]:
            obj.pop("polygon_topology", None)
        if stripped != original:
            raise ValueError("native reinspection changed non-topology inventory evidence")
        verify_quality_inventory(
            scope, output, service.contained(root, proof["candidate_validation"]["path"])
        )
        service.publish(
            receipt,
            dict(
                schema_version="0.1.0",
                status="succeeded",
                checkpoint=_artifact(root, root / native_stage_path(current.model)),
                source_blend=proof["candidate_blend"],
                prior_inventory=proof["candidate_inventory"],
                inventory=_artifact(root, output),
                inspector_sha256=sha256_file(script),
                command=command,
                additional_native_calls=1,
                reused_completed_native_calls=6,
                human_approval=False,
            ),
        )
    except Exception as exc:
        if not receipt.exists():
            service.publish(
                receipt,
                dict(
                    schema_version="0.1.0",
                    status="failed",
                    source_blend=proof["candidate_blend"],
                    error=f"{type(exc).__name__}: {exc}",
                    additional_native_calls=1,
                    human_approval=False,
                ),
            )
        service.close(root, decision, outcome="failed", result_sha256=sha256_file(receipt))
        raise
    service.close(root, decision, outcome="succeeded", result_sha256=sha256_file(receipt))
    return dict(
        proof=proof,
        candidate_inventory=output,
        baseline_blend=service.contained(root, proof["baseline_blend"]["path"]),
        baseline_inventory=service.contained(root, proof["baseline_inventory"]["path"]),
        baseline_validation=service.contained(root, proof["baseline_validation"]["path"]),
        candidate_blend=blend,
        candidate_validation=service.contained(root, proof["candidate_validation"]["path"]),
    )
