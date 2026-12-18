"""Pure supplement proposals preserve history without authorizing execution."""

import json
from types import SimpleNamespace

import pytest
from test_authoring_continuation import scope  # noqa: F401
from test_authoring_continuation_boundary import continuation_job  # noqa: F401
from test_authoring_source_transition import repaired  # noqa: F401

from codex_blender_modeler.authoring_policy import continuation, service
from codex_blender_modeler.authoring_policy.models import AuthoringCostV01, AuthoringMandateV01
from codex_blender_modeler.authoring_policy.supplement import (
    StandardSupplementLimitsV01,
    StandardSupplementProposalV01,
    validate_supplement_proposal,
)
from codex_blender_modeler.autonomy_v2.standard_history import make_standard_history_binding
from codex_blender_modeler.models import SceneSpec


@pytest.fixture
def proposal(repaired):  # noqa: F811
    """Construct an actual legacy fixture chain and an unsigned pending proposal."""
    root = repaired.root
    with continuation.continuation_context(root, repaired.artifact):
        continuation.activate_continuation(root)
    repo = root.parent
    service.publish(root / "supplement_inputs/check.json", {"purpose": "synthetic isolated check"})
    service.publish(
        root / "supplement_inputs/source_validation.json",
        {
            "schema_version": "0.1.0",
            "source_before": repaired.model.source_after,
            "source_after": service.source_digest(),
            "passed": True,
            "evidence": [
                service.artifact(root, root / "supplement_inputs/check.json").model_dump()
            ],
        },
    )
    mandate = AuthoringMandateV01.model_validate_json(
        (root / "authoring_policy/mandate.json").read_bytes()
    )
    scene = SceneSpec.model_validate_json((root / "analysis/scene_spec.json").read_bytes())
    value = StandardSupplementProposalV01(
        job_id=root.name,
        original_request=mandate.request,
        original_request_sha256=mandate.request_sha256,
        continuation_authority_excerpt=mandate.request,
        mandate=service.artifact(root, root / "authoring_policy/mandate.json"),
        prior_transition=service.artifact(root, root / "authoring_policy/continuation.json"),
        source_validation=service.artifact(root, root / "supplement_inputs/source_validation.json"),
        reference=mandate.reference,
        baseline_scene=service.artifact(root, root / "analysis/scene_spec.json"),
        history=make_standard_history_binding(repo, root),
        source_before=repaired.model.source_after,
        proposed_source_sha256=service.source_digest(),
        limits=StandardSupplementLimitsV01(
            resources=AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1)
        ),
        target_ids=[scene.objects[0].id],
        defect="fixture material mismatch",
    )
    return SimpleNamespace(repo=repo, root=root, value=value)


def test_pure_proposal_no_side_effects(proposal):
    """A valid proposal neither changes history nor implies a usable budget."""
    before = {
        p.relative_to(proposal.root): p.read_bytes()
        for p in proposal.root.rglob("*")
        if p.is_file()
    }
    result = validate_supplement_proposal(proposal.repo, proposal.root, proposal.value)
    assert result["executable"] is False and result["status"] == "proposal_valid_not_activated"
    after = {
        p.relative_to(proposal.root): p.read_bytes()
        for p in proposal.root.rglob("*")
        if p.is_file()
    }
    assert before == after


@pytest.mark.parametrize(
    "field,value",
    [
        ("camera_changes", 1),
        ("total_versions", 4),
        ("local_material_revisions", 3),
        ("technical_retries", 1),
    ],
)
def test_limits_reject_expansion(field, value):
    """No camera, repeated retry, or unbounded correction authority is proposed."""
    data = dict(
        resources=AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1), **{field: value}
    )
    with pytest.raises(ValueError):
        StandardSupplementLimitsV01(**data)


@pytest.mark.parametrize(
    "field", ["proposed_source_sha256", "source_before", "original_request_sha256"]
)
def test_identity_changes_fail(proposal, field):
    """Exact source and original request identities cannot be relabeled."""
    data = proposal.value.model_dump(mode="json")
    data[field] = "f" * 64
    with pytest.raises(ValueError):
        changed = StandardSupplementProposalV01.model_validate_json(json.dumps(data))
        validate_supplement_proposal(proposal.repo, proposal.root, changed)


