"""V04-only flat epoch snapshots preserve inherited nested history without path growth."""

from test_authoring_continuation import scope  # noqa:F401
from test_authoring_continuation_boundary import continuation_job  # noqa:F401
from test_authoring_source_transition import repaired  # noqa:F401
from test_detail_epoch import epoch_runtime, predecessor  # noqa:F401
from test_detail_epoch_successor import failed_parent  # noqa:F401
from test_material_epoch_successor import material_epoch  # noqa:F401
from test_standard_supplement import proposal, runtime  # noqa:F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.epoch_history import (
    make_epoch_history,
    validate_epoch_history,
)


def test_v04_flat_snapshot_and_collector_closure(material_epoch):  # noqa:F811
    """Preserve each declared history key with exact bytes and digest-bounded storage paths."""
    c = material_epoch
    e = c.e
    path = e.root / "finish/flat.json"
    service.publish(path, c.model)
    artifact = service.artifact(e.root, path)
    with e.api.detail_epoch_context(e.root, artifact):
        e.api.activate(e.root)
        rebound = e.api._snapshot_history(e.root, c.model)
        validate_epoch_history(e.root, rebound)
    base = e.api.epoch_paths(c.model)[2]
    for name, item in c.model.history.files.items():
        stored = e.root / f"{base}/{item.sha256}.blob"
        assert stored.is_file() and service.sha256_file(stored) == item.sha256
        assert rebound.files[name].path == stored.relative_to(e.root).as_posix()
    directory = e.root / base
    assert all(p.parent == directory for p in directory.rglob("*") if p.is_file())
    current = make_epoch_history(e.repo, e.root)
    for item in c.model.history.files.values():
        assert f"{base}/{item.sha256}.blob" in current.files
    assert current.reserved_usage == c.model.history.reserved_usage
    assert max(len(str(e.root / base / name)) for name in c.model.history.files) > max(
        len(str(path)) for path in directory.glob("*.blob")
    )
