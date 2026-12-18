"""Host doctor probes never substitute Codex authority or hide missing prerequisites."""

import json
import subprocess
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from codex_blender_modeler import host_doctor
from codex_blender_modeler.cli import app
from codex_blender_modeler.config import Settings
from codex_blender_modeler.models import SceneSpec


@pytest.fixture
def host(tmp_path, monkeypatch):
    """Supply explicit schema and version fixtures, without a fake CLI binary."""
    (tmp_path / "schemas").mkdir()
    (tmp_path / "schemas/scene_spec.schema.json").write_text(
        json.dumps(SceneSpec.model_json_schema()), encoding="utf-8"
    )
    settings = Settings(tmp_path, tmp_path / "workspaces", "blender-fixture", "MISSING", 30)

    def version(args, **kwargs):
        """Only the explicit Blender version probe may execute."""
        assert args == ["blender-fixture", "--version"]
        assert kwargs["shell"] is False
        return SimpleNamespace(returncode=0, stdout="Blender 5.0.1\n")

    monkeypatch.setattr(host_doctor.subprocess, "run", version)
    return settings


def test_host_capability_success_without_codex(host):
    """Staged prerequisites are not a claim of CLI or session availability."""
    report = host_doctor.check_host_authoring(host)
    assert report.passed
    assert report.codex_client_task_binding == "not_verified"
    assert report.external_codex_analyze_revise == "not_checked_requires_CODEX_BIN"


@pytest.mark.parametrize(
    "failure", ["missing_schema", "wrong_schema", "wrong_blender", "timeout", "dependency"]
)
def test_host_negative_controls(host, monkeypatch, failure):
    """Every declared prerequisite fails closed independently."""
    if failure == "missing_schema":
        (host.repo_root / "schemas/scene_spec.schema.json").unlink()
    elif failure == "wrong_schema":
        (host.repo_root / "schemas/scene_spec.schema.json").write_text("{}")
    elif failure == "wrong_blender":
        monkeypatch.setattr(
            host_doctor.subprocess,
            "run",
            lambda *a, **k: SimpleNamespace(returncode=0, stdout="Blender 4.5.0"),
        )
    elif failure == "timeout":

        def timeout(*args, **kwargs):
            """Simulate bounded native probe failure."""
            raise subprocess.TimeoutExpired("blender", 30)

        monkeypatch.setattr(host_doctor.subprocess, "run", timeout)
    else:
        original = host_doctor.importlib.import_module

        def missing(name):
            """Only the required staged host API is unavailable."""
            if name.endswith("orchestration.service"):
                raise ImportError("host API missing")
            return original(name)

        monkeypatch.setattr(host_doctor.importlib, "import_module", missing)
    assert not host_doctor.check_host_authoring(host).passed


def test_explicit_cli_modes(host, monkeypatch):
    """Default CLI still requires Codex; explicit host emits parseable evidence."""
    monkeypatch.setattr("codex_blender_modeler.cli.get_settings", lambda: host)
    monkeypatch.setattr(
        "codex_blender_modeler.cli.executable_exists", lambda value: value != "MISSING"
    )
    runner = CliRunner()
    assert runner.invoke(app, ["doctor"]).exit_code == 1
    result = runner.invoke(app, ["doctor", "--mode", "host_authoring", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["passed"]
    assert runner.invoke(app, ["doctor", "--mode", "unknown"]).exit_code != 0


def test_report_cannot_claim_pass_with_missing_checks(host):
    """Typed evidence rejects omitted capabilities or contradicted outcomes."""
    from pydantic import ValidationError

    report = host_doctor.check_host_authoring(host).model_dump()
    report["passed"] = False
    with pytest.raises(ValidationError):
        host_doctor.HostAuthoringDoctorReport.model_validate(report)
    report["passed"] = True
    report["checks"].pop()
    with pytest.raises(ValidationError):
        host_doctor.HostAuthoringDoctorReport.model_validate(report)
