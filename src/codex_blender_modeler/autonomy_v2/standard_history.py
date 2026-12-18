"""Strict read-only Standard history bridge for explicitly additive V02 campaigns."""

from __future__ import annotations

import json
from pathlib import Path

from ..authoring_policy.models import (
    AuthoringMandateV01,
    AuthoringOperationResultV01,
    parse_authoring_continuation,
)
from ..authoring_policy.service import parse_decision, usage
from ..production.validation import ensure_contained_production_path
from .delegation_models import StandardHistoryBindingV01


def _nested_artifacts(value):
    """Find exact job-relative artifact references inside authority JSON, not arbitrary strings."""
    if isinstance(value, dict):
        if isinstance(value.get("path"), str) and isinstance(value.get("sha256"), str):
            yield value
        for child in value.values():
            yield from _nested_artifacts(child)
    elif isinstance(value, list):
        for child in value:
            yield from _nested_artifacts(child)


def collect_standard_history_files(job_root: Path) -> dict[str, Path]:
    """Enumerate the full authority prefix and its exact dependency closure without writing."""
    root = job_root.resolve()
    names = {"authoring_policy/mandate.json", "input/reference.png", "analysis/scene_spec.json"}
    names.update(
        p.relative_to(root).as_posix() for p in (root / "authoring_policy").rglob("*.json")
    )
    names.update(p.relative_to(root).as_posix() for p in (root / "workflows").glob("*/state.json"))
    pending = list(names)
    checked = {}
    while pending:
        relative = pending.pop()
        if relative in checked:
            continue
        path = ensure_contained_production_path(root, root / relative, must_exist=True)
        checked[relative] = path
        # Authority dependencies are immutable; workflow projections stay verbatim.
        if relative.endswith(".json") and (
            relative.startswith("authoring_policy/")
            or relative.startswith("analysis/source_repair")
        ):
            value = json.loads(path.read_bytes())
            for artifact in _nested_artifacts(value):
                p = ensure_contained_production_path(root, root / artifact["path"], must_exist=True)
                from ..blender_artifacts import sha256_file

                if sha256_file(p) != artifact["sha256"]:
                    raise ValueError("Standard authority dependency hash changed")
                pending.append(p.relative_to(root).as_posix())
    return dict(sorted(checked.items()))


def validate_standard_binding(repo_root: Path, binding: StandardHistoryBindingV01):
    """Reconstruct original reservations/results without treating them as new authority."""
    from .delegation_service import _read

    payload = {name: _read(repo_root, artifact) for name, artifact in binding.files.items()}
    mandate = AuthoringMandateV01.model_validate_json(payload["authoring_policy/mandate.json"])
    if mandate.job_id != binding.job_id or mandate.reference.sha256 != binding.reference_sha256:
        raise ValueError("Standard history mandate/reference identity differs")

    def digest(name):
        """Hash preserved raw bytes exactly, never normalize old evidence."""
        import hashlib

        return hashlib.sha256(payload[name]).hexdigest()

    if digest("input/reference.png") != binding.reference_sha256:
        raise ValueError("Standard reference bytes differ")
    if json.loads(payload["analysis/scene_spec.json"]).get("job_id") != binding.job_id:
        raise ValueError("Standard canonical snapshot belongs to another job")
    expected = [
        f"authoring_policy/decisions/{i:04d}.json" for i in range(1, binding.ledger_sequence + 1)
    ]
    actual = sorted(
        n for n in payload if n.startswith("authoring_policy/decisions/") and n.endswith(".json")
    )
    if actual != expected:
        raise ValueError("Standard ledger omitted, duplicated or skipped a sequence")
    previous = None
    decisions = []
    operations = set()
    for i, name in enumerate(expected, 1):
        decision = parse_decision(payload[name])
        if (
            decision.sequence != i
            or decision.previous_sha256 != previous
            or decision.job_id != binding.job_id
            or decision.mandate_sha256 != digest("authoring_policy/mandate.json")
            or decision.operation_id in operations
        ):
            raise ValueError("Standard ledger chain or operation identity differs")
        operations.add(decision.operation_id)
        if decision.schema_version == "0.1.0":
            if decision.source_sha256 != mandate.source_sha256:
                raise ValueError("Standard original source binding differs")
        else:
            ref = decision.continuation
            if ref.path not in payload or digest(ref.path) != ref.sha256:
                raise ValueError("Standard continuation artifact missing or changed")
            continuation = parse_authoring_continuation(payload[ref.path])
            if (
                continuation.job_id != binding.job_id
                or continuation.source_before != mandate.source_sha256
                or continuation.source_after != decision.source_sha256
                or continuation.mandate.sha256 != digest("authoring_policy/mandate.json")
                or i <= continuation.ledger_sequence
                or continuation.ledger_head_sha256
                != digest(f"authoring_policy/decisions/{continuation.ledger_sequence:04d}.json")
                or continuation.prior_usage != usage(decisions[: continuation.ledger_sequence])
            ):
                raise ValueError("Standard source transition rewrites original prefix")
        previous = digest(name)
        decisions.append(decision)
    if previous != binding.ledger_head_sha256 or usage(decisions) != binding.reserved_usage:
        raise ValueError("Standard reserved usage/head differs; no refunds allowed")
    if mandate.previous_consumption != binding.prior_declared_consumption:
        raise ValueError("Standard prior declared consumption was hidden")
    for name, data in payload.items():
        if name.startswith("authoring_policy/results/") and name.endswith(".json"):
            result = AuthoringOperationResultV01.model_validate_json(data)
            key = f"authoring_policy/decisions/{Path(name).name}"
            if key not in payload or result.decision_sha256 != digest(key):
                raise ValueError("Standard result names another reservation")
    # Missing results and historical states are not acceptance or refunds.
    return decisions


