"""Check finite same-job continuation without rewriting the original authority or ledger."""

import hashlib
import json
import zipfile
from types import SimpleNamespace

import pytest
from test_candidate_review import _scene

from codex_blender_modeler.authoring_policy import continuation, service
from codex_blender_modeler.authoring_policy.models import (
    AuthoringContinuationV01,
    AuthoringCostV01,
    AuthoringSourceValidationV01,
)
from codex_blender_modeler.blender_artifacts import stable_json_digest


@pytest.fixture
def scope(tmp_path, monkeypatch):
    """Create real hashed fixture bytes with an explicit old-source archive and new-source proof."""
    root = tmp_path / "rock"
    (root / "input").mkdir(parents=True)
    reference = root / "input/reference.png"
    reference.write_bytes(b"isolated contract fixture reference")
    files = {
        "src/fixture.py": b"old = True\n",
        "pyproject.toml": b"[project]\n",
        "uv.lock": b"version = 1\n",
        "cbm.toml": b"[blender]\n",
    }
    before = stable_json_digest(
        {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    )
    monkeypatch.setattr(service, "source_digest", lambda: before)
    service.create_mandate(root, request="Create this isolated rock fixture", reference=reference)
    old = service.reserve(
        root,
        operation_id="old-pending",
        action="author_initial",
        target_sha256="c" * 64,
        current_source_sha256="d" * 64,
        reason="Initial fixture reservation remains charged",
        cost=AuthoringCostV01(qa_sets=6, diagnostic_images=22, native_calls=50),
    )
    _, scene = _scene(tmp_path)
    scene = scene.model_copy(update={"job_id": root.name})
    service.publish(root / "analysis/scene_spec.json", scene)
    service.publish(root / "continuation_inputs/baseline.json", scene)
    archive = root / "continuation_inputs/old-source.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        for name, data in files.items():
            stream.writestr(name, data)
    service.publish(
        root / "continuation_inputs/fixture-validation.json",
        {
            "status": "passed",
            "purpose": "isolated contract fixture; no production validation claim",
        },
    )
    validation = AuthoringSourceValidationV01(
        source_before=before,
        source_after="b" * 64,
        previous_source_snapshot=service.artifact(root, archive),
        passed=True,
        evidence=[service.artifact(root, root / "continuation_inputs/fixture-validation.json")],
    )
    service.publish(root / "continuation_inputs/source-validation.json", validation)
    request = "Continue exactly one structural candidate and final QA within the finite supplement"
    model = AuthoringContinuationV01(
        job_id=root.name,
        request=request,
        request_sha256=hashlib.sha256(request.encode()).hexdigest(),
        mandate=service.artifact(root, root / "authoring_policy/mandate.json"),
        reference=service.artifact(root, reference),
        baseline_scene=service.artifact(root, root / "continuation_inputs/baseline.json"),
        baseline_dependencies={},
        ledger_sequence=1,
        ledger_head_sha256=service.sha256_file(root / "authoring_policy/decisions/0001.json"),
        prior_usage=service.usage([old]),
        source_before=before,
        source_after="b" * 64,
        validation=service.artifact(root, root / "continuation_inputs/source-validation.json"),
        resource_delta=AuthoringCostV01(qa_sets=2, diagnostic_images=2),
        created_at=service.now(),
    )
    service.publish(root / "continuation_inputs/continuation.json", model)
    artifact = service.artifact(root, root / "continuation_inputs/continuation.json")
    monkeypatch.setattr(service, "source_digest", lambda: "b" * 64)
    return SimpleNamespace(root=root, model=model, artifact=artifact, old=old)


def reserve_revision(scope, operation="new-revision", **changes):
    """Reserve the exact one-candidate route using only its active continuation context."""
    values = dict(
        operation_id=operation,
        action="revise_structure",
        target_sha256="e" * 64,
        current_source_sha256=scope.model.baseline_scene.sha256,
        reason="One switched structural candidate",
        strategy_switch=True,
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
    values.update(changes)
    return service.reserve(scope.root, **values)


def test_continuation_context_is_explicit_and_read_only(scope):
    """A source change stays blocked without context, and context reads create no authority."""
    with pytest.raises(service.AuthoringBoundaryError, match="source/job"):
        service.load_mandate(scope.root)
    with continuation.continuation_context(scope.root, scope.artifact):
        assert service.load_mandate(scope.root).source_sha256 == scope.model.source_before
        assert continuation.current_continuation(scope.root) == scope.model
        assert not (scope.root / "authoring_policy/continuation.json").exists()
    with pytest.raises(service.AuthoringBoundaryError, match="source/job"):
        service.load_mandate(scope.root)


def test_activation_reuses_exact_bytes_and_retains_old_cost(scope):
    """Same-artifact crash recovery keeps the immutable v1 prefix and charges v2 in one chain."""
    original = (scope.root / "authoring_policy/decisions/0001.json").read_bytes()
    with continuation.continuation_context(
        scope.root, scope.artifact, workflow_id="new-revision", role="revision"
    ):
        first = continuation.activate_continuation(scope.root)
        assert continuation.activate_continuation(scope.root) == first
        decision = reserve_revision(scope)
        assert decision.schema_version == "0.2.0"
        assert decision.continuation == first
        assert decision.source_sha256 == scope.model.source_after
        used = service.usage(service.decisions(scope.root, service.load_mandate(scope.root)))
        assert used["native_calls"] == 66 and used["qa_sets"] == 8
        assert used["diagnostic_images"] == 30
        service.close(scope.root, decision, outcome="candidate_rejected", result_sha256="f" * 64)
        assert (
            service.usage(service.decisions(scope.root, service.load_mandate(scope.root))) == used
        )
    assert (scope.root / "authoring_policy/decisions/0001.json").read_bytes() == original


@pytest.mark.parametrize(
    "change",
    [
        {"strategy_switch": False},
        {"action": "technical_retry"},
        {"cost": AuthoringCostV01(native_calls=1)},
        {"operation_id": "old-pending"},
    ],
)
def test_unsupported_roles_and_old_operations_never_gain_authority(scope, change):
    """A supplement cannot buy retries, arbitrary costs, unswitched candidates or old work."""
    with continuation.continuation_context(
        scope.root, scope.artifact, workflow_id="new-revision", role="revision"
    ):
        continuation.activate_continuation(scope.root)
        with pytest.raises(service.AuthoringBoundaryError):
            reserve_revision(scope, **change)
    assert len(list((scope.root / "authoring_policy/decisions").glob("*.json"))) == 1


def test_second_revision_and_wrong_job_are_rejected(scope, tmp_path):
    """The role remains single-use even if its first candidate failed or another job is supplied."""
    with continuation.continuation_context(
        scope.root, scope.artifact, workflow_id="new-revision", role="revision"
    ):
        continuation.activate_continuation(scope.root)
        reserve_revision(scope)
        with pytest.raises(service.AuthoringBoundaryError):
            service.load_mandate(tmp_path / "another-job")
    with continuation.continuation_context(
        scope.root, scope.artifact, workflow_id="second-revision", role="revision"
    ):
        with pytest.raises(service.AuthoringBoundaryError):
            reserve_revision(scope, operation="second-revision")


def test_contract_delta_source_and_prefix_tampering_fail_closed(scope):
    """Additional cap changes or modified original reservations cannot be admitted."""
    with pytest.raises(ValueError):
        AuthoringContinuationV01.model_validate(
            {**scope.model.model_dump(), "resource_delta": AuthoringCostV01(qa_sets=3).model_dump()}
        )
    path = scope.root / "authoring_policy/decisions/0001.json"
    value = json.loads(path.read_bytes())
    value["cost"]["native_calls"] = 0
    path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(service.AuthoringBoundaryError):
        with continuation.continuation_context(scope.root, scope.artifact):
            pass


def test_final_qa_needs_a_successfully_promoted_revision(scope):
    """Unused QA allowance never authorizes a final render before the candidate was adopted."""
    with continuation.continuation_context(
        scope.root, scope.artifact, workflow_id="new-final", role="final_qa"
    ):
        continuation.activate_continuation(scope.root)
        with pytest.raises(service.AuthoringBoundaryError, match="sole continuation revision"):
            service.reserve(
                scope.root,
                operation_id="new-final",
                action="qa",
                target_sha256="c" * 64,
                current_source_sha256=scope.model.baseline_scene.sha256,
                reason="Must not render before a successful exact promotion",
                cost=continuation.ROLE_COSTS["final_qa"],
            )


def test_suffix_cost_cannot_be_rewritten_to_refund_work(scope):
    """A modified v2 cost fails even if no later link exposes the changed final digest."""
    with continuation.continuation_context(
        scope.root, scope.artifact, workflow_id="new-revision", role="revision"
    ):
        continuation.activate_continuation(scope.root)
        reserve_revision(scope)
    path = scope.root / "authoring_policy/decisions/0002.json"
    payload = json.loads(path.read_bytes())
    payload["cost"]["native_calls"] = 0
    path.write_text(json.dumps(payload), encoding="utf-8")
    with continuation.continuation_context(scope.root, scope.artifact):
        with pytest.raises(service.AuthoringBoundaryError, match="role history"):
            service.decisions(scope.root, service.load_mandate(scope.root))


def test_identical_workflow_copy_is_allowed_but_another_contract_is_not(scope):
    """Workflow-owned exact copies retain one authority; another request cannot replace it."""
    with continuation.continuation_context(scope.root, scope.artifact):
        continuation.activate_continuation(scope.root)
    copied = scope.root / "continuation_inputs/exact-copy.json"
    copied.write_bytes((scope.root / scope.artifact.path).read_bytes())
    with continuation.continuation_context(scope.root, service.artifact(scope.root, copied)):
        assert continuation.current_continuation(scope.root) == scope.model
    changed = scope.model.model_copy(update={"created_at": "2026-11-07T03:00:00+00:00"})
    service.publish(scope.root / "continuation_inputs/another.json", changed)
    with pytest.raises(service.AuthoringBoundaryError, match="another continuation"):
        with continuation.continuation_context(
            scope.root,
            service.artifact(scope.root, scope.root / "continuation_inputs/another.json"),
        ):
            pass


@pytest.mark.parametrize("target", ["reference", "baseline", "verification", "snapshot"])
def test_tampered_bound_evidence_never_activates(scope, target):
    """Every reference, baseline and execution proof remains exact before continuation."""
    validation = AuthoringSourceValidationV01.model_validate_json(
        (scope.root / scope.model.validation.path).read_bytes()
    )
    item = {
        "reference": scope.model.reference,
        "baseline": scope.model.baseline_scene,
        "verification": validation.evidence[0],
        "snapshot": validation.previous_source_snapshot,
    }[target]
    (scope.root / item.path).write_bytes(b"changed isolated fixture bytes")
    with pytest.raises(service.AuthoringBoundaryError):
        with continuation.continuation_context(scope.root, scope.artifact):
            pass
    assert not (scope.root / "authoring_policy/continuation.json").exists()


def test_nested_context_cannot_change_exact_operation_role(scope):
    """A nested helper cannot turn its existing revision scope into materialization authority."""
    with continuation.continuation_context(
        scope.root, scope.artifact, workflow_id="new-revision", role="revision"
    ):
        with pytest.raises(service.AuthoringBoundaryError, match="nested continuation"):
            with continuation.continuation_context(
                scope.root, scope.artifact, workflow_id="new-revision", role="materialize"
            ):
                pass


def successful_promotion_fixture(scope):
    """Publish isolated transaction evidence for final-QA authority tests, not native success."""
    root = scope.root
    wr = root / "workflows/new-revision"
    service.publish(
        wr / "plan.json",
        {
            "fixture": "unit transaction only; no native quality claim",
            "steps": [
                {"tool_name": "promote_candidate_revision", "parameters": {"trial_id": "unit"}}
            ],
        },
    )
    with continuation.continuation_context(
        root, scope.artifact, workflow_id="new-revision", role="revision"
    ):
        continuation.activate_continuation(root)
        revision = reserve_revision(scope, target_sha256=service.sha256_file(wr / "plan.json"))
        policy = service.reserve(
            root,
            operation_id="new-revision.revision.promotion_approval",
            action="promote",
            target_sha256="c" * 64,
            current_source_sha256=scope.model.baseline_scene.sha256,
            reason="Isolated unit promotion authority",
            cost=AuthoringCostV01(),
        )
        trial = root / "qa/candidate_reviews/unit"
        service.publish(
            trial / "decision_manifest.json",
            {"candidate_scene_spec": {"sha256": scope.model.baseline_scene.sha256}},
        )
        service.publish(
            trial / "promotion_receipt.json",
            {
                "status": "promoted",
                "workflow_id": "new-revision",
                "decision_sha256": service.sha256_file(trial / "decision_manifest.json"),
                "final_canonical_sha256": scope.model.baseline_scene.sha256,
                "policy_decision": service.artifact(
                    root, root / f"authoring_policy/decisions/{policy.sequence:04d}.json"
                ).model_dump(),
            },
        )
        service.publish(wr / "state.json", {"status": "completed"})
        service.close(root, policy, outcome="succeeded", result_sha256="d" * 64)
        service.close(root, revision, outcome="succeeded", result_sha256="e" * 64)
    return trial


def test_only_one_final_qa_follows_the_exact_completed_revision(scope):
    """Final QA consumes one exact role and cannot turn remaining native calls into extra QA."""
    successful_promotion_fixture(scope)
    with continuation.continuation_context(
        scope.root, scope.artifact, workflow_id="new-final", role="final_qa"
    ):
        decision = service.reserve(
            scope.root,
            operation_id="new-final",
            action="qa",
            target_sha256="c" * 64,
            current_source_sha256=scope.model.baseline_scene.sha256,
            reason="Final QA after unit transaction",
            cost=continuation.ROLE_COSTS["final_qa"],
        )
        assert decision.schema_version == "0.2.0"
        assert service.status(scope.root)["used"]["qa_sets"] == 9
    with continuation.continuation_context(
        scope.root, scope.artifact, workflow_id="second-final", role="final_qa"
    ):
        with pytest.raises(service.AuthoringBoundaryError, match="already reserved"):
            service.reserve(
                scope.root,
                operation_id="second-final",
                action="qa",
                target_sha256="d" * 64,
                current_source_sha256=scope.model.baseline_scene.sha256,
                reason="Forbidden repeated final QA",
                cost=continuation.ROLE_COSTS["final_qa"],
            )


def test_rolled_back_candidate_cannot_fund_final_qa(scope):
    """A saved baseline after failed promotion never masquerades as adopted candidate success."""
    trial = successful_promotion_fixture(scope)
    path = trial / "promotion_receipt.json"
    receipt = json.loads(path.read_bytes())
    receipt["status"] = "rolled_back"
    path.write_text(json.dumps(receipt), encoding="utf-8")
    with continuation.continuation_context(
        scope.root, scope.artifact, workflow_id="new-final", role="final_qa"
    ):
        with pytest.raises(service.AuthoringBoundaryError, match="promoted source"):
            service.reserve(
                scope.root,
                operation_id="new-final",
                action="qa",
                target_sha256="d" * 64,
                current_source_sha256=scope.model.baseline_scene.sha256,
                reason="Forbidden QA after rollback",
                cost=continuation.ROLE_COSTS["final_qa"],
            )
