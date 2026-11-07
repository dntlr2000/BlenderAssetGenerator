"""Production-request adapters reusing native AQ funding, envelope and revision execution."""

from pathlib import Path

from ..workspace import find_reference, job_dir, sha256_file
from .models import AuthoringCostV01, AuthoringLimitsV01
from .service import (
    POLICY_DIRECTORY,
    AuthoringBoundaryError,
    create_mandate,
    load_mandate,
    publish,
)

AUTHORING_GATES = [
    "geometry_candidate_promotion",
    "structural_candidate_promotion",
    "bounded_parametric_revision",
    "material_candidate_promotion",
    "material_quality_acknowledgement",
    "iq_quality_acceptance",
    "technical_retry",
    "rollback",
]
DELIVERY_ACTIONS = frozenset({"plan_delivery", "await_v07_approval", "execute_delivery"})


def prepare_funding(*, job_id: str, reference_path: Path, object_limit: int = 7):
    """Price one new 1+3+2 schedule using existing closure and promotion cost formulas."""
    from ..autonomy_v2.fidelity_budget_models import AuthoringFundingV02
    from ..autonomy_v2.fidelity_budget_service import plan_fidelity_budget_epoch

    funding = plan_fidelity_budget_epoch(
        epoch_id=f"authoring-{job_id}",
        job_id=job_id,
        reference_path=reference_path,
        initial_object_limit=object_limit,
        correction_object_limit=object_limit,
    )
    if funding.prior_history:
        raise AuthoringBoundaryError(
            "reference-identical history exists; preserve and resume its mandate, "
            "do not automatically add an epoch or reset consumption"
        )
    payload = funding.model_dump(mode="json")
    payload.update(schema_version="0.2.0", parametric_rounds=2, material_corrections=2)
    import json

    return AuthoringFundingV02.model_validate_json(json.dumps(payload))


def bind_session(base: dict, *, request: str, funding):
    """Bind the actual request and native finite schedule before an AQ action executes."""
    from ..autonomy_v2.approval_models import ApprovalArtifact

    root = job_dir(str(base["job_id"]))
    initial, correction = funding.initial_cost(), funding.revision_cost()
    costs = {key: initial[key] + correction[key] for key in initial}
    geometry_slots = 1 + funding.structural_rounds + funding.shared_local_limit
    # Geometry: build/inspect/validate + two snapshots. Material: compile + rebuild trio.
    # Closure has its own six native calls; one rollback rebuild is reserved separately.
    native_reserve = costs["materializations"] + 5 * geometry_slots + 10 * costs["closure_runs"] + 3
    create_mandate(
        root,
        request=request,
        reference=find_reference(root.name),
        limits=AuthoringLimitsV01(
            resources=AuthoringCostV01(
                materialize=costs["materializations"],
                build=costs["builds"],
                inventory=12,
                closure=costs["closure_runs"],
                qa_sets=7,
                qa_evaluations=costs["qa_runs"],
                diagnostic_images=28,
                promotion=costs["promotions"],
                recovery=1,
                native_calls=native_reserve + 7 + 7,
            )
        ),
    )
    path = root / POLICY_DIRECTORY / "mandate.json"
    artifact = ApprovalArtifact(
        artifact_id=f"authoring-{root.name}",
        kind="authoring-mandate-v01",
        path=path.relative_to(root).as_posix(),
        sha256=sha256_file(path),
        byte_size=path.stat().st_size,
    )
    publish(
        root / "production/autonomy_v2" / str(base["session_id"]) / "authoring_binding.json",
        {
            "schema_version": "0.1.0",
            "mandate": artifact.model_dump(mode="json"),
            "funding_sha256": funding.digest(),
            "additional_preflight_blender_runs": funding.preflight_limits()[
                "preflight_blender_runs"
            ],
            "human_acceptance": False,
            "native_price": {
                "geometry_slots": geometry_slots,
                "geometry_calls_each": 5,
                "material_and_closure_calls_each": 10,
                "rollback_calls": 3,
                "qa_calls": 7,
                "diagnostic_calls": 7,
            },
        },
    )
    from .service import reserve

    reserve(
        root,
        operation_id=str(base["session_id"]),
        action="routine_gate",
        target_sha256=base["artifacts"]["budget"]["sha256"],
        current_source_sha256=artifact.sha256,
        reason="Reserve complete native 1+3+2 schedule including six-call closure costs.",
        cost=AuthoringCostV01(
            materialize=costs["materializations"],
            build=costs["builds"],
            closure=costs["closure_runs"],
            qa_evaluations=costs["qa_runs"],
            promotion=costs["promotions"],
            native_calls=native_reserve,
        ),
    )
    return artifact


def session_mandate(root: Path, session_id: str):
    """Recognize only explicitly bound new sessions and revalidate the frozen source."""
    import json

    from .models import AuthoringArtifactV01
    from .service import contained, verify_artifact

    path = contained(root, f"production/autonomy_v2/{session_id}/authoring_binding.json")
    if not path.is_file():
        return None
    binding = json.loads(path.read_bytes())
    item = binding["mandate"]
    verify_artifact(root, AuthoringArtifactV01(path=item["path"], sha256=item["sha256"]))
    return load_mandate(root)


def guard_delivery(root: Path, session_id: str) -> None:
    """Block native delivery APIs as well as the high-level supervisor."""
    if session_mandate(root, session_id) is not None:
        raise AuthoringBoundaryError(
            "user delivery decision required: present QA, remaining findings and exact scope "
            "before optimization, baking, export, package or clean import"
        )


def preparation_boundary(root: Path, session_id: str) -> dict | None:
    """Request observed hypothesis data from the author, never a new user approval."""
    if session_mandate(root, session_id) is None:
        return None
    from ..autonomy_v2.quality_revision_service import load_optional_loop

    if load_optional_loop(root, session_id) is not None:
        return None
    return {
        "required_contract": "AuthoringQualityRevisionLoopV05",
        "next_action": "Observe the actual reference, write ModelingHypothesisV01, then bind "
        "the exact native 0.5 quality loop using the already reserved funding and initial state.",
        "routine_user_approval_wait": False,
        "production_authority_exists": True,
    }
