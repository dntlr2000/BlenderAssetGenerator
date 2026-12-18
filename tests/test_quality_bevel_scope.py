# ruff: noqa: F811
"""Explicit bevel reduction scope, retaining strict legacy modifier prohibition."""

import copy
from types import SimpleNamespace as NS

import pytest
from test_uv_candidate_equivalence import pair  # noqa:F401

from codex_blender_modeler.auto_revision.quality_candidate import (
    prove_quality_scope,
    validate_quality_revision_plan,
)
from codex_blender_modeler.models import SceneSpec
from codex_blender_modeler.revision import RevisionOperation, RevisionPlan


def setup(pair):
    """Use valid synthetic V02 geometry with one preexisting explicit bevel."""
    before, after = copy.deepcopy(pair.before), copy.deepcopy(pair.after)
    identifier = before["objects"][0]["id"]
    before["objects"][0]["modifiers"] = [
        dict(kind="bevel", width=0.006, segments=2, limit_method="ANGLE")
    ]
    after["objects"][0]["modifiers"] = [
        dict(kind="bevel", width=0.001, segments=2, limit_method="ANGLE")
    ]
    epoch = NS(
        schema_version="0.5.0",
        scope=NS(
            structural_targets=[identifier],
            added_object_ids=[],
            material_targets=[before["objects"][0]["material_id"]],
            visible_features=["plates"],
            bevel_width_reductions={identifier: 0.001},
        ),
    )
    return before, after, epoch


def test_declared_bevel_width_and_plan(pair):
    """Exact indexed width reduction passes while geometry/UV validation remains active."""
    before, after, epoch = setup(pair)
    baseline = SceneSpec.model_validate(before)
    assert prove_quality_scope(pair.root, baseline, SceneSpec.model_validate(after), epoch)
    plan = RevisionPlan(
        job_id=baseline.job_id,
        base_spec_sha256="a" * 64,
        request="Exact bevel fix",
        acceptance_criteria=["No evaluated degeneracy"],
        operations=[
            RevisionOperation(
                op="set",
                target_type="object",
                target_id=baseline.objects[0].id,
                path=["modifiers", 0, "width"],
                value=0.001,
                reason="Contracted diagnostic repair",
            )
        ],
    )
    validate_quality_revision_plan(plan, baseline, epoch)
    from codex_blender_modeler.authoring_policy import service
    from codex_blender_modeler.authoring_policy.detail_epoch_workflow import (
        _guard_quality_revision_payload,
    )

    source = pair.root / "baseline.json"
    source.write_text(baseline.model_dump_json())
    intent = NS(
        baseline_scene=service.artifact(pair.root, source), target_ids=[baseline.objects[0].id]
    )
    plan.job_id = pair.root.name
    plan.base_spec_sha256 = intent.baseline_scene.sha256
    staged = pair.root / "workflows/test/artifacts/r/revision_plan.json"
    staged.parent.mkdir(parents=True)
    staged.write_text(plan.model_dump_json())
    _guard_quality_revision_payload(pair.root, "test", intent, epoch)

    plan.operations[0].path = ["modifiers"]
    plan.operations[0].value = after["objects"][0]["modifiers"]
    with pytest.raises(ValueError):
        validate_quality_revision_plan(plan, baseline, epoch)


@pytest.mark.parametrize(
    "change",
    [
        "undeclared",
        "larger",
        "segments",
        "count",
        "kind",
        "transform",
        "material",
        "camera",
        "wrong_width",
    ],
)
def test_rejects_bevel_scope_expansion(pair, change):
    """The width-only permission cannot broaden into another modifier or scene edit."""
    before, after, epoch = setup(pair)
    target = before["objects"][0]["id"]
    if change == "undeclared":
        epoch.scope.bevel_width_reductions = {}
    elif change == "larger":
        epoch.scope.bevel_width_reductions[target] = 0.01
        after["objects"][0]["modifiers"][0]["width"] = 0.01
    elif change == "segments":
        after["objects"][0]["modifiers"][0]["segments"] = 3
    elif change == "count":
        after["objects"][0]["modifiers"].append(copy.deepcopy(after["objects"][0]["modifiers"][0]))
    elif change == "kind":
        after["objects"][0]["modifiers"] = [dict(kind="subdivision", levels=1)]
    elif change == "transform":
        after["objects"][0]["transform"]["location"][0] += 1
    elif change == "material":
        after["objects"][0]["material_id"] = "different"
    elif change == "camera":
        after["camera"]["ortho_scale"] *= 1.1
    else:
        after["objects"][0]["modifiers"][0]["width"] = 0.002
    with pytest.raises(ValueError):
        prove_quality_scope(
            pair.root, SceneSpec.model_validate(before), SceneSpec.model_validate(after), epoch
        )
