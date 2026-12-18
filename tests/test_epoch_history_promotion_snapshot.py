"""Receipt-owned immutable native snapshots are history, not hash-search substitutes."""

import pytest
from test_authoring_postpromotion_guard import promoted  # noqa:F401

from codex_blender_modeler.authoring_policy.epoch_history import _promotion_output_snapshot


@pytest.mark.parametrize("fault", [None, "receipt", "plan", "attempt", "output", "foreign"])
def test_exact_promotion_attempt_snapshot(promoted, fault):  # noqa:F811
    """Accept only one exact successful plan/receipt-owned output with unchanged bytes."""
    f = promoted
    source = f.receipt["final_blend"]
    snapshot = f.write("workflows/wf-repair/artifacts/s/frozen.blend", b"fake native blend")
    plan = f.write(
        "workflows/wf-repair/plan.json",
        dict(
            job_id="asset",
            workflow_id="wf-repair",
            steps=[
                dict(
                    step_id="revision.promote",
                    tool_name="promote_candidate_revision",
                    parameters={"trial_id": "cr-repair"},
                )
            ],
        ),
    )
    receipt = f.write(f.receipt_path, f.receipt)
    attempt = dict(f.attempt, plan_sha256=plan["sha256"], outputs=[receipt, snapshot])
    if fault == "receipt":
        attempt["outputs"][0] = dict(receipt, sha256="f" * 64)
    elif fault == "plan":
        attempt["plan_sha256"] = "f" * 64
    elif fault == "attempt":
        attempt["status"] = "failed"
    elif fault == "output":
        f.write(snapshot["path"], b"tampered")
    elif fault == "foreign":
        attempt["workflow_id"] = "other"
    f.write(f.attempt_path, attempt)
    if fault == "output":
        with pytest.raises(ValueError, match="output changed"):
            _promotion_output_snapshot(f.root, f.root / f.receipt_path, f.receipt, source)
    else:
        result = _promotion_output_snapshot(f.root, f.root / f.receipt_path, f.receipt, source)
        if fault is None:
            assert result[0] == f.root / snapshot["path"]
            assert result[1] == f.root / f.attempt_path
        else:
            assert result is None
