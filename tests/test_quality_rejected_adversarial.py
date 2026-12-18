"""Independent rejected-candidate counterexamples; synthetic data is not native evidence."""

import json
from types import SimpleNamespace as NS

import pytest

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.quality_rejected_candidate import (
    QualityRejectedCandidateBasisV01,
    is_rejected_basis,
    read_basis,
)
from codex_blender_modeler.auto_revision.quality_candidate import validate_quality_revision_plan
from codex_blender_modeler.revision import RevisionOperation, RevisionPlan


def parser_fields():
    """Make parser-only typed references without inventing settled or native validation."""
    return {
        name: {"path": f"synthetic/{name}.json", "sha256": "a" * 64}
        for name, field in QualityRejectedCandidateBasisV01.model_fields.items()
        if field.is_required()
    }


def test_parser_roundtrip_is_still_unverified():
    """A valid basis shape never becomes quality, approval, or changed-threshold evidence."""
    model = QualityRejectedCandidateBasisV01.model_validate(parser_fields())
    assert not model.threshold_changed
    assert not model.quality_satisfied
    assert not model.human_approval
    assert model.correction_status == "unverified_finite_silhouette_correction"
    assert QualityRejectedCandidateBasisV01.model_validate_json(model.model_dump_json()) == model


@pytest.mark.parametrize(
    "key,value",
    [
        ("kind", "quality_native_failure_basis"),
        ("schema_version", "0.2.0"),
        ("quality_satisfied", True),
        ("human_approval", True),
        ("threshold_changed", True),
        ("correction_status", "verified"),
        ("promotable", True),
        ("promotion_receipt", {"path": "fake.json", "sha256": "a" * 64}),
        ("independent_diagnostic_native_calls", 1),
        ("budget_reset", True),
        ("native_calls_refunded", 16),
    ],
)
def test_parser_rejects_false_authority_or_wrong_evidence_kind(key, value):
    """Rejected visual evidence cannot claim promotion, native failure, or reclaimed budget."""
    with pytest.raises(ValueError):
        QualityRejectedCandidateBasisV01.model_validate(parser_fields() | {key: value})


@pytest.mark.parametrize("missing", sorted(parser_fields()))
def test_every_exact_evidence_link_is_required(missing):
    """No corrected candidate/revision or paid historical artifact can be silently omitted."""
    fields = parser_fields()
    del fields[missing]
    with pytest.raises(ValueError):
        QualityRejectedCandidateBasisV01.model_validate(fields)


def test_basis_reader_rehashes_before_trusting_kind_or_fields(tmp_path):
    """An edit after binding is rejected even when both payloads are individually well-formed."""
    path = tmp_path / "basis.json"
    path.write_text(json.dumps(parser_fields() | {"kind": "quality_rejected_candidate_basis"}))
    model = NS(basis_review=service.artifact(tmp_path, path))
    assert is_rejected_basis(tmp_path, model)
    assert read_basis(tmp_path, model).kind == "quality_rejected_candidate_basis"
    data = json.loads(path.read_text())
    data["corrected_revision"]["sha256"] = "b" * 64
    path.write_text(json.dumps(data))
    for reader in (is_rejected_basis, read_basis):
        with pytest.raises(service.AuthoringBoundaryError):
            reader(tmp_path, model)


class SyntheticObject:
    """Supply only the precise object interface needed for pure scope checks."""

    def __init__(self, identifier):
        """Retain a fixed preexisting modifier stack for the isolated guard."""
        self.id = identifier

    def model_dump(self, **kwargs):
        """Return a fresh baseline stack so tests cannot modify shared fixture state."""
        return {"modifiers": [{"kind": "bevel", "width": 0.006, "segments": 3}]}


@pytest.mark.parametrize(
    "target_type,target_id,path,value",
    [
        ("camera", None, ["ortho_scale"], 2),
        ("object", "armor", ["material_id"], "other"),
        ("object", "armor", ["transform", "scale"], [2, 2, 2]),
        ("object", "barrel", ["modifiers", 0, "width"], 0.001),
        ("object", "armor", ["modifiers", 0, "segments"], 1),
        ("object", "armor", ["modifiers", 0, "width"], 0.002),
        ("object", "armor", ["modifiers"], []),
    ],
)
def test_rejected_correction_does_not_broaden_modifier_or_global_scope(
    target_type, target_id, path, value
):
    """The inherited armor width does not grant unrelated material/camera/modifier changes."""
    baseline = NS(objects=[SyntheticObject("armor"), SyntheticObject("barrel")])
    epoch = NS(
        scope=NS(
            structural_targets=["armor", "barrel"],
            added_object_ids=[],
            bevel_width_reductions={"armor": 0.001},
        )
    )
    operation = RevisionOperation(
        op="set",
        target_type=target_type,
        target_id=target_id,
        path=path,
        value=value,
        reason="Synthetic forbidden scope",
    )
    plan = RevisionPlan(
        job_id="job",
        base_spec_sha256="a" * 64,
        request="Synthetic guard check",
        acceptance_criteria=["No scope expansion"],
        operations=[operation],
    )
    with pytest.raises(ValueError):
        validate_quality_revision_plan(plan, baseline, epoch)