def validate_standard_history(repo_root: Path, asset, workspace_root: Path) -> None:
    """Validate frozen Standard evidence and reject any discoverable omitted or changed job."""
    from ..blender_artifacts import sha256_file
    from .delegation_service import _read

    by_job = {binding.job_id: binding for binding in asset.standard_history}
    for binding in asset.standard_history:
        validate_standard_binding(repo_root, binding)
    for path in workspace_root.glob("*/authoring_policy/mandate.json"):
        safe = ensure_contained_production_path(workspace_root, path, must_exist=True)
        mandate = AuthoringMandateV01.model_validate_json(safe.read_bytes())
        if mandate.reference.sha256 != asset.reference.sha256:
            continue
        root = path.parent.parent
        if root.name not in by_job:
            raise ValueError("delegation omitted reference-identical Standard history")
        binding = by_job[root.name]
        actual = collect_standard_history_files(root)
        if set(actual) != set(binding.files):
            raise ValueError("Standard history file inventory changed")
        for relative, file in actual.items():
            if sha256_file(file) != binding.files[relative].sha256 or file.read_bytes() != _read(
                repo_root, binding.files[relative]
            ):
                raise ValueError("Standard history snapshot differs from observed workspace")


def make_standard_history_binding(repo_root: Path, job_root: Path) -> StandardHistoryBindingV01:
    """Build an unsigned read-only binding from already preserved repository-contained history."""
    from .delegation_service import exact_artifact

    files = collect_standard_history_files(job_root)
    artifacts = {
        name: exact_artifact(repo_root, path, "standard_history") for name, path in files.items()
    }
    mandate = AuthoringMandateV01.model_validate_json(
        files["authoring_policy/mandate.json"].read_bytes()
    )
    names = sorted(
        name
        for name in files
        if name.startswith("authoring_policy/decisions/") and name.endswith(".json")
    )
    decisions = [parse_decision(files[name].read_bytes()) for name in names]
    if not decisions:
        raise ValueError("Standard history requires a nonempty reservation ledger")
    binding = StandardHistoryBindingV01(
        job_id=job_root.name,
        reference_sha256=mandate.reference.sha256,
        files=artifacts,
        ledger_sequence=len(decisions),
        ledger_head_sha256=artifacts[names[-1]].sha256,
        reserved_usage=usage(decisions),
        prior_declared_consumption=mandate.previous_consumption,
    )
    validate_standard_binding(repo_root, binding)
    return binding
