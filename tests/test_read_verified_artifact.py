"""Verify one-read evidence semantics without any cross-call or path-safety cache."""

import hashlib
from pathlib import Path

import pytest

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.models import AuthoringArtifactV01


def reference(path, payload):
    """Bind test bytes without writing any approval or production record."""
    return AuthoringArtifactV01(path=path, sha256=hashlib.sha256(payload).hexdigest())


@pytest.mark.parametrize(
    "payload",
    [b"", b"hello", bytes(range(256)), b"x" * (2**20 + 17)],
    ids=["empty", "text", "binary", "large"],
)
def test_verified_bytes_exact_one_read(tmp_path, monkeypatch, payload):
    """Read exact arbitrary bytes once while preserving the original Path-returning API."""
    p = tmp_path / "evidence.json"
    p.write_bytes(payload)
    ref = reference(p.name, payload)
    original = Path.read_bytes
    reads = []

    def counted(path):
        """Count actual payload reads, not path checks."""
        reads.append(path)
        return original(path)

    monkeypatch.setattr(Path, "read_bytes", counted)
    assert service.read_verified_artifact(tmp_path, ref) == payload
    assert reads == [p]
    assert service.verify_artifact(tmp_path, ref) == p


@pytest.mark.parametrize("path", ["../escape", "/absolute", ""])
def test_path_rejection_matches_original(tmp_path, path):
    """Retain strict artifact/path schema and containment rejection."""
    for reader in [service.verify_artifact, service.read_verified_artifact]:
        with pytest.raises((ValueError, service.AuthoringBoundaryError)):
            reader(tmp_path, reference(path, b""))


@pytest.mark.parametrize("kind", ["missing", "directory", "bad_hash"])
def test_stale_error_matches_original(tmp_path, kind):
    """Keep stale evidence errors for missing, non-file and hash-mismatched inputs."""
    p = tmp_path / "evidence"
    if kind == "directory":
        p.mkdir()
    if kind == "bad_hash":
        p.write_bytes(b"other")
    ref = reference(p.name, b"expected")
    for reader in [service.verify_artifact, service.read_verified_artifact]:
        with pytest.raises(
            service.AuthoringBoundaryError, match="stale authoring evidence: evidence"
        ):
            reader(tmp_path, ref)


@pytest.mark.parametrize("predicate", ["is_symlink", "is_junction"])
def test_same_live_link_check_is_retained(tmp_path, monkeypatch, predicate):
    """Exercise the unchanged live containment guard; this is not an OS link fixture."""
    p = tmp_path / "evidence"
    p.write_bytes(b"valid")
    ref = reference(p.name, b"valid")
    old = getattr(Path, predicate)
    monkeypatch.setattr(Path, predicate, lambda x: x == p or old(x))
    for reader in [service.verify_artifact, service.read_verified_artifact]:
        with pytest.raises(service.AuthoringBoundaryError, match="linked authoring evidence"):
            reader(tmp_path, ref)


def test_read_race_cannot_return_unhashed_second_bytes(tmp_path, monkeypatch):
    """Changing the file after the sole read cannot substitute unverified parse bytes."""
    p = tmp_path / "evidence"
    p.write_bytes(b"expected")
    ref = reference(p.name, b"expected")
    original = Path.read_bytes

    def changed_after_read(path):
        """Simulate mutation immediately after the reader got its byte snapshot."""
        data = original(path)
        path.write_bytes(b"changed")
        return data

    monkeypatch.setattr(Path, "read_bytes", changed_after_read)
    assert service.read_verified_artifact(tmp_path, ref) == b"expected"
    with pytest.raises(service.AuthoringBoundaryError):
        service.read_verified_artifact(tmp_path, ref)


def test_each_call_rehashes_current_bytes(tmp_path):
    """Never accept a previous result after mutation or deletion."""
    p = tmp_path / "evidence"
    ref = reference(p.name, b"expected")
    p.write_bytes(b"expected")
    assert service.read_verified_artifact(tmp_path, ref) == b"expected"
    p.write_bytes(b"wrong")
    with pytest.raises(service.AuthoringBoundaryError):
        service.read_verified_artifact(tmp_path, ref)
    p.unlink()
    with pytest.raises(service.AuthoringBoundaryError):
        service.read_verified_artifact(tmp_path, ref)


def test_unverified_read_bytes_rejected(tmp_path, monkeypatch):
    """Hash the actual returned byte buffer even when the read sees unexpected contents."""
    p = tmp_path / "evidence"
    p.write_bytes(b"expected")
    ref = reference(p.name, b"expected")
    monkeypatch.setattr(Path, "read_bytes", lambda _: b"changed during read")
    with pytest.raises(service.AuthoringBoundaryError):
        service.read_verified_artifact(tmp_path, ref)


def test_read_error_is_not_swallowed(tmp_path, monkeypatch):
    """Preserve read failure rather than treating a denied read as absent evidence."""
    p = tmp_path / "evidence"
    p.write_bytes(b"x")
    ref = reference(p.name, b"x")

    def denied(_):
        """Simulate an access failure after the unchanged path/existence checks."""
        raise PermissionError("read denied fixture")

    monkeypatch.setattr(Path, "read_bytes", denied)
    with pytest.raises(PermissionError, match="read denied"):
        service.read_verified_artifact(tmp_path, ref)
