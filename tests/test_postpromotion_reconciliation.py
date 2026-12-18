"""Postpromotion audit authority is finite, explicit, and unavailable without evidence."""

from types import SimpleNamespace

import pytest

from codex_blender_modeler.authoring_policy.postpromotion_reconciliation import (
    PostPromotionSourceAmendmentV01,
    proven_promoted_native_alias,
    validate_reconciled_promotion,
)


def test_missing_reconciliation_is_not_native_success(tmp_path):
    """Neither a missing audit nor a generic output can authorize terminal adoption."""
    assert (
        validate_reconciled_promotion(
            tmp_path, "wf", plan_sha256="a" * 64, input_fingerprint="b" * 64
        )
        is None
    )
    assert not proven_promoted_native_alias(
        tmp_path, SimpleNamespace(epoch_id="test"), "reports/validation.json", "a" * 64
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("added_native_allowance", 1),
        ("added_role_allowance", 1),
        ("human_approval", True),
        ("host_attempt_succeeded", True),
        ("native_promotion_succeeded", False),
    ],
)
def test_amendment_cannot_relabel_attempt_or_add_budget(field, value):
    """A source-only recovery can never become a paid retry or forged native attempt."""
    ref = dict(path="test.json", sha256="a" * 64)
    data = dict(
        proposal=ref,
        activation=ref,
        source_before="b" * 64,
        source_after="c" * 64,
        source_validation=ref,
        workflow_id="wf",
        trial_id="trial",
        ledger_sequence=3,
        ledger={"test": ref},
        proof={"test": ref},
        reason="source-only",
        recorded_at="2026-11-08T11:00:00+00:00",
    )
    assert PostPromotionSourceAmendmentV01.model_validate(data).human_approval is False
    with pytest.raises(ValueError):
        PostPromotionSourceAmendmentV01.model_validate(data | {field: value})


@pytest.mark.parametrize(
    "field,value",
    [
        ("added_native_allowance", 1),
        ("added_role_allowance", 1),
        ("human_approval", True),
        ("host_attempt_succeeded", False),
        ("native_promotion_succeeded", False),
    ],
)
def test_success_amendment_keeps_true_history_and_zero_budget(field, value):
    """Successful host evidence has a distinct literal, not a reinterpretation of failure."""
    from codex_blender_modeler.authoring_policy.postpromotion_reconciliation import (
        SuccessPromotionSourceAmendmentV01,
    )

    ref = dict(path="test.json", sha256="a" * 64)
    data = dict(
        proposal=ref,
        activation=ref,
        source_before="b" * 64,
        source_after="c" * 64,
        source_validation=ref,
        workflow_id="wf",
        trial_id="trial",
        ledger_sequence=3,
        ledger={"test": ref},
        proof={"test": ref},
        reason="source-only",
        recorded_at="2026-11-08T11:00:00+00:00",
    )
    assert SuccessPromotionSourceAmendmentV01.model_validate(data).host_attempt_succeeded
    with pytest.raises(ValueError):
        SuccessPromotionSourceAmendmentV01.model_validate(data | {field: value})


def test_success_and_failure_companions_cannot_coexist(tmp_path):
    """Ambiguous terminal source authority fails before either companion can be selected."""
    from codex_blender_modeler.authoring_policy import service
    from codex_blender_modeler.authoring_policy.postpromotion_reconciliation import (
        amendment_path,
        source_amendment,
        success_amendment_path,
    )

    model = SimpleNamespace(epoch_id="test")
    for name in (amendment_path(model), success_amendment_path(model)):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}")
    with pytest.raises(service.AuthoringBoundaryError, match="conflicting"):
        source_amendment(tmp_path, model)


@pytest.mark.parametrize("mutation", ["none", "machine", "display", "owner", "failed"])
def test_completion_display_never_changes_machine_authority(mutation):
    """Only a known informational annotation can be outside the exact paid machine digest."""
    from pydantic import BaseModel

    from codex_blender_modeler.authoring_policy.postpromotion_reconciliation import (
        _completed_success_result_matches,
    )
    from codex_blender_modeler.blender_artifacts import stable_json_digest

    class Step(BaseModel):
        """Minimal typed completed-step fixture."""

        status: str = "complete"

    class State(BaseModel):
        """Minimal typed state fixture with an authority-bearing machine token."""

        status: str = "completed"
        current_step_id: str | None = None
        workflow_id: str = "wf-test"
        steps: list[Step] = [Step()]
        next_action: str | None = None
        token: str = "original"

    state = State()
    digest = stable_json_digest(state.model_dump(mode="json"))
    annotation = (
        "Authoring policy: {'status': 'budget_exhausted', 'current_operation_id': 'wf-test'}"
        ". Preserve the best candidate and findings. "
        "Do not create additional work after a stop or budget boundary. "
        "Routine correction needs no user quality approval."
    )
    state = state.model_copy(update={"next_action": annotation})
    if mutation == "machine":
        state = state.model_copy(update={"token": "altered"})
    elif mutation == "display":
        state = state.model_copy(update={"next_action": "unrecognized instruction"})
    elif mutation == "owner":
        state = state.model_copy(update={"next_action": annotation.replace("wf-test", "wf-other")})
    elif mutation == "failed":
        state = state.model_copy(update={"status": "failed"})
    assert _completed_success_result_matches(state, digest) is (mutation == "none")
