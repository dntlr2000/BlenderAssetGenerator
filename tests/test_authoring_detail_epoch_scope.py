"""Exercise the request boundary without granting real detail_epochal execution authority."""

import json
from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from codex_blender_modeler.authoring_policy import detail_epoch_runtime, service
from codex_blender_modeler.orchestration import detail_epoch_scope
from codex_blender_modeler.orchestration.models import WorkflowRequest


@pytest.fixture
def boundary(tmp_path, monkeypatch):
    """Create isolated request bytes and a spy context, never a production authority."""
    root = tmp_path / "asset"
    root.mkdir()
    (root / "proposal.json").write_bytes(b"isolated boundary fixture")
    current = {"context": None, "entered": []}
    monkeypatch.setattr(detail_epoch_scope, "job_dir", lambda job_id: root)
    monkeypatch.setattr(detail_epoch_runtime, "active_context", lambda root: current["context"])

    @contextmanager
    def enter(root, artifact, workflow_id=None, role=None):
        """Record validated-wrapper arguments without activating or reserving anything."""
        current["entered"].append((artifact, workflow_id, role))
        yield

    monkeypatch.setattr(detail_epoch_runtime, "detail_epoch_context", enter)
    from codex_blender_modeler.authoring_policy import detail_epoch

    def parse_fixture(raw):
        """Match the existing fake context with an explicitly synthetic legacy proposal parser."""
        assert raw == b"isolated boundary fixture"
        return SimpleNamespace(schema_version="0.1.0")

    monkeypatch.setattr(detail_epoch, "parse_detail_epoch", parse_fixture)
    return root, current


def request(root, selected=True):
    """Create a valid immutable workflow request with an optional exact detail_epoch input."""
    value = WorkflowRequest(
        workflow_id="wf-20261108t051000z-12345678",
        job_id=root.name,
        raw_request="Isolated scope test",
        intent_hint="visual_qa",
        requested_scope="qa_only",
        delivery_scope="preview_only",
        created_at=datetime.now(UTC),
    )
    payload = value.model_dump(mode="json")
    if selected:
        payload["authoring_detail_epoch"] = {
            "path": "proposal.json",
            "sha256": service.sha256_file(root / "proposal.json"),
        }
    value = WorkflowRequest.model_validate_json(json.dumps(payload))
    folder = root / "workflows" / value.workflow_id
    folder.mkdir(parents=True)
    (folder / "request.json").write_text(value.model_dump_json(), encoding="utf-8")
    (folder / "plan.json").write_text(
        json.dumps(
            {
                "request_sha256": service.sha256_file(folder / "request.json"),
                "workflow_id": value.workflow_id,
                "job_id": root.name,
                "intent": "visual_qa",
            }
        ),
        encoding="utf-8",
    )
    return value


def test_omitted_field_retains_legacy_bytes(boundary):
    """An omitted companion is not serialized and does not select a new authority."""
    root, _ = boundary
    value = request(root, False)
    assert "authoring_detail_epoch" not in value.model_dump()


@pytest.mark.parametrize("intent", ["new_asset", "portable_package", "auto", "interior_scope"])
def test_roles_exclude_unfunded_work(intent):
    """No unrelated workflow can obtain a detail_epochal role."""
    with pytest.raises(service.AuthoringBoundaryError):
        detail_epoch_scope._role(intent)


def test_resume_enters_exact_request_context(boundary):
    """A persisted request resolves only its own exact proposal bytes and role."""
    root, current = boundary
    value = request(root)

    @detail_epoch_scope.scoped_authoring_detail_epoch
    def resume_workflow(job_id, workflow_id, authoring_detail_epoch_path=None):
        """Return a sentinel without performing host execution."""
        return "called"

    assert resume_workflow(root.name, value.workflow_id) == "called"
    assert current["entered"][0][1:] == (value.workflow_id, "final_qa")
    (root / "other.json").write_bytes(b"different")
    with pytest.raises(service.AuthoringBoundaryError, match="differs"):
        resume_workflow(root.name, value.workflow_id, "other.json")


