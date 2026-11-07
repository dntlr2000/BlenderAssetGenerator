"""Read-only Wood camera/volume preflight; this helper grants no asset execution authority."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

INITIAL = {"length": 1.55, "width": 0.44, "height": 0.42}
EXPECTED_COUNTS = {"cloth": 2, "rock": 5, "wood": 5}
REFERENCE_SHA256 = "b1312fedd5c1cfab2c7a1c522157442b1a3c543398612e8d02d4672af7df8fc7"
LIMIT = 0.04


def digest(path):
    """Hash existing bytes without normalization, migration or source mutation."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    """Read a task artifact without creating directories or derived state."""
    return json.loads(Path(path).read_bytes())


def checked_file(artifact):
    """Reject a missing, linked, or changed exact file before reading its evidence."""
    path = Path(artifact["path"])
    for member in (path, *path.parents):
        if member.is_symlink() or member.is_junction():
            raise ValueError("linked evidence is not permitted")
    if not path.is_file() or digest(path) != artifact["sha256"]:
        raise ValueError(f"changed bound file: {path}")
    return path


def history_counts(plan_artifact, ledger_artifacts):
    """Count original, failed and pending candidate claims without refund or name reset."""
    plan_path = checked_file(plan_artifact)
    plan = read_json(plan_path)
    ledger = plan_path.parent / "ledger"
    if {p.name for p in ledger.iterdir() if p.is_file()} != set(ledger_artifacts):
        raise ValueError("historical ledger membership changed")
    counts = dict(plan["consumed_before"]["per_asset_candidates"])
    for name, sha in ledger_artifacts.items():
        path = checked_file({"path": str(ledger / name), "sha256": sha})
        row = read_json(path)
        if name.endswith(".reservation.json"):
            if row["plan_sha256"] != plan_artifact["sha256"]:
                raise ValueError("mixed historical reservation")
            if row["resource"].startswith("candidate."):
                counts[row["resource"].split(".")[1]] += 1
        elif name.endswith(".result.json"):
            reservation = ledger / name.replace(".result.", ".reservation.")
            if row["reservation_sha256"] != digest(reservation):
                raise ValueError("mixed historical result")
    return counts


def finite_points(points, count, dimensions):
    """Validate finite numeric observations without accepting booleans or ragged points."""
    if len(points) != count or any(
        len(p) != dimensions or any(type(v) not in (int, float) or not math.isfinite(v) for v in p)
        for p in points
    ):
        raise ValueError("invalid finite point coordinates")


def projected_landmarks(camera, dimensions):
    """Project six nominal box corners using the unchanged orthographic view directions."""
    if camera["projection"] != "ORTHO":
        raise ValueError("the frozen study requires an orthographic camera")
    finite_points([camera["location"], camera["target"], dimensions], 3, 3)
    if min(dimensions) <= 0:
        raise ValueError("dimensions must be positive")

    def unit(vector):
        """Normalize a nonzero camera direction without an arbitrary roll fallback."""
        size = math.sqrt(sum(x * x for x in vector))
        if size <= 1e-12:
            raise ValueError("degenerate camera direction")
        return [x / size for x in vector]

    forward = unit([b - a for a, b in zip(camera["location"], camera["target"], strict=True)])
    right = unit([forward[1], -forward[0], 0.0])
    up = [right[1] * forward[2], -right[0] * forward[2],
          right[0] * forward[1] - right[1] * forward[0]]
    length, width, height = dimensions
    corners = [(-1, 1, 1), (-1, -1, 1), (-1, 1, -1), (-1, -1, -1),
               (1, 1, 1), (1, -1, 1)]
    return [[sum(p[k] * right[k] for k in range(3)), -sum(p[k] * up[k] for k in range(3))]
            for p in ([x * length / 2, y * width / 2, z * height / 2] for x, y, z in corners)]


def landmark_fit(projected, reference, normalization_span):
    """Fit positive uniform scale and translation only; retain all six unadjusted errors."""
    finite_points(projected, 6, 2)
    finite_points(reference, 6, 2)
    if (type(normalization_span) not in (int, float)
            or not math.isfinite(normalization_span) or normalization_span <= 0):
        raise ValueError("normalization must be the positive reference object long span")
    pc = [sum(p[k] for p in projected) / 6 for k in range(2)]
    rc = [sum(p[k] for p in reference) / 6 for k in range(2)]
    denominator = sum((p[k] - pc[k]) ** 2 for p in projected for k in range(2))
    if denominator <= 1e-12:
        raise ValueError("degenerate projected landmarks")
    scale = sum((p[k] - pc[k]) * (r[k] - rc[k])
                for p, r in zip(projected, reference, strict=True) for k in range(2)) / denominator
    if scale <= 0:
        raise ValueError("landmark mapping would reverse the asset")
    offset = [rc[k] - scale * pc[k] for k in range(2)]
    fitted = [[scale * p[k] + offset[k] for k in range(2)] for p in projected]
    pixels = [math.dist(p, r) for p, r in zip(fitted, reference, strict=True)]
    errors = [v / normalization_span for v in pixels]
    return {"uniform_scale": scale, "translation": offset, "fitted_points": fitted,
            "pixel_errors": pixels, "normalized_errors": errors,
            "maximum_error": max(errors), "passed": max(errors) <= LIMIT,
            "rotation_or_nonuniform_scale": False}


def preflight(camera, observation):
    """Check the initial hypothesis and a finite analytic ratio grid without creating meshes."""
    points = [v["pixel"] for v in observation["landmarks"]]
    span = observation["object_long_span_pixels"]
    if span != max(observation["object_bbox_size_pixels"]):
        raise ValueError("normalization cannot use the canvas or diagonal")
    initial = landmark_fit(projected_landmarks(camera, list(INITIAL.values())), points, span)
    best = None
    count = 0
    for wi in range(101):
        ratio = 0.95 + wi * 0.002
        for li in range(81):
            elongation = 3.4 + li * 0.01
            dimensions = [elongation * max(ratio, 1.0), ratio, 1.0]
            fit = landmark_fit(projected_landmarks(camera, dimensions), points, span)
            count += 1
            if best is None or fit["maximum_error"] < best["fit"]["maximum_error"]:
                best = {"width_height": ratio, "length_max_section": elongation, "fit": fit}
    demonstrated = initial["passed"] or best["fit"]["passed"]
    return {"kind": "wood_volume_preflight_result_v1", "initial_dimensions": INITIAL,
            "camera": camera, "initial_fit": initial, "bounded_grid_best": best,
            "analytic_ratio_samples": count, "maximum_error_limit": LIMIT,
            "passed": demonstrated,
            "status": "preflight_demonstrated" if demonstrated else "blocked_preflight",
            "limitations": ["Finite least-squares grid, not proof of global infeasibility.",
                            "Nominal box corners are uncertain observations, not measured truth.",
                            "Boundary uncertainty is not subtracted from errors.",
                            "A pass would not authorize or prove asset creation or quality."],
            "new_candidates": 0, "blender_processes": 0, "new_qa_sets": 0,
            "human_acceptance": "not_recorded"}


def evaluate_request(request_path, expected_sha):
    """Rehash frozen reference, controls and history before the task-only analytic check."""
    request = read_json(checked_file({"path": str(request_path), "sha256": expected_sha}))
    if request["kind"] != "wood_volume_preflight_request_v1":
        raise ValueError("unknown study request")
    if request["reference"]["sha256"] != REFERENCE_SHA256:
        raise ValueError("study reference changed")
    checked_file(request["reference"])
    if checked_file(request["implementation"]).resolve() != Path(__file__).resolve():
        raise ValueError("implementation binding names another file")
    for artifact in request["controls"]:
        checked_file(artifact)
    counts = history_counts(request["prior_plan"], request["prior_ledger"])
    if counts != EXPECTED_COUNTS:
        raise ValueError("historical consumption changed; no reset is permitted")
    scene = read_json(checked_file(request["camera_scene"]))
    observation = read_json(checked_file(request["observation"]))
    if observation["reference_sha256"] != request["reference"]["sha256"]:
        raise ValueError("landmarks belong to another reference")
    result = preflight(scene["camera"], observation)
    return {**result, "request_sha256": expected_sha,
            "implementation_sha256": request["implementation"]["sha256"],
            "consumed_before": counts, "consumed_after": counts}


def main():
    """Publish one new analytic report exclusively; never execute Blender or edit a job."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--request-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate_request(args.request, args.request_sha256)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "output_sha256": digest(args.output)}))


if __name__ == "__main__":
    main()
