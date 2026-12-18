"""Post-promotion guard tests with real hashed artifacts and isolated authority stubs."""

import json
from types import SimpleNamespace as NS

import pytest

from codex_blender_modeler.authoring_policy import service, source_transition
from codex_blender_modeler.auto_revision import candidate_review_service


@pytest.fixture
def promoted(tmp_path, monkeypatch):
    """Build synthetic completed evidence; native build and policy validation are not claimed."""
    root = tmp_path / "asset"
    root.mkdir()

    def write(relative, value):
        """Write fixture bytes and return their exact artifact binding."""
        p = root / relative
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode())
        return service.artifact(root, p).model_dump()

    canonical = write("analysis/scene_spec.json", b"candidate fixture")
    baseline = write("history/baseline.json", b"baseline fixture")
    blend = write("blender/scene.blend", b"fake native blend")
    inventory = write("reports/scene_inventory.json", {})
    validation = write("reports/validation.json", {"ok": True})
    policy = write("authoring_policy/decisions/0002.json", {"fixture": True})
    plan_art = write("workflows/wf-repair/plan.json", {"fixture": True})
    decision_art = write("qa/candidate_reviews/cr-repair/decision_manifest.json", {"fixture": True})
    receipt = dict(
        schema_version="0.1.0",
        promotion_kind="authoring_policy_promotion_v1",
        job_id="asset",
        trial_id="cr-repair",
        workflow_id="wf-repair",
        decision_sha256=decision_art["sha256"],
        approval_identity_sha256=policy["sha256"],
        previous_canonical_sha256=baseline["sha256"],
        candidate_scene_spec_sha256=canonical["sha256"],
        final_canonical_sha256=canonical["sha256"],
        archived_scene_spec=baseline,
        final_blend=blend,
        final_inventory=inventory,
        final_validation=validation,
        final_build_fingerprint="a" * 64,
        status="promoted",
        promoted_at="2026-11-08T02:53:14Z",
        policy_decision=policy,
    )
    rp = "qa/candidate_reviews/cr-repair/promotion_receipt.json"
    receipt_art = write(rp, receipt)
    write(
        "authoring_policy/results/0002.json",
        {"outcome": "succeeded", "decision_sha256": policy["sha256"]},
    )
    ap = "workflows/wf-repair/attempts/revision.promote/attempt.json"
    attempt = dict(
        status="succeeded",
        workflow_id="wf-repair",
        step_id="revision.promote",
        plan_sha256=plan_art["sha256"],
        outputs=[receipt_art, blend, inventory, validation],
    )
    write(ap, attempt)
    authority = NS(
        sequence=2, action="promote", operation_id="wf-repair.revision.promotion_approval"
    )
    monkeypatch.setattr(service, "parse_decision", lambda raw: authority)
    monkeypatch.setattr(service, "load_mandate", lambda root: object())
    monkeypatch.setattr(service, "decisions", lambda root, mandate: [authority])
    monkeypatch.setattr(
        candidate_review_service,
        "validate_candidate_review_decision",
        lambda *a, **kw: NS(
            candidate_scene_spec=NS(sha256=canonical["sha256"]),
            workflow_id="wf-repair",
            comparison_kind="camera_only",
        ),
    )
    context = NS(workflow_id="wf-repair")
    request = NS(workflow_id="wf-repair")
    plan = NS(
        workflow_id="wf-repair",
        steps=[
            NS(
                tool_name="promote_candidate_revision",
                parameters={"trial_id": "cr-repair"},
                step_id="revision.promote",
            )
        ],
    )
    intent = NS(baseline_scene=NS(sha256=baseline["sha256"]))
    return NS(
        root=root,
        context=context,
        request=request,
        plan=plan,
        intent=intent,
        write=write,
        receipt=receipt,
        receipt_path=rp,
        attempt=attempt,
        attempt_path=ap,
    )


def check(f):
    """Run only the strict read-only post-promotion guard under test."""
    source_transition._require_completed_camera_promotion(
        f.root, f.context, f.request, f.plan, f.intent
    )


def test_completed_attempt_allows_projection_without_execution(promoted):
    """A uniquely successful matching promotion is safe to inspect after canonical changes."""
    check(promoted)


@pytest.mark.parametrize(
    "kind",
    [
        "canonical",
        "blend",
        "attempt",
        "receipt_hash",
        "workflow",
        "authority_result",
        "archive",
        "missing_receipt",
    ],
)
def test_postpromotion_tampering_fails_closed(promoted, kind):
    """Any loss of exact committed evidence prevents a stale-baseline exception."""
    f = promoted
    if kind == "canonical":
        f.write("analysis/scene_spec.json", b"foreign")
    if kind == "blend":
        f.write("blender/scene.blend", b"foreign")
    if kind == "attempt":
        f.attempt["status"] = "running"
        f.write(f.attempt_path, f.attempt)
    if kind == "receipt_hash":
        f.receipt["decision_sha256"] = "f" * 64
        f.write(f.receipt_path, f.receipt)
    if kind == "workflow":
        f.context.workflow_id = "another"
    if kind == "authority_result":
        f.write("authoring_policy/results/0002.json", {"outcome": "failed"})
    if kind == "archive":
        f.write("history/baseline.json", b"tampered")
    if kind == "missing_receipt":
        (f.root / f.receipt_path).unlink()
    with pytest.raises((ValueError, FileNotFoundError, service.AuthoringBoundaryError)):
        check(f)
