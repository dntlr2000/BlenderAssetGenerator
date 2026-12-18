"""Read-only cumulative Standard history, including failed V05 epoch reservations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from ..blender_artifacts import sha256_file
from ..production.validation import ensure_contained_production_path
from . import service
from .history_validation_phase import history_memo, scoped_history_validation
from .models import (
    AuthoringArtifactV01,
    AuthoringMandateV01,
    AuthoringOperationResultV01,
    Digest,
    StrictModel,
)


class EpochHistoryV01(StrictModel):
    """Exact complete prefix, never a reset, refund or retroactive success declaration."""

    schema_version: Literal["0.1.0"] = "0.1.0"
    job_id: str
    files: dict[str, AuthoringArtifactV01] = Field(min_length=3)
    ledger_sequence: int = Field(ge=1)
    ledger_head_sha256: Digest
    reserved_usage: dict[str, int]
    prior_declared_consumption: dict[str, int]
    human_approval: Literal[False] = False

    @model_validator(mode="after")
    def exact_paths_and_counters(self):
        """Reject traversal and hidden negative or noninteger cumulative counters."""
        for name in self.files:
            if (
                name.startswith("/")
                or ":" in name
                or "\\" in name
                or any(part in {"", ".", ".."} for part in name.split("/"))
            ):
                raise ValueError("epoch history paths must be portable contained names")
        if any(
            type(v) is not int or v < 0
            for v in [*self.reserved_usage.values(), *self.prior_declared_consumption.values()]
        ):
            raise ValueError("epoch history counters cannot hide consumption")
        return self


def _references(value):
    """Identify job artifacts and explicitly typed repository artifacts separately."""
    if isinstance(value, dict):
        if isinstance(value.get("path"), str) and isinstance(value.get("sha256"), str):
            yield value
        for child in value.values():
            yield from _references(child)
    elif isinstance(value, list):
        for child in value:
            yield from _references(child)


def _opaque_evidence(value):
    """Only typed source-validation evidence may contain an opaque log despite a JSON suffix."""
    from pydantic import ValidationError

    from .supplement import SupplementSourceValidationV01

    try:
        proof = SupplementSourceValidationV01.model_validate(value)
    except ValidationError:
        return
    for artifact in proof.evidence:
        yield artifact.model_dump(mode="json")


def _promotion_output_snapshot(root, receipt_path, receipt, reference):
    """Resolve only an exact successful promotion attempt's declared immutable output."""
    if (
        not isinstance(receipt, dict)
        or receipt.get("promotion_kind") != "authoring_policy_promotion_v1"
        or receipt.get("job_id") != root.name
        or receipt.get("status") != "promoted"
        or receipt_path.name != "promotion_receipt.json"
    ):
        return None
    owner = receipt.get("workflow_id")
    plan_path = service.contained(root, f"workflows/{owner}/plan.json")
    plan = json.loads(plan_path.read_bytes())
    if plan.get("workflow_id") != owner or plan.get("job_id") != root.name:
        raise ValueError("historical promotion workflow identity differs")
    receipt_sha = sha256_file(receipt_path)
    receipt_name = receipt_path.relative_to(root).as_posix()
    matches = []
    for step in plan.get("steps", []):
        if step.get("tool_name") != "promote_candidate_revision":
            continue
        if step.get("parameters", {}).get("trial_id") != receipt.get("trial_id"):
            continue
        folder = service.contained(root, f"workflows/{owner}/attempts/{step['step_id']}")
        for path in folder.glob("*.json"):
            attempt = json.loads(path.read_bytes())
            outputs = attempt.get("outputs", [])
            if (
                attempt.get("status") != "succeeded"
                or attempt.get("workflow_id") != owner
                or attempt.get("step_id") != step["step_id"]
                or attempt.get("plan_sha256") != sha256_file(plan_path)
                or not any(
                    o.get("path") == receipt_name and o.get("sha256") == receipt_sha
                    for o in outputs
                )
            ):
                continue
            for output in outputs:
                if output.get("sha256") != reference["sha256"] or not output.get(
                    "path", ""
                ).startswith(f"workflows/{owner}/artifacts/"):
                    continue
                artifact_path = service.contained(root, output["path"])
                ensure_contained_production_path(root, artifact_path, must_exist=True)
                if sha256_file(artifact_path) != reference["sha256"]:
                    raise ValueError("historical promotion output changed")
                matches.append((artifact_path, path, plan_path))
    if len(matches) > 1:
        raise ValueError("historical promotion output has ambiguous successful attempts")
    return matches[0] if matches else None


