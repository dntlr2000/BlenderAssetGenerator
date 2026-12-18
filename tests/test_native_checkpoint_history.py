"""Historical post-native source selection; native stage validators explicitly isolated here."""

from types import SimpleNamespace as NS

import pytest

from codex_blender_modeler.authoring_policy import detail_epoch_native_checkpoint as native
from codex_blender_modeler.authoring_policy import detail_epoch_prenative_repair as pre
from codex_blender_modeler.authoring_policy.epoch_history import _native_checkpoint_decision_source
from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01, AuthoringCostV01


@pytest.fixture
def checkpoint_history(monkeypatch, tmp_path):
    """Model historical closure only; actual native prefix validation belongs to core tests."""
    model = NS(epoch_id="fixture")
    name = native.native_stage_path(model)
    ref = AuthoringArtifactV01(path="workflows/w/baseline.json", sha256="a" * 64)
    prior = AuthoringArtifactV01(path="prior.json", sha256="b" * 64)
    proof = AuthoringArtifactV01(path="source_validation.json", sha256="c" * 64)
    repair = NS(
        prior_source_repair=prior,
        source_before="d" * 64,
        source_after="e" * 64,
        history=NS(ledger_sequence=30, ledger_head_sha256="f" * 64, files={ref.path: ref}),
        canonical_scene=ref,
        stage_proof={"baseline": ref},
        source_validation=proof,
        workflow_id="w",
    )
    monkeypatch.setattr(
        native.DetailEpochSourceRepairV04, "model_validate_json", lambda raw: repair
    )
    monkeypatch.setattr(native, "validate_native_stage_repair", lambda *a: None)
    monkeypatch.setattr(
        pre.DetailEpochSourceRepairV03, "model_validate_json", lambda raw: NS(source_after="d" * 64)
    )
    files = {
        name: AuthoringArtifactV01(path=name, sha256="1" * 64),
        "authoring_policy/decisions/0030.json": NS(sha256="f" * 64),
        f"{native.snapshot_base(model)}/{ref.sha256}.blob": ref,
    }
    history = NS(ledger_sequence=31, files=files)
    decision = NS(
        schema_version="0.7.0",
        sequence=31,
        native_stage_repair=files[name],
        action="inspect_topology_recovery",
        epoch_role="structural_detail",
        operation_id="w.topology_reinspection",
        target_sha256="1" * 64,
        current_source_sha256=ref.sha256,
        cost=AuthoringCostV01(inventory=1, native_calls=1),
    )
    return NS(
        root=tmp_path,
        model=model,
        name=name,
        repair=repair,
        history=history,
        decision=decision,
        payload={name: b"synthetic"},
        read=lambda ref: b"synthetic",
    )


def resolve(c, old="2" * 64):
    """Pass the already selected V03 source through the additive V04 historical step."""
    return _native_checkpoint_decision_source(
        c.root, c.history, c.payload, c.model, c.decision, old, c.read, c.name
    )


def test_v04_cutoff_preserves_v03_old_source(checkpoint_history):
    """Paid source at cutoff stays unchanged; only future paid records use new source."""
    c = checkpoint_history
    assert resolve(c) == "e" * 64
    c.decision.schema_version = "0.6.0"
    c.decision.sequence = 30
    assert resolve(c) == "2" * 64
    c.decision.sequence = 32
    assert resolve(c) == "e" * 64


@pytest.mark.parametrize(
    "field,value",
    [
        ("sequence", 30),
        ("action", "revise_structure"),
        ("operation_id", "other"),
        ("epoch_role", "material"),
        ("target_sha256", "9" * 64),
        ("current_source_sha256", "9" * 64),
        ("cost", AuthoringCostV01(inventory=1, native_calls=2)),
    ],
)
def test_v07_rejects_other_cost_or_binding(checkpoint_history, field, value):
    """The recovery record cannot purchase another operation or rewrite old reservation cost."""
    c = checkpoint_history
    setattr(c.decision, field, value)
    with pytest.raises(ValueError, match="exact binding"):
        resolve(c)


def test_v04_requires_all_flat_evidence(checkpoint_history):
    """Preserved native evidence cannot silently disappear after canonical state advances."""
    c = checkpoint_history
    del c.history.files[f"{native.snapshot_base(c.model)}/{c.repair.canonical_scene.sha256}.blob"]
    with pytest.raises(ValueError, match="snapshot"):
        resolve(c)
