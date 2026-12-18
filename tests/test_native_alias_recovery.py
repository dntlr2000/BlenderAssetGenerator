"""Synthetic alias-only pre-reservation failure; no native execution or production mutation."""

# ruff: noqa: F811
import json
from types import SimpleNamespace as NS

import pytest
from test_native_stage_recovery import pair, prefix, proof, stage  # noqa: F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.auto_revision import native_alias_recovery as alias
from codex_blender_modeler.auto_revision.pre_native_recovery import _artifact
from codex_blender_modeler.workspace import sha256_file


@pytest.fixture
def alias_stage(stage):
    """Preserve a valid six-native prefix and append a synthetic uncharged alias rejection."""
    s = stage
    p = s.p
    wr = p.root / f"workflows/{p.wf}"
    request = json.loads((wr / "request.json").read_bytes())
    request.update(
        execution_policy="standard", delivery_scope="preview_only", intent_hint="revise_asset"
    )
    staged = p.write(f"workflows/{p.wf}/inputs/epoch.json", {"synthetic": True})
    request["authoring_detail_epoch"] = dict(
        kind="authoring_detail_epoch", **_artifact(p.root, staged)
    )
    p.write(f"workflows/{p.wf}/request.json", request)
    plan = json.loads((wr / "plan.json").read_bytes())
    plan["request_sha256"] = sha256_file(wr / "request.json")
    p.write(f"workflows/{p.wf}/plan.json", plan)
    planhash = sha256_file(wr / "plan.json")
    state = json.loads(p.state_path.read_bytes())
    state.update(plan_sha256=planhash, request_sha256=plan["request_sha256"])
    p.state_path.write_text(json.dumps(state))
    for path in (wr / "attempts/revision.evaluate").glob("*.json"):
        data = json.loads(path.read_bytes())
        data["plan_sha256"] = planhash
        path.write_text(json.dumps(data))
    p.policy.target_sha256 = planhash
    binding = json.loads((wr / "authoring_binding.json").read_bytes())
    binding["plan_sha256"] = planhash
    (wr / "authoring_binding.json").write_text(json.dumps(binding))
    old = proof(s)
    from codex_blender_modeler.authoring_policy.detail_epoch_native_checkpoint import snapshot_base

    archive = p.root / snapshot_base(s.model) / (old["state"]["sha256"] + ".blob")
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_bytes(p.state_path.read_bytes())
    repair = p.write(
        "repair.json",
        dict(
            workflow_id=p.wf,
            trial_id=p.trialid,
            proposal=old["epoch"],
            stage_proof={k: v for k, v in old.items() if isinstance(v, dict)},
            history=dict(
                ledger_sequence=len(list((p.root / "authoring_policy/decisions").glob("*.json"))),
                ledger_head_sha256=old["reservation"]["sha256"],
            ),
        ),
    )
    permit = p.write(
        f"workflows/{p.wf}/authoring_recovery/native_stage_evaluate.json",
        dict(
            proof=old,
            source_repair=_artifact(p.root, repair),
            expected_attempt_ordinal=3,
            additional_native_calls=1,
            human_approval=False,
            refund_granted=False,
        ),
    )
    state["steps"][1]["attempt_count"] = 3
    p.state_path.write_text(json.dumps(state))
    failure = s.failure.model_copy(
        update=dict(
            attempt_id="attempt-0003-synthetic",
            plan_sha256=planhash,
            error_type="AuthoringBoundaryError",
            error_message="topology recovery decision exceeds checkpoint",
        )
    )
    third = p.write(
        f"workflows/{p.wf}/attempts/revision.evaluate/{failure.attempt_id}.json", failure
    )
    return NS(s=s, p=p, old=old, permit=permit, repair=repair, third=third, failure=failure)


