"""Exercise the request boundary without granting real supplemental execution authority."""

import json
from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from codex_blender_modeler.authoring_policy import service, supplement_runtime
from codex_blender_modeler.orchestration import supplement_scope
from codex_blender_modeler.orchestration.models import WorkflowRequest


@pytest.fixture
def boundary(tmp_path, monkeypatch):
    """Create isolated request bytes and a spy context, never a production authority."""
    root = tmp_path / "asset"
    root.mkdir()
    (root / "proposal.json").write_bytes(b"isolated boundary fixture")
    current = {"context": None, "entered": []}
    monkeypatch.setattr(supplement_scope, "job_dir", lambda job_id: root)
    monkeypatch.setattr(supplement_runtime, "active_context", lambda root: current["context"])

    @contextmanager
    def enter(root, artifact, workflow_id=None, role=None):
        """Record validated-wrapper arguments without activating or reserving anything."""
        current["entered"].append((artifact, workflow_id, role))
        yield

    monkeypatch.setattr(supplement_runtime, "supplement_context", enter)
    return root, current


def request(root, selected=True):
    """Create a valid immutable workflow request with an optional exact supplement input."""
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
        payload["authoring_supplement"] = {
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
    assert "authoring_supplement" not in value.model_dump()


@pytest.mark.parametrize("intent", ["new_asset", "portable_package", "auto", "interior_scope"])
def test_roles_exclude_unfunded_work(intent):
    """No unrelated workflow can obtain a supplemental role."""
    with pytest.raises(service.AuthoringBoundaryError):
        supplement_scope._role(intent)


def test_resume_enters_exact_request_context(boundary):
    """A persisted request resolves only its own exact proposal bytes and role."""
    root, current = boundary
    value = request(root)

    @supplement_scope.scoped_authoring_supplement
    def resume_workflow(job_id, workflow_id, authoring_supplement_path=None):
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

    @supplement_scope.scoped_authoring_supplement
    def resume_workflow(job_id, workflow_id):
        """Fail the test if a forbidden host invocation is reached."""
        pytest.fail("historical operation ran")

    with pytest.raises(service.AuthoringBoundaryError, match="historical"):
        resume_workflow(root.name, value.workflow_id)


def test_plan_rejects_mixed_authority_before_execution(boundary):
    """Two distinct policy companions cannot silently broaden each other."""
    root, _ = boundary

    @supplement_scope.scoped_authoring_supplement
    def plan_workflow(job_id, authoring_supplement_path=None, authoring_continuation_path=None):
        """Fail the test if mixed planning is reached."""
        pytest.fail("mixed operation ran")

    with pytest.raises(service.AuthoringBoundaryError, match="mix"):
        plan_workflow(root.name, "proposal.json", "old.json")


def test_request_plan_tamper_is_rejected(boundary):
    """Changed request bindings are detected before entering supplemental authority."""
    root, current = boundary
    value = request(root)
    path = root / "workflows" / value.workflow_id / "plan.json"
    plan = json.loads(path.read_bytes())
    plan["request_sha256"] = "0" * 64
    path.write_text(json.dumps(plan), encoding="utf-8")

    @supplement_scope.scoped_authoring_supplement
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
    from codex_blender_modeler.authoring_policy.supplement_workflow import _guard_revision_payload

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
