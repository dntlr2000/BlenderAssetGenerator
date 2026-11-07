"""Verify bounded AQ native mesh nonpasses without publishing fake quality acceptance."""

import json
from types import SimpleNamespace

import pytest
from test_aq_candidate_budget_preflight import staged_candidate
from test_autonomy_v2_candidate_validation import _artifact, _candidate_state

from codex_blender_modeler.authoring_policy import aq_repair, service
from codex_blender_modeler.autonomy_v2 import approval_supervisor_service, controller_bridge
from codex_blender_modeler.autonomy_v2.candidate_validation_service import (
    _candidate_validation_root,
)
from codex_blender_modeler.autonomy_v2.transitions import (
    transition_state,
    validate_state_transition,
)
from codex_blender_modeler.production.controller_executor.models import ControllerResult


def test_rejection_event_requires_distinct_provenance_and_never_accepts_quality():
    """The additive correction event is distinguishable from a successful candidate promotion."""
    state = _candidate_state()
    with pytest.raises(ValueError, match="exact new authoring"):
        transition_state(
            state,
            event="authoring_candidate_rejected",
            evidence=_artifact("not-repair", "controller_result"),
            created_at=state.created_at,
        )
    changed = transition_state(
        state,
        event="authoring_candidate_rejected",
        evidence=_artifact("repair", aq_repair.KIND),
        created_at=state.created_at,
    )
    validate_state_transition(state, changed)
    assert changed.next_action == "execute_controller"
    assert changed.quality_terminal is None and changed.source_freeze is None


@pytest.mark.parametrize("crash", [None, "reservation", "marker", "receipt"])
def test_native_mesh_nonpass_reserves_same_session_correction(tmp_path, monkeypatch, crash):
    """Resume each rejection crash boundary without rerunning native work or charging twice."""
    root, session, plan, budget, state, _ = staged_candidate(tmp_path, monkeypatch, object_count=1)
    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    reference = next((root / "input").glob("reference.*"))
    service.create_mandate(root, request="Create the finite test fixture", reference=reference)
    service.publish(
        session / "authoring_binding.json",
        {"mandate": service.artifact(root, root / "authoring_policy/mandate.json").model_dump()},
    )
    # Use a synthetic funding adapter here; the real new-plan funding has its own test.
    funding = SimpleNamespace(
        route_cost=lambda _route: {
            "materializations": 1,
            "builds": 3,
            "promotions": 2,
            "closure_runs": 1,
            "qa_runs": 3,
        }
    )
    proxy_budget = SimpleNamespace(
        **budget.model_dump(), funding=funding, model_dump=budget.model_dump
    )
    original_bundle = controller_bridge._session_bundle

    def priced_bundle(*args, **kwargs):
        """Keep native state validation and replace only the fixture's finite funding adapter."""
        values = list(original_bundle(*args, **kwargs))
        values[3] = proxy_budget
        return tuple(values)

    monkeypatch.setattr(controller_bridge, "_session_bundle", priced_bundle)
    result = ControllerResult.model_validate_json((root / state.provenance[-1].path).read_bytes())
    validation_root = _candidate_validation_root(root, plan, result)
    validation = root / "aq2w" / validation_root.name / "build/validation.json"
    validation.parent.mkdir(parents=True)
    validation.write_text('{"ok": false, "errors": ["mesh nonmanifold fixture"]}')
    before = {p: service.sha256_file(p) for p in (session / "states").glob("*.json")}

    def failed_native(*_args, **_kwargs):
        """Represent a Blender mesh-check failure before canonical promotion."""
        raise RuntimeError("fixture native mesh nonpass")

    monkeypatch.setattr(approval_supervisor_service, "_run_autonomy_v2_with_policy", failed_native)
    if crash:
        from codex_blender_modeler.autonomy_v2 import delivery_service

        with monkeypatch.context() as interruption:
            if crash == "reservation":
                original = aq_repair.reserve

                def interrupted_reserve(*args, **kwargs):
                    """Crash only after the nonrefundable reservation was published."""
                    original(*args, **kwargs)
                    raise KeyboardInterrupt("after reservation")

                interruption.setattr(aq_repair, "reserve", interrupted_reserve)
            elif crash == "marker":
                original = aq_repair.publish

                def interrupted_marker(path, value):
                    """Crash after publishing the exact failed candidate marker."""
                    original(path, value)
                    raise KeyboardInterrupt("after marker")

                interruption.setattr(aq_repair, "publish", interrupted_marker)
            else:
                original = delivery_service.write_immutable_v2_model

                def interrupted_state(root, path, value, **kwargs):
                    """Crash before state publication, after the rejected policy receipt."""
                    if path.parent.name == "states":
                        raise KeyboardInterrupt("after receipt")
                    return original(root, path, value, **kwargs)

                interruption.setattr(
                    delivery_service, "write_immutable_v2_model", interrupted_state
                )
            with pytest.raises(KeyboardInterrupt):
                approval_supervisor_service._advance_geometry_with_policy(
                    root.name, session.name, state, quality_submission=None
                )
    outcome = approval_supervisor_service._advance_geometry_with_policy(
        root.name, session.name, state, quality_submission=None
    )
    assert outcome["outcome"] == "candidate_correction_required"
    assert outcome["state"]["budget_usage"]["initial_candidates"] == 1
    assert outcome["state"]["budget_usage"]["total_blender_builds"] == 2
    assert outcome["state"]["next_action"] == "execute_controller"
    assert all(service.sha256_file(path) == digest for path, digest in before.items())
    latest = controller_bridge._session_bundle(root.name, session.name)[4]
    assert aq_repair.active_repair(root, plan, latest)["canonical_adopted"] is False
    assert service.status(root)["used"]["structural_revisions"] == 1
    receipts = list((session / "approval_envelope").rglob("*.json"))
    assert any(json.loads(path.read_bytes()).get("outcome") == "rejected" for path in receipts)
