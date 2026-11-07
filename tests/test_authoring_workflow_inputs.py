"""Keep correction intent exact and aligned across the existing public entry points."""

import json

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from codex_blender_modeler.authoring_policy.models import AuthoringRevisionIntentV01
from codex_blender_modeler.orchestration.models import (
    WorkflowAuthoringIntentArtifact,
    WorkflowInputArtifact,
)
from codex_blender_modeler.orchestration.service import _stage_authoring_revision_intent
from codex_blender_modeler.workspace import sha256_file


def test_intent_artifact_does_not_expand_reference_kind():
    """Correction data cannot masquerade as an ordinary reference or CAD input."""
    value = WorkflowAuthoringIntentArtifact(path="inputs/intent.json", sha256="a" * 64)
    with pytest.raises(ValidationError):
        WorkflowInputArtifact.model_validate(value.model_dump())
    with pytest.raises(ValidationError):
        WorkflowAuthoringIntentArtifact(path="../intent.json", sha256="a" * 64)


def test_stage_intent_freezes_exact_bytes_and_rejects_foreign_job(tmp_path):
    """A mutable author draft cannot change its frozen workflow input after publication."""
    root = tmp_path / "asset"
    root.mkdir()
    intent = AuthoringRevisionIntentV01(
        job_id="asset", baseline_scene={"path": "authoring/base.json", "sha256": "a" * 64},
        purpose="technical_metadata", proposed_strategy="observed_subject_bounds",
        hypothesis="Bind existing reference observations without changing geometry.",
    )
    draft = root / "intent.json"
    original = json.dumps(intent.model_dump(), indent=4).encode()
    draft.write_bytes(original)
    artifact = _stage_authoring_revision_intent(root, root / "workflows/wf-test", "intent.json")
    assert (root / artifact.path).read_bytes() == original
    assert artifact.sha256 == sha256_file(draft)
    draft.write_text(intent.model_copy(update={"job_id": "another"}).model_dump_json())
    assert (root / artifact.path).read_bytes() == original
    with pytest.raises(ValueError, match="different job"):
        _stage_authoring_revision_intent(root, root / "workflows/wf-foreign", "intent.json")


@pytest.mark.parametrize("entrypoint", ["cli", "mcp"])
def test_public_entrypoint_forwards_intent_without_minting_approval(monkeypatch, entrypoint):
    """CLI and MCP forward the same optional data path to the shared host planner."""
    captured = {}

    class Result:
        """Supply the normal host response surface without invoking a production planner."""

        def model_dump(self, **kwargs):
            """Return a simple serializable result for public argument-parity testing."""
            return {"status": "planned"}

        def model_dump_json(self, **kwargs):
            """Provide the CLI's JSON serialization boundary without executing a job."""
            return json.dumps(self.model_dump())

    def plan(request, **kwargs):
        """Capture the exact public request and optional artifact path."""
        captured.update(request=request, **kwargs)
        return Result()

    if entrypoint == "cli":
        from codex_blender_modeler import cli

        monkeypatch.setattr(cli, "plan_orchestrated_workflow", plan)
        result = CliRunner().invoke(cli.app, [
            "workflow-plan", "--request", "Correct the existing asset",
            "--authoring-revision-intent-path", "authoring/intent.json",
        ])
        assert result.exit_code == 0, result.output
    else:
        from codex_blender_modeler import mcp_server

        monkeypatch.setattr(mcp_server, "plan_workflow_internal", plan)
        mcp_server.plan_short_workflow(
            "Correct the existing asset", authoring_revision_intent_path="authoring/intent.json",
        )
    assert captured["authoring_revision_intent_path"] == "authoring/intent.json"
    assert not any("approval" in name for name in captured)


@pytest.mark.parametrize("entrypoint", ["cli", "mcp"])
@pytest.mark.parametrize("action", ["plan", "run", "resume"])
def test_cycle_public_entries_forward_exact_intent(monkeypatch, entrypoint, action):
    """All Standard adapters expose the same data path without minting approvals."""
    captured = {}

    def capture(*args, **kwargs):
        """Capture host arguments without creating a workflow or an authorization."""
        captured.update(kwargs)
        return {"status": "waiting_for_agent"}

    if entrypoint == "cli":
        from codex_blender_modeler import cli

        monkeypatch.setattr(cli, f"{action}_standard_asset_cycle", capture)
        arguments = [f"standard-asset-cycle-{action}"]
        if action == "plan":
            arguments += ["Correct the existing asset", "--job-id", "asset",
                          "--goal", "polish_existing_to_qa",
                          "--authoring-policy", "legacy_interactive"]
        else:
            arguments += ["asset", "cycle-1"]
        arguments += ["--authoring-revision-intent-path", "authoring/intent.json"]
        result = CliRunner().invoke(cli.app, arguments)
        assert result.exit_code == 0, result.output
    else:
        from codex_blender_modeler import mcp_server

        monkeypatch.setattr(mcp_server, f"{action}_standard_asset_cycle_internal", capture)
        kwargs = {"authoring_revision_intent_path": "authoring/intent.json"}
        if action == "plan":
            mcp_server.plan_standard_asset_cycle(
                "Correct the existing asset", "asset", "polish_existing_to_qa",
                authoring_policy="legacy_interactive", **kwargs,
            )
        else:
            getattr(mcp_server, f"{action}_standard_asset_cycle")("asset", "cycle-1", **kwargs)
    assert captured["authoring_revision_intent_path"] == "authoring/intent.json"
    if action == "plan":
        assert captured["authoring_policy"] == "legacy_interactive"
    assert not any("approval" in key for key in captured)
