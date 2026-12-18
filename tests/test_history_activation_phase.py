"""Activation reuses only read semantics and releases its phase before immutable writes."""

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

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.history_validation_phase import history_memo


def test_activation_validation_phase_ends_before_writes(quality_epoch, monkeypatch):  # noqa:F811
    """Exercise both fresh and idempotent activation with real validators and publication."""
    c = quality_epoch
    root, api = c.e.root, c.e.api
    path = root / "test-quality-proposal.json"
    service.publish(path, c.model)
    ref = service.artifact(root, path)
    counts = {"proposal": 0, "active": 0, "write": 0}

    def wrap_validation(original, key):
        """Require a bounded phase without substituting any validation result."""
        def checked(*args, **kwargs):
            """Verify phase presence before the original immutable evidence checks."""
            assert history_memo(root) is not None
            counts[key] += 1
            return original(*args, **kwargs)
        return checked

    monkeypatch.setattr(api, "validate_detail_epoch_proposal",
                        wrap_validation(api.validate_detail_epoch_proposal, "proposal"))
    monkeypatch.setattr(api, "_validate_active", wrap_validation(api._validate_active, "active"))
    original = api.publish_bytes_create_once

    def publish(*args, **kwargs):
        """No historical semantic memo is retained across any activation publication."""
        assert history_memo(root) is None
        counts["write"] += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(api, "publish_bytes_create_once", publish)
    original_service_publish = service.publish

    def service_publish(*args, **kwargs):
        """Cover child-link and activation-receipt publication as well as snapshots."""
        assert history_memo(root) is None
        counts["write"] += 1
        return original_service_publish(*args, **kwargs)

    monkeypatch.setattr(service, "publish", service_publish)
    with api.detail_epoch_context(root, ref, role="structural_detail"):
        assert history_memo(root) is None
        first = api.activate(root)
        assert history_memo(root) is None
        second = api.activate(root)
        assert first == second and history_memo(root) is None
    assert counts["proposal"] >= 2 and counts["active"] >= 1 and counts["write"] > 0
