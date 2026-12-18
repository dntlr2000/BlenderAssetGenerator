"""Tests for the opt-in active UV scope and fail-closed result handling."""

from types import SimpleNamespace

import pytest

from codex_blender_modeler.blender_scripts.check_evaluated_active_uv import audit_targets


def mesh(object_id):
    """Create the small portion of Blender mesh identity used by the audit."""
    metadata = {"cbm_id": object_id}
    return SimpleNamespace(type="MESH", name=f"name_{object_id}", get=metadata.get)


def measurement(**changes):
    """Provide the schema subset emitted by the official material inspector."""
    return {
        "active_uv": "UVMap",
        "triangle_count": 2,
        "degenerate_uv_triangles": 0,
        "outside_unit_uv_loops": 0,
        "evaluated_uv_layer_metrics": [{"name": "UVMap", "non_finite_coordinate_count": 0}],
        **changes,
    }


def test_measures_target_without_applying_legacy_warnings_globally():
    """Only the exact requested material layer and object are assessed."""
    def measure(obj):
        """Do not visit unrelated objects or disallow intentionally tiled UVs."""
        assert obj.name == "name_selected"
        return measurement(outside_unit_uv_loops=1, warnings=["not this audit's scope"])

    report = audit_targets([mesh("selected"), mesh("other")], [("selected", "UVMap")], measure)
    assert report["ok"]
    assert report["scope"] == "explicit_targets_active_layer_only"
    assert report["targets"][0]["outside_unit_uv_loops"] == 1


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"degenerate_uv_triangles": 1}, "evaluated_uv_degeneracy_not_zero"),
        ({"degenerate_uv_triangles": False}, "evaluated_uv_degeneracy_not_zero"),
        ({"active_uv": None}, "expected_layer_not_active"),
        ({"active_uv": "Other"}, "expected_layer_not_active"),
        ({"triangle_count": 0}, "no_evaluated_triangles"),
        ({"evaluated_uv_layer_metrics": []}, "missing_or_nonfinite_evaluated_uv_measurement"),
        (
            {"evaluated_uv_layer_metrics": [{"name": "UVMap", "non_finite_coordinate_count": 1}]},
            "missing_or_nonfinite_evaluated_uv_measurement",
        ),
    ],
)
def test_fails_closed_on_wrong_or_invalid_measurement(changes, error):
    """Nonzero, missing or inapplicable measurements cannot claim success."""
    report = audit_targets([mesh("selected")], [("selected", "UVMap")],
                           lambda _: measurement(**changes))
    assert not report["ok"]
    assert error in report["targets"][0]["errors"]


@pytest.mark.parametrize("objects", [[], [mesh("x"), mesh("x")]])
def test_target_must_resolve_to_exactly_one_mesh(objects):
    """Do not silently omit unresolved or ambiguous requested mesh IDs."""
    report = audit_targets(objects, [("x", "UVMap")], lambda _: measurement())
    assert not report["ok"]
    assert report["targets"][0]["errors"] == ["mesh_target_missing_or_ambiguous"]


@pytest.mark.parametrize("targets", [[], [("x", "UVMap"), ("x", "Other")], [("x", "")]])
def test_target_definition_is_explicit(targets):
    """Do not allow empty or duplicate target policy."""
    with pytest.raises(ValueError):
        audit_targets([], targets, lambda _: measurement())