def test_stale_scene_rejected(proposal):
    """Current scene bytes cannot change between proposal construction and validation."""
    (proposal.root / "analysis/scene_spec.json").write_text("{}")
    with pytest.raises(service.AuthoringBoundaryError):
        validate_supplement_proposal(proposal.repo, proposal.root, proposal.value)


@pytest.fixture
def runtime(proposal, monkeypatch):
    """Use only an isolated fixture repository for activation and reservation tests."""
    from codex_blender_modeler.authoring_policy import supplement_runtime as runtime

    monkeypatch.setattr(runtime, "_repo", lambda root: proposal.repo)
    path = proposal.root / "supplement_inputs/proposal.json"
    service.publish(path, proposal.value)
    return SimpleNamespace(
        **vars(proposal), artifact=service.artifact(proposal.root, path), api=runtime
    )


def test_activate_once_preserves_old_records(runtime):
    """One exact activation is idempotent, with no changed old authority or charged use."""
    root, api = runtime.root, runtime.api
    old = {p: p.read_bytes() for p in (root / "authoring_policy").rglob("*.json")}
    with api.supplement_context(root, runtime.artifact):
        first = api.activate(root)
        assert api.activate(root) == first
        assert (
            service.usage(service.decisions(root, service.load_mandate(root)))
            == runtime.value.history.reserved_usage
        )
    assert all(p.read_bytes() == raw for p, raw in old.items())
    assert (root / "analysis/supplement_v01/history/analysis/scene_spec.json").exists()


def test_qa_reserved_once_and_old_operation_denied(runtime):
    """New QA consumes its own finite reserve; old pending work never inherits it."""
    from test_authoring_source_transition import plan

    root, api = runtime.root, runtime.api
    target = plan(root, "new-final")
    with api.supplement_context(root, runtime.artifact, workflow_id="new-final", role="final_qa"):
        api.activate(root)
        values = dict(
            operation_id="new-final",
            action="qa",
            target_sha256=target,
            current_source_sha256=runtime.value.baseline_scene.sha256,
            reason="isolated fixture",
            cost=AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1),
        )
        decision = service.reserve(root, **values)
        assert decision.schema_version == "0.4.0"
        with pytest.raises(service.AuthoringBoundaryError, match="already reserved"):
            service.reserve(root, **values)
        service.close(root, decision, outcome="succeeded", result_sha256="a" * 64)
    next_target = plan(root, "second-final")
    with api.supplement_context(
        root, runtime.artifact, workflow_id="second-final", role="final_qa"
    ):
        values.update(operation_id="second-final", target_sha256=next_target)
        with pytest.raises(service.AuthoringBoundaryError, match="allowance exhausted"):
            service.reserve(root, **values)
    with api.supplement_context(root, runtime.artifact, workflow_id="old-pending", role="final_qa"):
        with pytest.raises(service.AuthoringBoundaryError, match="historical"):
            api.require_operation(root, "old-pending", "final_qa")


def test_singleton_replacement_and_scene_mutation_rejected(runtime):
    """Changed contract and unproven canonical drift cannot be accepted on resume."""
    root, api = runtime.root, runtime.api
    with api.supplement_context(root, runtime.artifact):
        api.activate(root)
    other = runtime.value.model_copy(update={"defect": "different contract"})
    path = root / "supplement_inputs/other.json"
    service.publish(path, other)
    with pytest.raises(service.AuthoringBoundaryError, match="different supplement"):
        with api.supplement_context(root, service.artifact(root, path)):
            pass


@pytest.mark.parametrize("mutation", ["source", "prefix", "validation", "scene"])
def test_active_tamper_fails_closed(runtime, monkeypatch, mutation):
    """Runtime, prefix, evidence, and unproven scene changes invalidate active scope."""
    root, api = runtime.root, runtime.api
    with api.supplement_context(root, runtime.artifact):
        api.activate(root)
    if mutation == "source":
        monkeypatch.setattr(service, "source_digest", lambda: "f" * 64)
    elif mutation == "prefix":
        (root / "authoring_policy/decisions/0001.json").write_text("{}")
    elif mutation == "validation":
        (root / "supplement_inputs/check.json").write_text("{}")
    else:
        scene = json.loads((root / "analysis/scene_spec.json").read_bytes())
        scene["asset_name"] = "tampered"
        (root / "analysis/scene_spec.json").write_text(json.dumps(scene))
    with pytest.raises((ValueError, service.AuthoringBoundaryError)):
        with api.supplement_context(root, runtime.artifact):
            pass


