"""Keep explicit detail_epoch inputs additive across CLI and MCP boundaries."""

import inspect
import json

import pytest
from typer.testing import CliRunner


@pytest.mark.parametrize("entrypoint", ["cli", "mcp"])
@pytest.mark.parametrize("action", ["plan", "resume"])
@pytest.mark.parametrize("selected", [None, "authoring/detail_epoch.json"])
def test_optional_detail_epoch_public_parity(monkeypatch, entrypoint, action, selected):
    """Forward the exact opt-in path without inventing authority when omitted."""
    captured = {}

    class Result:
        """Expose the existing response interface without executing any workflow."""

        status = "waiting_for_agent"

        def model_dump(self, **kwargs):
            """Return only the fake response state for argument forwarding tests."""
            return {"status": self.status}

        def model_dump_json(self, **kwargs):
            """Serialize the same response used by the public CLI."""
            return json.dumps(self.model_dump())

    def capture(*args, **kwargs):
        """Record shared host arguments without creating a mandate or decision."""
        captured.update(kwargs)
        return Result()

    if entrypoint == "cli":
        from codex_blender_modeler import cli

        name = "plan_orchestrated_workflow" if action == "plan" else "resume_workflow"
        monkeypatch.setattr(cli, name, capture)
        args = (
            ["workflow-plan", "--request", "Continue the exact correction"]
            if action == "plan"
            else ["workflow-resume", "asset", "wf-1"]
        )
        if selected is not None:
            args.extend(["--authoring-detail-epoch-path", selected])
        result = CliRunner().invoke(cli.app, args)
        assert result.exit_code == 0, result.output
    else:
        from codex_blender_modeler import mcp_server

        name = "plan_workflow_internal" if action == "plan" else "resume_workflow_internal"
        monkeypatch.setattr(mcp_server, name, capture)
        kwargs = {} if selected is None else {"authoring_detail_epoch_path": selected}
        if action == "plan":
            mcp_server.plan_short_workflow("Continue the exact correction", **kwargs)
        else:
            mcp_server.resume_short_workflow("asset", "wf-1", **kwargs)
    assert captured.get("authoring_detail_epoch_path") == selected
    if selected is None:
        assert "authoring_detail_epoch_path" not in captured
    assert not any("approval" in key for key in captured)


@pytest.mark.parametrize("entrypoint", ["cli", "mcp"])
@pytest.mark.parametrize("action", ["plan", "resume"])
def test_detail_epoch_does_not_shift_existing_positional_arguments(entrypoint, action):
    """Append the new input so existing Python/public positional calls retain their meaning."""
    if entrypoint == "cli":
        from codex_blender_modeler import cli

        function = getattr(cli, f"workflow_{action}_command")
        expected = (
            ["request", "authoring_revision_intent_path"]
            if action == "plan"
            else ["job_id", "workflow_id", "max_host_steps"]
        )
    else:
        from codex_blender_modeler import mcp_server

        function = getattr(mcp_server, f"{action}_short_workflow")
        expected = (
            ["request", "job_id"]
            if action == "plan"
            else ["job_id", "workflow_id", "max_host_steps"]
        )
    parameters = list(inspect.signature(function).parameters)
    assert parameters[: len(expected)] == expected
    assert parameters[-3:] == [
        "authoring_continuation_path",
        "authoring_supplement_path",
        "authoring_detail_epoch_path",
    ]

