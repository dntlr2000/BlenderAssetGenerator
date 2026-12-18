"""Native-failure intent is distinct from QA and preserves structural boundaries."""

import json
from types import SimpleNamespace as NS

import pytest

from codex_blender_modeler.authoring_policy import detail_epoch_runtime as runtime
from codex_blender_modeler.authoring_policy import revision_intent as intent_module
from codex_blender_modeler.authoring_policy import service


def test_native_basis_dispatch_not_visual_review(tmp_path, monkeypatch):
    """Synthetic dispatch uses explicit authority, not a fabricated QA review."""
    root = tmp_path
    (root / "analysis").mkdir()
    data = json.dumps(dict(objects=[dict(id="object")])).encode()
    (root / "analysis/scene_spec.json").write_bytes(data)
    (root / "baseline.json").write_bytes(data)
    (root / "basis.json").write_text('{"kind":"quality_native_failure_basis"}')
    (root / "intent.json").write_text("{}")
    intent = NS(
        job_id=root.name,
        baseline_scene=service.artifact(root, root / "baseline.json"),
        basis_review=service.artifact(root, root / "basis.json"),
        target_ids=["object"],
    )
    request = NS(authoring_revision_intent=service.artifact(root, root / "intent.json"))
    monkeypatch.setattr(intent_module, "parse_authoring_revision_intent", lambda _: intent)
    seen = []
    monkeypatch.setattr(
        intent_module, "_validate_native_failure_intent", lambda *a, **k: seen.append(k)
    )
    assert intent_module.validate_revision_intent(root, request) is intent
    assert seen == [dict(require_current=True)]


@pytest.mark.parametrize(
    "change", ["missing", "role", "purpose", "target", "basis", "defect", "strategy_scope"]
)
def test_native_failure_intent_rejects_unbound_scope(tmp_path, monkeypatch, change):
    """Invalid current requests fail before parent evidence can be interpreted as permission."""
    ref = NS(sha256="a" * 64)
    model = NS(
        schema_version="0.5.0",
        basis_review=ref,
        baseline_scene=ref,
        scope=NS(structural_targets=["object"]),
        limits=NS(structural_detail=1),
    )
    context = NS(model=model, artifact=ref, role="structural_detail")
    request = NS(workflow_id="new", authoring_detail_epoch=ref)
    intent = NS(
        purpose="structural",
        basis_review=ref,
        baseline_scene=ref,
        target_ids=["object"],
        defect="evaluated_bevel_degeneracy",
    )
    if change == "missing":
        context = None
    elif change == "role":
        context.role = "material"
    elif change == "purpose":
        intent.purpose = "local_material"
    elif change == "target":
        intent.target_ids = ["other"]
    elif change == "basis":
        intent.basis_review = None
    elif change == "defect":
        intent.defect = "camera"
    else:
        model.limits.structural_detail = 0
    monkeypatch.setattr(runtime, "active_context", lambda _: context)
    with pytest.raises(service.AuthoringBoundaryError, match="exact structural epoch"):
        intent_module._validate_native_failure_intent(
            tmp_path, request, intent, require_current=True
        )


def test_historical_failure_baseline_exact_archive_only(tmp_path):
    """Later canonical replacement never changes the original paid-epoch evidence."""
    from codex_blender_modeler.authoring_policy.detail_epoch_runtime import epoch_paths

    root = tmp_path
    (root / "analysis").mkdir()
    source = root / "analysis/scene_spec.json"
    source.write_bytes(b"old")
    ref = service.artifact(root, source)
    model = NS(schema_version="0.5.0", epoch_id="test", history=NS(files={ref.path: ref}))
    archive = root / epoch_paths(model)[2] / (ref.sha256 + ".blob")
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"old")
    source.write_bytes(b"new")
    assert intent_module._verify_historical_failure_baseline(root, model, ref) == archive
    archive.write_bytes(b"changed")
    with pytest.raises(service.AuthoringBoundaryError):
        intent_module._verify_historical_failure_baseline(root, model, ref)
    model.history.files = {}
    with pytest.raises(service.AuthoringBoundaryError, match="outside exact"):
        intent_module._verify_historical_failure_baseline(root, model, ref)
