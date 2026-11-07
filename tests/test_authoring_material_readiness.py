"""Exercise the zero-native current-material preflight without weakening source integrity."""

import json
from types import SimpleNamespace

import pytest

from codex_blender_modeler.authoring_policy import material_readiness, service, workflow
from codex_blender_modeler.materials.models import MaterialPlan, MaterialPlanItem


@pytest.fixture
def job(tmp_path):
    """Create only the minimal canonical scene inputs needed by the pure material validator."""
    root = tmp_path / "asset"
    (root / "analysis").mkdir(parents=True)
    (root / "analysis/scene_spec.json").write_text(
        json.dumps(
            {
                "job_id": "asset",
                "materials": [{"id": "mat"}],
            }
        )
    )
    return root


def write_plan(job, **updates):
    """Write a test-owned material contract without invoking production authoring helpers."""
    plan = MaterialPlan(
        job_id="asset",
        stage="authored",
        materials=[MaterialPlanItem(material_id="mat", label="Basic")],
    ).model_copy(update=updates)
    (job / "analysis/material_plan.json").write_text(plan.model_dump_json())


def test_absent_and_valid_materials_allow_current_build(job):
    """No plan uses basic scene materials; a valid authored contract uses the current plan."""
    assert material_readiness.current_material_readiness(job)["material_source"] == "scene_spec"
    write_plan(job)
    assert (
        material_readiness.current_material_readiness(job)["material_source"] == "current_contract"
    )


@pytest.mark.parametrize("case", ["coverage", "scaffold"])
def test_semantic_invalid_materials_route_to_existing_authoring(job, case):
    """Known coverage or unfinished authoring stops before native work and retains bytes."""
    write_plan(
        job,
        **(
            {"materials": [MaterialPlanItem(material_id="old", label="Old")]}
            if case == "coverage"
            else {"stage": "scaffold"}
        ),
    )
    before = {str(path): path.read_bytes() for path in job.rglob("*.json")}
    result = material_readiness.current_material_readiness(job)
    assert result["status"] == "material_authoring_required"
    assert result["strategy_switch"] is False and result["native_execution_started"] is False
    assert result["next_intent"] == "material_initial"
    assert before == {str(path): path.read_bytes() for path in job.rglob("*.json")}


@pytest.mark.parametrize("case", ["wrong_job", "escape", "missing", "malformed"])
def test_integrity_failure_is_never_material_correction(job, case):
    """Wrong job, unknown schema, escaped paths and missing bytes retain the hard boundary."""
    if case == "wrong_job":
        write_plan(job, job_id="other")
    elif case == "malformed":
        (job / "analysis/material_plan.json").write_text('{"unknown":true}')
    else:
        write_plan(
            job,
            materials=[
                MaterialPlanItem(
                    material_id="mat",
                    label="Basic",
                    shader_recipe="../outside.json"
                    if case == "escape"
                    else "analysis/missing.json",
                )
            ],
        )
    with pytest.raises(service.AuthoringBoundaryError):
        material_readiness.current_material_readiness(job)


def test_pending_bridge_stops_without_repricing_or_native_execution(job, monkeypatch):
    """A semantic material gap blocks the prepaid bridge while exposing the existing repair path."""
    from codex_blender_modeler.authoring_policy import operation_recovery

    write_plan(job, stage="scaffold")
    monkeypatch.setattr(workflow, "binding", lambda *_: {})
    monkeypatch.setattr(operation_recovery, "validate_current_operation", lambda *_: None)
    monkeypatch.setattr(workflow, "reserve", lambda **_: pytest.fail("must not reprice"))
    step = SimpleNamespace(step_id="qa.current_build", tool_name="build_scene")
    with pytest.raises(service.AuthoringBoundaryError, match="requires material_authoring"):
        workflow.guard_host_step(job, job / "workflows/wf", step, attempt_count=0)
    assert (
        material_readiness.material_boundary_status(
            job, SimpleNamespace(current_step_id="qa.current_build")
        )["status"]
        == "material_authoring_required"
    )
    assert (
        material_readiness.material_boundary_status(
            job, SimpleNamespace(current_step_id="geometry.build")
        )
        is None
    )