def collect_epoch_history(repo: Path, root: Path) -> dict[str, Path]:
    """Collect authority closure without misreading embedded repo paths as job paths."""
    initial = {"authoring_policy/mandate.json", "input/reference.png", "analysis/scene_spec.json"}
    initial.update(
        p.relative_to(root).as_posix()
        for p in (root / "authoring_policy").rglob("*.json")
        if "/history/" not in p.relative_to(root).as_posix()
    )
    # Keep exact historical workflow projections but never resume them under new authority.
    initial.update(
        p.relative_to(root).as_posix() for p in (root / "workflows").glob("*/state.json")
    )
    pending = list(initial)
    found = {}
    opaque = set()
    opaque_hashes = set()
    deferred_logs = {}
    while pending:
        name = pending.pop()
        if name in found:
            continue
        path = service.contained(root, name)
        ensure_contained_production_path(root, path, must_exist=True)
        found[name] = path
        if path.suffix != ".json" or name.startswith("workflows/"):
            continue
        try:
            parsed = json.loads(path.read_bytes())
        except (ValueError, UnicodeDecodeError):
            if name.startswith("authoring_policy/") and "/history/" not in name:
                raise
            deferred_logs[name] = sha256_file(path)
            continue
        if (
            isinstance(parsed, dict)
            and parsed.get("kind") == "detail_epoch_completed_uv_source_repair"
        ):
            epoch_dir = Path(parsed["proposal"]["path"]).parent.as_posix()
            pending.extend(
                f"{epoch_dir}/source_checkpoint/history/{artifact['sha256']}.blob"
                for artifact in parsed["history"]["files"].values()
            )
        if (
            isinstance(parsed, dict)
            and parsed.get("kind") == "detail_epoch_pre_native_source_repair"
        ):
            from .detail_epoch_prenative_repair import DetailEpochSourceRepairV03

            repair = DetailEpochSourceRepairV03.model_validate(parsed)
            directory = Path(repair.proposal.path).parent.as_posix()
            refs = [
                *repair.history.files.values(),
                repair.canonical_scene,
                repair.revision_plan,
                *repair.pre_native_proof.values(),
            ]
            pending.extend(
                f"{directory}/pre_native_checkpoint/history/{ref.sha256}.blob" for ref in refs
            )
        if isinstance(parsed, dict) and parsed.get("kind") in {
            "postpromotion_source_amendment",
            "successful_promotion_source_amendment",
        }:
            from .postpromotion_reconciliation import (
                PostPromotionSourceAmendmentV01,
                SuccessPromotionSourceAmendmentV01,
            )

            cls = (
                SuccessPromotionSourceAmendmentV01
                if parsed["kind"] == "successful_promotion_source_amendment"
                else PostPromotionSourceAmendmentV01
            )
            terminal = cls.model_validate(parsed)
            directory = Path(terminal.proposal.path).parent.as_posix()
            pending.extend(
                f"{directory}/postpromotion_history/{ref.sha256}.blob"
                for ref in [*terminal.ledger.values(), *terminal.proof.values()]
            )
        if (
            isinstance(parsed, dict)
            and parsed.get("kind") == "material_host_checkpoint_source_repair"
        ):
            from .material_source_repair import parse_material_source_repair

            repair = parse_material_source_repair(parsed)
            directory = Path(repair.proposal.path).parent.as_posix()
            pending.extend(
                f"{directory}/material_source_repair_history/{ref.sha256}.blob"
                for ref in [*repair.ledger.values(), *repair.proof.values()]
            )
        if (
            isinstance(parsed, dict)
            and parsed.get("kind") == "material_prebinding_source_successor"
        ):
            from .prebinding_source_successor import (
                PrebindingSourceSuccessorV01,
                checkpoint_refs,
            )

            repair = PrebindingSourceSuccessorV01.model_validate(parsed)
            directory = Path(repair.proposal.path).parent.as_posix()
            pending.extend(
                f"{directory}/prebinding_source_history/{ref.sha256}.blob"
                for ref in checkpoint_refs(repair)
            )
        if isinstance(parsed, dict) and parsed.get("kind") == "native_alias_source_amendment":
            from .detail_epoch_native_amendment import NativeAliasSourceAmendmentV01

            amendment = NativeAliasSourceAmendmentV01.model_validate(parsed)
            directory = Path(amendment.proposal.path).parent.as_posix()
            pending.extend(
                f"{directory}/native_alias_checkpoint/history/{ref.sha256}.blob"
                for ref in [
                    *amendment.history.files.values(),
                    *amendment.alias_failure_proof.values(),
                ]
            )
        if (
            isinstance(parsed, dict)
            and parsed.get("kind") == "detail_epoch_native_stage_source_repair"
        ):
            from .detail_epoch_native_checkpoint import DetailEpochSourceRepairV04

            repair = DetailEpochSourceRepairV04.model_validate(parsed)
            directory = Path(repair.proposal.path).parent.as_posix()
            refs = [
                *repair.history.files.values(),
                repair.canonical_scene,
                *repair.stage_proof.values(),
            ]
            pending.extend(
                f"{directory}/native_stage_checkpoint/history/{ref.sha256}.blob" for ref in refs
            )
        if (
            isinstance(parsed, dict)
            and parsed.get("kind") == "standard_detail_epoch_proposal"
            and parsed.get("schema_version") in {"0.4.0", "0.5.0"}
            and name == f"authoring_policy/detail_epochs/{parsed.get('epoch_id')}/proposal.json"
        ):
            from .detail_epoch import parse_detail_epoch

            flat_model = parse_detail_epoch(path.read_bytes())
            pending.extend(
                f"authoring_policy/detail_epochs/{flat_model.epoch_id}/history/{artifact.sha256}.blob"
                for artifact in flat_model.history.files.values()
            )
        if isinstance(parsed, dict) and parsed.get("kind") == "evaluated_uv_diagnostic_contract":
            from .uv_diagnostic import EvaluatedUVDiagnosticContractV01, _snapshot_ref

            diagnostic = EvaluatedUVDiagnosticContractV01.model_validate(parsed)
            pending.extend(
                _snapshot_ref(diagnostic, ref).path
                for ref in [
                    *diagnostic.history.files.values(),
                    *diagnostic.proof.values(),
                    diagnostic.mandate,
                    diagnostic.reference,
                    diagnostic.parent_epoch,
                ]
            )
        for evidence in _opaque_evidence(parsed):
            opaque.add(evidence["path"])
            opaque_hashes.add(evidence["sha256"])
        for item in _references(parsed):
            repository_relative = {"kind", "byte_size", "artifact_id"}.issubset(item)
            target = repo / item["path"] if repository_relative else root / item["path"]
            if (
                isinstance(parsed, dict)
                and path.name == "render_pass_manifest.json"
                and item in parsed.get("passes", [])
            ):
                from ..qa.models import RenderPassManifest

                RenderPassManifest.model_validate(parsed)
                target = path.parent / item["path"]
            target = ensure_contained_production_path(root, target, must_exist=True)
            relative = target.relative_to(root.resolve()).as_posix()
            if sha256_file(target) != item["sha256"]:
                # Embedded past canonical/workflow aliases bind preserved activation bytes.
                archives = [root / "analysis/supplement_v01/history" / relative]
                archives.extend(
                    directory / subdir / relative
                    for directory in (root / "authoring_policy/detail_epochs").glob("*")
                    if directory.is_dir()
                    for subdir in (
                        "history",
                        "source_checkpoint/history",
                        "pre_native_checkpoint/history",
                        "native_stage_checkpoint/history",
                        "postpromotion_history",
                    )
                )
                archives.extend(
                    directory / "source_checkpoint/history" / f"{item['sha256']}.blob"
                    for directory in (root / "authoring_policy/detail_epochs").glob("*")
                    if directory.is_dir()
                )
                archives.extend(
                    directory / "pre_native_checkpoint/history" / f"{item['sha256']}.blob"
                    for directory in (root / "authoring_policy/detail_epochs").glob("*")
                    if directory.is_dir()
                )
                archives.extend(
                    directory / "postpromotion_history" / f"{item['sha256']}.blob"
                    for directory in (root / "authoring_policy/detail_epochs").glob("*")
                    if directory.is_dir()
                )
                archives.extend(
                    directory / "native_alias_checkpoint/history" / f"{item['sha256']}.blob"
                    for directory in (root / "authoring_policy/detail_epochs").glob("*")
                    if directory.is_dir()
                )
                archives.extend(
                    directory / "native_stage_checkpoint/history" / f"{item['sha256']}.blob"
                    for directory in (root / "authoring_policy/detail_epochs").glob("*")
                    if directory.is_dir()
                )
                archives.extend(
                    directory / "history" / f"{item['sha256']}.blob"
                    for directory in (root / "authoring_policy/detail_epochs").glob("*")
                    if directory.is_dir()
                    and (directory / "proposal.json").is_file()
                    and json.loads((directory / "proposal.json").read_bytes()).get("schema_version")
                    in {"0.4.0", "0.5.0"}
                )
                # Only this typed repair's exact declared historical reference may
                # resolve to its immutable checkpoint; current workflow stays current.
                if isinstance(parsed, dict) and parsed.get("kind") == (
                    "material_host_checkpoint_source_repair"
                ):
                    from .material_source_repair import parse_material_source_repair

                    checkpoint = parse_material_source_repair(parsed)
                    if any(
                        ref.path == item["path"] and ref.sha256 == item["sha256"]
                        for ref in [*checkpoint.ledger.values(), *checkpoint.proof.values()]
                    ):
                        directory = Path(checkpoint.proposal.path).parent
                        archives.append(
                            root / directory / "material_source_repair_history"
                            / f"{item['sha256']}.blob"
                        )
                matches = []
                for archived in archives:
                    if not archived.is_file():
                        continue
                    archived = ensure_contained_production_path(root, archived, must_exist=True)
                    if sha256_file(archived) == item["sha256"]:
                        matches.append(archived)
                if not matches:
                    promoted = _promotion_output_snapshot(root, path, parsed, item)
                    if promoted is not None:
                        output, attempt, plan = promoted
                        matches.append(output)
                        pending.extend(p.relative_to(root).as_posix() for p in (attempt, plan))
                if not matches:
                    raise ValueError(f"epoch history dependency changed: {relative}")
                # Same exact bytes in several immutable epoch snapshots are not ambiguity.
                target = sorted(matches)[0]
                relative = target.relative_to(root.resolve()).as_posix()
            pending.append(relative)
    if any(digest not in opaque_hashes for digest in deferred_logs.values()):
        raise ValueError("epoch history contains malformed undeclared structured JSON")
    return found