def test_alias_failure_exact_readonly(alias_stage):
    """The failure is admissible without changing its prior permit or native files."""
    a = alias_stage
    before = a.permit.read_bytes()
    refs = alias.validate_native_alias_failure(a.p.root, a.p.wf, a.p.trialid)
    assert len(refs) == 7 and a.permit.read_bytes() == before
    assert (
        alias.validate_recorded_native_alias_failure(
            a.p.root, refs, workflow_id=a.p.wf, trial_id=a.p.trialid
        )
        == a.old
    )


@pytest.mark.parametrize("change", ["decision", "marker", "native", "error", "fourth_failed"])
def test_alias_failure_rejects_extra_work(alias_stage, change):
    """No charged inspection, later native output, or generic failed retry gains admission."""
    a = alias_stage
    p = a.p
    if change == "decision":
        p.write("authoring_policy/decisions/9999.json", {})
    elif change == "marker":
        p.write(f"workflows/{p.wf}/authoring_recovery/native_stage_evaluate_started.json", {})
    elif change == "native":
        (p.trial / "candidate/build/topology_inventory.json").write_text("{}")
    elif change == "error":
        d = json.loads(a.third.read_bytes())
        d["error_message"] = "something else"
        a.third.write_text(json.dumps(d))
    else:
        p.write(
            f"workflows/{p.wf}/attempts/revision.evaluate/attempt-0004-synthetic.json",
            a.failure.model_copy(update=dict(attempt_id="attempt-0004-synthetic")),
        )
    with pytest.raises(ValueError):
        alias.validate_native_alias_failure(p.root, p.wf, p.trialid, allow_running_attempt=True)


def test_fourth_permit_preserves_old_and_requires_amendment(alias_stage, monkeypatch):
    """Actual helper validates native prefix; only the synthetic amendment authority is mocked."""
    from codex_blender_modeler.authoring_policy import detail_epoch_native_amendment as amendment
    from codex_blender_modeler.authoring_policy import detail_epoch_runtime as runtime
    from codex_blender_modeler.auto_revision.native_stage_recovery import (
        validate_native_stage_checkpoint,
    )
    from codex_blender_modeler.orchestration.models import WorkflowPlan

    a = alias_stage
    p = a.p
    refs = alias.validate_native_alias_failure(p.root, p.wf, p.trialid)
    context = NS(model=a.s.model, role="structural_detail", workflow_id=p.wf)
    monkeypatch.setattr(runtime, "active_context", lambda _: context)

    def authority(*args):
        """Synthetic amendment admission only; native prefix proof remains production code."""
        return NS(
            alias_failure_proof={
                k: service.AuthoringArtifactV01.model_validate(v) for k, v in refs.items()
            }
        )

    monkeypatch.setattr(amendment, "validated_native_alias_amendment", authority)
    p.write(amendment.amendment_path(a.s.model), {"synthetic_authority": True})
    wr = p.root / f"workflows/{p.wf}"
    step = WorkflowPlan.model_validate_json((wr / "plan.json").read_bytes()).steps[0]
    old = a.permit.read_bytes()
    assert alias.prepare_native_alias_retry(p.root, wr, step, "b" * 64)
    assert a.permit.read_bytes() == old
    new = json.loads((wr / "authoring_recovery/native_stage_alias_evaluate.json").read_bytes())
    assert new["expected_attempt_ordinal"] == 4 and new["added_native_allowance"] == 0
    fourth = a.failure.model_copy(
        update=dict(
            attempt_id="attempt-0004-synthetic",
            status="running",
            completed_at=None,
            error_type=None,
            error_message=None,
        )
    )
    p.write(f"workflows/{p.wf}/attempts/revision.evaluate/{fourth.attempt_id}.json", fourth)
    restored = validate_native_stage_checkpoint(p.root, p.wf, p.trialid, allow_running_attempt=True)
    assert restored["candidate_blend"] == a.old["candidate_blend"]
    assert alias.alias_permit_payload(p.root, p.wf, p.trialid, allow_running_attempt=True) == new
    with pytest.raises(ValueError):
        validate_native_stage_checkpoint(p.root, p.wf, p.trialid)
