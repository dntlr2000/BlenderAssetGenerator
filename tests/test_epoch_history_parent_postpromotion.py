"""Historical parent amendments require declared identity and complete archived closure."""

import hashlib
from types import SimpleNamespace as NS

import pytest

from codex_blender_modeler.authoring_policy.epoch_history import _validated_postpromotion_history
from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01
from codex_blender_modeler.authoring_policy.postpromotion_reconciliation import (
    PostPromotionSourceAmendmentV01,
)


@pytest.mark.parametrize(
    "mutation", [None, "missing_declaration", "wrong_parent", "missing_blob", "changed_blob"]
)
@pytest.mark.parametrize("frozen", [False, True])
def test_history_retains_exact_postpromotion_closure(tmp_path, monkeypatch, mutation, frozen):
    """Isolate closure checks; native proof validator is explicitly stubbed for this unit."""
    from codex_blender_modeler.authoring_policy import postpromotion_reconciliation as module

    called = []
    monkeypatch.setattr(
        module, "validate_postpromotion_amendment", lambda *args: called.append(True)
    )
    model = NS(epoch_id="parent")
    base = "authoring_policy/detail_epochs/parent"

    def ref(name, data=b"x"):
        """Create a byte-bound typed reference."""
        return AuthoringArtifactV01(path=name, sha256=hashlib.sha256(data).hexdigest())

    p = ref(base + "/proposal.json")
    a = ref(base + "/activation.json")
    v = ref("validation.json")
    artifact = ref("paid.json")
    blob = f"{base}/postpromotion_history/{artifact.sha256}.blob"
    terminal = PostPromotionSourceAmendmentV01(
        proposal=p,
        activation=a,
        source_before="a" * 64,
        source_after="b" * 64,
        source_validation=v,
        workflow_id="wf",
        trial_id="trial",
        ledger_sequence=3,
        ledger={"paid.json": artifact},
        proof={"native": artifact},
        reason="exact source repair",
        recorded_at="2026-11-08T11:00:00+00:00",
    )
    name = base + "/postpromotion_source_amendment.json"
    raw = terminal.model_dump_json().encode()
    files = {p.path: p, a.path: a, v.path: v, blob: ref(blob), name: ref(name, raw)}
    payload = {k: b"x" for k in files}
    payload[name] = raw
    if frozen:
        files = {
            name: AuthoringArtifactV01(path=f"archive/{ref.sha256}.blob", sha256=ref.sha256)
            for name, ref in files.items()
        }
    if mutation == "missing_declaration":
        del files[name]
    if mutation == "wrong_parent":
        files[p.path] = ref(p.path, b"other")
    if mutation == "missing_blob":
        del files[blob]
    if mutation == "changed_blob":
        files[blob] = ref(blob, b"other")

    def read(item):
        """Check exact declared payload digest, as the production history reader does."""
        data = payload[item.path]
        assert hashlib.sha256(data).hexdigest() == item.sha256
        return data

    if mutation:
        with pytest.raises(ValueError):
            _validated_postpromotion_history(tmp_path, model, NS(files=files), payload, read)
    else:
        assert (
            _validated_postpromotion_history(tmp_path, model, NS(files=files), payload, read)
            == terminal
        )
        assert called == [True]


def test_absent_postpromotion_preserves_legacy_source(tmp_path):
    """No implicit transition is inferred when old history contains no amendment."""
    assert (
        _validated_postpromotion_history(tmp_path, NS(epoch_id="old"), NS(files={}), {}, None)
        is None
    )