def make_epoch_history(repo: Path, root: Path) -> EpochHistoryV01:
    """Build and strictly validate one read-only cumulative prefix from actual bytes."""
    files = collect_epoch_history(repo, root)
    names = sorted(name for name in files if name.startswith("authoring_policy/decisions/"))
    if not names:
        raise ValueError("epoch requires existing governed history")
    decisions = [service.parse_decision(files[name].read_bytes()) for name in names]
    mandate = AuthoringMandateV01.model_validate_json(
        files["authoring_policy/mandate.json"].read_bytes()
    )
    model = EpochHistoryV01(
        job_id=root.name,
        files={name: service.artifact(root, path) for name, path in files.items()},
        ledger_sequence=len(decisions),
        ledger_head_sha256=sha256_file(files[names[-1]]),
        reserved_usage=service.usage(decisions),
        prior_declared_consumption=mandate.previous_consumption,
    )
    validate_epoch_history(root, model)
    return model


@scoped_history_validation
def validate_epoch_history(root: Path, history: EpochHistoryV01):
    """Reconstruct V01/V02/V03/V04 source chains and every charged reservation/result."""
    from .models import parse_authoring_continuation
    from .supplement import StandardSupplementProposalV01
    from .supplement_runtime import SupplementActivationV01

    payload = {
        name: service.read_verified_artifact(root, artifact)
        for name, artifact in history.files.items()
    }
    mandatory = {"authoring_policy/mandate.json", "input/reference.png", "analysis/scene_spec.json"}
    if not mandatory.issubset(payload) or history.job_id != root.name:
        raise ValueError("epoch history core identity missing")
    mandate = AuthoringMandateV01.model_validate_json(payload["authoring_policy/mandate.json"])
    if (
        mandate.job_id != root.name
        or service.sha256_file(root / "input/reference.png") != mandate.reference.sha256
    ):
        raise ValueError("epoch mandate/reference identity differs")
    # Rehash every historical artifact above and every live immutable policy identity here.
    # Memoization skips only repeated semantic recursion, not file-integrity verification.
    for name, ref in history.files.items():
        if name.startswith("authoring_policy/") and ref.path != name:
            service.verify_artifact(root, AuthoringArtifactV01(path=name, sha256=ref.sha256))
    import hashlib

    memo = history_memo(root)
    memo_key = hashlib.sha256(history.model_dump_json().encode()).hexdigest()
    if memo is not None and memo_key in memo:
        return [item.model_copy(deep=True) for item in memo[memo_key]]
    names = sorted(n for n in payload if n.startswith("authoring_policy/decisions/"))
    if names != [
        f"authoring_policy/decisions/{i:04d}.json" for i in range(1, history.ledger_sequence + 1)
    ]:
        raise ValueError("epoch prefix omitted or reordered reservations")
    items = []
    previous = None
    operations = set()
    for index, name in enumerate(names, 1):
        decision = service.parse_decision(payload[name])
        if (
            decision.sequence != index
            or decision.previous_sha256 != previous
            or decision.job_id != root.name
            or decision.mandate_sha256 != history.files["authoring_policy/mandate.json"].sha256
            or decision.operation_id in operations
        ):
            raise ValueError("epoch reservation hash chain differs")
        if decision.schema_version == "0.1.0":
            if decision.source_sha256 != mandate.source_sha256:
                raise ValueError("epoch original source changed")
        elif decision.schema_version in {"0.2.0", "0.3.0"}:
            ref = decision.continuation
            if ref.path not in payload or history.files[ref.path].sha256 != ref.sha256:
                raise ValueError("epoch continuation missing")
            prior = parse_authoring_continuation(payload[ref.path])
            if (
                prior.source_before != mandate.source_sha256
                or prior.source_after != decision.source_sha256
                or prior.mandate.sha256 != decision.mandate_sha256
                or prior.ledger_sequence >= index
                or prior.ledger_head_sha256
                != history.files[
                    f"authoring_policy/decisions/{prior.ledger_sequence:04d}.json"
                ].sha256
                or prior.prior_usage != service.usage(items[: prior.ledger_sequence])
            ):
                raise ValueError("epoch continuation source/prefix differs")
        elif decision.schema_version == "0.4.0":
            ref = decision.supplement
            if ref.path != "authoring_policy/supplement.json" or (
                ref.path not in history.files or history.files[ref.path].sha256 != ref.sha256
            ):
                raise ValueError("epoch V04 supplement reference differs")
            proposal = StandardSupplementProposalV01.model_validate_json(payload[ref.path])
            activation = SupplementActivationV01.model_validate_json(
                payload["authoring_policy/supplement_activation.json"]
            )
            if (
                activation.proposal != ref
                or activation.source_sha256 != proposal.proposed_source_sha256
                or activation.ledger_head_sha256 != proposal.history.ledger_head_sha256
                or activation.job_id != root.name
                or proposal.mandate.sha256 != decision.mandate_sha256
                or proposal.history.ledger_sequence >= index
                or proposal.history.reserved_usage
                != service.usage(items[: proposal.history.ledger_sequence])
                or proposal.history.ledger_head_sha256
                != history.files[
                    f"authoring_policy/decisions/{proposal.history.ledger_sequence:04d}.json"
                ].sha256
                or decision.source_sha256 != proposal.proposed_source_sha256
                or proposal.original_request != mandate.request
                or proposal.reference != mandate.reference
            ):
                raise ValueError("epoch V04 authority source/prefix differs")
        elif decision.schema_version == "0.8.0":
            from .uv_diagnostic import validate_decision

            if (
                decision.diagnostic_contract.path not in history.files
                or history.files[decision.diagnostic_contract.path].sha256
                != decision.diagnostic_contract.sha256
            ):
                raise ValueError("UV diagnostic contract missing from historical closure")
            contract = validate_decision(root, decision)
            if contract.history.ledger_sequence != len(
                items
            ) or contract.history.reserved_usage != service.usage(items):
                raise ValueError("UV diagnostic cumulative predecessor differs")
        elif decision.schema_version in {"0.5.0", "0.6.0", "0.7.0"}:
            _validate_v05_authority(root, history, payload, decision, items, mandate)
        else:
            raise ValueError("unsupported predecessor decision version")
        previous = history.files[name].sha256
        operations.add(decision.operation_id)
        items.append(decision)
    if previous != history.ledger_head_sha256 or service.usage(items) != history.reserved_usage:
        raise ValueError("epoch cumulative consumption/head differs")
    if mandate.previous_consumption != history.prior_declared_consumption:
        raise ValueError("epoch hid previously declared consumption")
    for name, raw in payload.items():
        if name.startswith("authoring_policy/results/"):
            result = AuthoringOperationResultV01.model_validate_json(raw)
            decision_name = f"authoring_policy/decisions/{Path(name).name}"
            if (
                decision_name not in history.files
                or result.decision_sha256 != history.files[decision_name].sha256
            ):
                raise ValueError("epoch result targets another reservation")
    if memo is not None:
        memo[memo_key] = tuple(item.model_copy(deep=True) for item in items)
    return items


