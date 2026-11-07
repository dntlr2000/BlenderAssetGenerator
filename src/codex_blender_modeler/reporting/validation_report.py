"""Human-readable QA from an exact validation decision, never from mutable canonical pointers."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table

from ..autonomy.io import write_immutable_json
from ..production.validation import ensure_contained_production_path
from ..reference_fidelity.models import ModelingHypothesisV01, VisualFindingSetV01
from ..reference_fidelity.service import artifact_at, read_artifact
from ..reference_fidelity.validation_decision import (
    ReferenceValidationDecisionV01,
    ReferenceValidationRequestV01,
    derive_validation_decision,
)
from .models import HumanReportManifest
from .pdf_renderer import _register_report_fonts, _report_styles
from .service import _source_fingerprint, _source_record


def generate_validation_pdf_report(
    root: Path, decision_path: Path, output_dir: Path, *, execution_cost: dict
):
    """Render the exact candidate, both reviewers and anchors with a hashed derivative manifest."""
    decision_artifact = artifact_at(root, decision_path)
    decision = ReferenceValidationDecisionV01.model_validate_json(
        read_artifact(root, decision_artifact)
    )
    if decision != derive_validation_decision(root, decision.request):
        raise ValueError("PDF decision differs from current exact evidence")
    request = ReferenceValidationRequestV01.model_validate_json(
        read_artifact(root, decision.request)
    )
    reviews = [
        VisualFindingSetV01.model_validate_json(read_artifact(root, s.review))
        for s in (request.reviews.author, request.reviews.independent)
    ]
    hypothesis = ModelingHypothesisV01.model_validate_json(
        read_artifact(root, reviews[0].hypothesis)
    )
    output_dir = ensure_contained_production_path(root, output_dir, must_exist=False)
    output_dir.mkdir(parents=True, exist_ok=False)
    fonts = _register_report_fonts()
    styles = _report_styles(fonts)
    body = styles["body"]
    story, sources = [], {}

    def source(artifact, kind):
        """Rehash an exact displayed artifact and retain its source record once."""
        read_artifact(root, artifact)
        path = root / artifact.path
        sources[artifact.path] = _source_record(root, kind, path)
        return path

    def paragraph(value, style=body):
        """Escape evidence text before placing it into a bounded, Korean-capable paragraph."""
        return Paragraph(escape(str(value)).replace("\n", "<br/>"), style)

    def picture(artifact, width=82 * mm, height=82 * mm):
        """Fit a source image without stretching or replacing actual evidence pixels."""
        image = Image(str(source(artifact, "image")))
        scale = min(width / image.imageWidth, height / image.imageHeight)
        image.drawWidth, image.drawHeight = image.imageWidth * scale, image.imageHeight * scale
        return image

    source(decision_artifact, "validation_decision")
    source(decision.request, "validation_request")
    source(request.candidate_scene, "candidate_scene")
    source(request.diagnostics, "native_diagnostics")
    source(reviews[0].hypothesis, "frozen_hypothesis")
    for submission in (request.reviews.author, request.reviews.independent):
        source(submission.review, "visual_review")
        source(submission.evaluation, "fidelity_evaluation")
    for review in reviews:
        for artifact in (
            review.evidence.qa_report,
            review.evidence.qa_request,
            review.evidence.pass_manifest,
        ):
            source(artifact, "actual_qa")
    for artifact in (request.glb, request.roundtrip):
        if artifact:
            source(artifact, "validation_export")
    story += [
        paragraph(f"{hypothesis.job_id} - 시각 QA", styles["title"]),
        paragraph("형상·기본 재질 검증 / 인간 수용 아님", styles["subtitle"]),
        Spacer(1, 5 * mm),
        paragraph(f"기술: {decision.technical_status} | 시각: {decision.visual_status}"),
        paragraph(f"전후 개선: {decision.comparison_status} | 선택: {decision.selection_status}"),
        paragraph("인간 beauty·package·Activation 수용: 모두 not_recorded"),
        paragraph("Production package를 생성하거나 수용한 보고서가 아닙니다."),
        Spacer(1, 5 * mm),
        Table(
            [
                [paragraph("원본 레퍼런스"), paragraph("검토 후보 / 실제 beauty")],
                [picture(hypothesis.reference), picture(reviews[0].evidence.passes["beauty"])],
            ],
            colWidths=[87 * mm, 87 * mm],
        ),
    ]
    if decision.reasons:
        story += [paragraph("남은 문제와 차단 사유", styles["h1"])]
        story += [paragraph(reason) for reason in decision.reasons]
    story.append(PageBreak())
    story.append(paragraph("이전 형상과 동일 조건 비교", styles["h1"]))
    if not request.baselines:
        story.append(paragraph("기존 결과를 재평가했습니다. 새 전후 개선으로 계산하지 않습니다."))
    for pair in request.baselines:
        before = VisualFindingSetV01.model_validate_json(read_artifact(root, pair.author.review))
        for submission in (pair.author, pair.independent):
            source(submission.review, "baseline_review")
            source(submission.evaluation, "baseline_evaluation")
        story.append(
            Table(
                [
                    [paragraph(before.review_id), paragraph(reviews[0].review_id)],
                    [
                        picture(before.evidence.passes["beauty"]),
                        picture(reviews[0].evidence.passes["beauty"]),
                    ],
                ],
                colWidths=[87 * mm, 87 * mm],
            )
        )
    story.append(
        paragraph("비교 판정은 카메라·조명·해상도·관찰 항목과 실제 렌더 해시를 검증합니다.")
    )
    for comparison in decision.comparisons:
        story.append(
            paragraph(
                f"{comparison.outcome}: 해소 {', '.join(comparison.resolved_features) or '없음'}; "
                f"남은 주요 문제 {', '.join(comparison.unresolved_major_features) or '없음'}."
            )
        )
    story.append(PageBreak())
    story.append(paragraph("고정 관찰 항목과 두 검토자의 판정", styles["h1"]))
    for requirement in hypothesis.requirements:
        story.append(paragraph(requirement.feature_id, styles["h2"]))
        story.append(paragraph("기준: " + requirement.expected))
        for role, review in zip(("저작 담당", "독립 검토"), reviews, strict=True):
            assessment = next(
                (a for a in review.assessments if a.feature_id == requirement.feature_id), None
            )
            text = (
                "누락 / unscorable"
                if assessment is None
                else (
                    f"{assessment.outcome} (confidence {assessment.confidence:.2f}): "
                    f"{assessment.actual}"
                )
            )
            story.append(paragraph(f"{role}: {text}"))
    story.append(PageBreak())
    story.append(paragraph("중립 재질·단면·후면 진단", styles["h1"]))
    for offset in range(0, len(reviews[0].evidence.auxiliary_views), 2):
        group = reviews[0].evidence.auxiliary_views[offset : offset + 2]
        story.append(
            Table(
                [[paragraph(Path(a.path).stem) for a in group], [picture(a) for a in group]],
                colWidths=[87 * mm] * len(group),
            )
        )
    story.append(PageBreak())
    story.append(paragraph("기술 진단과 시각 판정의 구분", styles["h1"]))
    native = json.loads(read_artifact(root, request.diagnostics))
    for index, topology in enumerate(native.get("topology", [])):
        story.append(paragraph(f"메시 {index + 1}", styles["h2"]))
        for domain in ("authored", "evaluated"):
            stats = topology[domain]
            story.append(
                paragraph(
                    f"{domain}: tris {stats.get('triangle_faces', 'n/a')} / "
                    f"quads {stats.get('quad_faces', 'n/a')} / "
                    f"n-gon {stats.get('ngon_faces', 'n/a')}; "
                    f"quad 면 비율 {stats.get('quad_face_ratio', 0):.2%}, "
                    f"면적 비율 {stats.get('quad_area_ratio', 0):.2%}; "
                    f"최대 quad warp {stats.get('maximum_quad_warp_degrees', 'n/a')} deg"
                )
            )
        if index < len(native.get("self_intersection", [])):
            intersection = native["self_intersection"][index]
            story.append(
                paragraph(
                    f"교차 진단: {intersection.get('passed')} / "
                    f"검출 쌍 {intersection.get('measured_value', 'n/a')}"
                )
            )
    if request.roundtrip:
        imported = json.loads(read_artifact(root, request.roundtrip))
        story.append(
            paragraph(
                f"독립 GLB 재가져오기: {imported.get('status')}. "
                "원본 보존 검사이며 reference 일치 판정이 아닙니다."
            )
        )
    qa = json.loads(read_artifact(root, reviews[0].evidence.qa_report))
    story.append(
        paragraph(
            f"Direct score: {qa['direct_metrics']['overall_direct_score']} / "
            "실루엣·bbox 지표입니다. 내부 단면·부피·파단 배치를 보증하지 않습니다."
        )
    )
    for role, submission in (
        ("저작 담당", request.reviews.author),
        ("독립 검토", request.reviews.independent),
    ):
        for concern in submission.qa_concerns:
            story.append(
                paragraph(
                    f"{role} / {concern.finding_id} / {concern.outcome}: {concern.explanation}"
                )
            )
    story.append(PageBreak())
    story.append(paragraph("재현 정보·한계·실행 비용", styles["h1"]))
    story.append(
        paragraph(
            "실측 없는 concept 자산입니다. 숨은 면과 균열 깊이는 가정입니다. "
            "세부 텍스처와 미세 마모의 유사성은 이번 완료 범위에 포함하지 않습니다."
        )
    )
    story.append(paragraph(json.dumps(execution_cost, ensure_ascii=False, indent=2)))
    story.append(paragraph("판정 SHA-256: " + decision_artifact.sha256))
    story.append(paragraph("후보 SceneSpec SHA-256: " + request.candidate_scene.sha256))
    story.append(paragraph("원본 blend SHA-256: " + request.blend.sha256))
    pdf = output_dir / "QA_KO.pdf"
    SimpleDocTemplate(
        str(pdf),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    ).build(story)
    if decision != derive_validation_decision(root, decision.request):
        raise ValueError("evidence changed while PDF was generated")
    records = [sources[key] for key in sorted(sources)]
    manifest = HumanReportManifest(
        job_id=hypothesis.job_id,
        scope="qa",
        generated_at=datetime.now(UTC),
        pdf_path=pdf.relative_to(root).as_posix(),
        pdf_sha256=artifact_at(root, pdf).sha256,
        source_fingerprint=_source_fingerprint(records),
        font=fonts["source"],
        sources=records,
        warnings=["Derived nonhuman validation report; JSON and exact hashes are authoritative."],
    )
    write_immutable_json(root, output_dir / "manifest.json", manifest.model_dump(mode="json"))
    return manifest
