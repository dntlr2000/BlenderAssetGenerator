"""Exercise an exact source continuation without renewing old workflow authority."""

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

import pytest
from PIL import Image
from test_candidate_review import _fake_candidate_qa

from codex_blender_modeler.authoring_policy import service as policy
from codex_blender_modeler.authoring_policy.diagnostics import AuthoringQAReviewV01
from codex_blender_modeler.authoring_policy.models import (
    AuthoringContinuationV01,
    AuthoringCostV01,
    AuthoringFindingV01,
    AuthoringRevisionIntentV01,
    AuthoringSourceValidationV01,
)
from codex_blender_modeler.orchestration import service as workflow
from codex_blender_modeler.workspace import create_job, sha256_file


def fixture_source_archive(source_root: Path, output: Path) -> None:
    """Archive actual fixture source bytes in the same layout as repository snapshots."""
    with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(source_root.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(source_root).as_posix())


def write_baseline_reading(root: Path, qa_root: Path) -> Path:
    """Bind fixture or actual QA pixels to the deliberately narrow baseline box width."""
    request = json.loads((qa_root / "request.json").read_bytes())
    finding = AuthoringFindingV01(
        candidate_sha256=sha256_file(root / "analysis/scene_spec.json"),
        evidence=[policy.artifact(root, qa_root / "passes/beauty.png")],
        strategy="fixture_narrow_width", defect="fixture_width_mismatch", kind="structural",
        improved=False, comparison_conditions_sha256=request["camera_fingerprint"],
    )
    review = AuthoringQAReviewV01(
        scene_sha256=finding.candidate_sha256,
        qa_request=policy.artifact(root, qa_root / "request.json"),
        render_manifest=policy.artifact(root, qa_root / "render_pass_manifest.json"),
        qa_report=policy.artifact(root, qa_root / "visual_qa_report.json"),
        observations=["Synthetic box fixture width differs from its known rectangular target."],
        findings=[finding],
    )
    path = root / "workflows/historical-initial/artifacts/authoring/qa_review.json"
    policy.publish(path, review)
    workflow_root = root / "workflows/historical-initial"
    policy.publish(workflow_root / "plan.json", {
        "fixture_only": True,
        "scope": "Synthetic historical routing fixture, never executed or resumed",
    })
    policy.publish(workflow_root / "authoring_binding.json", {
        "schema_version": "0.1.0", "routing_version": "operation_v1",
        "mandate_sha256": sha256_file(root / "authoring_policy/mandate.json"),
        "plan_sha256": sha256_file(workflow_root / "plan.json"),
        "reservation": "authoring_policy/decisions/0001.json",
        "reservation_sha256": sha256_file(root / "authoring_policy/decisions/0001.json"),
        "human_approval": False,
    })
    return path


def write_continuation_contract(root: Path, archive: Path, mandate, old_decisions) -> str:
    """Create explicitly synthetic contract evidence over genuine old snapshot bytes."""
    folder = root / "fixture"
    folder.mkdir(exist_ok=True)
    snapshot = folder / "previous-source.zip"
    shutil.copyfile(archive, snapshot)
    source_after = policy.source_digest()
    proof = folder / "source-validation-evidence.json"
    policy.publish(proof, {
        "fixture_only": True, "source_after": source_after,
        "scope": "Synthetic continuation contract; not a production approval or gate receipt",
        "human_acceptance": False,
    })
    validation = AuthoringSourceValidationV01(
        source_before=mandate.source_sha256, source_after=source_after,
        previous_source_snapshot=policy.artifact(root, snapshot), passed=True,
        evidence=[policy.artifact(root, proof)],
    )
    policy.publish(folder / "source-validation.json", validation)
    baseline = folder / "baseline.json"
    baseline.write_bytes((root / "analysis/scene_spec.json").read_bytes())
    text = "Continue this synthetic fixture once with the existing finite structural reserve"
    value = AuthoringContinuationV01(
        job_id=root.name, request=text,
        request_sha256=hashlib.sha256(text.encode()).hexdigest(),
        mandate=policy.artifact(root, root / "authoring_policy/mandate.json"),
        reference=mandate.reference, baseline_scene=policy.artifact(root, baseline),
        baseline_dependencies={}, ledger_sequence=len(old_decisions),
        ledger_head_sha256=sha256_file(
            root / f"authoring_policy/decisions/{len(old_decisions):04d}.json"
        ),
        prior_usage=policy.usage(old_decisions), source_before=mandate.source_sha256,
        source_after=source_after,
        validation=policy.artifact(root, folder / "source-validation.json"),
        created_at=policy.now(),
    )
    policy.publish(folder / "continuation.json", value)
    return "fixture/continuation.json"


def write_structural_intent(root: Path, basis: Path) -> str:
    """Declare the single strategy change explicitly without creating human approval."""
    value = AuthoringRevisionIntentV01(
        job_id=root.name, baseline_scene=policy.artifact(root, root / "fixture/baseline.json"),
        basis_review=policy.artifact(root, basis), purpose="structural",
        defect="fixture_width_mismatch", target_ids=["asset.box"],
        previous_strategy="fixture_narrow_width", proposed_strategy="fixture_target_width",
        hypothesis="Use the known target width under the same fixed front camera.",
    )
    policy.publish(root / "fixture/revision-intent.json", value)
    return "fixture/revision-intent.json"