def test_cancelled_workflow_and_extra_native_cost_fail(runtime):
    """No retry or undeclared closure calls can draw the prepaid final-QA slot."""
    from test_authoring_source_transition import plan

    root, api = runtime.root, runtime.api
    target = plan(root, "excess-cost", tools=("run_visual_qa", "build_asset"))
    with api.supplement_context(root, runtime.artifact, workflow_id="excess-cost", role="final_qa"):
        api.activate(root)
        with pytest.raises(service.AuthoringBoundaryError):
            service.reserve(
                root,
                operation_id="excess-cost",
                action="qa",
                target_sha256=target,
                current_source_sha256=runtime.value.baseline_scene.sha256,
                reason="fixture",
                cost=AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1),
            )
    service.publish(root / "workflows/cancelled/state.json", {"status": "cancelled"})
    with api.supplement_context(root, runtime.artifact, workflow_id="cancelled", role="material"):
        with pytest.raises(service.AuthoringBoundaryError, match="cancelled"):
            api.require_operation(root, "cancelled", "material")


@pytest.mark.parametrize(
    "field,value",
    [
        ("executable", True),
        ("human_approval", True),
        ("delivery_allowed", True),
        ("status", "approved"),
    ],
)
def test_proposal_never_serializes_user_approval(proposal, field, value):
    """Host request policy cannot be serialized as human approval or active execution."""
    data = proposal.value.model_dump(mode="json")
    data[field] = value
    with pytest.raises(ValueError):
        StandardSupplementProposalV01.model_validate_json(json.dumps(data))


def test_activation_receipt_is_required_and_interrupted_publish_resumes(runtime, monkeypatch):
    """A singleton without a receipt cannot reserve; verified finalization is idempotent."""
    from test_authoring_source_transition import plan

    root, api = runtime.root, runtime.api
    real_publish = service.publish

    def interrupt_receipt(path, model):
        """Simulate interruption after exact singleton publication, before its receipt."""
        if path.name == "supplement_activation.json":
            raise RuntimeError("isolated simulated interruption")
        return real_publish(path, model)

    monkeypatch.setattr(service, "publish", interrupt_receipt)
    with api.supplement_context(root, runtime.artifact):
        with pytest.raises(RuntimeError, match="simulated"):
            api.activate(root)
    assert (root / api.SINGLETON).exists() and not (root / api.ACTIVATION).exists()
    monkeypatch.setattr(service, "publish", real_publish)
    target = plan(root, "new-final")
    with api.supplement_context(root, runtime.artifact, workflow_id="new-final", role="final_qa"):
        with pytest.raises(FileNotFoundError):
            service.reserve(
                root,
                operation_id="new-final",
                action="qa",
                target_sha256=target,
                current_source_sha256=runtime.value.baseline_scene.sha256,
                reason="fixture",
                cost=AuthoringCostV01(qa_sets=1, qa_evaluations=1, native_calls=1),
            )
        api.activate(root)
        raw = (root / api.ACTIVATION).read_bytes()
        receipt = api.SupplementActivationV01.model_validate_json(raw)
        assert receipt.human_approval is False
        assert receipt.proposal.sha256 == runtime.artifact.sha256
        api.activate(root)
        assert (root / api.ACTIVATION).read_bytes() == raw


def test_tampered_activation_receipt_rejected(runtime):
    """Activation receipt cannot be relabeled for another source or proposal."""
    root, api = runtime.root, runtime.api
    with api.supplement_context(root, runtime.artifact):
        api.activate(root)
    data = json.loads((root / api.ACTIVATION).read_bytes())
    data["source_sha256"] = "f" * 64
    (root / api.ACTIVATION).write_text(json.dumps(data))
    with pytest.raises(service.AuthoringBoundaryError, match="receipt differs"):
        with api.supplement_context(root, runtime.artifact):
            pass
