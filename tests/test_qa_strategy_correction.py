"""Exact label correction unit fixtures; never execution or approval evidence."""

import json
from types import SimpleNamespace as NS

import pytest

from codex_blender_modeler.authoring_policy import qa_strategy_correction as q
from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.models import AuthoringFindingV01
from codex_blender_modeler.blender_artifacts import stable_json_digest


@pytest.fixture
def case(tmp_path, monkeypatch):
    """Publish a small independent synthetic job; mock only its test source identity."""
    root = tmp_path / "job"
    root.mkdir()
    owner = "workflows/wf-test"

    def put(path, value):
        """Write synthetic fixture bytes and return their actual hash."""
        p = root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(value), encoding="utf8")
        return service.artifact(root, p)

    monkeypatch.setattr(service, "source_digest", lambda: "a" * 64)
    scene = put("baseline.json", {})
    intent = put(
        f"{owner}/inputs/authoring_revision_intent.json",
        {
            "schema_version": "0.1.0",
            "job_id": "job",
            "baseline_scene": scene.model_dump(),
            "basis_review": scene.model_dump(),
            "purpose": "local_material",
            "target_ids": ["stock", "supports"],
            "defect": "streaks",
            "previous_strategy": "normal_weighted_uv_atlas_surface_projection",
            "proposed_strategy": "normal_weighted_uv_atlas_surface_projection",
            "hypothesis": (
                "Correct narrow iron stock rails and grip caps "
                "using targeted face-normal texture projection"
            ),
        },
    )
    finding = AuthoringFindingV01(
        candidate_sha256=scene.sha256,
        evidence=[scene],
        strategy="targeted_geometric_face_normal_projection",
        defect="streaks",
        kind="local_material",
        explicit_requirement=True,
        improved=True,
        regression=False,
        comparison_conditions_sha256="b" * 64,
    )
    review = put(
        f"{owner}/artifacts/authoring/qa_review.json",
        {"scene_sha256": scene.sha256, "findings": [finding.model_dump(mode="json")]},
    )
    state_value = {"workflow_id": "wf-test", "status": "completed"}
    state = put(f"{owner}/state.json", state_value)
    request_ref = put(
        f"{owner}/request.json",
        {
            "workflow_id": "wf-test",
            "job_id": "job",
            "authoring_revision_intent": intent.model_dump(),
        },
    )
    plan = put(
        f"{owner}/plan.json",
        {"workflow_id": "wf-test", "job_id": "job", "request_sha256": request_ref.sha256},
    )

    qa_completion = put(
        f"{owner}/completions/qa.visual_reading.json",
        {
            "workflow_id": "wf-test",
            "step_id": "qa.visual_reading",
            "plan_sha256": plan.sha256,
            "output_artifacts": [review.model_dump()],
        },
    )
    decision = put(
        "authoring_policy/decisions/0046.json",
        {
            "sequence": 46,
            "operation_id": "wf-test",
            "action": "revise_local_material",
            "strategy_switch": False,
            "source_sha256": "b" * 64,
            "target_sha256": plan.sha256,
        },
    )
    binding = put(
        f"{owner}/authoring_binding.json",
        {
            "reservation": decision.path,
            "reservation_sha256": decision.sha256,
            "plan_sha256": plan.sha256,
        },
    )
    result = put(
        "authoring_policy/results/0046.json",
        {
            "decision_sha256": decision.sha256,
            "outcome": "succeeded",
            "result_sha256": stable_json_digest(state_value),
        },
    )
    log = put("proof/log.json", {"unit_fixture_only": True})
    validation = put(
        "proof/validation.json",
        {
            "source_before": "b" * 64,
            "source_after": "a" * 64,
            "passed": True,
            "evidence": [log.model_dump()],
        },
    )
    mats, channels = [], {}
    for material in ("bronze", "iron", "leather"):
        folder = f"{owner}/artifacts/m/authored/{material}"
        entries, hashes = {}, {}
        for c in ("base_color", "roughness", "height"):
            ref = put(f"{folder}/{c}.png", {"fixture": c})
            entries[c], hashes[c] = {"path": f"{c}.png"}, ref.sha256
        mats.append(put(f"{folder}/manifest.json", {"material_id": material, "channels": entries}))
        channels[material] = {"channels": hashes}
    authored = put(
        f"{owner}/artifacts/m/authored/material_plan.json",
        {
            "materials": [
                {"notes": ["Targeted31 narrow iron faces use geometric-face-normal"]}
                for _ in range(3)
            ]
        },
    )
    completion = put(
        f"{owner}/completions/material.author.json",
        {
            "workflow_id": "wf-test",
            "step_id": "material.author",
            "plan_sha256": plan.sha256,
            "note": "Authored targeted31 narrow iron faces geometric-normal albedo atlas",
        },
    )
    deps = {r.path: r.sha256 for r in mats}
    for material, item in channels.items():
        for channel, digest in item["channels"].items():
            deps[f"{owner}/artifacts/m/authored/{material}/{channel}.png"] = digest
    promotion = put(
        f"{owner}/artifacts/m/promotion.json",
        {
            "workflow_id": "wf-test",
            "status": "promoted",
            "ok": True,
            "candidate_plan_path": authored.path,
            "candidate_plan_sha256": authored.sha256,
            "scene_spec_sha256": scene.sha256,
            "dependency_sha256": deps,
        },
    )
    report = put(
        "proof/atlas.json",
        {
            "provider": "imagegen_albedo15_targeted_iron_face_projection_uv12",
            "target_projection_faces": {"stock": [2, 6, 8], "supports": list(range(28))},
            "materials": channels,
            "unchanged_channels": (
                "All roughness/height and bronze/leather preserved; "
                "only selected iron base color projection changes"
            ),
        },
    )
    args = put("proof/args.json", ["--workflow-id", "wf-test"])
    model = q.QAReviewStrategyCorrectionV01(
        profile="targeted_face_normal_hypothesis_label_v1",
        job_id="job",
        workflow_id="wf-test",
        intent=intent,
        review=review,
        state=state,
        binding=binding,
        decision=decision,
        result=result,
        source_validation=validation,
        source_after="a" * 64,
        finding_index=0,
        finding_sha256=stable_json_digest(finding.model_dump(mode="json")),
        hypothesis_quote="using targeted face-normal texture projection",
        recorded_strategy=finding.strategy,
        comparison_strategy="normal_weighted_uv_atlas_surface_projection",
        atlas_report=report,
        authored_plan=authored,
        author_completion=completion,
        qa_completion=qa_completion,
        promotion_receipt=promotion,
        author_args=args,
        material_manifests=mats,
        evidence=[log],
    )
    return root, model, finding, put


