"""Independent exact-width and parser counterexamples; no native evidence is fabricated."""

import copy
import json
from types import SimpleNamespace as NS

import pytest

from codex_blender_modeler.authoring_policy.quality_native_failure import (
    QualityNativeFailureBasisV01,
    QualityNativeFailureBasisV02,
    parse_native_failure_basis,
)
from codex_blender_modeler.auto_revision.quality_candidate import validate_bevel_reduction


def reduction_fixture():
    """Use a two-item synthetic stack so order/count broadening cannot hide in a singleton."""
    prior = {
        "modifiers": [
            {"kind": "bevel", "width": 0.006, "segments": 3, "limit_method": "ANGLE"},
            {"kind": "weighted_normal", "keep_sharp": True},
        ]
    }
    epoch = NS(scope=NS(bevel_width_reductions={"armor": 0.001}, structural_targets=["armor"]))
    candidate = copy.deepcopy(prior["modifiers"])
    candidate[0]["width"] = 0.001
    return prior, epoch, candidate


def test_exact_single_width_reduction():
    """The explicit armor width is the sole accepted change in this scoped stack."""
    prior, epoch, candidate = reduction_fixture()
    assert validate_bevel_reduction(prior, candidate, "armor", epoch) == 0


@pytest.mark.parametrize(
    "mutation",
    ["reorder", "remove", "append", "kind", "segments", "limit", "other_setting", "wrong_width"],
)
def test_reject_modifier_scope_broadening(mutation):
    """Each independent unrelated stack change remains rejected beside an allowed width."""
    prior, epoch, candidate = reduction_fixture()
    if mutation == "reorder":
        candidate.reverse()
    elif mutation == "remove":
        candidate.pop()
    elif mutation == "append":
        candidate.append(copy.deepcopy(candidate[1]))
    elif mutation == "kind":
        candidate[0]["kind"] = "solidify"
    elif mutation == "segments":
        candidate[0]["segments"] = 1
    elif mutation == "limit":
        candidate[0]["limit_method"] = "NONE"
    elif mutation == "other_setting":
        candidate[1]["keep_sharp"] = False
    else:
        candidate[0]["width"] = 0.002
    with pytest.raises(ValueError, match="undeclared modifier"):
        validate_bevel_reduction(prior, candidate, "armor", epoch)


@pytest.mark.parametrize("width", [-0.001, 0, 0.007, float("nan"), float("inf"), True])
def test_reject_invalid_declared_width(width):
    """A forged declaration does not make negative, nonfinite, enlarged or boolean width valid."""
    prior, epoch, candidate = reduction_fixture()
    epoch.scope.bevel_width_reductions["armor"] = width
    candidate[0]["width"] = width
    with pytest.raises(ValueError):
        validate_bevel_reduction(prior, candidate, "armor", epoch)


@pytest.mark.parametrize(
    "mutation", ["unaffected_target", "out_of_structural_scope", "multiple_bevels"]
)
def test_reject_unaffected_or_ambiguous_target(mutation):
    """No permission leaks from armor into another object or a second bevel."""
    prior, epoch, candidate = reduction_fixture()
    target = "armor"
    if mutation == "unaffected_target":
        target = "barrel"
    elif mutation == "out_of_structural_scope":
        epoch.scope.structural_targets = ["barrel"]
    else:
        prior["modifiers"].append(copy.deepcopy(prior["modifiers"][0]))
        candidate.append(copy.deepcopy(candidate[0]))
    with pytest.raises(ValueError):
        validate_bevel_reduction(prior, candidate, target, epoch)


def basis_fields(cls):
    """Supply synthetic references for parser-only tests, not validation or paid evidence."""
    artifact = {"path": "synthetic.json", "sha256": "a" * 64}
    fields = {
        k: artifact
        for k, v in cls.model_fields.items()
        if v.is_required() and k != "bevel_width_reductions"
    }
    fields["bevel_width_reductions"] = {"armor": 0.001}
    return cls.model_validate(fields).model_dump(mode="json")


@pytest.mark.parametrize(
    "key,value",
    [
        ("human_approval", True),
        ("quality_satisfied", True),
        ("independent_diagnostic_native_calls", 1),
        ("correction_status", "verified"),
        ("inspection_receipt", {"path": "fake.json", "sha256": "a" * 64}),
    ],
)
def test_direct_basis_cannot_claim_diagnostic_or_success(key, value):
    """V02 is an unverified finite hypothesis and cannot invent V01 diagnostic evidence."""
    data = basis_fields(QualityNativeFailureBasisV02)
    data[key] = value
    with pytest.raises(ValueError):
        parse_native_failure_basis(json.dumps(data))


def test_old_basis_roundtrip_preserves_its_original_semantics():
    """The legacy diagnostic variant stays V01 and requires its own unchanged fields."""
    data = basis_fields(QualityNativeFailureBasisV01)
    parsed = parse_native_failure_basis(json.dumps(data))
    assert type(parsed) is QualityNativeFailureBasisV01
    assert parsed.model_dump(mode="json") == data
    assert parsed.independent_diagnostic_native_calls == 1
    del data["inspection_receipt"]
    with pytest.raises(ValueError):
        parse_native_failure_basis(json.dumps(data))
