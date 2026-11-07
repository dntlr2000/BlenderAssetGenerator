"""Finite additive validation consumption without session-name refunds."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from quad_revalidation_ledger import LIMITS, Ledger  # noqa: E402


def ledger(tmp_path):
    """Create a bounded plan that retains the eight historical geometry candidates."""
    plan = tmp_path / "plan.json"
    plan.write_text(
        json.dumps({"limits": LIMITS, "consumed_before": {"cloth": 2, "rock": 3, "wood": 3}})
    )
    return Ledger(tmp_path / "ledger", plan)


def test_duplicate_resume_and_exhaustion(tmp_path):
    """A completed operation is idempotent; another name consumes the same finite pool."""
    book = ledger(tmp_path)
    for number in (4, 5):
        key = f"wood-v{number}"
        assert book.reserve(key, "candidate.wood", {"source": str(number)})
        book.finish(key, passed=True)
        assert not book.reserve(key, "candidate.wood", {"source": str(number)})
    with pytest.raises(RuntimeError, match="exhausted"):
        book.reserve("wood-new-name", "candidate.wood", {"source": "6"})


def test_crash_pending_and_stale_inputs_remain_charged(tmp_path):
    """A missing completion cannot silently repeat an effect or replace its source binding."""
    book = ledger(tmp_path)
    book.reserve("first", "candidate.rock", {"source": "a"})
    with pytest.raises(RuntimeError, match="pending"):
        book.reserve("first", "candidate.rock", {"source": "a"})
    with pytest.raises(ValueError, match="input changed"):
        book.reserve("first", "candidate.rock", {"source": "b"})
    assert len(book.reservations()) == 1


def test_failed_retry_is_bounded_and_not_a_new_candidate(tmp_path):
    """Only failed same-input technical work can consume the two additional technical attempts."""
    book = ledger(tmp_path)
    book.reserve("initial", "build", {"source": "a"})
    book.finish("initial", passed=False)
    for key in ("retry1", "retry2"):
        book.reserve(key, "build", {"source": "a"}, retry_of="initial")
        book.finish(key, passed=False)
    with pytest.raises(RuntimeError, match="exhausted"):
        book.reserve("retry3", "build", {"source": "a"}, retry_of="initial")
    with pytest.raises(ValueError, match="same-input"):
        book.reserve("different", "build", {"source": "b"}, retry_of="initial")


def test_receipt_mix_and_plan_reset_are_rejected(tmp_path):
    """New plan names or tampered reservation files cannot reset an existing ledger."""
    book = ledger(tmp_path)
    book.reserve("one", "qa", {"source": "a"})
    book.finish("one", passed=True)
    path = book.root / "one.reservation.json"
    payload = json.loads(path.read_bytes())
    payload["inputs"] = {"source": "b"}
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="changed reservation"):
        book.reservations()
