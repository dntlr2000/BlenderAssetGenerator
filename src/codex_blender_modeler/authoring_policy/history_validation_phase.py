"""Call-scoped historical semantics memo; artifact bytes and live guards are never cached."""

from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps

_MEMO = ContextVar("authoring_history_phase", default=None)


@contextmanager
def history_validation_phase(root):
    """Share successful immutable semantics only within one same-job validation phase."""
    current = _MEMO.get()
    if current is not None and current[0] == root.resolve():
        yield current[1]
        return
    token = _MEMO.set((root.resolve(), {}))
    try:
        yield _MEMO.get()[1]
    finally:
        _MEMO.reset(token)


def scoped_history_validation(function):
    """Provide standalone validations the same bounded phase as nested calls."""

    @wraps(function)
    def invoke(root, *args, **kwargs):
        """Create or join one phase; always discard cached semantics before returning."""
        with history_validation_phase(root):
            return function(root, *args, **kwargs)

    return invoke


def history_memo(root):
    """Expose only the matching live phase, never process-persistent authority."""
    current = _MEMO.get()
    return current[1] if current is not None and current[0] == root.resolve() else None
