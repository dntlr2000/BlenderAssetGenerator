"""Dual-review gating regressions; fixture images are not evidence of real visual quality."""

import json
from pathlib import Path

import pytest
from PIL import Image
from test_reference_fidelity_files import file_fixture

from codex_blender_modeler.reference_fidelity.models import VisualFindingSetV01
from codex_blender_modeler.reference_fidelity.service import (
    artifact_at,
    capture_render_evidence,
    evaluate_review_file,
    publish,
)
from codex_blender_modeler.reference_fidelity.validation_decision import (
    ReferenceValidationRequestV01,
    derive_validation_decision,
    publish_validation_decision,
    require_validated_selection,
)


def request_fixture(
    tmp_path, monkeypatch, author="satisfied", independent="satisfied", qa_high=False
):
    """Produce two exact reviews and native-format fixture diagnostics with separated identities."""
    root, evidence = file_fixture(tmp_path, monkeypatch)
    base = json.loads((root / "fidelity/review.json").read_bytes())
    if qa_high:
        report = json.loads((root / evidence.qa_report.path).read_bytes())
        report["findings"] = [
            {
                "id": "direct.global_silhouette",
                "target_ids": [],
                "issue_type": "silhouette",
                "severity": "high",
                "description": "Deliberate high concern in contract fixture.",
                "evidence_sources": ["direct_reference"],
                "confidence": 0.9,
                "metrics": {},
                "suggestion": None,
            }
        ]
        path = root / "fidelity/high_qa.json"
        path.write_text(json.dumps(report))
        base["evidence"]["qa_report"] = artifact_at(root, path).model_dump(mode="json")
    submissions = {}
    for role, outcome in (("author", author), ("independent", independent)):
        data = json.loads(json.dumps(base))
        data["review_id"] = role
        if outcome is None:
            data["assessments"] = []
        else:
            data["assessments"][0]["outcome"] = outcome
        review = publish(
            root,
            root / f"fidelity/{role}.json",
            VisualFindingSetV01.model_validate_json(json.dumps(data)),
        )
        evaluation = evaluate_review_file(
            root, root / review.path, root / f"fidelity/{role}-evaluation.json"
        )
        submissions[role] = {
            "context_id": role,
            "review": review.model_dump(mode="json"),
            "evaluation": evaluation.model_dump(mode="json"),
        }
    blend = root / "fidelity/source.blend"
    blend.write_bytes(b"contract fixture, not real Blender output")
    stat = {
        "closed_outward_orientation": True,
        "degenerate_faces": 0,
        "boundary_edges": 0,
        "non_manifold_edges": 0,
        "edge_winding_conflicts": 0,
        "quad_face_ratio": 1.0,
        "quad_area_ratio": 1.0,
    }
    views = []
    for name in ("one", "two", "three", "four"):
        image = root / f"fidelity/{name}.png"
        Image.new("RGB", (40, 40), "gray").save(image)
        views.append({"name": name, "sha256": artifact_at(root, image).sha256})
    report = {
        "source_blend_sha256": artifact_at(root, blend).sha256,
        "scene_spec_sha256": evidence.scene_spec.sha256,
        "build_fingerprint": evidence.build_fingerprint,
        "source_unchanged": True,
        "blender_version": "5.0.1",
        "topology": [{"authored": stat, "evaluated": stat}],
        "self_intersection": [{"passed": True}],
        "editability": [
            {"moved_vertices": 4, "restored_exactly": True, "original_untouched": True}
        ],
        "views": views,
    }
    path = root / "fidelity/diagnostics.json"
    path.write_text(json.dumps(report))
    request = ReferenceValidationRequestV01.model_validate_json(
        json.dumps(
            {
                "candidate_scene": evidence.scene_spec.model_dump(mode="json"),
                "blend": artifact_at(root, blend).model_dump(mode="json"),
                "diagnostics": artifact_at(root, path).model_dump(mode="json"),
                "reviews": submissions,
                "comparison_required": False,
            }
        )
    )
    return root, publish(root, root / "fidelity/request.json", request)


@pytest.mark.parametrize(
    ("author", "independent", "expected"),
    [
        ("satisfied", "satisfied", "satisfied"),
        ("defect", "defect", "needs_revision"),
        ("satisfied", "defect", "disagreement"),
        (None, None, "unscorable"),
    ],
)
def test_visual_status_cannot_be_borrowed_from_technical_success(
    tmp_path,
    monkeypatch,
    author,
    independent,
    expected,
):
    """High direct score and perfect quad ratios never clear a missing or defective requirement."""
    root, request = request_fixture(tmp_path, monkeypatch, author, independent)
    result = derive_validation_decision(root, request)
    assert result.technical_status == "passed"
    assert result.visual_status == expected
    assert (result.selection_status == "eligible") == (expected == "satisfied")
    assert result.human_beauty_acceptance == "not_recorded"


def test_missing_comparison_and_import_block_final_selection(tmp_path, monkeypatch):
    """A good-looking candidate cannot claim paired improvement or final technical delivery."""
    root, original = request_fixture(tmp_path, monkeypatch)
    data = json.loads((root / original.path).read_bytes())
    data.update(comparison_required=True, purpose="final")
    request = publish(
        root,
        root / "fidelity/final-request.json",
        ReferenceValidationRequestV01.model_validate_json(json.dumps(data)),
    )
    result = derive_validation_decision(root, request)
    assert result.comparison_status == "not_proven"
    assert result.technical_status == "incomplete"
    assert result.selection_status == "blocked"


