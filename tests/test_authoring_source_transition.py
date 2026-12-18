"""Verify explicit zero-extension source repair without weakening legacy continuation."""

import json
from types import SimpleNamespace

import pytest
from test_authoring_continuation import scope  # noqa: F401
from test_authoring_continuation_boundary import continuation_job  # noqa: F401

from codex_blender_modeler.authoring_policy import continuation, service
from codex_blender_modeler.authoring_policy.models import (
    AuthoringCostV01,
    AuthoringSourceTransitionV02,
    parse_authoring_continuation,
)


@pytest.fixture
def repaired(scope):  # noqa: F811
    """Retain real original authority/usage while selecting the separate source-repair version."""
    values = scope.model.model_dump(mode="json")
    mandate = json.loads((scope.root / "authoring_policy/mandate.json").read_bytes())
    values.update(
        schema_version="0.2.0",
        request=mandate["request"],
        request_sha256=mandate["request_sha256"],
        resource_delta=AuthoringCostV01().model_dump(),
    )
    model = AuthoringSourceTransitionV02.model_validate_json(json.dumps(values))
    path = scope.root / "continuation_inputs/source-repair.json"
    service.publish(path, model)
    return SimpleNamespace(
        root=scope.root, model=model, artifact=service.artifact(scope.root, path)
    )


def plan(root, workflow, intent="visual_qa", tools=("run_visual_qa",)):
    """Publish fixture-only host steps so native costs are recomputed, not caller supplied."""
    value = {
        "intent": intent,
        "steps": [
            {"step_id": f"host-{i}", "execution_mode": "host", "tool_name": name}
            for i, name in enumerate(tools)
        ],
    }
    p = root / f"workflows/{workflow}/plan.json"
    service.publish(p, value)
    return service.sha256_file(p)


def reserve(repaired, workflow="qa-next", **changes):
    """Reserve the exact fixture QA role against its original unchanged ceilings."""
    h = plan(repaired.root, workflow)
    values = dict(
        operation_id=workflow,
        action="qa",
        target_sha256=h,
        current_source_sha256=repaired.model.baseline_scene.sha256,
        reason="isolated repair contract test",
        cost=AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1),
    )
    values.update(changes)
    return service.reserve(repaired.root, **values)


def test_repair_retains_prefix_caps_and_appends_v03(repaired):
    """A new source never refunds prior reservations or writes the original mandate."""
    root = repaired.root
    before = {
        p: p.read_bytes()
        for p in [
            root / "authoring_policy/mandate.json",
            root / "authoring_policy/decisions/0001.json",
        ]
    }
    with continuation.continuation_context(
        root, repaired.artifact, workflow_id="qa-next", role="final_qa"
    ):
        continuation.activate_continuation(root)
        decision = reserve(repaired)
        assert decision.schema_version == "0.3.0"
        mandate = service.load_mandate(root)
        assert continuation.effective_limits(root, mandate)["qa_sets"] == 7
        assert service.usage(service.decisions(root, mandate))["qa_sets"] == 7
    assert all(p.read_bytes() == raw for p, raw in before.items())


def test_repair_rejects_extra_budget(repaired):
    """Even a single additional QA unit cannot be added to the source repair contract."""
    values = repaired.model.model_dump(mode="json")
    values["resource_delta"]["qa_sets"] = 1
    with pytest.raises(ValueError, match="cannot add"):
        AuthoringSourceTransitionV02.model_validate_json(json.dumps(values))


