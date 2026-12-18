"""Cumulative failed V05/source-repair history, using explicit synthetic fixtures only."""

import pytest
from test_authoring_continuation import scope  # noqa:F401
from test_authoring_continuation_boundary import continuation_job  # noqa:F401
from test_authoring_source_transition import plan, repaired  # noqa:F401
from test_detail_epoch import epoch_runtime, predecessor  # noqa:F401
from test_detail_epoch_source_repair import repair_case  # noqa:F401
from test_standard_supplement import proposal, runtime  # noqa:F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.detail_epoch_source_repair import append_source_repair
from codex_blender_modeler.authoring_policy.epoch_history import (
    make_epoch_history,
    validate_epoch_history,
)
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01


@pytest.fixture
def failed_repaired_epoch(repair_case):  # noqa:F811
    """Consume sixteen native slots and retain the actual synthetic failed result unchanged."""
    c = repair_case
    e = c.e
    append_source_repair(e.root, e.model, c.repair)
    target = plan(
        e.root,
        "repair-uv",
        intent="revise_asset",
        tools=("evaluate_candidate_revision", "promote_candidate_revision"),
    )
    with e.api.detail_epoch_context(e.root, e.artifact, workflow_id="repair-uv", role="uv_only"):
        item = service.reserve(
            e.root,
            operation_id="repair-uv",
            action="author_uv",
            target_sha256=target,
            current_source_sha256=e.model.baseline_scene.sha256,
            reason="Synthetic failed native fixture",
            cost=AuthoringCostV01(
                build=4,
                inventory=4,
                qa_sets=2,
                qa_evaluations=2,
                diagnostic_images=8,
                promotion=1,
                native_calls=16,
            ),
        )
        service.close(e.root, item, outcome="failed", result_sha256="e" * 64)
    return e


def test_failed_repaired_v05_full_history_preserves_consumption(failed_repaired_epoch):
    """Collect actual V05 plus repair bytes without resetting failed use or editing originals."""
    e = failed_repaired_epoch
    before = {p: p.read_bytes() for p in e.root.rglob("*") if p.is_file()}
    history = make_epoch_history(e.repo, e.root)
    chain = validate_epoch_history(e.root, history)
    assert chain[-1].schema_version == "0.5.0"
    assert chain[-1].source_sha256 == "a" * 64
    assert history.reserved_usage["native_calls"] == e.history.reserved_usage["native_calls"] + 16
    assert history.reserved_usage["uv_authoring"] == 1
    assert any(name.endswith("/source_repair.json") for name in history.files)
    assert all(path.read_bytes() == raw for path, raw in before.items())


@pytest.mark.parametrize("fault", ["repair", "activation", "child", "refund"])
def test_v05_history_rejects_missing_authority_and_refund(failed_repaired_epoch, fault):
    """Even reserialized history cannot omit exact source authority or hide charged work."""
    e = failed_repaired_epoch
    history = make_epoch_history(e.repo, e.root)
    data = history.model_dump(mode="json")
    if fault == "refund":
        data["reserved_usage"]["native_calls"] -= 16
    else:
        suffix = "/source_repair.json" if fault == "repair" else "/activation.json"
        name = next(
            n
            for n in data["files"]
            if (
                n.startswith("authoring_policy/detail_epoch_children/")
                if fault == "child"
                else n.startswith("authoring_policy/detail_epochs/") and n.endswith(suffix)
            )
        )
        del data["files"][name]
    with pytest.raises((ValueError, KeyError)):
        validate_epoch_history(e.root, type(history).model_validate(data))


@pytest.mark.parametrize(
    "case", ["declared_log", "undeclared_json", "tampered_log", "authority_log"]
)
def test_collector_retains_explicit_opaque_evidence_without_relaxing_authority(
    failed_repaired_epoch, case
):
    """A traceback named .json remains hashed failed evidence, not parsed or rewritten authority."""
    from codex_blender_modeler.authoring_policy.epoch_history import collect_epoch_history

    e = failed_repaired_epoch
    path = e.root / (
        "authoring_policy/failed_authority.json"
        if case == "authority_log"
        else "epoch_inputs/failed_cli.json"
    )
    path.write_bytes(b"Traceback: explicitly synthetic failed command log, not JSON")
    reference = service.artifact(e.root, path)
    key = "evidence" if case != "undeclared_json" else "required_structured_input"
    service.publish(
        e.root / "authoring_policy/fixture_evidence.json",
        dict(
            schema_version="0.1.0",
            source_before="a" * 64,
            source_after="b" * 64,
            passed=True,
            **{key: [reference.model_dump()]},
        ),
    )
    if case == "tampered_log":
        path.write_bytes(b"changed")
    if case == "declared_log":
        files = collect_epoch_history(e.repo, e.root)
        assert reference.path in files
        assert service.sha256_file(files[reference.path]) == reference.sha256
    else:
        with pytest.raises(ValueError):
            collect_epoch_history(e.repo, e.root)
