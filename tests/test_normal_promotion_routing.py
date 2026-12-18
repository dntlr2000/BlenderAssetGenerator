"""Synthetic routing only: two future epochs need no invented source amendments."""

from types import SimpleNamespace

from codex_blender_modeler.authoring_policy import normal_promotion_succession as normal
from codex_blender_modeler.authoring_policy import postpromotion_reconciliation as promotion
from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01


def test_one_source_companion_then_two_no_amendment_epochs(tmp_path, monkeypatch):
    """Test dispatch only; full native proof is independently covered by real-copy tests."""
    first = SimpleNamespace(epoch_id="source_repair_epoch")
    second = SimpleNamespace(epoch_id="same_source_epoch_two")
    third = SimpleNamespace(epoch_id="same_source_epoch_three")
    digest = "a" * 64
    name = "reports/validation.json"
    companion = SimpleNamespace(
        proof={
            "final_blend": AuthoringArtifactV01(path="blender/scene.blend", sha256="b" * 64),
            "final_inventory": AuthoringArtifactV01(
                path="reports/scene_inventory.json", sha256="c" * 64
            ),
            "final_validation": AuthoringArtifactV01(path=name, sha256=digest),
        }
    )
    calls = []
    monkeypatch.setattr(
        promotion, "source_amendment", lambda root, model: companion if model is first else None
    )

    def validate(root, model, item):
        """Synthetic source-companion route, not source-approval validation evidence."""
        assert model is first and item is companion
        calls.append(("companion", model.epoch_id))

    def native(root, model, path, actual):
        """Synthetic normal route, not a native execution or completed-epoch claim."""
        assert model in (second, third) and path == name and actual == digest
        calls.append(("normal", model.epoch_id))
        return True

    monkeypatch.setattr(promotion, "validate_postpromotion_amendment", validate)
    monkeypatch.setattr(normal, "proven_normal_promotion_alias", native)
    for model in (first, second, third):
        assert promotion.proven_promoted_native_alias(tmp_path, model, name, digest)
    assert calls == [
        ("companion", first.epoch_id),
        ("normal", second.epoch_id),
        ("normal", third.epoch_id),
    ]
    assert list(tmp_path.iterdir()) == []