def test_repair_still_enforces_lifetime_budget(repaired):
    """Two QA sets exceed the fixture's single remaining set; no decision is published."""
    root = repaired.root
    h = plan(
        root,
        "camera-next",
        "revise_asset",
        ("evaluate_candidate_revision", "promote_candidate_revision"),
    )
    with continuation.continuation_context(
        root, repaired.artifact, workflow_id="camera-next", role="revision"
    ):
        continuation.activate_continuation(root)
        with pytest.raises(service.AuthoringBoundaryError, match="budget exhausted"):
            service.reserve(
                root,
                operation_id="camera-next",
                action="change_camera",
                target_sha256=h,
                current_source_sha256=repaired.model.baseline_scene.sha256,
                reason="fixture",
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
    assert not (root / "authoring_policy/decisions/0002.json").exists()


def test_repair_rejects_request_rewording(repaired):
    """A reformulated production request cannot stand in for the authorized original."""
    import hashlib

    values = repaired.model.model_dump(mode="json")
    values["request"] = "Create unrelated work"
    values["request_sha256"] = hashlib.sha256(values["request"].encode()).hexdigest()
    p = repaired.root / "continuation_inputs/reworded.json"
    service.publish(p, values)
    with pytest.raises(service.AuthoringBoundaryError, match="original request"):
        with continuation.continuation_context(repaired.root, service.artifact(repaired.root, p)):
            pass


def test_repair_rejects_old_operation_and_strategy_switch(repaired):
    """A historical operation cannot gain the new source context or refundable retry."""
    with continuation.continuation_context(
        repaired.root, repaired.artifact, workflow_id="old-pending", role="final_qa"
    ):
        continuation.activate_continuation(repaired.root)
        with pytest.raises(service.AuthoringBoundaryError, match="historical operation"):
            reserve(repaired, "old-pending")


def test_version_dispatch_and_material_role(repaired):
    """Material scope is additive only for the new version; V01 role mapping stays closed."""
    from codex_blender_modeler.orchestration.continuation_scope import _role

    assert parse_authoring_continuation(repaired.model.model_dump_json().encode()) == repaired.model
    assert _role("material_authoring", True) == "material"
    with pytest.raises(service.AuthoringBoundaryError):
        _role("material_authoring")


def test_public_camera_plan_uses_original_budget_and_no_user_approval(continuation_job):  # noqa: F811
    """Exercise the real planning wrapper/staging/guard path using only synthetic fixtures."""
    from codex_blender_modeler.orchestration import service as workflow

    root, contract, intent_path, old = continuation_job
    mandate = json.loads((root / "authoring_policy/mandate.json").read_bytes())
    values = json.loads((root / contract).read_bytes())
    values.update(
        schema_version="0.2.0",
        request=mandate["request"],
        request_sha256=mandate["request_sha256"],
        resource_delta=AuthoringCostV01().model_dump(),
    )
    model = AuthoringSourceTransitionV02.model_validate_json(json.dumps(values))
    service.publish(root / "fixture/source-repair.json", model)
    # Alter explicitly synthetic fixture setup before invoking any operation.
    intent = json.loads((root / intent_path).read_bytes())
    basis_path = root / intent["basis_review"]["path"]
    basis = json.loads(basis_path.read_bytes())
    basis["findings"][0]["kind"] = "camera_assumption"
    basis_path.write_text(json.dumps(basis), encoding="utf-8")
    intent.update(purpose="camera", proposed_strategy=intent["previous_strategy"])
    intent["basis_review"]["sha256"] = service.sha256_file(basis_path)
    service.publish(root / "fixture/camera-intent.json", intent)
    prefix = {p: p.read_bytes() for p in (root / "authoring_policy/decisions").glob("*.json")}
    state = workflow.plan_workflow(
        "Correct synthetic camera after verified runtime repair",
        job_id=root.name,
        intent="revise_asset",
        scope="geometry_only",
        revision_strategy="candidate_review",
        authoring_revision_intent_path="fixture/camera-intent.json",
        authoring_continuation_path="fixture/source-repair.json",
    )
    records = sorted((root / "authoring_policy/decisions").glob("*.json"))
    decision = json.loads(records[-1].read_bytes())
    assert decision["schema_version"] == "0.3.0"
    assert decision["action"] == "change_camera"
    assert decision["operation_id"] == state.workflow_id
    assert decision["human_approval"] is False
    assert decision["cost"]["qa_sets"] == 2
    assert all(p.read_bytes() == raw for p, raw in prefix.items())
    assert not list((root / "workflows").glob("*/approvals/*.json"))