def _validate_v05_authority(root, history, payload, decision, items, mandate):
    """Reconstruct one epoch's original/repaired source and immutable parent-prefix linkage."""
    from datetime import datetime

    from .detail_epoch import parse_detail_epoch
    from .detail_epoch_runtime import DetailEpochActivationV02, epoch_paths
    from .detail_epoch_source_repair import DetailEpochSourceRepairV01, repair_path
    from .supplement import SupplementSourceValidationV01

    def read(reference):
        """Read only a reference already present in this exact historical closure."""
        if reference.path in payload and history.files[reference.path].sha256 == reference.sha256:
            return payload[reference.path]
        if reference.path.startswith(("analysis/", "workflows/")):
            for key, artifact in history.files.items():
                if (
                    "/history/" in key
                    and artifact.sha256 == reference.sha256
                    and (
                        key.endswith("/" + reference.path)
                        or key.endswith(f"/source_checkpoint/history/{reference.sha256}.blob")
                        or key.endswith(f"/history/{reference.sha256}.blob")
                    )
                ):
                    return payload[key]
        raise ValueError("epoch V05 authority dependency missing or changed")

    model = parse_detail_epoch(read(decision.epoch))
    expected_versions = {"0.6.0", "0.7.0"} if model.schema_version == "0.5.0" else {"0.5.0"}
    if decision.schema_version not in expected_versions:
        raise ValueError("historical epoch decision version differs")
    proposal_path, activation_path, _ = epoch_paths(model)
    if decision.epoch.path != proposal_path or activation_path not in payload:
        raise ValueError("epoch V05 proposal/activation identity differs")
    activation = DetailEpochActivationV02.model_validate_json(payload[activation_path])
    prefix = model.history.ledger_sequence
    if (
        activation.proposal != decision.epoch
        or activation.parent_proposal != model.parent_proposal
        or activation.parent_activation != model.parent_activation
        or activation.source_sha256 != model.proposed_source_sha256
        or activation.ledger_head_sha256 != model.history.ledger_head_sha256
        or model.job_id != root.name
        or model.mandate.sha256 != decision.mandate_sha256
        or model.original_request != mandate.request
        or model.reference != mandate.reference
        or prefix >= decision.sequence
        or model.history.reserved_usage != service.usage(items[:prefix])
        or model.history.ledger_head_sha256
        != history.files[f"authoring_policy/decisions/{prefix:04d}.json"].sha256
        or datetime.fromisoformat(activation.activated_at).tzinfo is None
    ):
        raise ValueError("epoch V05 authority source/prefix differs")
    parent_bytes = read(model.parent_proposal)
    read(model.parent_activation)
    read(model.parent_outcome)
    parent = json.loads(parent_bytes)
    if model.schema_version in {"0.3.0", "0.4.0", "0.5.0"}:
        parent_model = parse_detail_epoch(parent_bytes)
        parent_paths = epoch_paths(parent_model)
        parent_source = parent_model.proposed_source_sha256
        parent_repair = repair_path(parent_model)
        if parent_repair in payload:
            parent_source = DetailEpochSourceRepairV01.model_validate_json(
                payload[parent_repair]
            ).source_after
        parent_checkpoint = (
            f"authoring_policy/detail_epochs/{parent_model.epoch_id}/"
            "completed_uv_source_repair.json"
        )
        if parent_checkpoint in payload:
            from .detail_epoch_checkpoint_repair import DetailEpochSourceRepairV02

            parent_source = DetailEpochSourceRepairV02.model_validate_json(
                payload[parent_checkpoint]
            ).source_after
        parent_pre = (
            f"authoring_policy/detail_epochs/{parent_model.epoch_id}/pre_native_source_repair.json"
        )
        if parent_pre in payload:
            from .detail_epoch_prenative_repair import DetailEpochSourceRepairV03

            parent_source = DetailEpochSourceRepairV03.model_validate_json(
                payload[parent_pre]
            ).source_after
        parent_native = (
            f"authoring_policy/detail_epochs/{parent_model.epoch_id}/"
            "native_stage_source_repair.json"
        )
        if parent_native in payload:
            from .detail_epoch_native_checkpoint import DetailEpochSourceRepairV04

            parent_source = DetailEpochSourceRepairV04.model_validate_json(
                payload[parent_native]
            ).source_after
        parent_alias = (
            f"authoring_policy/detail_epochs/{parent_model.epoch_id}/"
            "native_alias_source_amendment.json"
        )
        if parent_alias in payload:
            from .detail_epoch_native_amendment import NativeAliasSourceAmendmentV01

            parent_source = NativeAliasSourceAmendmentV01.model_validate_json(
                payload[parent_alias]
            ).source_after

        parent_terminal = _validated_postpromotion_history(
            root, parent_model, history, payload, read
        )
        if parent_terminal is not None:
            if (
                parent_terminal.source_before != parent_source
                or parent_terminal.ledger_sequence > model.history.ledger_sequence
            ):
                raise ValueError("parent postpromotion transition exceeds child prefix/source")
            parent_source = parent_terminal.source_after
        prebinding_parent = _validated_prebinding_history(
            root, parent_model, history, payload, read
        )
        if prebinding_parent is not None:
            if (
                prebinding_parent.source_before != parent_source
                or prebinding_parent.ledger_sequence > model.history.ledger_sequence
            ):
                raise ValueError("prebinding parent source transition exceeds prefix")
            parent_source = prebinding_parent.source_after
        material_parent = _validated_material_repair_history(
            root, parent_model, history, payload, read
        )
        if material_parent is not None:
            if (
                material_parent.source_before != parent_source
                or material_parent.ledger_sequence > model.history.ledger_sequence
            ):
                raise ValueError("material parent source transition exceeds prefix")
            parent_source = material_parent.source_after

        if (
            model.epoch_sequence != parent_model.epoch_sequence + 1
            or model.parent_proposal.path != parent_paths[0]
            or model.parent_activation.path != parent_paths[1]
            or model.source_before != parent_source
            or model.schema_version != "0.5.0"
            and model.scope != parent_model.scope
            or model.schema_version == "0.3.0"
            and (
                model.baseline_scene.sha256 != parent_model.baseline_scene.sha256
                or model.appearance_metadata_append != parent_model.appearance_metadata_append
            )
            or model.mandate != parent_model.mandate
            or model.reference != parent_model.reference
        ):
            raise ValueError("epoch V03 parent sequence/source/scope differs")
        if model.schema_version in {"0.4.0", "0.5.0"}:
            allowed = {"0.4.0", "0.5.0"} if model.schema_version == "0.5.0" else {"0.3.0", "0.4.0"}
            if parent_model.schema_version not in allowed:
                raise ValueError("material successor requires its exact detail-epoch parent")
            evidence_items = (
                model.retained_modeling_plan,
                model.basis_review,
                model.parent_material_workflow_state,
            )
        else:
            evidence_items = (
                model.failed_workflow_state,
                model.failed_attempt,
                model.corrected_candidate,
            )
        for evidence in evidence_items:
            read(evidence)
        if model.schema_version == "0.5.0":
            for evidence in (model.paired_modeling_plan, model.geometry_appearance_decisions):
                if evidence is not None:
                    read(evidence)
    elif parent.get("schema_version") != "0.1.0":
        raise ValueError("epoch V02 requires its original supplement parent")
    child = f"authoring_policy/detail_epoch_children/{model.parent_proposal.sha256}.json"
    if child not in payload or json.loads(payload[child]) != decision.epoch.model_dump(mode="json"):
        raise ValueError("epoch V05 predecessor-child link differs")
    source = model.proposed_source_sha256
    repair_name = repair_path(model)
    if repair_name in payload:
        repair = DetailEpochSourceRepairV01.model_validate_json(payload[repair_name])
        if (
            repair.proposal != decision.epoch
            or repair.activation.sha256 != history.files[activation_path].sha256
            or repair.activation.path != activation_path
            or repair.source_before != source
            or repair.source_after == source
            or repair.ledger_sequence != prefix
            or repair.ledger_head_sha256 != model.history.ledger_head_sha256
            or not repair.reason.strip()
            or datetime.fromisoformat(repair.recorded_at).tzinfo is None
        ):
            raise ValueError("epoch V05 source repair identity/prefix differs")
        proof = SupplementSourceValidationV01.model_validate_json(read(repair.source_validation))
        if (proof.source_before, proof.source_after) != (source, repair.source_after):
            raise ValueError("epoch V05 source repair evidence differs")
        for artifact in proof.evidence:
            read(artifact)
        source = repair.source_after
    checkpoint_name = (
        f"authoring_policy/detail_epochs/{model.epoch_id}/completed_uv_source_repair.json"
    )
    if checkpoint_name in payload:
        source = _checkpoint_decision_source(
            root, history, payload, model, decision, source, items, read, checkpoint_name
        )
    pre_name = f"authoring_policy/detail_epochs/{model.epoch_id}/pre_native_source_repair.json"
    if pre_name in payload:
        from .detail_epoch_prenative_repair import (
            DetailEpochSourceRepairV03,
            validate_pre_native_repair,
        )

        pre = DetailEpochSourceRepairV03.model_validate_json(payload[pre_name])
        validate_pre_native_repair(root, model, pre)
        if pre.source_before != source:
            raise ValueError("pre-native historical source predecessor differs")
        for artifact in [pre.source_validation, *pre.pre_native_proof.values()]:
            read(artifact)
        source = (
            pre.source_before
            if decision.sequence <= pre.history.ledger_sequence
            else pre.source_after
        )
    native_name = f"authoring_policy/detail_epochs/{model.epoch_id}/native_stage_source_repair.json"
    if native_name in payload:
        source = _native_checkpoint_decision_source(
            root, history, payload, model, decision, source, read, native_name
        )
    elif decision.schema_version == "0.7.0":
        raise ValueError("topology recovery decision requires exact native checkpoint")
    alias_name = (
        f"authoring_policy/detail_epochs/{model.epoch_id}/native_alias_source_amendment.json"
    )
    if alias_name in payload:
        from .detail_epoch_native_amendment import (
            NativeAliasSourceAmendmentV01,
            validate_native_alias_amendment,
        )
        from .detail_epoch_native_amendment import (
            snapshot_base as alias_base,
        )

        amendment = NativeAliasSourceAmendmentV01.model_validate_json(payload[alias_name])
        validate_native_alias_amendment(root, model, amendment)
        read(amendment.native_checkpoint)
        read(amendment.source_validation)
        for ref in [*amendment.history.files.values(), *amendment.alias_failure_proof.values()]:
            archived = f"{alias_base(model)}/{ref.sha256}.blob"
            if archived not in history.files or history.files[archived].sha256 != ref.sha256:
                raise ValueError("native alias immutable snapshot missing or changed")
        if decision.sequence > amendment.history.ledger_sequence:
            source = amendment.source_after
    terminal = _validated_postpromotion_history(root, model, history, payload, read)
    if terminal is not None:
        source = (
            terminal.source_before
            if decision.sequence <= terminal.ledger_sequence
            else terminal.source_after
        )
    material = _validated_material_repair_history(root, model, history, payload, read)
    if material is not None and decision.sequence > material.ledger_sequence:
        source = material.source_after
    prebinding = _validated_prebinding_history(root, model, history, payload, read)
    if prebinding is not None and decision.sequence > prebinding.ledger_sequence:
        source = prebinding.source_after
    if decision.source_sha256 != source:
        raise ValueError("epoch V05 decision source differs from explicit repair")


