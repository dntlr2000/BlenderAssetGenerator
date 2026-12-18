"""Normal paid promotion output succession, independent of source amendment authority."""

import json
from contextvars import ContextVar
from types import SimpleNamespace

from . import service
from .models import AuthoringArtifactV01

_promotion_sources = ContextVar("normal_promotion_source_resolution", default=frozenset())


def promotion_execution_source(root, model):
    """Validate the pre-consumption repair only; reject recursive same-epoch authority reads."""
    from .detail_epoch_source_repair import initial_effective_source

    key = (str(root.resolve()), model.epoch_id)
    active = _promotion_sources.get()
    if key in active:
        raise service.AuthoringBoundaryError("recursive promotion execution source")
    token = _promotion_sources.set(active | {key})
    try:
        return initial_effective_source(root, model)
    finally:
        _promotion_sources.reset(token)


def proven_normal_promotion_alias(root, model, name, digest):
    """Bind only exact current native outputs to a completed same-epoch structural promotion."""
    from .detail_epoch_runtime import epoch_paths
    from .postpromotion_reconciliation import validate_native_promotion_evidence

    keys = {
        "blender/scene.blend": "final_blend",
        "reports/scene_inventory.json": "final_inventory",
        "reports/validation.json": "final_validation",
    }
    if name not in keys or getattr(model, "schema_version", None) != "0.5.0":
        return False
    proposal = service.artifact(root, root / epoch_paths(model)[0])
    execution_source = promotion_execution_source(root, model)
    if service.source_digest() != execution_source:
        raise service.AuthoringBoundaryError("normal promotion runtime source differs")
    from .detail_epoch import parse_detail_epoch

    if parse_detail_epoch(service.verify_artifact(root, proposal).read_bytes()) != model:
        raise service.AuthoringBoundaryError("normal promotion epoch payload differs")
    # A source-change companion is a different authority. This path never creates one.
    paid_files = sorted((root / "authoring_policy/decisions").glob("*.json"))
    candidates = []
    previous = None
    ledger = {}
    for index, path in enumerate(paid_files, 1):
        paid = service.parse_decision(path.read_bytes())
        ref = service.artifact(root, path)
        if (
            path.name != f"{index:04d}.json"
            or paid.sequence != index
            or paid.previous_sha256 != previous
            or paid.job_id != root.name
            or paid.mandate_sha256 != model.mandate.sha256
        ):
            raise service.AuthoringBoundaryError("normal promotion ledger chain differs")
        previous = ref.sha256
        ledger[ref.path] = ref
        result = root / f"authoring_policy/results/{index:04d}.json"
        if result.exists():
            result_ref = service.artifact(root, result)
            ledger[result_ref.path] = result_ref
        if (
            paid.sequence > model.history.ledger_sequence
            and paid.action == "promote"
            and getattr(paid, "epoch", None) == proposal
        ):
            candidates.append(paid)
    if not candidates:
        return False
    if len(candidates) != 1:
        raise service.AuthoringBoundaryError("ambiguous normal promotion")
    promoted = candidates[0]
    if (
        promoted.sequence != model.history.ledger_sequence + 2
        or promoted.source_sha256 != execution_source
    ):
        raise service.AuthoringBoundaryError("normal promotion prefix/source differs")
    for logical, ref in model.history.files.items():
        if logical.startswith(("authoring_policy/decisions/", "authoring_policy/results/")):
            if logical not in ledger or ledger[logical].sha256 != ref.sha256:
                raise service.AuthoringBoundaryError("normal promotion inherited ledger changed")
    suffix = ".revision.promotion_approval"
    if not promoted.operation_id.endswith(suffix):
        raise service.AuthoringBoundaryError("normal promotion operation differs")
    owner = promoted.operation_id[: -len(suffix)]
    folder = service.contained(root, f"workflows/{owner}")
    binding = json.loads((folder / "authoring_binding.json").read_bytes())
    base_ref = ledger[f"authoring_policy/decisions/{promoted.sequence - 1:04d}.json"]
    if (
        binding.get("reservation") != base_ref.path
        or binding.get("reservation_sha256") != base_ref.sha256
    ):
        raise service.AuthoringBoundaryError("normal promotion workflow binding differs")
    plan = json.loads((folder / "plan.json").read_bytes())
    steps = [s for s in plan["steps"] if s["step_id"] == "revision.promote"]
    if len(steps) != 1:
        raise service.AuthoringBoundaryError("normal promotion step missing")
    trial = steps[0]["parameters"]["trial_id"]
    trial_dir = service.contained(root, f"qa/candidate_reviews/{trial}")
    receipt_path = trial_dir / "promotion_receipt.json"
    if not receipt_path.exists():
        return False
    receipt = json.loads(receipt_path.read_bytes())
    if receipt.get(keys[name], {}).get("sha256") != digest:
        return False
    attempts = list((folder / "attempts/revision.promote").glob("*.json"))
    if len(attempts) != 1:
        raise service.AuthoringBoundaryError("normal promotion attempt count differs")
    pair = root / f"authoring_policy/detail_epochs/{model.epoch_id}/quality_pair"
    paths = dict(
        request=folder / "request.json",
        plan=folder / "plan.json",
        state=folder / "state.json",
        successful_attempt=attempts[0],
        receipt=receipt_path,
        pair_intent=pair / "intent.json",
        pair_receipt=pair / "receipt.json",
        scene_before=pair / "scene.before.json",
        scene_after=pair / "scene.after.json",
        model_before=pair / "model.before.json",
        model_after=pair / "model.after.json",
        candidate_decision=trial_dir / "decision_manifest.json",
    )
    proof = {key: service.artifact(root, path) for key, path in paths.items()}
    snapshots = {}
    attempt = json.loads(attempts[0].read_bytes())
    for canonical, key in keys.items():
        ref = AuthoringArtifactV01.model_validate(receipt[key])
        if ref.path != canonical:
            raise service.AuthoringBoundaryError("normal promotion native path differs")
        output_id = {
            "final_blend": "revision.promoted_blend",
            "final_inventory": "revision.promoted_inventory",
            "final_validation": "revision.promoted_validation",
        }[key]
        outputs = [o for o in attempt["outputs"] if o["artifact_id"] == output_id]
        if len(outputs) != 1 or outputs[0]["sha256"] != ref.sha256:
            raise service.AuthoringBoundaryError("normal promotion native snapshot differs")
        snapshots[canonical] = AuthoringArtifactV01(path=outputs[0]["path"], sha256=ref.sha256)
        proof[key] = ref
        service.verify_artifact(root, ref)
    # Exact current pair is mandatory; this reader is not an archive adoption mechanism.
    for canonical, key in [
        ("analysis/scene_spec.json", "scene_after"),
        ("analysis/modeling_plan.json", "model_after"),
    ]:
        if service.sha256_file(root / canonical) != proof[key].sha256:
            raise service.AuthoringBoundaryError("normal promotion current pair differs")
    item = SimpleNamespace(
        proposal=proposal,
        source_before=execution_source,
        workflow_id=owner,
        trial_id=trial,
        proof=proof,
        ledger={
            k: v for k, v in ledger.items() if int(k.rsplit("/", 1)[1][:-5]) <= promoted.sequence
        },
        ledger_sequence=promoted.sequence,
    )

    def read(ref):
        """Verify successful snapshots, never substitute unproven canonical bytes."""
        return service.verify_artifact(root, snapshots.get(ref.path, ref)).read_bytes()

    validate_native_promotion_evidence(root, model, item, read, successful=True)
    return True