def test_exact_companion_preserves_finding(case):
    """Only the comparison name changes, never evidence or the finding object."""
    root, model, finding, put = case
    before = finding.model_dump()
    q.validate_correction(root, model)
    put(q.correction_path("wf-test"), model.model_dump(mode="json"))
    assert (
        q.effective_strategy(
            root, "wf-test", NS(proposed_strategy=model.comparison_strategy), finding
        )
        == model.comparison_strategy
    )
    assert finding.model_dump() == before


@pytest.mark.parametrize(
    "field",
    [
        "intent",
        "review",
        "state",
        "binding",
        "decision",
        "result",
        "source_validation",
        "atlas_report",
        "author_args",
        "authored_plan",
        "author_completion",
        "promotion_receipt",
    ],
)
def test_tampered_dependency_rejected(case, field):
    """Any bound dependency byte change invalidates correction."""
    root, model, _, _ = case
    (root / getattr(model, field).path).write_bytes(b"{}")
    with pytest.raises((ValueError, KeyError, service.AuthoringBoundaryError)):
        q.validate_correction(root, model)


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_after", "f" * 64),
        ("workflow_id", "other"),
        ("finding_index", 5),
        ("finding_sha256", "f" * 64),
    ],
)
def test_wrong_binding_rejected(case, field, value):
    """Another owner, source or finding cannot borrow the exact correction."""
    root, model, _, _ = case
    with pytest.raises((ValueError, KeyError, service.AuthoringBoundaryError)):
        q.validate_correction(root, model.model_copy(update={field: value}))