def _checkpoint_decision_source(root, history, payload, model, decision, source, items, read, name):
    """Validate a completed UV checkpoint from historical bytes without live-context recursion."""
    from datetime import datetime

    from .detail_epoch_checkpoint_repair import DetailEpochSourceRepairV02
    from .detail_epoch_runtime import epoch_paths
    from .supplement import SupplementSourceValidationV01

    repair = DetailEpochSourceRepairV02.model_validate_json(payload[name])
    proposal, activation, _ = epoch_paths(model)
    cutoff = repair.history.ledger_sequence
    # The checkpoint can refer to records after the currently visited old-prefix decision.
    paid = [
        service.parse_decision(payload[f"authoring_policy/decisions/{i:04d}.json"])
        for i in range(1, cutoff + 1)
    ]
    if (
        repair.proposal.path != proposal
        or repair.proposal.sha256 != history.files[proposal].sha256
        or repair.activation.path != activation
        or repair.activation.sha256 != history.files[activation].sha256
        or repair.source_before != source
        or repair.source_before == repair.source_after
        or cutoff <= model.history.ledger_sequence
        or cutoff > history.ledger_sequence
        or repair.history.job_id != root.name
        or repair.history.ledger_head_sha256
        != history.files[f"authoring_policy/decisions/{cutoff:04d}.json"].sha256
        or repair.history.reserved_usage != service.usage(paid)
        or repair.canonical_scene.path != "analysis/scene_spec.json"
        or repair.canonical_scene.sha256 == model.baseline_scene.sha256
        or datetime.fromisoformat(repair.recorded_at).tzinfo is None
    ):
        raise ValueError("epoch checkpoint authority/source/prefix differs")
    base = f"authoring_policy/detail_epochs/{model.epoch_id}/source_checkpoint/history"
    for artifact in repair.history.files.values():
        archived = f"{base}/{artifact.sha256}.blob"
        if archived not in history.files or history.files[archived].sha256 != artifact.sha256:
            raise ValueError("epoch checkpoint snapshot missing or changed")
    proof = SupplementSourceValidationV01.model_validate_json(read(repair.source_validation))
    if (proof.source_before, proof.source_after) != (source, repair.source_after):
        raise ValueError("epoch checkpoint source tests differ")
    for artifact in proof.evidence:
        read(artifact)
    suffix = paid[model.history.ledger_sequence :]
    if len(suffix) != 2 or [item.action for item in suffix] != ["author_uv", "promote"]:
        raise ValueError("epoch checkpoint is not an exact paid UV completion")
    keys = {
        "decision",
        "receipt",
        "inventory",
        "scene_artifact",
        "policy_decision",
        "promotion_attempt",
        "workflow_state",
    }
    for item in suffix:
        if item.source_sha256 != source or item.epoch != repair.proposal:
            raise ValueError("epoch checkpoint paid source differs")
        for kind, folder in (("policy_decision", "decisions"), ("policy_result", "results")):
            key = f"{kind}_{item.sequence:04d}"
            keys.add(key)
            expected_path = f"authoring_policy/{folder}/{item.sequence:04d}.json"
            expected = history.files[expected_path]
            actual = repair.checkpoint_proof.get(key)
            if actual is None or actual.path != expected_path or actual.sha256 != expected.sha256:
                raise ValueError("epoch checkpoint paid proof differs")
        result = AuthoringOperationResultV01.model_validate_json(
            payload[f"authoring_policy/results/{item.sequence:04d}.json"]
        )
        if result.outcome != "succeeded":
            raise ValueError("epoch checkpoint paid operation did not succeed")
    if set(repair.checkpoint_proof) != keys or (
        repair.checkpoint_proof["scene_artifact"].sha256 != repair.canonical_scene.sha256
    ):
        raise ValueError("epoch checkpoint native proof identity differs")
    for artifact in repair.checkpoint_proof.values():
        read(artifact)
    return source if decision.sequence <= cutoff else repair.source_after


