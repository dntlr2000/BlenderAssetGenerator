"""Append-only runtime repair at an exact completed material-host checkpoint."""

import json
from datetime import datetime
from typing import Literal

from . import service
from .models import AuthoringArtifactV01, Digest, StrictModel
from .supplement import SupplementSourceValidationV01


class MaterialSourceRepairV01(StrictModel):
    """Preserve paid work and source history while binding tested host validation repairs."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    kind: Literal["material_host_checkpoint_source_repair"] = (
        "material_host_checkpoint_source_repair"
    )
    proposal: AuthoringArtifactV01
    activation: AuthoringArtifactV01
    workflow_id: str
    source_before: Digest
    source_after: Digest
    source_validation: AuthoringArtifactV01
    ledger_sequence: int
    ledger: dict[str, AuthoringArtifactV01]
    proof: dict[str, AuthoringArtifactV01]
    native_executed: Literal[False] = False
    additional_budget: Literal[0] = 0
    human_approval: Literal[False] = False
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    reason: str
    recorded_at: str


class MaterialSourceRepairV02(MaterialSourceRepairV01):
    """Bind a pre-swatch integrity block after successful native build/inspect, without replay."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    checkpoint: Literal["material_swatches_before_attempt"] = "material_swatches_before_attempt"
    blocked_error: Literal[
        "AuthoringBoundaryError: stale authoring evidence: reports/material_validation.json"
    ] = "AuthoringBoundaryError: stale authoring evidence: reports/material_validation.json"


def parse_material_source_repair(payload):
    """Dispatch exact version without migrating or relaxing historical V01 semantics."""
    raw = json.loads(payload) if isinstance(payload, (str, bytes)) else payload
    version = raw.get("schema_version")
    if version == "0.1.0":
        return MaterialSourceRepairV01.model_validate(raw)
    if version == "0.2.0":
        return MaterialSourceRepairV02.model_validate(raw)
    raise service.AuthoringBoundaryError("unknown material source repair version")


def _checkpoint_steps(item, state):
    """Validate distinct swatch-approved and pre-attempt blocked checkpoints, never recategorize."""
    expected = {
        "geometry.prerequisite",
        "material.uv_inventory",
        "material.scaffold",
        "material.author",
        "material.promote",
        "material.contract_validate",
        "material.fidelity",
        "material.build",
        "material.inspect",
    }
    if item.schema_version == "0.1.0":
        expected |= {"material.swatches", "material.report"}
        valid = (
            state.status == "waiting_for_approval"
            and state.current_step_id == "material.approval"
            and state.waiting_gate == "material_swatches"
            and all(
                s.status in {"complete", "pending", "ready", "waiting_for_approval"}
                for s in state.steps
            )
        )
    elif item.schema_version == "0.2.0":
        blocked = [s for s in state.steps if s.step_id == "material.swatches"]
        valid = (
            state.status == "blocked"
            and state.reason_code == "host_failure"
            and state.current_step_id == "material.swatches"
            and state.waiting_gate is None
            and len(blocked) == 1
            and blocked[0].status == "blocked"
            and blocked[0].reason_code == "host_failure"
            and blocked[0].error == item.blocked_error
            and blocked[0].attempt_count == 0
            and blocked[0].started_at is None
            and blocked[0].completed_at is None
            and blocked[0].completion_fingerprint is None
            and all(a.sha256 is None for a in blocked[0].artifacts)
            and all(
                s.attempt_count == 0
                and s.completion_fingerprint is None
                and s.status
                in ({"blocked"} if s.step_id == "material.swatches" else {"pending", "ready"})
                for s in state.steps
                if s.step_id not in expected
            )
        )
    else:
        valid = False
    if not valid or {s.step_id for s in state.steps if s.status == "complete"} != expected:
        raise service.AuthoringBoundaryError("material source repair host checkpoint steps differ")
    return expected


