"""Dispatch exact material succession without weakening structural fallback errors."""

import pytest

from codex_blender_modeler.authoring_policy import detail_epoch_runtime as runtime
from codex_blender_modeler.authoring_policy import native_output_succession as material
from codex_blender_modeler.authoring_policy import postpromotion_reconciliation as structural
from codex_blender_modeler.authoring_policy.service import AuthoringBoundaryError


def test_material_exact_proof_precedes_structural_source_check(monkeypatch):
    """A proved material output does not need unrelated structural promotion authority."""
    monkeypatch.setattr(material, "proven_material_native_alias", lambda *a: True)

    def forbidden(*args):
        """Represent the strict unrelated structural source boundary."""
        raise AssertionError("structural branch must not run")

    monkeypatch.setattr(structural, "proven_promoted_native_alias", forbidden)
    assert runtime._proven_current_native_alias(None, None, "blender/scene.blend", "digest")


@pytest.mark.parametrize("structural_result", [True, False])
def test_unproved_material_keeps_structural_validation(monkeypatch, structural_result):
    """A material miss still requires the existing structural validator result."""
    monkeypatch.setattr(material, "proven_material_native_alias", lambda *a: False)
    monkeypatch.setattr(structural, "proven_promoted_native_alias", lambda *a: structural_result)
    assert (
        runtime._proven_current_native_alias(None, None, "blender/scene.blend", "digest")
        is structural_result
    )


def test_material_integrity_error_not_swallowed(monkeypatch):
    """Invalid material evidence is not converted into an ordinary alias miss."""

    def reject(*args):
        """Represent exact material evidence corruption."""
        raise AuthoringBoundaryError("bad proof")

    monkeypatch.setattr(material, "proven_material_native_alias", reject)
    with pytest.raises(AuthoringBoundaryError):
        runtime._proven_current_native_alias(None, None, "x", "y")
