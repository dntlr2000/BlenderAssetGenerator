"""Exact material succession helper tests on copied actual paid44 evidence; no native."""

import json
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.native_output_succession import validate_material_output
from codex_blender_modeler.orchestration.models import WorkflowAttempt


@pytest.fixture
def material_copy(tmp_path):
    """Copy actual receipt dependencies independently, never original locks or shared links."""
    location = os.environ.get("BAG_MATERIAL_EVIDENCE_ROOT")
    if not location:
        pytest.skip("requires explicit read-only evidence source")
    original = Path(location)
    root = tmp_path / original.name
    owner = "wf-20261108t185705z-2101c31d"
    folder = f"workflows/{owner}"
    paid = service.parse_decision((original / "authoring_policy/decisions/0044.json").read_bytes())
    attempt_path = next((original / folder / "attempts/material.promote").glob("*.json"))
    attempt = WorkflowAttempt.model_validate_json(attempt_path.read_bytes())
    receipt_path = folder + "/artifacts/m/promotion.json"
    receipt = json.loads((original / receipt_path).read_bytes())
    names = {
        receipt_path,
        "analysis/material_plan.json",
        "reports/material_validation.json",
        "reports/material_contract_validation.json",
        "reports/material_fidelity_validation.json",
        "reports/material_swatches.json",
        "input/reference.png",
        receipt["candidate_plan_path"],
        receipt["history_path"],
    }
    names.update(receipt["dependency_sha256"])
    names.update(
        p.relative_to(original).as_posix()
        for p in (original / receipt["candidate_plan_path"]).parent.rglob("*")
        if p.is_file()
    )
    for name in names:
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original / name, p)
        assert not os.path.samefile(original / name, p)
    return root, paid, attempt, receipt_path, receipt


def test_actual_material_promotion_copy(material_copy):
    """Exact real successful receipt remains valid without changing a source or approval."""
    root, paid, attempt, _, _ = material_copy
    validate_material_output(
        root,
        paid,
        SimpleNamespace(step_id="material.promote"),
        attempt,
        "analysis/material_plan.json",
        service.sha256_file(root / "analysis/material_plan.json"),
    )


@pytest.mark.parametrize(
    "mutation", ["owner", "scene", "input", "candidate", "dependency", "history", "status"]
)
def test_material_receipt_tamper_rejected(material_copy, mutation):
    """Rehash a forged fixture receipt so semantic constraints, not just outer SHA, reject it."""
    root, paid, attempt, path, value = material_copy
    if mutation == "owner":
        value["workflow_id"] = "wf-other"
    elif mutation == "scene":
        value["scene_spec_sha256"] = "f" * 64
    elif mutation == "input":
        value["input_fingerprint"] = "f" * 64
    elif mutation == "candidate":
        value["candidate_plan_path"] = "analysis/material_plan.json"
    elif mutation == "dependency":
        value["dependency_sha256"] = {}
    elif mutation == "history":
        value["history_path"] = "analysis/material_plan.json"
    else:
        value["status"] = "prepared"
    (root / path).write_text(json.dumps(value))
    outputs = [
        o.model_copy(update={"sha256": service.sha256_file(root / path)}) if o.path == path else o
        for o in attempt.outputs
    ]
    attempt = attempt.model_copy(update={"outputs": outputs})
    with pytest.raises((ValueError, service.AuthoringBoundaryError)):
        validate_material_output(
            root,
            paid,
            SimpleNamespace(step_id="material.promote"),
            attempt,
            "analysis/material_plan.json",
            service.sha256_file(root / "analysis/material_plan.json"),
        )


@pytest.mark.parametrize(
    "name",
    [
        "reports/material_contract_validation.json",
        "reports/material_fidelity_validation.json",
        "reports/material_validation.json",
        "reports/material_swatches.json",
    ],
)
def test_each_material_report_stage_identity(material_copy, name):
    """Stage-specific canonical byte/semantic checks remain exact before the next gate."""
    root, paid, attempt, _, _ = material_copy
    validate_material_output(
        root,
        paid,
        SimpleNamespace(step_id="material.inspect"),
        attempt,
        name,
        service.sha256_file(root / name),
    )
    value = json.loads((root / name).read_bytes())
    value["job_id"] = "different-job"
    (root / name).write_text(json.dumps(value))
    with pytest.raises(service.AuthoringBoundaryError, match="job differs"):
        validate_material_output(
            root,
            paid,
            SimpleNamespace(step_id="material.inspect"),
            attempt,
            name,
            service.sha256_file(root / name),
        )
