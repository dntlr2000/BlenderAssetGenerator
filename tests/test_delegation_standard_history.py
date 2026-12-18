"""Typed Standard history remains evidence, never retroactive AQ authority."""

import json
from types import SimpleNamespace

import pytest

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01
from codex_blender_modeler.autonomy_v2.delegation_models import parse_fidelity_campaign
from codex_blender_modeler.autonomy_v2.standard_history import (
    make_standard_history_binding,
    validate_standard_binding,
    validate_standard_history,
)


@pytest.fixture
def history(tmp_path, monkeypatch):
    """Create real immutable synthetic Standard records without claiming asset quality."""
    root = tmp_path / "workspaces" / "standard"
    (root / "input").mkdir(parents=True)
    reference = root / "input/reference.png"
    reference.write_bytes(b"fixture image")
    (root / "analysis").mkdir()
    (root / "analysis/scene_spec.json").write_text(json.dumps({"job_id": "standard"}))
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    service.create_mandate(root, request="Build fixture model", reference=reference)
    first = service.reserve(
        root,
        operation_id="wf-initial",
        action="author_initial",
        target_sha256="b" * 64,
        current_source_sha256="c" * 64,
        reason="fixture",
        cost=AuthoringCostV01(build=2, qa_sets=1),
    )
    service.close(root, first, outcome="failed", result_sha256="d" * 64)
    service.reserve(
        root,
        operation_id="wf-unfinished",
        action="change_camera",
        target_sha256="e" * 64,
        current_source_sha256="f" * 64,
        reason="fixture pending",
        cost=AuthoringCostV01(build=4, qa_sets=2),
    )
    binding = make_standard_history_binding(tmp_path, root)
    return SimpleNamespace(repo=tmp_path, root=root, binding=binding)


def test_exact_history_retains_failed_and_unfinished_consumption(history):
    """Failure and missing result records never refund capacity or become acceptance."""
    b = history.binding
    assert b.reserved_usage["build"] == 6
    assert b.reserved_usage["local_material_revisions"] == 1
    assert b.ledger_sequence == 2 and b.human_acceptance is False
    assert len(validate_standard_binding(history.repo, b)) == 2
    asset = SimpleNamespace(
        standard_history=[b], reference=SimpleNamespace(sha256=b.reference_sha256)
    )
    validate_standard_history(history.repo, asset, history.repo / "workspaces")


@pytest.mark.parametrize("change", ["refund", "head", "missing", "extra", "prior"])
def test_false_history_declarations_fail(history, change):
    """Bind exact chain/head/counters instead of accepting the proposal author's claims."""
    b = history.binding
    data = b.model_dump(mode="json")
    if change == "refund":
        data["reserved_usage"]["build"] = 0
    if change == "head":
        data["ledger_head_sha256"] = "f" * 64
    if change == "missing":
        del data["files"]["authoring_policy/decisions/0002.json"]
    if change == "extra":
        data["ledger_sequence"] = 3
    if change == "prior":
        data["prior_declared_consumption"] = {"build": 2}
    altered = type(b).model_validate_json(json.dumps(data))
    with pytest.raises(ValueError):
        validate_standard_binding(history.repo, altered)


def test_discoverable_standard_job_cannot_be_omitted(history):
    """A matching Standard job in configured history cannot vanish from the new proposal."""
    asset = SimpleNamespace(
        standard_history=[], reference=SimpleNamespace(sha256=history.binding.reference_sha256)
    )
    with pytest.raises(ValueError, match="omitted"):
        validate_standard_history(history.repo, asset, history.repo / "workspaces")


def test_changed_result_bytes_fail(history):
    """Historical records stay raw-byte immutable, including failed result records."""
    (history.root / "authoring_policy/results/0001.json").write_text("{}")
    with pytest.raises(ValueError):
        validate_standard_binding(history.repo, history.binding)


def test_changed_live_inventory_fails(history):
    """New Standard activity invalidates the frozen proposal rather than silently ignoring it."""
    state = history.root / "workflows/new/state.json"
    state.parent.mkdir(parents=True)
    state.write_text("{}")
    asset = SimpleNamespace(
        standard_history=[history.binding],
        reference=SimpleNamespace(sha256=history.binding.reference_sha256),
    )
    with pytest.raises(ValueError, match="inventory"):
        validate_standard_history(history.repo, asset, history.repo / "workspaces")


def test_path_escape_and_negative_counters_rejected(history):
    """Typed history rejects portable-path traversal and negative consumed amounts."""
    data = history.binding.model_dump(mode="json")
    data["files"]["../escape"] = next(iter(data["files"].values()))
    with pytest.raises(ValueError):
        type(history.binding).model_validate_json(json.dumps(data))
    data = history.binding.model_dump(mode="json")
    data["reserved_usage"]["build"] = -1
    with pytest.raises(ValueError):
        type(history.binding).model_validate_json(json.dumps(data))


def test_unknown_campaign_version_not_guessed():
    """Only explicitly supported versions can reach a planning host."""
    with pytest.raises(ValueError, match="unknown"):
        parse_fidelity_campaign('{"schema_version":"9.0.0"}')