def test_selection_rehashes_source_and_rejects_forged_outcome(tmp_path, monkeypatch):
    """Validated export cannot trust a caller-supplied eligible flag or stale exact decision."""
    root, request = request_fixture(tmp_path, monkeypatch, "defect", "defect")
    decision = publish_validation_decision(
        root, root / request.path, root / "fidelity/decision.json"
    )
    source = ReferenceValidationRequestV01.model_validate_json(
        (root / request.path).read_bytes()
    ).candidate_scene
    with pytest.raises(ValueError, match="blocks"):
        require_validated_selection(root, decision, source)
    data = json.loads((root / decision.path).read_bytes())
    data["selection_status"] = "eligible"
    (root / decision.path).write_text(json.dumps(data))
    with pytest.raises(ValueError, match="changed"):
        require_validated_selection(root, artifact_at(root, root / decision.path), source)


def test_explicit_qa_path_preserves_run_identity(tmp_path, monkeypatch):
    """Candidate QA directories are opt-in and never weaken run identity or source checks."""
    root, _ = file_fixture(tmp_path, monkeypatch)
    source = root / "qa/runs/fixture"
    moved = root / "candidate_qa"
    source.rename(moved)
    with pytest.raises(ValueError, match="another run"):
        capture_render_evidence(
            root, qa_run_id="wrong", qa_run_dir=moved, output_dir=root / "fidelity/wrong"
        )
    result = capture_render_evidence(
        root, qa_run_id="fixture", qa_run_dir=moved, output_dir=root / "fidelity/selected"
    )
    assert result.pass_manifest.path == "candidate_qa/render_pass_manifest.json"


def test_schema_projections_match_models():
    """Keep both new opt-in contracts in the authoritative schema generator."""
    import runpy

    root = Path(__file__).resolve().parents[1]
    registry = runpy.run_path(str(root / "scripts/generate_schemas.py"))["SCHEMAS"]
    for name in (
        "reference_validation_request_v01.schema.json",
        "reference_validation_decision_v01.schema.json",
    ):
        assert (
            json.loads((root / "schemas" / name).read_bytes()) == registry[name].model_json_schema()
        )


@pytest.mark.parametrize(
    "outcome,eligible", [(None, False), ("defect", False), ("metric_limitation", True)]
)
def test_high_direct_concern_requires_both_exact_explanations(
    tmp_path, monkeypatch, outcome, eligible
):
    """Satisfactory checklist votes cannot silently discard a high direct-render mismatch."""
    root, original = request_fixture(tmp_path, monkeypatch, qa_high=True)
    data = json.loads((root / original.path).read_bytes())
    if outcome:
        for reviewer in data["reviews"].values():
            reviewer["qa_concerns"] = [
                {
                    "finding_id": "direct.global_silhouette",
                    "outcome": outcome,
                    "explanation": (
                        "Explicit fixture-only attribution explains the exact observed concern; "
                        "not real visual evidence."
                    ),
                }
            ]
    request = publish(
        root,
        root / "fidelity/attributed.json",
        ReferenceValidationRequestV01.model_validate_json(json.dumps(data)),
    )
    assert (derive_validation_decision(root, request).selection_status == "eligible") == eligible


def test_native_intersection_blocks_visually_satisfied_quad_candidate(tmp_path, monkeypatch):
    """Perfect quad ratios and two visual votes cannot override actual mesh intersection failure."""
    root, original = request_fixture(tmp_path, monkeypatch)
    data = json.loads((root / original.path).read_bytes())
    diagnostic = root / data["diagnostics"]["path"]
    report = json.loads(diagnostic.read_bytes())
    report["self_intersection"] = [{"passed": False, "measured_value": 11}]
    diagnostic.write_text(json.dumps(report))
    data["diagnostics"] = artifact_at(root, diagnostic).model_dump(mode="json")
    request = publish(
        root,
        root / "fidelity/intersection-request.json",
        ReferenceValidationRequestV01.model_validate_json(json.dumps(data)),
    )
    result = derive_validation_decision(root, request)
    assert result.visual_status == "satisfied"
    assert result.technical_status == "failed" and result.selection_status == "blocked"


def test_selected_decision_rejects_changed_render_bytes(tmp_path, monkeypatch):
    """A formerly eligible decision must fail before export after a bound render changes."""
    root, request = request_fixture(tmp_path, monkeypatch)
    decision = publish_validation_decision(
        root, root / request.path, root / "fidelity/decision.json"
    )
    data = ReferenceValidationRequestV01.model_validate_json((root / request.path).read_bytes())
    review = VisualFindingSetV01.model_validate_json(
        (root / data.reviews.author.review.path).read_bytes()
    )
    (root / review.evidence.passes["beauty"].path).write_bytes(b"changed render")
    with pytest.raises(ValueError, match="changed"):
        require_validated_selection(root, decision, data.candidate_scene)


def test_pdf_uses_exact_staging_candidate_not_mutable_canonical(tmp_path, monkeypatch):
    """Changing canonical pointers cannot mix another candidate into a source-bound QA PDF."""
    from pypdf import PdfReader

    from codex_blender_modeler.reporting.validation_report import generate_validation_pdf_report

    root, request = request_fixture(tmp_path, monkeypatch, "defect", "defect")
    decision = publish_validation_decision(
        root, root / request.path, root / "fidelity/decision.json"
    )
    (root / "analysis/scene_spec.json").write_text("unrelated later canonical source")
    result = generate_validation_pdf_report(
        root, root / decision.path, root / "fidelity/pdf", execution_cost={"new_candidates": 0}
    )
    text = " ".join(page.extract_text() for page in PdfReader(root / result.pdf_path).pages)
    assert "needs_revision" in text and "not_recorded" in text
    assert all(source.path != "analysis/scene_spec.json" for source in result.sources)