def _native_checkpoint_decision_source(root, history, payload, model, decision, source, read, name):
    """Bind a post-native source transition without rewriting pre-checkpoint paid decisions."""
    from .detail_epoch_native_checkpoint import (
        DetailEpochSourceRepairV04,
        snapshot_base,
        validate_native_stage_repair,
    )
    from .detail_epoch_prenative_repair import DetailEpochSourceRepairV03
    from .models import AuthoringCostV01

    repair = DetailEpochSourceRepairV04.model_validate_json(payload[name])
    validate_native_stage_repair(root, model, repair)
    prior = DetailEpochSourceRepairV03.model_validate_json(read(repair.prior_source_repair))
    cutoff = repair.history.ledger_sequence
    if (
        repair.source_before != prior.source_after
        or cutoff > history.ledger_sequence
        or history.files[f"authoring_policy/decisions/{cutoff:04d}.json"].sha256
        != repair.history.ledger_head_sha256
    ):
        raise ValueError("native checkpoint historical source/prefix differs")
    refs = [*repair.history.files.values(), repair.canonical_scene, *repair.stage_proof.values()]
    for ref in refs:
        archived = f"{snapshot_base(model)}/{ref.sha256}.blob"
        if archived not in history.files or history.files[archived].sha256 != ref.sha256:
            raise ValueError("native checkpoint immutable snapshot missing or changed")
    read(repair.source_validation)
    if decision.schema_version == "0.7.0":
        if (
            decision.sequence <= cutoff
            or decision.native_stage_repair.path != name
            or decision.native_stage_repair.sha256 != history.files[name].sha256
            or decision.action != "inspect_topology_recovery"
            or decision.epoch_role != "structural_detail"
            or decision.operation_id != repair.workflow_id + ".topology_reinspection"
            or decision.target_sha256 != history.files[name].sha256
            or decision.current_source_sha256 != repair.canonical_scene.sha256
            or decision.cost != AuthoringCostV01(inventory=1, native_calls=1)
        ):
            raise ValueError("native checkpoint recovery decision exact binding differs")
    return source if decision.sequence <= cutoff else repair.source_after


