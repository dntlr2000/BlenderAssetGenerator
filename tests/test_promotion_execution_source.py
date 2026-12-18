"""Pure dispatch and reentry controls; real evidence validation is tested separately."""

from types import SimpleNamespace

import pytest

from codex_blender_modeler.authoring_policy import detail_epoch_source_repair as repair
from codex_blender_modeler.authoring_policy import normal_promotion_succession as n
from codex_blender_modeler.authoring_policy import service


@pytest.mark.parametrize("value", ["a" * 64, "b" * 64])
def test_prior_source_only(tmp_path, monkeypatch, value):
    """Never call whole effective-source/amendment dispatch from native proof validation."""
    model = SimpleNamespace(epoch_id="one", proposed_source_sha256="a" * 64)
    monkeypatch.setattr(repair, "initial_effective_source", lambda root, supplied: value)

    def forbidden(*args):
        """Reject accidental full dispatcher recursion."""
        raise AssertionError("full effective dispatcher called")

    monkeypatch.setattr(repair, "effective_source", forbidden)
    assert n.promotion_execution_source(tmp_path, model) == value


def test_reentry_fails_closed_and_context_resets(tmp_path, monkeypatch):
    """A cyclic authority reference fails without poisoning subsequent independent reads."""
    model = SimpleNamespace(epoch_id="one")
    monkeypatch.setattr(
        repair,
        "initial_effective_source",
        lambda root, supplied: n.promotion_execution_source(root, supplied),
    )
    with pytest.raises(service.AuthoringBoundaryError, match="recursive"):
        n.promotion_execution_source(tmp_path, model)
    monkeypatch.setattr(repair, "initial_effective_source", lambda root, supplied: "b" * 64)
    assert n.promotion_execution_source(tmp_path, model) == "b" * 64


def test_invalid_prior_proof_is_not_swallowed(tmp_path, monkeypatch):
    """Every exact prior-source proof failure propagates rather than falling back to proposal."""

    def invalid(*args):
        """Represent an invalid exact repair proof; not a live proof bypass."""
        raise service.AuthoringBoundaryError("stale proof")

    monkeypatch.setattr(repair, "initial_effective_source", invalid)
    with pytest.raises(service.AuthoringBoundaryError, match="stale proof"):
        n.promotion_execution_source(tmp_path, SimpleNamespace(epoch_id="one"))