def test_historical_workflow_cannot_inherit_context(boundary):
    """Ambient authority cannot adopt a pre-existing pending workflow."""
    root, current = boundary
    value = request(root, False)
    current["context"] = SimpleNamespace()

    @detail_epoch_scope.scoped_authoring_detail_epoch
    def resume_workflow(job_id, workflow_id):
        """Fail the test if a forbidden host invocation is reached."""
        pytest.fail("historical operation ran")

    with pytest.raises(service.AuthoringBoundaryError, match="historical"):
        resume_workflow(root.name, value.workflow_id)


def test_plan_rejects_mixed_authority_before_execution(boundary):
    """Two distinct policy companions cannot silently broaden each other."""
    root, _ = boundary

    @detail_epoch_scope.scoped_authoring_detail_epoch
    def plan_workflow(job_id, authoring_detail_epoch_path=None, authoring_continuation_path=None):
        """Fail the test if mixed planning is reached."""
        pytest.fail("mixed operation ran")

    with pytest.raises(service.AuthoringBoundaryError, match="mix"):
        plan_workflow(root.name, "proposal.json", "old.json")


def test_plan_cannot_mix_original_supplement(boundary):
    """A detail epoch never silently reuses the original supplemental input."""
    root, _ = boundary

    @detail_epoch_scope.scoped_authoring_detail_epoch
    def plan_workflow(job_id, authoring_detail_epoch_path=None, authoring_supplement_path=None):
        """Reject before any host function can be reached."""
        pytest.fail("mixed original supplement ran")

    with pytest.raises(service.AuthoringBoundaryError, match="mix"):
        plan_workflow(root.name, "proposal.json", "old.json")


def test_uv_role_is_not_structural_improvement():
    """The explicit epoch maps revision work to UV-only rather than structural authority."""
    assert detail_epoch_scope._role("revise_asset") == "uv_only"


def test_request_plan_tamper_is_rejected(boundary):
    """Changed request bindings are detected before entering detail_epochal authority."""
    root, current = boundary
    value = request(root)
    path = root / "workflows" / value.workflow_id / "plan.json"
    plan = json.loads(path.read_bytes())
    plan["request_sha256"] = "0" * 64
    path.write_text(json.dumps(plan), encoding="utf-8")

    @detail_epoch_scope.scoped_authoring_detail_epoch
    def resume_workflow(job_id, workflow_id):
        """Fail the test if tampered planning is reached."""
        pytest.fail("tampered operation ran")

    with pytest.raises(service.AuthoringBoundaryError, match="binding changed"):
        resume_workflow(root.name, value.workflow_id)
    assert not current["entered"]


@pytest.mark.parametrize(
    "target,path,allowed",
    [
        ("object", ["geometry"], True),
        ("object", ["material"], False),
        ("camera", ["roll_deg"], False),
        ("scene", ["objects"], False),
    ],
)
def test_structural_payload_cannot_smuggle_other_scope(boundary, target, path, allowed):
    """An intent label does not authorize a camera, material or membership operation."""
    from codex_blender_modeler.authoring_policy.detail_epoch_workflow import _guard_revision_payload

    root, _ = boundary
    workflow_id = "wf-20261108t051000z-12345678"
    output = root / f"workflows/{workflow_id}/artifacts/r/revision_plan.json"
    output.parent.mkdir(parents=True)
    output.write_text(
        json.dumps(
            {
                "job_id": root.name,
                "base_spec_sha256": "a" * 64,
                "request": "fixture",
                "operations": [
                    {
                        "op": "set",
                        "target_type": target,
                        "target_id": "body" if target == "object" else None,
                        "path": path,
                        "value": {},
                        "reason": "fixture bounded test",
                    }
                ],
                "acceptance_criteria": ["fixture"],
            }
        ),
        encoding="utf-8",
    )
    intent = SimpleNamespace(baseline_scene=SimpleNamespace(sha256="a" * 64), target_ids=["body"])
    if allowed:
        _guard_revision_payload(root, workflow_id, intent, ["body"])
    else:
        with pytest.raises(service.AuthoringBoundaryError, match="geometry scope"):
            _guard_revision_payload(root, workflow_id, intent, ["body"])