def verify_declared_history_artifact(root, reference, history, archive_base):
    """Resolve only an exact logical path and digest declared in immutable paid history."""
    recorded = history.files.get(reference.path)
    if recorded is None or recorded.sha256 != reference.sha256:
        raise service.AuthoringBoundaryError(
            "historical artifact is outside exact declared history"
        )
    archived = AuthoringArtifactV01(
        path=f"{archive_base}/{reference.sha256}.blob", sha256=reference.sha256
    )
    return service.verify_artifact(root, archived)


def _validated_postpromotion_history(root, model, history, payload, read):
    """Resolve only an exact retained transition with complete paid/native snapshot closure."""
    from .detail_epoch_runtime import epoch_paths
    from .postpromotion_reconciliation import (
        PostPromotionSourceAmendmentV01,
        SuccessPromotionSourceAmendmentV01,
        validate_postpromotion_amendment,
    )

    directory = f"authoring_policy/detail_epochs/{model.epoch_id}"
    choices = [
        (f"{directory}/postpromotion_source_amendment.json", PostPromotionSourceAmendmentV01),
        (
            f"{directory}/successful_promotion_source_amendment.json",
            SuccessPromotionSourceAmendmentV01,
        ),
    ]
    found = [(name, cls) for name, cls in choices if name in payload]
    if not found:
        return None
    if len(found) != 1:
        raise ValueError("conflicting historical promotion source amendments")
    name, cls = found[0]
    if name not in history.files:
        raise ValueError("postpromotion transition is not declared in historical closure")
    terminal = cls.model_validate_json(
        read(AuthoringArtifactV01(path=name, sha256=history.files[name].sha256))
    )
    proposal_path, activation_path, _ = epoch_paths(model)
    if (
        terminal.proposal.path != proposal_path
        or terminal.activation.path != activation_path
        or proposal_path not in history.files
        or activation_path not in history.files
        or terminal.proposal.sha256 != history.files[proposal_path].sha256
        or terminal.activation.sha256 != history.files[activation_path].sha256
    ):
        raise ValueError("postpromotion history parent identity differs")
    validate_postpromotion_amendment(root, model, terminal)
    read(terminal.source_validation)
    for ref in [*terminal.ledger.values(), *terminal.proof.values()]:
        snapshot_name = (
            f"authoring_policy/detail_epochs/{model.epoch_id}/"
            f"postpromotion_history/{ref.sha256}.blob"
        )
        if snapshot_name not in history.files or history.files[snapshot_name].sha256 != ref.sha256:
            raise ValueError("postpromotion immutable snapshot missing or changed")
        read(AuthoringArtifactV01(path=snapshot_name, sha256=ref.sha256))
    return terminal


