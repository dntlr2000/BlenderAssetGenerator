"""The explicit metadata entrypoints delegate to one exact host action only."""

import sys
from types import ModuleType

import pytest
from typer.testing import CliRunner


@pytest.mark.parametrize("entrypoint", ["cli", "mcp"])
def test_metadata_public_forwards_exact_arguments(monkeypatch, entrypoint):
    """Do not activate authority, invent approvals or broaden metadata scope in wrappers."""
    calls = []
    name = "codex_blender_modeler.authoring_policy.appearance_metadata"
    module = ModuleType(name)

    def append(job_id, epoch_path):
        """Record a synthetic request without executing filesystem operations."""
        calls.append((job_id, epoch_path))
        return {"fixture": True}

    module.append_appearance_metadata = append
    monkeypatch.setitem(sys.modules, name, module)
    if entrypoint == "cli":
        from codex_blender_modeler.cli import app

        result = CliRunner().invoke(
            app, ["detail-epoch-append-metadata", "asset", "--epoch-path", "inputs/epoch.json"]
        )
        assert result.exit_code == 0, result.output
    else:
        from codex_blender_modeler.mcp_server import append_detail_epoch_metadata

        assert append_detail_epoch_metadata("asset", "inputs/epoch.json") == {"fixture": True}
    assert calls == [("asset", "inputs/epoch.json")]