def repair_path(model):
    """Use a separate one-time companion without replacing prior source evidence."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/material_source_repair.json"


def archive_base(model):
    """Keep checkpoint bytes immutable even when the workflow later progresses."""
    return f"authoring_policy/detail_epochs/{model.epoch_id}/material_source_repair_history"


def load_repair(root, model):
    """Load only the explicitly published typed companion, never infer one."""
    path = root / repair_path(model)
    return parse_material_source_repair(path.read_bytes()) if path.exists() else None


def _read(root, model, ref, live):
    """Rehash live bytes for admission or exact archived bytes for historical validation."""
    target = (
        ref
        if live
        else AuthoringArtifactV01(
            path=f"{archive_base(model)}/{ref.sha256}.blob", sha256=ref.sha256
        )
    )
    return service.verify_artifact(root, target).read_bytes()


def validate_material_source_repair(root, model, item, *, live=False):
    """Validate the exact paid material checkpoint without granting new work or replay."""
    from ..orchestration.models import WorkflowAttempt, WorkflowPlan, WorkflowRequest, WorkflowState
    from ..orchestration.service import _artifact_digest, _artifact_fingerprint
    from .detail_epoch_runtime import epoch_paths
    from .detail_epoch_source_repair import base_decision_source, base_effective_source

    def fail(message):
        """Fail closed with a specific material-source-boundary message."""
        raise service.AuthoringBoundaryError("material source repair " + message)

    if (
        item.proposal != service.artifact(root, root / epoch_paths(model)[0])
        or item.activation != service.artifact(root, root / epoch_paths(model)[1])
        or item.source_before != base_effective_source(root, model)
        or item.source_before == item.source_after
        or not item.reason.strip()
        or datetime.fromisoformat(item.recorded_at).tzinfo is None
    ):
        fail("identity/source differs")
    proof = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, item.source_validation).read_bytes()
    )
    if (proof.source_before, proof.source_after) != (item.source_before, item.source_after):
        fail("source validation differs")
    for ref in proof.evidence:
        service.verify_artifact(root, ref)
    required = {"request", "plan", "state", "binding", "scene", "model", "paid"}
    if not required <= item.proof.keys():
        fail("checkpoint proof missing")
    data = {name: _read(root, model, ref, live) for name, ref in item.proof.items()}
    ledger = {name: _read(root, model, ref, live) for name, ref in item.ledger.items()}
    previous = None
    for sequence in range(1, item.ledger_sequence + 1):
        name = f"authoring_policy/decisions/{sequence:04d}.json"
        if name not in ledger or item.ledger[name].path != name:
            fail("ledger prefix incomplete")
        decision = json.loads(ledger[name])
        if decision.get("sequence") != sequence or decision.get("previous_sha256") != previous:
            fail("ledger chain differs")
        previous = item.ledger[name].sha256
    if any(
        name.startswith("authoring_policy/decisions/")
        and int(name.rsplit("/", 1)[1][:-5]) > item.ledger_sequence
        for name in ledger
    ):
        fail("ledger suffix outside checkpoint")
    paid = service.parse_decision(data["paid"])
    request = WorkflowRequest.model_validate_json(data["request"])
    plan = WorkflowPlan.model_validate_json(data["plan"])
    state = WorkflowState.model_validate_json(data["state"])
    binding = json.loads(data["binding"])
    folder = f"workflows/{item.workflow_id}"
    expected_paths = dict(
        request=f"{folder}/request.json",
        plan=f"{folder}/plan.json",
        state=f"{folder}/state.json",
        binding=f"{folder}/authoring_binding.json",
        scene="analysis/scene_spec.json",
        model="analysis/modeling_plan.json",
        paid=f"authoring_policy/decisions/{paid.sequence:04d}.json",
    )
    if any(item.proof[k].path != v for k, v in expected_paths.items()):
        fail("proof paths differ")
    if (
        paid.job_id != root.name
        or paid.sequence != item.ledger_sequence
        or paid.action != "revise_local_material"
        or paid.operation_id != item.workflow_id
        or paid.epoch != item.proposal
        or paid.epoch_role != "material"
        or paid.source_sha256 != base_decision_source(root, model, paid.sequence)
        or paid.source_sha256 != item.source_before
        or item.proof["paid"] != item.ledger.get(expected_paths["paid"])
        or f"authoring_policy/results/{paid.sequence:04d}.json" in ledger
        or binding.get("reservation") != expected_paths["paid"]
        or binding.get("reservation_sha256") != item.proof["paid"].sha256
        or request.workflow_id != item.workflow_id
        or request.job_id != root.name
        or request.authoring_detail_epoch is None
        or request.authoring_detail_epoch.sha256 != item.proposal.sha256
        or request.requested_scope != "material_only"
        or plan.workflow_id != item.workflow_id
        or plan.job_id != root.name
        or plan.intent != "material_authoring"
        or plan.request_sha256 != item.proof["request"].sha256
        or paid.target_sha256 != item.proof["plan"].sha256
        or state.workflow_id != item.workflow_id
        or state.job_id != root.name
        or state.plan_sha256 != item.proof["plan"].sha256
        or state.request_sha256 != item.proof["request"].sha256
        or paid.current_source_sha256 != item.proof["scene"].sha256
    ):
        fail("paid workflow/checkpoint differs")
    service.verify_artifact(root, request.authoring_detail_epoch)
    expected = _checkpoint_steps(item, state)
    attempts = [
        WorkflowAttempt.model_validate_json(value)
        for key, value in data.items()
        if key.startswith("attempt:")
    ]
    host_steps = {
        s.step_id: s for s in plan.steps if s.step_id in expected and s.execution_mode == "host"
    }
    if len(attempts) != len(host_steps) or {a.step_id for a in attempts} != host_steps.keys():
        fail("successful host attempts missing")
    for attempt in attempts:
        if (
            attempt.status != "succeeded"
            or attempt.workflow_id != item.workflow_id
            or attempt.job_id != root.name
            or attempt.plan_sha256 != item.proof["plan"].sha256
            or attempt.output_fingerprint != _artifact_fingerprint(attempt.outputs)
        ):
            fail("attempt identity/fingerprint differs")
        ref = item.proof["attempt:" + attempt.step_id]
        if not ref.path.startswith(f"{folder}/attempts/{attempt.step_id}/"):
            fail("attempt path differs")
        step_state = next(s for s in state.steps if s.step_id == attempt.step_id)
        if (
            step_state.attempt_count != 1
            or step_state.input_fingerprint != attempt.input_fingerprint
        ):
            fail("checkpoint retry is not supported")
        for output in attempt.outputs:
            if output.sha256 is None or output.integrity != "valid":
                fail("output incomplete")
            requirements = [
                r
                for r in host_steps[attempt.step_id].outputs
                if r.artifact_id == output.artifact_id and r.path == output.path
            ]
            if len(requirements) != 1:
                fail("attempt output not declared")
            path = service.contained(root, output.path)
            if _artifact_digest(path) != output.sha256:
                fail("attempt output bytes differ")
    if item.schema_version == "0.2.0":
        if {s.step_id for s in state.steps} != {s.step_id for s in plan.steps}:
            fail("pre-swatch planned step set differs")
        if item.proof["model"].sha256 != model.retained_modeling_plan.sha256:
            fail("pre-swatch retained modeling identity differs")
        required_native = {
            "current_blend": ("material.build", "blender/scene.blend"),
            "current_inventory": ("material.build", "reports/scene_inventory.json"),
            "current_material_report": ("material.inspect", "reports/material_validation.json"),
            "current_material_plan": ("material.promote", "analysis/material_plan.json"),
        }
        for key, (step_id, name) in required_native.items():
            if key not in item.proof or item.proof[key].path != name:
                fail("pre-swatch native output proof missing")
            declarations = [
                r
                for r in host_steps[step_id].outputs
                if r.source_path == name and r.lifecycle == "workflow_snapshot"
            ]
            if len(declarations) != 1:
                fail("pre-swatch native output declaration differs")
            attempt = next(a for a in attempts if a.step_id == step_id)
            outputs = [
                o
                for o in attempt.outputs
                if o.path == declarations[0].path and o.artifact_id == declarations[0].artifact_id
            ]
            if len(outputs) != 1 or outputs[0].sha256 != item.proof[key].sha256:
                fail("pre-swatch native canonical/snapshot differs")
        native = json.loads(data["current_material_report"])
        if (
            native.get("ok") is not True
            or native.get("errors") != []
            or native.get("job_id") != root.name
            or native.get("blender_version") != "5.0.1"
        ):
            fail("pre-swatch native inspection was not successful")
        if live:
            if (root / f"authoring_policy/results/{paid.sequence:04d}.json").exists():
                fail("pre-swatch paid result already settled")
            actual_paths = {
                p.relative_to(root).as_posix()
                for p in (root / folder / "attempts").glob("*/*.json")
            }
            declared_paths = {
                ref.path for key, ref in item.proof.items() if key.startswith("attempt:")
            }
            if actual_paths != declared_paths:
                fail("pre-swatch undeclared live attempt exists")
            for step in state.steps:
                actual_attempts = list((root / folder / "attempts" / step.step_id).glob("*.json"))
                count = 1 if step.step_id in host_steps else 0
                if len(actual_attempts) != count:
                    fail("pre-swatch live attempt set differs")
    if live:
        if len(list((root / "authoring_policy/decisions").glob("*.json"))) != item.ledger_sequence:
            fail("live ledger advanced")
        if service.source_digest() != item.source_after:
            fail("runtime differs from tested source")
    return item.source_after


def append_material_source_repair(root, model, item):
    """Archive exact successful host evidence and append source binding with zero new budget."""
    from ..blender_artifacts import publish_bytes_create_once
    from ..orchestration.locks import _lock_transition_guard

    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        prior = load_repair(root, model)
        if prior is not None:
            if prior != item:
                raise service.AuthoringBoundaryError("different material source repair exists")
            validate_material_source_repair(root, model, prior)
            return service.artifact(root, root / repair_path(model))
        validate_material_source_repair(root, model, item, live=True)
        for ref in [*item.ledger.values(), *item.proof.values()]:
            destination = root / f"{archive_base(model)}/{ref.sha256}.blob"
            if destination.exists():
                service.verify_artifact(
                    root,
                    AuthoringArtifactV01(
                        path=destination.relative_to(root).as_posix(), sha256=ref.sha256
                    ),
                )
            else:
                publish_bytes_create_once(
                    destination, service.verify_artifact(root, ref).read_bytes()
                )
        validate_material_source_repair(root, model, item)
        service.publish(root / repair_path(model), item)
        return service.artifact(root, root / repair_path(model))