def test_different_finding_gets_no_alias(case):
    """Even in the same review, another defect is not silently relabeled."""
    root, model, finding, put = case
    put(q.correction_path("wf-test"), model.model_dump(mode="json"))
    other = finding.model_copy(update={"defect": "another"})
    assert (
        q.effective_strategy(
            root, "wf-test", NS(proposed_strategy=model.comparison_strategy), other
        )
        == other.strategy
    )


def test_qa_completion_failfast(monkeypatch, tmp_path):
    """Reject mismatched observed intent at visual completion, before terminal/result writes."""
    from codex_blender_modeler.authoring_policy import diagnostics, revision_intent
    from codex_blender_modeler.orchestration import service as orchestration

    monkeypatch.setattr(orchestration, "_verify_revision_modeling_plan_binding", lambda *a: None)
    monkeypatch.setattr(diagnostics, "validate_qa_review", lambda *a: NS(findings=[]))

    def reject(*args):
        """Stand in for the separately tested strict strategy comparison."""
        raise service.AuthoringBoundaryError("strategy mismatch failfast")

    monkeypatch.setattr(revision_intent, "validate_observed_intent", reject)
    step = NS(
        tool_name="review_authoring_qa",
        outputs=[NS(path="review.json")],
        step_id="qa.visual_reading",
    )
    with pytest.raises(service.AuthoringBoundaryError, match="failfast"):
        orchestration._validate_agent_completion_semantics(
            tmp_path, step, NS(workflow_id="wf-test")
        )


@pytest.mark.parametrize("hypothesis", ["Repaint everything", "Change the mesh and UV layout"])
def test_rebound_unauthorized_method_rejected(case, hypothesis):
    """Fresh hashes cannot turn a different originally reserved method into this profile."""
    root, model, _, put = case
    payload = json.loads((root / model.intent.path).read_bytes())
    payload["hypothesis"] = hypothesis
    ref = put(model.intent.path, payload)
    request = json.loads((root / "workflows/wf-test/request.json").read_bytes())
    request["authoring_revision_intent"] = ref.model_dump()
    put("workflows/wf-test/request.json", request)
    with pytest.raises(service.AuthoringBoundaryError, match="paid request chain"):
        q.validate_correction(root, model.model_copy(update={"intent": ref}))


def test_missing_companion_retains_strict_name(case):
    """Similar text alone never grants a strategy alias."""
    root, model, finding, _ = case
    assert (
        q.effective_strategy(
            root, "wf-test", NS(proposed_strategy=model.comparison_strategy), finding
        )
        == finding.strategy
    )


@pytest.mark.parametrize(
    "field,value",
    [("budget_change", 1), ("human_approval", True), ("recorded_strategy", "anything")],
)
def test_schema_forbids_widening(case, field, value):
    """Reject budget, human-authority and global-alias changes at the typed boundary."""
    from pydantic import ValidationError

    _, model, _, _ = case
    payload = model.model_dump(mode="json")
    payload[field] = value
    with pytest.raises(ValidationError):
        q.QAReviewStrategyCorrectionV01.model_validate(payload)


def test_historical_reader_requires_source_proof(case, monkeypatch):
    """A changed runtime cannot inherit the correction through a missing epoch context."""
    root, model, finding, put = case
    put(q.correction_path(model.workflow_id), model.model_dump(mode="json"))
    monkeypatch.setattr(service, "source_digest", lambda: "f" * 64)
    with pytest.raises(service.AuthoringBoundaryError):
        q.effective_strategy(
            root, model.workflow_id, NS(proposed_strategy=model.comparison_strategy), finding
        )


def test_creation_remains_live_source_exact(case, monkeypatch):
    """A historical reader capability never authorizes creating a stale correction."""
    root, model, _, _ = case
    monkeypatch.setattr(service, "source_digest", lambda: "f" * 64)
    monkeypatch.setattr(q, "_validate_historical_source", lambda *args: None)
    with pytest.raises(service.AuthoringBoundaryError, match="tested source"):
        q.append_correction(root, model)
    assert not (root / q.correction_path(model.workflow_id)).exists()


