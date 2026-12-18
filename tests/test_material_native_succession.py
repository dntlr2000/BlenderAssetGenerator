"""Paid native snapshots authorize only their exact canonical material outputs."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace as NS

import pytest
from test_quality_epoch import (  # noqa:F401
    continuation_job,
    epoch_runtime,
    failed_parent,
    material_epoch,
    plan,
    predecessor,
    proposal,
    quality_epoch,
    repaired,
    runtime,
    scope,
)

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01
from codex_blender_modeler.authoring_policy.native_output_succession import (
    proven_material_native_alias,
)
from codex_blender_modeler.orchestration.models import (
    ArtifactFreshness,
    WorkflowAttempt,
    WorkflowPlan,
    WorkflowRequest,
    WorkflowStep,
)
from codex_blender_modeler.orchestration.service import _artifact_fingerprint


@pytest.fixture
def material_native(quality_epoch):  # noqa:F811
    """Use real finite reservation and typed plan; native success evidence is synthetic here."""
    c = quality_epoch
    root = c.e.root
    api = c.e.api
    wf = "material-native"
    folder = root / f"workflows/{wf}"
    service.publish(root / "quality-test.json", c.model)
    ref = service.artifact(root, root / "quality-test.json")
    now = datetime.now(UTC)
    request = WorkflowRequest(
        workflow_id=wf,
        job_id=root.name,
        raw_request="Fixture material only",
        requested_scope="material_only",
        intent_hint="material_authoring",
        delivery_scope="preview_only",
        authoring_detail_epoch=ref.model_dump(),
        created_at=now,
    )
    service.publish(folder / "request.json", request)
    plan_model = WorkflowPlan(
        workflow_id=wf,
        job_id=root.name,
        request_sha256=service.sha256_file(folder / "request.json"),
        routing_sha256="a" * 64,
        intent="material_authoring",
        scope="material_only",
        destination=dict(requested={}, status="not_requested", reason="Fixture"),
        steps=[
            WorkflowStep(
                step_id="material.build",
                title="Build",
                phase="material",
                execution_mode="host",
                tool_name="build_scene",
                outputs=[
                    dict(
                        artifact_id="material.validation",
                        path=f"workflows/{wf}/snapshot.json",
                        source_path="reports/validation.json",
                        lifecycle="workflow_snapshot",
                    )
                ],
            )
        ],
        terminal_step_id="material.build",
        created_at=now,
    )
    service.publish(folder / "plan.json", plan_model)
    with api.detail_epoch_context(root, ref, workflow_id=wf, role="material"):
        api.activate(root)
        paid = service.reserve(
            root,
            operation_id=wf,
            action="revise_local_material",
            target_sha256=service.sha256_file(folder / "plan.json"),
            current_source_sha256=c.model.baseline_scene.sha256,
            reason="Fixture",
            cost=AuthoringCostV01(build=1, native_calls=1),
        )
    pp = root / f"authoring_policy/decisions/{paid.sequence:04d}.json"
    service.publish(
        folder / "authoring_binding.json",
        dict(
            reservation=pp.relative_to(root).as_posix(), reservation_sha256=service.sha256_file(pp)
        ),
    )
    service.publish(folder / "snapshot.json", dict(ok=True, errors=[]))
    digest = service.sha256_file(folder / "snapshot.json")
    output = ArtifactFreshness(
        artifact_id="material.validation",
        path=f"workflows/{wf}/snapshot.json",
        sha256=digest,
        integrity="valid",
        currency="current",
        verification="verified",
        reason="Synthetic native output",
    )
    attempt = WorkflowAttempt(
        attempt_id="attempt-0001-test",
        workflow_id=wf,
        job_id=root.name,
        step_id="material.build",
        plan_sha256=service.sha256_file(folder / "plan.json"),
        input_fingerprint="b" * 64,
        status="succeeded",
        output_fingerprint=_artifact_fingerprint([output]),
        outputs=[output],
        started_at=now,
        completed_at=now,
    )
    ap = folder / "attempts/material.build/attempt-0001-test.json"
    service.publish(ap, attempt)
    return NS(root=root, model=c.model, digest=digest, attempt=attempt, path=ap)


def test_material_native_exact_snapshot(material_native):
    """A paid successful exact snapshot is accepted; arbitrary reports and hashes are not."""
    c = material_native
    assert proven_material_native_alias(c.root, c.model, "reports/validation.json", c.digest)
    assert not proven_material_native_alias(c.root, c.model, "reports/validation.json", "f" * 64)
    assert not proven_material_native_alias(c.root, c.model, "private-user-file.json", c.digest)


@pytest.mark.parametrize(
    "change", ["failed", "wrong-plan", "wrong-fingerprint", "tampered-snapshot"]
)
def test_material_native_success_cannot_be_forged(material_native, change):
    """Incomplete, changed or differently bound native evidence cannot supersede history."""
    c = material_native
    data = c.attempt.model_dump(mode="json")
    if change == "failed":
        data.update(status="failed", error_type="Test", error_message="Test failure")
    if change == "wrong-plan":
        data["plan_sha256"] = "f" * 64
    if change == "wrong-fingerprint":
        data["output_fingerprint"] = "f" * 64
    if change == "tampered-snapshot":
        (c.root / data["outputs"][0]["path"]).write_text('{"ok":false}')
    c.path.write_text(json.dumps(data))
    try:
        result = proven_material_native_alias(c.root, c.model, "reports/validation.json", c.digest)
    except (ValueError, service.AuthoringBoundaryError):
        result = False
    assert result is False

