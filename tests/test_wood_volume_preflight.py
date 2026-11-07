"""Pure pre-effect checks for the finite Wood nominal-section study."""

import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_wood_volume import (  # noqa: E402
    checked_file,
    digest,
    history_counts,
    landmark_fit,
    preflight,
    projected_landmarks,
)

CAMERA = {"projection": "ORTHO", "location": [-2.4, -3.4, 3.7], "target": [0, 0, 0.225]}


def write_json(path, value):
    """Write only a unique temporary test fixture and return its exact artifact binding."""
    path.write_text(json.dumps(value), encoding="utf-8")
    return {"path": str(path), "sha256": digest(path)}


def test_uniform_alignment_preserves_the_nominal_six_corners():
    """A known shape differs only by allowed screen translation and uniform scale."""
    projected = projected_landmarks(CAMERA, [1.5, 0.4, 0.4])
    observed = [[x * 720 + 610, y * 720 + 590] for x, y in projected]
    result = landmark_fit(projected, observed, 1100)
    assert result["passed"]
    assert result["maximum_error"] < 1e-12
    assert result["uniform_scale"] == pytest.approx(720)
    assert result["translation"] == pytest.approx([610, 590])
    assert result["rotation_or_nonuniform_scale"] is False


@pytest.mark.parametrize("change", ["rotate", "stretch"])
def test_alignment_cannot_hide_camera_or_shape_error(change):
    """Forbidden rotation and anisotropic scaling remain visible as residual error."""
    projected = projected_landmarks(CAMERA, [1.5, 0.4, 0.4])
    angle = math.radians(24)
    if change == "rotate":
        observed = [[700 * (x * math.cos(angle) - y * math.sin(angle)),
                     700 * (x * math.sin(angle) + y * math.cos(angle))] for x, y in projected]
    else:
        observed = [[x * 700, y * 1400] for x, y in projected]
    assert not landmark_fit(projected, observed, 1100)["passed"]


@pytest.mark.parametrize("camera,dimensions", [
    ({**CAMERA, "projection": "PERSP"}, [1, 1, 1]),
    ({**CAMERA, "location": CAMERA["target"]}, [1, 1, 1]),
    ({**CAMERA, "location": [0, 0, 3]}, [1, 1, 1]),
    (CAMERA, [0, 1, 1]), (CAMERA, [math.nan, 1, 1]), (CAMERA, [True, 1, 1]),
])
def test_unknown_projection_and_invalid_dimensions_fail_closed(camera, dimensions):
    """Invalid geometry assumptions cannot produce plausible passing coordinates."""
    with pytest.raises(ValueError):
        projected_landmarks(camera, dimensions)


@pytest.mark.parametrize("points,span", [([[0, 0]] * 6, 1100),
    ([[math.inf, 0]] * 6, 1100), ([[1, 1]] * 5, 1100), ([[1, 1]] * 6, 0)])
def test_degenerate_or_nonfinite_fit_is_rejected(points, span):
    """Incomplete, nonfinite or collapsed point sets cannot satisfy a gate by accident."""
    with pytest.raises(ValueError):
        landmark_fit(points, [[0, 0]] * 6, span)


def test_bbox_span_cannot_be_silently_replaced_with_canvas_diagonal():
    """A larger denominator may not disguise the same landmark mismatch."""
    observation = {"landmarks": [{"pixel": [i, i]} for i in range(6)],
                   "object_bbox_size_pixels": [1000, 700], "object_long_span_pixels": 1254}
    with pytest.raises(ValueError, match="canvas"):
        preflight(CAMERA, observation)


def test_camera_preflight_stays_analytic_and_preserves_blocked_uncertainty():
    """An incompatible frozen view reports a stop without candidate or Blender effects."""
    points = [[65, 602], [290, 795], [81, 790], [306, 968], [938, 270], [1194, 401]]
    observation = {"landmarks": [{"pixel": p, "uncertainty_radius_pixels": 100} for p in points],
                   "object_bbox_size_pixels": [1148, 712], "object_long_span_pixels": 1148}
    result = preflight(CAMERA, observation)
    assert result["status"] == "blocked_preflight"
    assert result["initial_fit"]["maximum_error"] == pytest.approx(0.049432, abs=0.00001)
    assert result["bounded_grid_best"]["fit"]["maximum_error"] > 0.04
    assert result["analytic_ratio_samples"] == 8181
    assert result["new_candidates"] == result["blender_processes"] == result["new_qa_sets"] == 0
    assert result["human_acceptance"] == "not_recorded"


def test_checked_file_rejects_stale_hash_without_modifying_source(tmp_path):
    """Exact stale input detection cannot be repaired by writing new source bytes."""
    path = tmp_path / "reference.json"
    artifact = write_json(path, {"source": 1})
    before = path.read_bytes()
    assert checked_file(artifact) == path
    with pytest.raises(ValueError, match="changed"):
        checked_file({**artifact, "sha256": "0" * 64})
    assert path.read_bytes() == before


def test_historical_failed_and_pending_candidates_remain_consumed(tmp_path):
    """Missing or failed results never refund a previously published candidate claim."""
    ledger = tmp_path / "ledger"
    ledger.mkdir()
    plan = write_json(
        tmp_path / "run_plan.json",
        {"consumed_before": {"per_asset_candidates": {"wood": 3, "rock": 3, "cloth": 2}}},
    )
    for name, resource in [("wood4", "candidate.wood"), ("wood5", "candidate.wood"),
                           ("rock4", "candidate.rock"), ("rock5", "candidate.rock")]:
        claim = write_json(ledger / f"{name}.reservation.json",
                           {"plan_sha256": plan["sha256"], "resource": resource})
        if name != "wood5":
            write_json(ledger / f"{name}.result.json",
                       {"reservation_sha256": claim["sha256"], "status": "failed"})
    bindings = {p.name: digest(p) for p in ledger.iterdir()}
    assert history_counts(plan, bindings) == {"cloth": 2, "wood": 5, "rock": 5}
    write_json(ledger / "renamed.reservation.json", {"resource": "candidate.wood"})
    with pytest.raises(ValueError, match="membership"):
        history_counts(plan, bindings)


def test_historical_result_cannot_mix_reservations(tmp_path):
    """Even exact-listed bytes fail when a result claims another reservation."""
    ledger = tmp_path / "ledger"
    ledger.mkdir()
    plan = write_json(tmp_path / "run_plan.json",
                      {"consumed_before": {"per_asset_candidates": {"wood": 3}}})
    write_json(ledger / "wood4.reservation.json",
               {"plan_sha256": plan["sha256"], "resource": "candidate.wood"})
    write_json(ledger / "wood4.result.json", {"reservation_sha256": "0" * 64, "status": "passed"})
    with pytest.raises(ValueError, match="mixed historical result"):
        history_counts(plan, {p.name: digest(p) for p in ledger.iterdir()})
