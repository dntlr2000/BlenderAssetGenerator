"""Finite append-only accounting for the explicit quad revalidation, not an AQ budget epoch."""

from __future__ import annotations

import hashlib
import json
import re
from contextlib import contextmanager
from pathlib import Path

from codex_blender_modeler.autonomy.io import write_immutable_json
from codex_blender_modeler.production.validation import ensure_contained_production_path

LIMITS = {
    "candidate.wood": 2,
    "candidate.rock": 2,
    "materialize": 4,
    "build": 8,
    "inventory": 8,
    "qa": 8,
    "diagnostics": 8,
    "export.wood": 2,
    "export.rock": 2,
    "import.wood": 2,
    "import.rock": 2,
    "technical_retry": 2,
}


def digest(path):
    """Hash one actual input or append-only accounting record."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@contextmanager
def ledger_lock(root):
    """Hold a single-writer lock; never remove another process's or a crashed owner's lock."""
    path = ensure_contained_production_path(root, root / "ledger.lock", must_exist=False)
    with path.open("x", encoding="utf-8") as stream:
        stream.write("quad revalidation single writer\n")
    try:
        yield
    finally:
        path.unlink()


class Ledger:
    """Reserve before effects; incomplete/failed attempts remain charged across resume."""

    def __init__(self, root: Path, plan: Path):
        """Bind the immutable finite plan before accepting any command reservation."""
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.plan_path, self.plan_sha256 = plan, digest(plan)
        self.plan = json.loads(plan.read_bytes())
        limits = self.plan["limits"]
        if set(limits) != set(LIMITS) or any(
            type(v) is not int or v < 0 or v > LIMITS[k] for k, v in limits.items()
        ):
            raise ValueError("revalidation resource limits exceed the explicit finite plan")
        self.limits = limits
        write_immutable_json(
            self.root,
            self.root / "plan_binding.json",
            {"plan_sha256": self.plan_sha256, "consumed_before": self.plan["consumed_before"]},
        )

    def reservations(self):
        """Rehash reservation/result bindings before deriving actual accumulated consumption."""
        records = []
        for path in sorted(self.root.glob("*.reservation.json")):
            record = json.loads(path.read_bytes())
            if record["plan_sha256"] != self.plan_sha256:
                raise ValueError("mixed plan accounting")
            result = path.with_name(path.name.replace(".reservation.", ".result."))
            if result.exists() and json.loads(result.read_bytes())["reservation_sha256"] != digest(
                path
            ):
                raise ValueError("changed reservation or mixed receipt")
            records.append(record)
        return records

    def reserve(self, operation, resource, inputs, *, retry_of=None):
        """Charge one exact operation or adopt only its completed same-input result."""
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,95}", operation) or resource not in self.limits:
            raise ValueError("unknown operation or resource")
        path = self.root / f"{operation}.reservation.json"
        record = {
            "operation": operation,
            "resource": resource,
            "inputs": inputs,
            "plan_sha256": self.plan_sha256,
            "retry_of": retry_of,
        }
        with ledger_lock(self.root):
            rows = self.reservations()
            if path.exists():
                if json.loads(path.read_bytes()) != record:
                    raise ValueError("operation input changed")
                result = self.root / f"{operation}.result.json"
                if not result.exists():
                    raise RuntimeError("pending operation remains charged; inspect before recovery")
                if json.loads(result.read_bytes())["status"] != "passed":
                    raise RuntimeError(
                        "failed operation remains charged; explicit bounded retry only"
                    )
                return False
            charged = resource
            if retry_of is not None:
                previous = next((r for r in rows if r["operation"] == retry_of), None)
                previous_result = self.root / f"{retry_of}.result.json"
                if (
                    resource not in {"materialize", "build", "inventory"}
                    or previous is None
                    or previous["resource"] != resource
                    or previous["inputs"] != inputs
                    or not previous_result.is_file()
                    or json.loads(previous_result.read_bytes())["status"] != "failed"
                ):
                    raise ValueError(
                        "technical retry requires a failed same-input eligible operation"
                    )
                charged = "technical_retry"
            used = sum(
                ("technical_retry" if r["retry_of"] else r["resource"]) == charged for r in rows
            )
            if used >= self.limits[charged]:
                raise RuntimeError(f"finite {charged} budget exhausted")
            write_immutable_json(self.root, path, record)
        return True

    def finish(self, operation, *, passed, outputs=None, error=None):
        """Publish one immutable completion without refunding a failed reservation."""
        with ledger_lock(self.root):
            self.reservations()
            reservation = self.root / f"{operation}.reservation.json"
            write_immutable_json(
                self.root,
                self.root / f"{operation}.result.json",
                {
                    "reservation_sha256": digest(reservation),
                    "status": "passed" if passed else "failed",
                    "outputs": outputs or {},
                    "error": error,
                },
            )

    def run(self, operation, resource, inputs, callback, *, retry_of=None):
        """Execute one fixed caller-selected stage only after successful finite reservation."""
        if not self.reserve(operation, resource, inputs, retry_of=retry_of):
            return {"status": "already_completed"}
        try:
            outputs = callback()
        except BaseException as error:
            self.finish(operation, passed=False, error=f"{type(error).__name__}: {error}")
            raise
        self.finish(operation, passed=True, outputs=outputs)
        return outputs
