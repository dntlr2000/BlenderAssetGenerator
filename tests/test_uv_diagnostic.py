"""Contract/ledger unit tests; native calls are explicit fakes, never Blender evidence."""

import json
from types import SimpleNamespace

import pytest

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy import uv_diagnostic as uv
from codex_blender_modeler.authoring_policy.epoch_history import EpochHistoryV01


@pytest.fixture
def fixture(tmp_path, monkeypatch):
    """Small exact-byte test records; deep admission is separately integration-tested."""
    root = tmp_path / "asset"
    root.mkdir()
    (root/"authoring_policy").mkdir()
    for name in ["mandate.json", "reference.bin", "scene.json", "blend.bin"]:
        (root / name).write_bytes(b"fixture " + name.encode())
    refs = {
        n: service.artifact(root, root / n)
        for n in ["mandate.json", "reference.bin", "scene.json", "blend.bin"]
    }
    history = EpochHistoryV01(
        job_id="asset",
        files={n: r for n, r in refs.items()},
        ledger_sequence=1,
        ledger_head_sha256="a" * 64,
        reserved_usage={},
        prior_declared_consumption={},
    )
    contract = uv.EvaluatedUVDiagnosticContractV01(
        diagnostic_id="uv-test",
        job_id="asset",
        original_request="fixture",
        mandate=refs["mandate.json"],
        reference=refs["reference.bin"],
        parent_epoch=refs["scene.json"],
        parent_workflow_id="wf-test",
        parent_paid_sequence=1,
        history=history,
        proof={"blend": refs["blend.bin"], "scene": refs["scene.json"]},
        source_before="b" * 64,
        source_after="c" * 64,
        source_validation=refs["scene.json"],
        script_sha256="d" * 64,
        targets=["barrel"],
    )
    monkeypatch.setattr(uv, "validate_contract", lambda root, c, live=False: c)
    monkeypatch.setattr(service, "source_digest", lambda: "c" * 64)
    return root, contract


@pytest.mark.parametrize(
    "field,value",
    [
        ("native_calls", 2),
        ("inventory_calls", 0),
        ("retries", 1),
        ("render_allowed", True),
        ("save_blend_allowed", True),
        ("human_approval", True),
    ],
)
def test_contract_cannot_expand_operations(fixture, field, value):
    """The bounded diagnostic contract cannot become a render, edit, retry or approval."""
    _, c = fixture
    with pytest.raises(ValueError):
        uv.EvaluatedUVDiagnosticContractV01.model_validate(c.model_dump() | {field: value})


def test_reservation_idempotent_and_renamed_contract_rejected(fixture):
    """An exact retry keeps the same paid reservation; renaming cannot add one."""
    root, c = fixture
    first = uv.reserve_diagnostic(root, c)
    assert uv.reserve_diagnostic(root, c) == first
    assert service.usage([first])["native_calls"] == 1
    assert service.usage([first])["inventory"] == 1
    with pytest.raises(service.AuthoringBoundaryError, match="already reserved"):
        uv.reserve_diagnostic(root, c.model_copy(update={"diagnostic_id": "renamed"}))


@pytest.mark.parametrize("change", ["cost", "source", "scene", "target", "operation", "sequence"])
def test_decision_exact_binding_rejects_tamper(fixture, change):
    """V08 fields cannot reprice or redirect an admitted exact reservation."""
    root, c = fixture
    decision = uv.reserve_diagnostic(root, c)
    changes = {
        "cost": {"cost": uv.COST.model_copy(update={"native_calls": 2})},
        "source": {"source_sha256": "f" * 64},
        "scene": {"current_source_sha256": "f" * 64},
        "target": {"target_sha256": "f" * 64},
        "operation": {"operation_id": "foreign"},
        "sequence": {"sequence": 3},
    }
    with pytest.raises(service.AuthoringBoundaryError):
        uv.validate_decision(root, decision.model_copy(update=changes[change]))


@pytest.mark.parametrize("fail", [False, True])
def test_native_one_shot_no_refund_or_retry(fixture, monkeypatch, fail):
    """A fake native success/failure consumes the one reservation and cannot be replayed."""
    from codex_blender_modeler import blender_runner

    root, c = fixture
    calls = []

    def native(script, args, **kwargs):
        """Record intended read-only invocation; never invoke Blender."""
        calls.append((script, kwargs))
        if fail:
            raise RuntimeError("fake native failure")
        output = root / uv.base_path(c) / "report.json"
        output.write_text(
            json.dumps(
                dict(
                    blend_sha256=c.proof["blend"].sha256,
                    blender_version="5.0.1",
                    saved_blend=False,
                    rendered=False,
                    input_sha_unchanged=True,
                    objects={"barrel": {}},
                )
            )
        )
        return SimpleNamespace(stdout="fake", stderr="", returncode=0)

    monkeypatch.setattr(blender_runner, "run_blender", native)
    if fail:
        with pytest.raises(RuntimeError, match="fake"):
            uv.run_diagnostic(root, c)
    else:
        uv.run_diagnostic(root, c)
    assert len(calls) == 1 and calls[0][1]["disable_autoexec"] is True
    result = json.loads((root / "authoring_policy/results/0002.json").read_bytes())
    assert result["outcome"] == ("failed" if fail else "succeeded")
    with pytest.raises(service.AuthoringBoundaryError, match="already started"):
        uv.run_diagnostic(root, c)
    assert len(calls) == 1
