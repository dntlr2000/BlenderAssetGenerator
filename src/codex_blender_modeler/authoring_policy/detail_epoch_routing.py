"""Select only an explicitly validated epoch correction without erasing other findings."""

from . import service
from .detail_epoch_runtime import active_context, effective_limits


def route_validated_intent(root, intent, route):
    """Use the funded UV/material role; fatal integrity routes always remain stops."""
    current = active_context(root)
    if current is None or intent is None or route.get("status") == "stopped":
        return route
    expected = {
        "uv_only": ("uv_authoring", "uv_authoring"),
        "structural_detail": ("structural", "structural_revisions"),
        "material": ("local_material", "local_material_revisions"),
    }
    if current.role not in expected or intent.purpose != expected[current.role][0]:
        return route
    if intent.basis_review is None:
        raise service.AuthoringBoundaryError("epoch correction requires actual reviewed finding")
    counter = expected[current.role][1]
    mandate = service.load_mandate(root)
    used = service.usage(service.decisions(root, mandate))
    limits = effective_limits(root, mandate)
    exhausted = (
        used.get(counter, 0) >= limits[counter]
        or used["total_versions"] >= limits["total_versions"]
    )
    switching = intent.previous_strategy != intent.proposed_strategy
    if current.role in {"material", "structural_detail"} and switching:
        exhausted |= used["strategy_switches"] >= limits["strategy_switches"]
    return {
        **route,
        "status": "budget_exhausted" if exhausted else "revision_required",
        "route": counter,
        "defect": intent.defect,
        "strategy_switch": switching,
        "camera_change_required": False,
        "new_reservation_allowed": not exhausted,
        "unresolved_prior_route": route,
    }