def _validated_prebinding_history(root, model, history, payload, read):
    """Require the complete explicit prebinding checkpoint in historical source closure."""
    from .prebinding_source_successor import (
        PrebindingSourceSuccessorV01,
        archive_base,
        checkpoint_refs,
        successor_path,
        validate_successor,
    )

    name = successor_path(model)
    if name not in payload:
        return None
    if name not in history.files:
        raise ValueError("prebinding source successor missing from history")
    item = PrebindingSourceSuccessorV01.model_validate_json(
        read(AuthoringArtifactV01(path=name, sha256=history.files[name].sha256))
    )
    validate_successor(root, model, item)
    for ref in (item.source_validation, item.successful_amendment, item.proposal, item.activation):
        read(ref)
    for ref in checkpoint_refs(item):
        snapshot = f"{archive_base(model)}/{ref.sha256}.blob"
        if snapshot not in history.files or history.files[snapshot].sha256 != ref.sha256:
            raise ValueError("prebinding source snapshot missing or changed")
        read(AuthoringArtifactV01(path=snapshot, sha256=ref.sha256))
    return item


def _validated_material_repair_history(root, model, history, payload, read):
    """Require full archived material checkpoint closure before historical source succession."""
    from .material_source_repair import (
        archive_base,
        parse_material_source_repair,
        repair_path,
        validate_material_source_repair,
    )

    name = repair_path(model)
    if name not in payload:
        return None
    if name not in history.files:
        raise ValueError("material source repair missing from history")
    item = parse_material_source_repair(
        read(AuthoringArtifactV01(path=name, sha256=history.files[name].sha256))
    )
    validate_material_source_repair(root, model, item)
    read(item.source_validation)
    for ref in [*item.ledger.values(), *item.proof.values()]:
        snapshot = f"{archive_base(model)}/{ref.sha256}.blob"
        if snapshot not in history.files or history.files[snapshot].sha256 != ref.sha256:
            raise ValueError("material source repair snapshot missing or changed")
        read(AuthoringArtifactV01(path=snapshot, sha256=ref.sha256))
    return item