@pytest.mark.parametrize(
    "target,allowed",
    [
        ("material-object", True),
        ("atlas-object", False),
        ("mat.allowed", False),
        ("unknown", False),
    ],
)
def test_material_scope_uses_material_targets_not_atlas_scope(
    boundary, monkeypatch, target, allowed
):
    """Object intent IDs must map to allowed material IDs, never alias the two namespaces."""
    from codex_blender_modeler.authoring_policy import detail_epoch_workflow, revision_intent

    root, state = boundary
    value = request(root)
    value = value.model_copy(update={"intent_hint": "material_authoring"})
    plan = SimpleNamespace(intent="material_authoring", workflow_id=value.workflow_id)
    state["context"] = SimpleNamespace(
        artifact=value.authoring_detail_epoch,
        workflow_id=None,
        role=None,
        model=SimpleNamespace(
            scope=SimpleNamespace(
                material_targets=["mat.allowed"], surface_detail_targets=["atlas-object"]
            )
        ),
    )
    (root / "analysis").mkdir()
    (root / "analysis/scene_spec.json").write_text(
        json.dumps(
            {
                "objects": [
                    {"id": "material-object", "material_id": "mat.allowed"},
                    {"id": "atlas-object", "material_id": "mat.other"},
                ]
            }
        ),
        encoding="utf-8",
    )
    intent = SimpleNamespace(
        purpose="local_material",
        target_ids=[target],
        baseline_scene=SimpleNamespace(
            sha256=service.sha256_file(root / "analysis/scene_spec.json")
        ),
    )
    monkeypatch.setattr(revision_intent, "validate_revision_intent", lambda *a, **k: intent)
    if allowed:
        detail_epoch_workflow.guard_existing_workflow(root, value, plan)
    else:
        with pytest.raises(service.AuthoringBoundaryError, match="declared targets"):
            detail_epoch_workflow.guard_existing_workflow(root, value, plan)


@pytest.mark.parametrize("matches", [True, False])
def test_successor_uv_payload_requires_exact_corrected_candidate(boundary, matches):
    """A V03 successor cannot substitute another geometry delta under its finite authority."""
    from codex_blender_modeler.authoring_policy.detail_epoch_workflow import _guard_revision_payload

    root, current = boundary
    workflow_id = "wf-20261108t051000z-12345678"
    path = root / f"workflows/{workflow_id}/artifacts/r/revision_plan.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            dict(
                job_id=root.name,
                base_spec_sha256="a" * 64,
                request="Synthetic exact candidate fixture",
                acceptance_criteria=["fixture"],
                operations=[
                    dict(
                        op="set",
                        target_type="object",
                        target_id="body",
                        path=["geometry"],
                        value={},
                        reason="Synthetic exact fixture",
                    )
                ],
            )
        )
    )
    current["context"] = SimpleNamespace(
        model=SimpleNamespace(
            schema_version="0.3.0",
            corrected_candidate=SimpleNamespace(
                sha256=service.sha256_file(path) if matches else "b" * 64
            ),
        )
    )
    intent = SimpleNamespace(baseline_scene=SimpleNamespace(sha256="a" * 64), target_ids=["body"])
    if matches:
        _guard_revision_payload(root, workflow_id, intent, ["body"])
    else:
        with pytest.raises(service.AuthoringBoundaryError, match="exact corrected candidate"):
            _guard_revision_payload(root, workflow_id, intent, ["body"])
