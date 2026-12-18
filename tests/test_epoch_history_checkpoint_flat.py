"""Flat checkpoint snapshots preserve exact old bytes without long-path expansion."""

import json

from test_authoring_continuation import scope  # noqa:F401
from test_authoring_continuation_boundary import continuation_job  # noqa:F401
from test_authoring_source_transition import repaired  # noqa:F401
from test_detail_epoch import epoch_runtime, predecessor  # noqa:F401
from test_detail_epoch_checkpoint_repair import checkpoint  # noqa:F401
from test_standard_supplement import proposal, runtime  # noqa:F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.detail_epoch_checkpoint_repair import (
    append_checkpoint_source_repair,
)
from codex_blender_modeler.authoring_policy.epoch_history import make_epoch_history


def test_flat_checkpoint_retains_old_canonical_alias(checkpoint):  # noqa:F811
    """A later synthetic canonical value cannot erase the hash-addressed checkpoint baseline."""
    e = checkpoint.e
    append_checkpoint_source_repair(e.root, e.model, checkpoint.repair)
    base = e.root / f"authoring_policy/detail_epochs/{e.model.epoch_id}/source_checkpoint/history"
    for item in checkpoint.repair.history.files.values():
        path = base / f"{item.sha256}.blob"
        assert path.is_file() and service.sha256_file(path) == item.sha256
    canonical = e.root / "analysis/scene_spec.json"
    old = canonical.read_bytes()
    data = json.loads(old)
    data["revision_notes"] = ["Synthetic later canonical metadata, never native evidence"]
    canonical.write_text(json.dumps(data))
    history = make_epoch_history(e.repo, e.root)
    frozen = (
        (base / f"{checkpoint.repair.canonical_scene.sha256}.blob").relative_to(e.root).as_posix()
    )
    assert frozen in history.files
    assert history.files[frozen].sha256 == checkpoint.repair.canonical_scene.sha256
    assert (
        history.files["analysis/scene_spec.json"].sha256 != checkpoint.repair.canonical_scene.sha256
    )
    assert history.reserved_usage == checkpoint.repair.history.reserved_usage
