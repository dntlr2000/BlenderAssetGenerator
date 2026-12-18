"""Semantic memo must retain byte verification and end before the next independent call."""

import os
from types import SimpleNamespace as NS

import pytest
from test_authoring_continuation import scope  # noqa:F401

from codex_blender_modeler.authoring_policy import service
from codex_blender_modeler.authoring_policy.epoch_history import (
    EpochHistoryV01,
    validate_epoch_history,
)
from codex_blender_modeler.authoring_policy.history_validation_phase import (
    history_memo,
    history_validation_phase,
)


@pytest.fixture
def small(scope):  # noqa:F811
    """Use real immutable Standard policy files, without any synthetic native execution."""
    r = scope.root
    names = [
        "authoring_policy/mandate.json",
        "input/reference.png",
        "analysis/scene_spec.json",
        "authoring_policy/decisions/0001.json",
    ]
    files = {name: service.artifact(r, r / name) for name in names}
    decision = service.parse_decision((r / names[-1]).read_bytes())
    from codex_blender_modeler.authoring_policy.models import AuthoringMandateV01

    mandate = AuthoringMandateV01.model_validate_json((r / names[0]).read_bytes())
    history = EpochHistoryV01(
        job_id=r.name,
        files=files,
        ledger_sequence=1,
        ledger_head_sha256=files[names[-1]].sha256,
        reserved_usage=service.usage([decision]),
        prior_declared_consumption=mandate.previous_consumption,
    )
    return NS(root=r, history=history)


def test_semantic_memo_one_phase_only(small, monkeypatch):
    """Identical verified evidence is parsed once, but a new phase validates it again."""
    calls = []
    original = service.parse_decision

    def parse(raw):
        """Count semantic reconstruction without replacing validation."""
        calls.append(raw)
        return original(raw)

    monkeypatch.setattr(service, "parse_decision", parse)
    with history_validation_phase(small.root):
        a = validate_epoch_history(small.root, small.history)
        b = validate_epoch_history(small.root, small.history)
        assert len(calls) == 1 and a == b and a[0] is not b[0]
    assert history_memo(small.root) is None
    validate_epoch_history(small.root, small.history)
    assert len(calls) == 2


@pytest.mark.parametrize("name", ["input/reference.png", "authoring_policy/decisions/0001.json"])
def test_same_stat_tamper_rejected_inside_phase(small, name):
    """An unchanged size/mtime never substitutes for actual bytes on a cache hit."""
    p = small.root / name
    original = p.read_bytes()
    st = p.stat()
    with history_validation_phase(small.root):
        validate_epoch_history(small.root, small.history)
        p.write_bytes(bytes([original[0] ^ 1]) + original[1:])
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        with pytest.raises((ValueError, service.AuthoringBoundaryError)):
            validate_epoch_history(small.root, small.history)
        p.write_bytes(original)
