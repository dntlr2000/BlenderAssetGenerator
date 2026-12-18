"""Exact quality-pair model transition; synthetic authority validator is explicit."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace as NS

import pytest

from codex_blender_modeler.authoring_policy import detail_epoch, quality_paired, service
from codex_blender_modeler.authoring_policy.quality_model_binding import (
    committed_quality_model_hash,
)
from codex_blender_modeler.orchestration.models import WorkflowRequest, WorkflowStep


@pytest.fixture
def binding(tmp_path, monkeypatch):
    """Build exact typed request and step; mock only the separate pair authority proof."""
    root = tmp_path

    def write(name, value):
        """Write synthetic owned fixture bytes."""
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(value))
        return service.artifact(root, p)

    proposed = write("paired.json", {})
    epoch = write("epoch.json", {})
    model = NS(
        schema_version="0.5.0",
        epoch_id="e",
        paired_modeling_plan=proposed,
        retained_modeling_plan=NS(sha256="a" * 64),
    )
    request = WorkflowRequest(
        workflow_id="w",
        job_id=root.name,
        raw_request="test",
        requested_scope="geometry_only",
        created_at=datetime.now(UTC),
        execution_policy="standard",
        delivery_scope="preview_only",
        intent_hint="revise_asset",
        revision_strategy="candidate_review",
        authoring_detail_epoch=dict(kind="authoring_detail_epoch", **epoch.model_dump()),
        paired_modeling_plan_path=proposed.path,
        paired_modeling_plan_sha256=proposed.sha256,
    )
    req = write("workflows/w/request.json", request.model_dump(mode="json"))
    step = WorkflowStep(
        step_id="revision.promote",
        title="Promote",
        phase="geometry",
        execution_mode="host",
        tool_name="promote_candidate_revision",
        parameters=dict(paired_workflow_id="w", paired_modeling_plan_path=proposed.path),
    )
    write(
        "workflows/w/plan.json",
        dict(
            workflow_id="w",
            job_id=root.name,
            request_sha256=req.sha256,
            steps=[step.model_dump(mode="json")],
        ),
    )
    write("authoring_policy/detail_epochs/e/quality_pair/receipt.json", {})
    write("authoring_policy/detail_epochs/e/quality_pair/intent.json", dict(workflow_id="w"))
    monkeypatch.setattr(detail_epoch, "parse_detail_epoch", lambda _: model)
    seen = []
    monkeypatch.setattr(
        quality_paired, "validate_committed_quality_pair", lambda *a: seen.append(a)
    )
    return NS(root=root, step=step, model=model, seen=seen, write=write)


def test_exact_committed_transition(binding):
    """Only the declared committed hash replaces its exact prior model binding."""
    b = binding
    assert (
        committed_quality_model_hash(b.root, b.step, "a" * 64)
        == b.model.paired_modeling_plan.sha256
    )
    assert len(b.seen) == 1


@pytest.mark.parametrize("change", ["before", "step", "owner", "request"])
def test_changed_binding_rejected(binding, change):
    """Unknown model edits and cross-workflow journals never become expected supersession."""
    b = binding
    old = "a" * 64
    if change == "before":
        old = "b" * 64
    elif change == "step":
        b.step.parameters["extra"] = "tampered"
    elif change == "owner":
        b.write(
            "authoring_policy/detail_epochs/e/quality_pair/intent.json", dict(workflow_id="other")
        )
    else:
        b.write("workflows/w/request.json", {})
    with pytest.raises(ValueError):
        committed_quality_model_hash(b.root, b.step, old)


def test_quality_pair_preserves_paid_input_fingerprint(tmp_path, monkeypatch):
    """Only proven paired supersession retains before identity; unknown edits change the hash."""
    from codex_blender_modeler.authoring_policy import quality_model_binding
    from codex_blender_modeler.orchestration import service as workflows

    root = tmp_path
    (root / "analysis").mkdir()
    (root / "analysis/modeling_plan.json").write_bytes(b"before")
    before = service.sha256_file(root / "analysis/modeling_plan.json")
    wr = root / "workflows/w"
    wr.mkdir(parents=True)
    (wr / "plan.json").write_text("{}")
    monkeypatch.setattr(workflows, "job_dir", lambda _: root)
    step = WorkflowStep(
        step_id="revision.evaluate",
        title="Evaluate",
        phase="geometry",
        execution_mode="host",
        tool_name="evaluate_candidate_revision",
        parameters=dict(
            expected_modeling_plan_sha256=before,
            expected_assembly_consistency_policy="strict",
            paired_modeling_plan_path="paired.json",
            paired_workflow_id="w",
        ),
    )
    plan = NS(job_id=root.name, workflow_id="w", request_sha256="a" * 64)
    request = NS(primary_reference=None)
    monkeypatch.setattr(quality_model_binding, "committed_quality_model_hash", lambda *a: None)
    original = workflows._step_input_fingerprint(plan, request, step, {})
    (root / "analysis/modeling_plan.json").write_bytes(b"after")
    assert workflows._step_input_fingerprint(plan, request, step, {}) != original
    monkeypatch.setattr(
        quality_model_binding,
        "committed_quality_model_hash",
        lambda *a: service.sha256_file(root / "analysis/modeling_plan.json"),
    )
    assert workflows._step_input_fingerprint(plan, request, step, {}) == original
