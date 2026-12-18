"""Read-only real-record copy regressions; never run Blender or alter the evidence source."""

import json
import os
import shutil
from pathlib import Path

import pytest

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.detail_epoch import parse_detail_epoch
from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01
from codex_blender_modeler.authoring_policy.postpromotion_reconciliation import (
    SuccessPromotionSourceAmendmentV01,
    archive_base,
    validate_native_promotion_evidence,
)


@pytest.fixture
def evidence(tmp_path):
    """Copy immutable evidence bytes, not locks or shared links, into an isolated job."""
    configured = os.environ.get("BAG_PROMOTION_EVIDENCE_ROOT")
    if not configured:
        pytest.skip("requires explicit original read-only evidence root")
    original = Path(configured)
    root = tmp_path / original.name
    epoch = "authoring_policy/detail_epochs/exterior_silhouette_finish_20261108"
    model = parse_detail_epoch((original / epoch / "proposal.json").read_bytes())
    item = SuccessPromotionSourceAmendmentV01.model_validate_json(
        (original / epoch / "successful_promotion_source_amendment.json").read_bytes()
    )
    paths = {item.proposal.path, item.activation.path}
    paths.update(item.ledger)
    paths.update(
        f"{archive_base(model)}/{ref.sha256}.blob"
        for ref in [*item.ledger.values(), *item.proof.values()]
    )
    attempt = json.loads(
        (
            original / f"{archive_base(model)}/{item.proof['successful_attempt'].sha256}.blob"
        ).read_bytes()
    )
    paths.update(o["path"] for o in attempt["outputs"])
    for name in paths:
        source = original / name
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        assert not os.path.samefile(source, target)

    def read(ref):
        """Read and verify only retained immutable evidence."""
        return service.verify_artifact(
            root,
            AuthoringArtifactV01(
                path=f"{archive_base(model)}/{ref.sha256}.blob", sha256=ref.sha256
            ),
        ).read_bytes()

    return root, model, item, read


def test_real_completed_native_evidence_without_source_transition(evidence):
    """The common success verifier needs no invented same-source validation artifact."""
    root, model, item, read = evidence
    validate_native_promotion_evidence(root, model, item, read, successful=True)


@pytest.mark.parametrize(
    "mutation",
    ["failed", "partial", "wrong_receipt", "wrong_source", "pair", "history", "native_snapshot"],
)
def test_real_copy_rejects_bad_promotion_evidence(evidence, mutation):
    """All variants alter copies only; no fake native run or approval is introduced."""
    root, model, item, read = evidence
    if mutation == "wrong_source":
        item = item.model_copy(update={"source_before": "f" * 64})
    elif mutation == "history":
        p = root / "authoring_policy/decisions/0001.json"
        p.write_bytes(p.read_bytes() + b" ")
    elif mutation == "native_snapshot":
        a = json.loads(read(item.proof["successful_attempt"]))
        p = root / a["outputs"][0]["path"]
        p.write_bytes(p.read_bytes() + b" ")
    else:
        key = {
            "failed": "successful_attempt",
            "partial": "state",
            "wrong_receipt": "receipt",
            "pair": "pair_receipt",
        }[mutation]
        value = json.loads(read(item.proof[key]))
        if mutation == "failed":
            value["status"] = "failed"
        elif mutation == "partial":
            value["status"] = "running"
        elif mutation == "wrong_receipt":
            value["workflow_id"] = "wf-unrelated"
        else:
            value["status"] = "prepared"
        data = json.dumps(value).encode()
        import hashlib

        digest = hashlib.sha256(data).hexdigest()
        p = root / f"{archive_base(model)}/{digest}.blob"
        p.write_bytes(data)
        proof = dict(item.proof)
        proof[key] = item.proof[key].model_copy(update={"sha256": digest})
        item = item.model_copy(update={"proof": proof})
    with pytest.raises((ValueError, service.AuthoringBoundaryError)):
        validate_native_promotion_evidence(root, model, item, read, successful=True)


def test_normal_same_source_path_from_copied_real_records(evidence, monkeypatch):
    """Use real receipts with an injected historical runtime identity in this test only."""
    from codex_blender_modeler.authoring_policy.normal_promotion_succession import (
        proven_normal_promotion_alias,
    )

    root, model, item, read = evidence
    for ref in item.proof.values():
        p = root / ref.path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(read(ref))
    for canonical, key in [
        ("analysis/scene_spec.json", "scene_after"),
        ("analysis/modeling_plan.json", "model_after"),
    ]:
        p = root / canonical
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(read(item.proof[key]))
    binding = root / f"workflows/{item.workflow_id}/authoring_binding.json"
    source = Path(os.environ["BAG_PROMOTION_EVIDENCE_ROOT"]) / binding.relative_to(root)
    shutil.copy2(source, binding)
    # Historical paid source differs from the implementation under test.
    # This is a test-only source provider, not production acceptance or activation evidence.
    monkeypatch.setattr(service, "source_digest", lambda: model.proposed_source_sha256)
    ref = item.proof["final_validation"]
    assert proven_normal_promotion_alias(root, model, ref.path, ref.sha256)
    assert not proven_normal_promotion_alias(root, model, "reports/unrelated.json", ref.sha256)
    monkeypatch.setattr(service, "source_digest", lambda: "0" * 64)
    with pytest.raises(service.AuthoringBoundaryError, match="runtime source"):
        proven_normal_promotion_alias(root, model, ref.path, ref.sha256)