@pytest.fixture
def continuation_job(tmp_path, monkeypatch):
    """Keep a real immutable V01 prefix while changing isolated unit-fixture source bytes."""
    repo = tmp_path / "fixture-repository"
    (repo / "src").mkdir(parents=True)
    (repo / "src/fixture.py").write_text("fixture_version = 1\n")
    for filename in ("pyproject.toml", "uv.lock", "cbm.toml"):
        (repo / filename).write_text("# fixture source definition\n")
    archive = tmp_path / "old-source.zip"
    fixture_source_archive(repo, archive)
    monkeypatch.setattr(policy, "REPO_ROOT", repo)
    monkeypatch.setenv("CBM_WORKSPACE_ROOT", str(tmp_path / "jobs"))
    reference = tmp_path / "reference.png"
    Image.new("RGB", (128, 128), "gray").save(reference)
    create_job("continuation_fixture", reference, "concept", [])
    root = tmp_path / "jobs/continuation_fixture"
    seed = Path(__file__).resolve().parents[1] / "examples/measured_box/scene_spec.seed.json"
    scene = json.loads(seed.read_bytes())
    scene.update(job_id=root.name, mode="concept")
    policy.publish(root / "analysis/scene_spec.json", scene)
    policy.publish(root / "analysis/modeling_plan.json", {
        "schema_version": "0.4.0", "job_id": root.name, "stage": "authored",
        "reference_analysis_path": "analysis/reference_analysis.json",
        "camera_solution_path": "analysis/camera_solution.json",
        "objects": [{"id": "asset.box", "label": "Fixture box", "scope_role": "primary"}],
        "assembly_consistency_policy": "legacy_unbound",
    })
    mandate = policy.create_mandate(
        root, request="Create this synthetic boundary fixture",
        reference=root / "input/reference.png",
    )
    for operation, action in [
        ("historical-initial", "author_initial"),
        ("historical-reserved-1", "revise_structure"),
        ("historical-reserved-2", "revise_structure"),
    ]:
        policy.reserve(
            root, operation_id=operation, action=action,
            target_sha256=sha256_file(root / "analysis/scene_spec.json"),
            current_source_sha256=sha256_file(root / "analysis/scene_spec.json"),
            reason="Synthetic historical reservation; not a claim of prior native execution",
            cost=AuthoringCostV01(),
        )
    old = policy.decisions(root, mandate)
    qa_root = root / "qa/runs/fixture-baseline"
    _fake_candidate_qa(
        root.name, scene_spec_path=root / "analysis/scene_spec.json",
        blend_path=root / "unused.blend", run_dir=qa_root, run_id="fixture-baseline",
    )
    basis = write_baseline_reading(root, qa_root)
    (repo / "src/fixture.py").write_text("fixture_version = 2\n")
    contract = write_continuation_contract(root, archive, mandate, old)
    intent = write_structural_intent(root, basis)
    return root, contract, intent, old


def test_stale_source_stays_blocked_without_explicit_companion(continuation_job):
    """A new source cannot use the old mandate simply because a draft contract exists."""
    root, _, _, _ = continuation_job
    before = {p.name: sha256_file(p) for p in (root / "authoring_policy/decisions").glob("*")}
    with pytest.raises(policy.AuthoringBoundaryError, match="source"):
        workflow.plan_workflow("Correct the fixture", job_id=root.name, intent="revise_asset")
    assert before == {
        p.name: sha256_file(p) for p in (root / "authoring_policy/decisions").glob("*")
    }
    assert not (root / "authoring_policy/continuation.json").exists()


def test_exact_continuation_appends_v02_and_retains_old_prefix(continuation_job):
    """Public planning spends the remaining structural slot and exact switch without reset."""
    root, contract, intent, old = continuation_job
    prefix = {p.name: p.read_bytes() for p in (root / "authoring_policy/decisions").glob("*")}
    state = workflow.plan_workflow(
        "Correct the known fixture width", job_id=root.name, intent="revise_asset",
        scope="geometry_only", revision_strategy="candidate_review",
        authoring_revision_intent_path=intent, authoring_continuation_path=contract,
    )
    for filename, payload in prefix.items():
        assert (root / "authoring_policy/decisions" / filename).read_bytes() == payload
    decisions = sorted((root / "authoring_policy/decisions").glob("*.json"))
    assert len(decisions) == len(old) + 1
    latest = json.loads(decisions[-1].read_bytes())
    assert latest["schema_version"] == "0.2.0"
    assert latest["operation_id"] == state.workflow_id
    assert latest["action"] == "revise_structure" and latest["strategy_switch"]
    assert latest["human_approval"] is False
    assert latest["previous_sha256"] == sha256_file(decisions[-2])
    assert not list((root / "workflows").glob("*/approvals/*.json"))


def test_new_continuation_cannot_relabel_camera_as_structural(continuation_job):
    """A source bridge does not broaden the approved structural continuation scope."""
    root, contract, intent, _ = continuation_job
    value = json.loads((root / intent).read_bytes())
    value.update(purpose="camera")
    (root / "fixture/camera-intent.json").write_text(json.dumps(value))
    with pytest.raises((ValueError, policy.AuthoringBoundaryError)):
        workflow.plan_workflow(
            "Change the fixture camera", job_id=root.name, intent="revise_asset",
            scope="geometry_only", revision_strategy="candidate_review",
            authoring_revision_intent_path="fixture/camera-intent.json",
            authoring_continuation_path=contract,
        )
    assert len(list((root / "authoring_policy/decisions").glob("*.json"))) == 3
