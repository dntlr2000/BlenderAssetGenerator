"""Legacy V05 serialization and explicit failed-parent-only modifier authority."""

import pytest
from test_quality_epoch import (  # noqa:F401
    continuation_job,
    epoch_runtime,
    failed_parent,
    material_epoch,
    plan,
    predecessor,
    proposal,
    quality_epoch,
    repaired,
    runtime,
    scope,
)

from codex_blender_modeler.authoring_policy.detail_epoch import (
    QualityEpochScopeV05,
    validate_detail_epoch_proposal,
)
from codex_blender_modeler.authoring_policy.quality_native_failure import (
    QualityNativeFailureBasisV01,
)


def test_empty_bevel_field_preserves_legacy_scope_serialization():
    """Old V05 JSON does not gain a field merely by being read with the new runtime."""
    data = dict(
        uv_targets=["muzzle"],
        surface_detail_targets=["muzzle"],
        material_targets=["bronze"],
        structural_targets=["muzzle"],
        added_object_ids=[],
        visible_features=["muzzle_rim"],
    )
    model = QualityEpochScopeV05.model_validate(data)
    assert "bevel_width_reductions" not in model.model_dump(mode="json")
    assert (
        QualityEpochScopeV05.model_validate(model.model_dump()).model_dump_json()
        == model.model_dump_json()
    )
    for values in ({"foreign": 0.001}, {"muzzle": 0}, {"muzzle": float("nan")}):
        with pytest.raises(ValueError):
            QualityEpochScopeV05.model_validate(data | dict(bevel_width_reductions=values))


def test_completed_review_cannot_grant_bevel_change(quality_epoch):  # noqa:F811
    """Old success-parent authority must not silently acquire modifier editing."""
    c = quality_epoch
    target = c.model.scope.structural_targets[0]
    model = c.model.model_copy(
        update={
            "scope": c.model.scope.model_copy(update={"bevel_width_reductions": {target: 0.001}})
        }
    )
    with pytest.raises(ValueError, match="failed-native"):
        validate_detail_epoch_proposal(c.e.repo, c.e.root, model)


def test_failure_basis_never_claims_success_or_human_acceptance():
    """A failed native observation cannot be serialized as final quality or user approval."""
    artifact = {"path": "test.json", "sha256": "a" * 64}
    fields = {
        k: artifact
        for k, v in QualityNativeFailureBasisV01.model_fields.items()
        if v.is_required() and k != "bevel_width_reductions"
    }
    fields["bevel_width_reductions"] = {"muzzle": 0.001}
    model = QualityNativeFailureBasisV01.model_validate(fields)
    assert model.quality_satisfied is False and model.human_approval is False
    for key in ("quality_satisfied", "human_approval"):
        with pytest.raises(ValueError):
            QualityNativeFailureBasisV01.model_validate(fields | {key: True})
