"""Material checkpoint repair rejection tests over independent actual-record fixtures."""

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.material_source_repair import (
    MaterialSourceRepairV01,
    validate_material_source_repair,
)
from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01

ROOT = Path("E:/CodexTemp/ancient_bazooka_20261108/material_source_copy02/ancient_bazooka_20261108")


@pytest.fixture
def pair():
    """Load immutable actual-copy checkpoint, skipping portable CI without fixture data."""
    if not ROOT.exists():
        pytest.skip("local actual-copy evidence fixture unavailable")
    sys.path.insert(0, "E:/CodexTemp/ancient_bazooka_20261108")
    from prepare_material_source_repair import build

    return build(
        ROOT,
        service.artifact(
            ROOT, ROOT / "source_validation/material_source_repair_probe/validation.json"
        ),
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_before", "a" * 64),
        ("source_after", "c6d6e99f79934ff3f65c44f500db394d1ba1a09ba157b1a2aced444432fc7887"),
        ("workflow_id", "other-workflow"),
        ("ledger_sequence", 43),
        ("reason", ""),
    ],
)
def test_wrong_identity_rejected(pair, field, value):
    """Changing a paid identity, prefix or tested source cannot create continuation authority."""
    model, item = pair
    with pytest.raises(service.AuthoringBoundaryError):
        validate_material_source_repair(
            ROOT, model, item.model_copy(update={field: value}), live=True
        )


@pytest.mark.parametrize(
    "key", ["paid", "state", "request", "attempt:material.inspect", "attempt:material.build"]
)
def test_tampered_proof_rejected(pair, key):
    """A changed snapshot digest is rejected before interpreting its contents."""
    model, item = pair
    proof = dict(item.proof)
    proof[key] = AuthoringArtifactV01(path=proof[key].path, sha256="f" * 64)
    with pytest.raises(service.AuthoringBoundaryError):
        validate_material_source_repair(
            ROOT, model, item.model_copy(update={"proof": proof}), live=True
        )


@pytest.mark.parametrize(
    "field,value", [("additional_budget", 1), ("human_approval", True), ("native_executed", True)]
)
def test_no_budget_native_or_human_authority(pair, field, value):
    """This companion cannot encode resources, execution or human approval."""
    _, item = pair
    raw = item.model_dump()
    raw[field] = value
    with pytest.raises(ValidationError):
        MaterialSourceRepairV01.model_validate(raw)


@pytest.mark.parametrize(
    "target,field,value",
    [
        ("state", "status", "failed"),
        ("state", "current_step_id", "qa.run"),
        ("attempt:material.inspect", "status", "failed"),
        ("attempt:material.inspect", "output_fingerprint", "0" * 64),
        ("attempt:material.build", "input_fingerprint", "0" * 64),
        ("paid", "action", "inspect_evaluated_uv"),
    ],
)
def test_semantic_checkpoint_tamper(pair, monkeypatch, target, field, value):
    """After verified fixture reads, synthetic semantic changes must still fail closed."""
    import json

    from codex_blender_modeler.authoring_policy import material_source_repair as module

    model, item = pair
    original = module._read

    def altered(root, candidate, ref, live):
        """Inject one semantic fixture mutation, not production hash or source authority."""
        raw = original(root, candidate, ref, live)
        if ref == item.proof[target]:
            data = json.loads(raw)
            data[field] = value
            return json.dumps(data).encode()
        return raw

    monkeypatch.setattr(module, "_read", altered)
    with pytest.raises((service.AuthoringBoundaryError, ValidationError)):
        validate_material_source_repair(ROOT, model, item, live=True)


def test_actual_checkpoint_source_preserved(pair):
    """A real archived checkpoint preserves paid44 source and uses new source only afterward."""
    from codex_blender_modeler.authoring_policy.detail_epoch_source_repair import (
        decision_source,
        effective_source,
    )
    from codex_blender_modeler.authoring_policy.material_source_repair import load_repair

    model, _ = pair
    item = load_repair(ROOT, model)
    assert decision_source(ROOT, model, 44) == item.source_before
    assert decision_source(ROOT, model, 45) == item.source_after
    assert effective_source(ROOT, model) == item.source_after