def test_historical_reader_keeps_frozen_semantics(case, monkeypatch):
    """Even proved succession still verifies all originally reserved material evidence."""
    root, model, finding, put = case
    put(q.correction_path(model.workflow_id), model.model_dump(mode="json"))
    monkeypatch.setattr(service, "source_digest", lambda: "f" * 64)
    monkeypatch.setattr(q, "_validate_historical_source", lambda *args: None)
    assert (
        q.effective_strategy(
            root, model.workflow_id, NS(proposed_strategy=model.comparison_strategy), finding
        )
        == model.comparison_strategy
    )
    (root / model.author_args.path).write_bytes(b"[]")
    with pytest.raises(service.AuthoringBoundaryError):
        q.effective_strategy(
            root, model.workflow_id, NS(proposed_strategy=model.comparison_strategy), finding
        )


@pytest.fixture
def succession_case(case, monkeypatch):
    """Isolate source resolution while retaining real correction bytes and reference checks."""
    from codex_blender_modeler.authoring_policy import detail_epoch_runtime as runtime
    from codex_blender_modeler.authoring_policy import postpromotion_reconciliation as post
    from codex_blender_modeler.authoring_policy import prebinding_source_successor as successor

    root, model, finding, put = case
    correction = put(q.correction_path(model.workflow_id), model.model_dump(mode="json"))
    epoch = NS(
        schema_version="0.5.0",
        job_id=root.name,
        basis_review=model.review,
        parent_material_workflow_state=model.state,
        history=NS(files={ref.path: ref for ref in (model.state, model.decision, model.result)}),
    )
    context = NS(validated=True, model=epoch)
    item = NS(
        qa_correction=correction,
        qa_source_validation=model.source_validation,
        source_before="b" * 64,
    )
    terminal = NS(source_before=model.source_after, source_after=item.source_before)
    monkeypatch.setattr(runtime, "active_context", lambda root: context)
    monkeypatch.setattr(successor, "load_successor", lambda *args: item)
    monkeypatch.setattr(successor, "validate_successor", lambda *args: "f" * 64)
    monkeypatch.setattr(post, "source_amendment", lambda *args: terminal)
    monkeypatch.setattr(post, "SuccessPromotionSourceAmendmentV01", NS)
    monkeypatch.setattr(
        post, "validate_postpromotion_amendment", lambda *args: terminal.source_after
    )
    monkeypatch.setattr(service, "source_digest", lambda: "f" * 64)
    return root, model, finding, epoch, context, item, terminal


def test_exact_historical_source_chain(succession_case):
    """The narrow reader resolves an exactly retained correction through proved succession."""
    root, model, finding, *_ = succession_case
    assert (
        q.effective_strategy(
            root, model.workflow_id, NS(proposed_strategy=model.comparison_strategy), finding
        )
        == model.comparison_strategy
    )


@pytest.mark.parametrize(
    "fault",
    [
        "job",
        "unvalidated",
        "review",
        "history",
        "correction",
        "proof",
        "before",
        "after",
        "runtime",
    ],
)
def test_historical_source_boundary_rejects(succession_case, monkeypatch, fault):
    """Reject changed current bounds and disconnected historical owner or source chain."""
    root, model, finding, epoch, context, item, terminal = succession_case
    if fault == "job":
        epoch.job_id = "other"
    elif fault == "unvalidated":
        context.validated = False
    elif fault == "review":
        epoch.basis_review = model.state
    elif fault == "history":
        epoch.history.files.pop(model.decision.path)
    elif fault == "correction":
        (root / item.qa_correction.path).write_bytes(b"{}")
    elif fault == "proof":
        item.qa_source_validation = model.state
    elif fault == "before":
        terminal.source_before = "b" * 64
    elif fault == "after":
        terminal.source_after = "c" * 64
    else:
        monkeypatch.setattr(service, "source_digest", lambda: "e" * 64)
    with pytest.raises((service.AuthoringBoundaryError, ValueError)):
        q.effective_strategy(
            root, model.workflow_id, NS(proposed_strategy=model.comparison_strategy), finding
        )
