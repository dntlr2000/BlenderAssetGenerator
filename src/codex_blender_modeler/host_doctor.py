"""Explicit prerequisites for the staged host path, not Codex client authority."""

from __future__ import annotations

import hashlib
import importlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from .config import Settings


class CapabilityCheck(BaseModel):
    """One observed prerequisite, with its bounded probe result."""

    model_config = ConfigDict(extra="forbid", strict=True)
    name: str
    passed: bool
    evidence: str


class HostAuthoringDoctorReport(BaseModel):
    """No task binding, execution authority, or full gate claim is conveyed."""

    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal["0.1.0"] = "0.1.0"
    mode: Literal["host_authoring"] = "host_authoring"
    checked_at: str
    checks: list[CapabilityCheck]
    codex_client_task_binding: Literal["not_verified"] = "not_verified"
    external_codex_analyze_revise: Literal["not_checked_requires_CODEX_BIN"] = (
        "not_checked_requires_CODEX_BIN"
    )
    scope: Literal["staged_host_prerequisites_only"] = "staged_host_prerequisites_only"

    passed: bool

    @model_validator(mode="after")
    def check_outcome(self) -> HostAuthoringDoctorReport:
        """Reject evidence whose aggregate outcome contradicts its checks."""
        required = {
            "repository",
            "python",
            "PIL.Image",
            "jsonschema",
            "mcp.server.fastmcp",
            "codex_blender_modeler.orchestration.service",
            "codex_blender_modeler.blender_runner",
            "scene_schema",
            "blender_version",
        }
        if len(self.checks) != len(required) or {c.name for c in self.checks} != required:
            raise ValueError("doctor capability inventory is incomplete or unknown")
        if self.passed != (bool(self.checks) and all(check.passed for check in self.checks)):
            raise ValueError("doctor outcome contradicts capability checks")
        return self


def check_host_authoring(settings: Settings) -> HostAuthoringDoctorReport:
    """Probe explicit staged host dependencies without looking up or launching Codex."""
    checks = [
        CapabilityCheck(
            name="repository", passed=settings.repo_root.is_dir(), evidence=str(settings.repo_root)
        ),
        CapabilityCheck(name="python", passed=sys.version_info >= (3, 11), evidence=sys.version),
    ]
    for module, symbol in (
        ("PIL.Image", "open"),
        ("jsonschema", "Draft202012Validator"),
        ("mcp.server.fastmcp", "FastMCP"),
        ("codex_blender_modeler.orchestration.service", "resume_workflow"),
        ("codex_blender_modeler.blender_runner", "run_blender"),
    ):
        try:
            imported = importlib.import_module(module)
            if not callable(getattr(imported, symbol)):
                raise ValueError("required API is not callable")
            evidence, passed = f"{module}:{symbol} importable", True
        except Exception as exc:
            evidence, passed = f"{type(exc).__name__}: {exc}", False
        checks.append(CapabilityCheck(name=module, passed=passed, evidence=evidence))
    try:
        from jsonschema import Draft202012Validator

        from .models import SceneSpec

        path = settings.repo_root / "schemas" / "scene_spec.schema.json"
        raw = path.read_bytes()
        schema = json.loads(raw)
        Draft202012Validator.check_schema(schema)
        if schema != SceneSpec.model_json_schema():
            raise ValueError("published SceneSpec schema differs from loaded runtime")
        evidence, passed = f"{path} sha256={hashlib.sha256(raw).hexdigest()}", True
    except Exception as exc:
        evidence, passed = f"{type(exc).__name__}: {exc}", False
    checks.append(CapabilityCheck(name="scene_schema", passed=passed, evidence=evidence))
    try:
        result = subprocess.run(
            [settings.blender_bin, "--version"],
            shell=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
            cwd=settings.repo_root,
        )
        first = result.stdout.splitlines()[0] if result.stdout else ""
        passed = result.returncode == 0 and first.strip() == "Blender 5.0.1"
        evidence = f"{settings.blender_bin}: exit={result.returncode}; {first}"
    except (OSError, subprocess.SubprocessError) as exc:
        evidence, passed = f"{type(exc).__name__}: {exc}", False
    checks.append(CapabilityCheck(name="blender_version", passed=passed, evidence=evidence))
    return HostAuthoringDoctorReport(
        checked_at=datetime.now(UTC).isoformat(),
        checks=checks,
        passed=all(c.passed for c in checks),
    )
