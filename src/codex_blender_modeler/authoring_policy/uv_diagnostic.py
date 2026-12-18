"""One exact read-only evaluated-UV diagnostic, with a separate nonrefundable native ledger cost."""

import json
from typing import Literal

from pydantic import Field

from . import service
from .epoch_history import EpochHistoryV01, validate_epoch_history
from .models import (
    AuthoringArtifactV01,
    AuthoringCostV01,
    AuthoringPolicyDecisionV01,
    Digest,
    StrictModel,
)
from .supplement import SupplementSourceValidationV01

SCRIPT = "diagnose_evaluated_uv_readonly.py"
COST = AuthoringCostV01(inventory=1, native_calls=1)


class EvaluatedUVDiagnosticContractV01(StrictModel):
    """One-shot inspection without model mutation, rendering, delivery or retry authority."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    kind: Literal["evaluated_uv_diagnostic_contract"] = "evaluated_uv_diagnostic_contract"
    diagnostic_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,79}$")
    job_id: str
    original_request: str = Field(min_length=1)
    mandate: AuthoringArtifactV01
    reference: AuthoringArtifactV01
    parent_epoch: AuthoringArtifactV01
    parent_workflow_id: str
    parent_paid_sequence: int = Field(gt=0)
    history: EpochHistoryV01
    proof: dict[str, AuthoringArtifactV01]
    source_before: Digest
    source_after: Digest
    source_validation: AuthoringArtifactV01
    script_sha256: Digest
    targets: list[str] = Field(min_length=1, max_length=32)
    native_calls: Literal[1] = 1
    inventory_calls: Literal[1] = 1
    retries: Literal[0] = 0
    render_allowed: Literal[False] = False
    save_blend_allowed: Literal[False] = False
    human_approval: Literal[False] = False
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"


class EvaluatedUVDiagnosticDecisionV08(AuthoringPolicyDecisionV01):
    """Charge an independent diagnostic without disguising it as a revision or free inspection."""

    schema_version: Literal["0.8.0"] = "0.8.0"
    authority_kind: Literal["request_authorized_host_policy"] = "request_authorized_host_policy"
    action: Literal["inspect_evaluated_uv"] = "inspect_evaluated_uv"
    diagnostic_contract: AuthoringArtifactV01


def base_path(contract):
    """Keep the exact single-use diagnostic and its snapshots separate from epoch authority."""
    return f"authoring_policy/uv_diagnostics/{contract.diagnostic_id}"


def _snapshot_ref(contract, ref):
    """Retain source bytes after later authorized asset revisions supersede canonical outputs."""
    return AuthoringArtifactV01(
        path=f"{base_path(contract)}/history/{ref.sha256}.blob", sha256=ref.sha256
    )


def validate_contract(root, contract, *, live=False):
    """Verify completed material work, tested source and preserved predecessor history."""
    from ..config import get_settings
    from ..orchestration.models import WorkflowState
    from .detail_epoch import parse_detail_epoch
    from .detail_epoch_source_repair import effective_source
    from .models import AuthoringMandateV01
    from .postpromotion_reconciliation import _completed_success_result_matches

    def read(ref):
        """Use immutable snapshots except during exact current admission."""
        return service.verify_artifact(
            root, ref if live else _snapshot_ref(contract, ref)
        ).read_bytes()

    raw = contract.history.model_dump(mode="json")
    if not live:
        raw["files"] = {
            name: _snapshot_ref(contract, ref).model_dump(mode="json")
            for name, ref in contract.history.files.items()
        }
    items = validate_epoch_history(root, EpochHistoryV01.model_validate(raw))
    mandate = AuthoringMandateV01.model_validate_json(read(contract.mandate))
    parent = parse_detail_epoch(read(contract.parent_epoch))
    expected = {
        "blend",
        "scene",
        "model",
        "material",
        "request",
        "plan",
        "state",
        "paid",
        "result",
        "qa_review",
        "uv_inventory",
    }
    if set(contract.proof) != expected:
        raise service.AuthoringBoundaryError("UV diagnostic proof closure differs")
    data = {key: json.loads(read(ref)) for key, ref in contract.proof.items() if key != "blend"}
    paid = service.parse_decision(read(contract.proof["paid"]))
    state = WorkflowState.model_validate(data["state"])
    p = contract.proof
    owner = contract.parent_workflow_id
    expected_paths = {
        "blend": "blender/scene.blend",
        "scene": "analysis/scene_spec.json",
        "model": "analysis/modeling_plan.json",
        "material": "analysis/material_plan.json",
        "request": f"workflows/{owner}/request.json",
        "plan": f"workflows/{owner}/plan.json",
        "state": f"workflows/{owner}/state.json",
        "paid": f"authoring_policy/decisions/{contract.parent_paid_sequence:04d}.json",
        "result": f"authoring_policy/results/{contract.parent_paid_sequence:04d}.json",
        "qa_review": f"workflows/{owner}/artifacts/authoring/qa_review.json",
        "uv_inventory": "reports/material_validation.json",
    }
    if (
        contract.job_id != root.name
        or contract.history.job_id != root.name
        or contract.original_request != mandate.request
        or contract.reference != mandate.reference
        or contract.mandate.sha256 != service.sha256_file(root / "authoring_policy/mandate.json")
        or parent.mandate != contract.mandate
        or parent.reference != contract.reference
        or contract.source_before != effective_source(root, parent)
        or contract.source_after == contract.source_before
        or len(set(contract.targets)) != len(contract.targets)
        or any(p[key].path != path for key, path in expected_paths.items())
        or paid.schema_version != "0.6.0"
        or paid.action != "revise_local_material"
        or paid.operation_id != owner
        or paid.sequence != contract.parent_paid_sequence
        or paid.epoch != contract.parent_epoch
        or paid.source_sha256 != contract.source_before
        or not items
        or items[-1] != paid
        or state.workflow_id != owner
        or state.job_id != root.name
        or state.status != "completed"
        or state.plan_sha256 != p["plan"].sha256
        or data["plan"].get("request_sha256") != p["request"].sha256
        or data["request"].get("intent_hint") != "material_authoring"
        or data["result"].get("outcome") != "succeeded"
        or data["result"].get("decision_sha256") != p["paid"].sha256
        or not _completed_success_result_matches(state, data["result"].get("result_sha256"))
        or data["qa_review"].get("scene_sha256") != p["scene"].sha256
        or not data["qa_review"].get("findings")
    ):
        raise service.AuthoringBoundaryError("UV diagnostic completed predecessor/source differs")
    inventory = {item["object_id"]: item for item in data["uv_inventory"]["objects"]}
    if any(
        inventory.get(target, {}).get("degenerate_uv_triangles", 0) <= 0
        for target in contract.targets
    ):
        raise service.AuthoringBoundaryError(
            "UV diagnostic targets lack actual evaluated UV defects"
        )
    ids = {item["id"] for item in data["scene"]["objects"]}
    if not set(contract.targets) <= ids:
        raise service.AuthoringBoundaryError("UV diagnostic target is outside current scene")
    validation = SupplementSourceValidationV01.model_validate_json(
        service.verify_artifact(root, contract.source_validation).read_bytes()
    )
    if (validation.source_before, validation.source_after) != (
        contract.source_before,
        contract.source_after,
    ):
        raise service.AuthoringBoundaryError("UV diagnostic tested source differs")
    for ref in validation.evidence:
        service.verify_artifact(root, ref)
    if live:
        if (
            len(list((root / "authoring_policy/decisions").glob("*.json")))
            != contract.history.ledger_sequence
        ):
            raise service.AuthoringBoundaryError("UV diagnostic live predecessor advanced")
        script = get_settings().repo_root / "src/codex_blender_modeler/blender_scripts" / SCRIPT
        if (
            service.source_digest() != contract.source_after
            or service.sha256_file(script) != contract.script_sha256
        ):
            raise service.AuthoringBoundaryError("UV diagnostic runtime/script differs")
    return contract


def validate_decision(root, decision):
    """Recognize only the single contract-bound native1 reservation; never a replenished role."""
    contract = EvaluatedUVDiagnosticContractV01.model_validate_json(
        service.verify_artifact(root, decision.diagnostic_contract).read_bytes()
    )
    validate_contract(root, contract)
    if (
        decision.sequence != contract.history.ledger_sequence + 1
        or decision.previous_sha256 != contract.history.ledger_head_sha256
        or decision.job_id != contract.job_id
        or decision.mandate_sha256 != contract.mandate.sha256
        or decision.source_sha256 != contract.source_after
        or decision.target_sha256 != decision.diagnostic_contract.sha256
        or decision.diagnostic_contract.path != base_path(contract) + "/contract.json"
        or decision.operation_id != "uv-diagnostic-" + contract.diagnostic_id
        or decision.current_source_sha256 != contract.proof["scene"].sha256
        or decision.cost != COST
        or decision.strategy_switch
    ):
        raise service.AuthoringBoundaryError("UV diagnostic reservation exceeds exact contract")
    return contract


def reserve_diagnostic(root, contract):
    """Publish snapshots and one exact paid reservation under the existing host lock."""
    from ..blender_artifacts import publish_bytes_create_once
    from ..orchestration.locks import _lock_transition_guard

    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        destination = root / base_path(contract) / "contract.json"
        if destination.exists():
            if (
                EvaluatedUVDiagnosticContractV01.model_validate_json(destination.read_bytes())
                != contract
            ):
                raise service.AuthoringBoundaryError("different diagnostic contract already exists")
            decision_path = (
                root / f"authoring_policy/decisions/{contract.history.ledger_sequence + 1:04d}.json"
            )
            if decision_path.exists():
                decision = service.parse_decision(decision_path.read_bytes())
                validate_decision(root, decision)
                return decision
        validate_contract(root, contract, live=True)
        # Same parent/reference inspection cannot be renamed to mint another free retry.
        for path in (root / "authoring_policy/uv_diagnostics").glob("*/contract.json"):
            if path == destination:
                continue
            previous = EvaluatedUVDiagnosticContractV01.model_validate_json(path.read_bytes())
            if (
                previous.proof["blend"].sha256 == contract.proof["blend"].sha256
                and previous.parent_workflow_id == contract.parent_workflow_id
            ):
                raise service.AuthoringBoundaryError(
                    "diagnostic for this completed asset already reserved"
                )
        for ref in [
            *contract.history.files.values(),
            *contract.proof.values(),
            contract.mandate,
            contract.reference,
            contract.parent_epoch,
        ]:
            snapshot = _snapshot_ref(contract, ref)
            publish_bytes_create_once(
                root / snapshot.path, service.verify_artifact(root, ref).read_bytes()
            )
        service.publish(destination, contract)
        ref = service.artifact(root, destination)
        decision = EvaluatedUVDiagnosticDecisionV08(
            job_id=root.name,
            mandate_sha256=contract.mandate.sha256,
            source_sha256=contract.source_after,
            sequence=contract.history.ledger_sequence + 1,
            previous_sha256=contract.history.ledger_head_sha256,
            operation_id="uv-diagnostic-" + contract.diagnostic_id,
            target_sha256=ref.sha256,
            current_source_sha256=contract.proof["scene"].sha256,
            reason="One exact read-only evaluated UV diagnostic; no save/render or retry.",
            cost=COST,
            created_at=service.now(),
            diagnostic_contract=ref,
        )
        service.publish(root / f"authoring_policy/decisions/{decision.sequence:04d}.json", decision)
        return decision


def run_diagnostic(root, contract):
    """Consume once before fixed Blender inspection; preserve failed cost and never replay it."""
    from ..blender_runner import run_blender
    from ..orchestration.locks import _lock_transition_guard

    decision = reserve_diagnostic(root, contract)
    folder = root / base_path(contract)
    with _lock_transition_guard(root / "authoring_policy/reservation.lock"):
        if (folder / "started.json").exists():
            raise service.AuthoringBoundaryError(
                "diagnostic already started; inspect outcome, never replay"
            )
        if service.source_digest() != contract.source_after:
            raise service.AuthoringBoundaryError("diagnostic source changed before execution")
        for ref in contract.proof.values():
            service.verify_artifact(root, ref)
        service.publish(
            folder / "started.json",
            dict(
                decision=service.artifact(
                    root, root / f"authoring_policy/decisions/{decision.sequence:04d}.json"
                ).model_dump(mode="json"),
                started_at=service.now(),
                native_reserved=1,
            ),
        )
    output = folder / "report.json"
    try:
        result = run_blender(
            SCRIPT,
            [
                "--expected-blend-sha",
                contract.proof["blend"].sha256,
                "--output",
                str(output),
                "--targets-json",
                json.dumps(contract.targets),
            ],
            blend_file=root / contract.proof["blend"].path,
            disable_autoexec=True,
        )
        service.publish(
            folder / "native_log.json",
            dict(stdout=result.stdout, stderr=result.stderr, returncode=result.returncode),
        )
        for ref in contract.proof.values():
            service.verify_artifact(root, ref)
        report = json.loads(output.read_bytes())
        if (
            report.get("blend_sha256") != contract.proof["blend"].sha256
            or report.get("blender_version") != "5.0.1"
            or report.get("saved_blend") is not False
            or report.get("rendered") is not False
            or report.get("input_sha_unchanged") is not True
            or set(report.get("objects", {})) != set(contract.targets)
        ):
            raise service.AuthoringBoundaryError("diagnostic output identity differs")
        service.close(
            root, decision, outcome="succeeded", result_sha256=service.sha256_file(output)
        )
    except Exception as exc:
        failure = folder / "failure.json"
        service.publish(
            failure, dict(error_type=type(exc).__name__, error=str(exc), native_calls_reserved=1)
        )
        service.close(root, decision, outcome="failed", result_sha256=service.sha256_file(failure))
        raise
    return service.artifact(root, output)


def diagnostic_parent_completion(root, owner, parent_ref, state, digest):
    """Preserve paid completion despite later diagnostic display-usage changes."""
    from ..orchestration.models import WorkflowState
    from .postpromotion_reconciliation import _completed_success_result_matches

    matches = []
    for path in (root / "authoring_policy/decisions").glob("*.json"):
        item = service.parse_decision(path.read_bytes())
        if item.schema_version != "0.8.0":
            continue
        contract = validate_decision(root, item)
        if contract.parent_epoch == parent_ref and contract.parent_workflow_id == owner:
            matches.append(contract)
    return len(matches) == 1 and _completed_success_result_matches(
        WorkflowState.model_validate(state), digest
    )
