# Cloth·Rock·Wood 시각 검증 보완 및 재검증

## 결과

시작 소스는 `Dots`의 `d150236be4b060df31cfde0e385905dd7b52b293`이며 시작 시 작업 트리는 clean이었다.
프로젝트 0.9.1, SceneSpec 0.2.0과 기존 Standard/AQ 기본 동작을 유지했다.
이번 변경은 별도 검증 경로의 판정·보고·유한 실행 보완이다. 기존 reference-fidelity 캠페인,
canonical promotion, Production package, 인간 수용을 실행하지 않았다.

**하네스가 미달 결과를 차단하는 것은 확인했지만, 세 자산의 시각 목표는 달성하지 못했다.**
Cloth는 기존 v002를 재평가했고, Wood와 Rock은 각각 v004와 마지막 수정 v005를 만들었다.
형상 추가 생성은 후보 상한에서 종료했다. 좋은 기존 후보를 일부러 악화시키지 않았으며,
Rock v001과 v003을 모두 비교 기준으로 보존했다.

| 자산 | 검토 소스 | 기술 판정 | 시각 판정과 남은 문제 | 최종 선택 |
|---|---|---|---|---|
| Cloth | 기존 v002 | 통과: 기존 GLB/import 증거 재사용, 새 진단 | `needs_revision`: 판처럼 규칙적인 겹침, 앞 틈, 뾰족한 자유 모서리 | 차단 |
| Wood | 새 v005 | 통과: 교차 0, 새 GLB/import | `disagreement`: 기본 부피 충족에 의견 차이. 단면·큰 균열·균일한 라운딩은 양쪽 모두 미달 | 차단 |
| Rock | 새 v005 | 실패: 교차 11쌍. GLB/import 자체는 통과 | `needs_revision`: 상부 파단면과 앞 중앙 돌출·후퇴 배치 미달 | 차단 |

Rock은 같은 조건의 두 기준 후보에 비해 기본 덩어리와 반복 홈 문제에서 `partially_improved`였다.
그러나 주요 구조 결함이 남아 전체 비교 상태는 `not_proven`이다. Wood는 저작자의 부분 개선
판단과 독립 검토의 `unchanged`가 달라 개선 입증으로 인정하지 않았다.
Cloth는 새 형상을 만들지 않았으므로 새 전후 개선으로 계산하지 않았다.
인간 beauty·package·Activation 수용은 모두 `not_recorded`다.

| 원본 메시 | 삼각형 / 사각형 | 사각형 면 수 비율 | 사각형 면적 비율 | 최대 quad warp |
|---|---:|---:|---:|---:|
| Cloth v002 | 0 / 2,480 | 100% | 100% | 8.26° |
| Wood v005 | 50 / 1,091 | 95.62% | 98.70% | 32.33° |
| Rock v005 | 22 / 759 | 97.18% | 99.38% | 34.48° |

비율은 형태 점수가 아니다. Wood v004의 교차 23쌍은 v005에서 0이 됐지만 끝단 형태는 미달이다.
Rock은 v004와 v005 모두 교차 11쌍이 검출돼, 낮아진 warp만으로 기술 통과시키지 않았다.
재가져오기는 source의 형상·UV·기본 재질·축·크기 보존 검사이며 원본 reference 일치 증거가 아니다.

## 왜 보완했는가

기존 direct QA는 실루엣과 전체/semantic bbox를 측정한다. 내부 단면, 부피의 배치, 파단면 관계를
완전히 판단하지 못한다. 이전 자산의 높은 사각형 비율과 GLB import 통과를 시각적 완료 판단과
충분히 분리하지 못했고, 저작자가 자기 결과를 검토하는 과정에서도 형태 차이를 과소평가했다.
이번에도 Rock v001 기준 렌더의 direct score는 약 0.87이지만, 얇은 판을 겹친 형태 때문에
고정 구조 항목 네 개가 모두 미달이었다. Wood v005도 direct score 약 0.87과 단면 미달이 공존한다.
이는 해당 지표가 틀린 수치를 냈다는 뜻이 아니라, 그 수치가 답하지 않는 질문까지 통과로
확장하면 안 된다는 실제 사례다.

이번 고정 관찰은 Wood의 두꺼운 각재 비율·가까운 단면·연결된 큰 균열·국소 모서리 마모,
Rock의 낮고 넓은 덩어리·큰 상부 파단면·층상 돌출 관계·비주기적 파단,
Cloth의 겹친 부피·돌아 접히는 곡면·앞 틈·얇은 자유 모서리를 각각 평가한다.
실측이 없는 concept이며 카메라·절대 크기·숨은 면은 가정이다. 미세 목리·직조·암석 텍스처는 범위 밖이다.

## 적용한 실행 순서

1. 기존 reference와 후보·QA·consumption을 해시로 보존한다.
2. 새 고정 관찰·카메라·reference-only mask를 작성한다. Wood/Rock의 기존 형상을 같은 조건으로 다시 렌더한다.
3. 저작 담당과 별도 읽기 전용 검토자가 실제 7-pass와 단면·후면 진단을 보고 독립 판단한다.
4. 기존 `ModelingHypothesisV01`, `VisualFindingSetV01`, evaluator/comparison으로 판정을 소스에 연결한다.
5. native 기술 결과와 양쪽 시각 판단, 전후 개선, 선택 가능 여부, 인간 수용을 별도 필드로 계산한다.
6. 미달·누락·의견 차이·고정 비교 미입증·메시 교차는 validated export/final selection을 차단한다.
7. 진단용 export는 명확히 표시해 허용하되 Production이나 시각 완료로 기록하지 않는다.

`ReferenceValidationRequestV01` / `ReferenceValidationDecisionV01`은 추가 선택형 계약이다.
`scripts/validate_quad_references.py --revalidation-plan ...` 경로가 사용하며,
일반 Standard/AQ 사용자에게 이 두 검토자나 새 예산 계약을 자동 강제하지 않는다.
CLI/MCP 공개 명령·allowlist·builder 권한은 확대하지 않았다. 기존 레시피와 과거 receipt 의미도 유지한다.

판정 시 요청·scene·blend·render·평가·진단·import 해시를 다시 검사한다. 높은 direct finding에는
양쪽 검토자의 구체적인 결함/측정 한계 설명을 요구한다. 요청이 비교를 끄거나 기준 후보를 빼거나
고정 관찰을 바꿔서 통과할 수도 없게 했다. 별도 검토자 ID만으로 실제 독립 판단의 진실성까지
증명하는 것은 아니다. 이번 실행은 별도 agent context에서 실제 이미지 읽기 검토를 수행했다.

## 실행 중 발견한 실패와 한계

- Wood 기준 후보의 첫 QA는 observed whole-part bbox 누락으로 **렌더 시작 전** 거부됐다.
  실패 예약을 환급하지 않았다. 새 `observed/scene_spec.json`에 관찰 metadata만 추가하고
  geometry/camera 불변성을 기록했다. 기존 파일을 수정하지 않았다. 추가 build/inventory 각 1회가 들었다.
- 수정 후보 v005는 실제 native 진단과 독립 검토 결과를 보고 만들었지만, typed dual-review 파일의
  정식 발행은 그 후였다. 따라서 이번 전체 실행을 “수정 전 host 판정까지 완전히 강제된 실행”으로
  주장하지 않는다. 최종 코드에는 이전 후보의 exact 판정이 없으면 수정 준비를 거부하는 preflight를
  추가했고 focused test로 확인했다. 이를 입증하려고 새 후보나 렌더를 더 만들지는 않았다.
- 실행 당시 source snapshot은 `execution_sources/`에 보존했다. 관찰 metadata preflight와
  요청 범위 검사는 자산 실행 이후 보완됐다. 원래 `run_plan.json`의 해시를 바꾸지 않았으며,
  새 소스로 기존 계획을 다시 실행하면 source guard에서 차단된다. 소비 초기화 권한이 아니다.
- v004 저작 recipe는 재현용 실험 가설로 남겼다. 시각/기술 승인된 범용 모델러로 제시하지 않는다.
  v005의 실제 geometry와 작성 스크립트는 해당 evidence에 보존했다.

## 비용과 중단 경계

| 자원 | 과거 소비 | 이번 예약 / 상한 | 이번 실제 결과 |
|---|---:|---:|---|
| Cloth 후보 | 2 | 0 / 0 | v002 재사용 |
| Wood 후보 | 3 | 2 / 2 | v004, v005 |
| Rock 후보 | 3 | 2 / 2 | v004, v005 |
| Materialization | 8 | 4 / 4 | 4 완료 |
| Author build | 9 시도 | 8 / 8 | 8 완료 |
| Inventory | 9 시도 | 8 / 8 | 8 완료 |
| QA 7-pass | 8 세트 | 8 / 8 | 7 세트 완료, 1 예약은 렌더 전 실패 |
| 중립 진단 | 32장 | 8 세트 / 8 | 32장 완료 |
| GLB export/import | 3쌍 | Wood 1/2, Rock 1/2 | 2쌍 완료, Cloth 과거 증거 재사용 |
| 동일 입력 기술 재시도 | 기존 이력 보존 | 0 / 2 | 사용 안 함 |

이번 native 단계 예약은 40회, 실제 시작은 39회이며 전체 상한 46회를 넘지 않았다.
형상 후보는 누적 Cloth 2, Wood 5, Rock 5다. 검사·렌더·미달 횟수는 품질 KPI로 사용하지 않는다.
남은 export 또는 기술 복구 여유를 새 형상 후보로 전환하지 않는다.

## QA PDF와 원본 증거

각 PDF는 실제 후보의 판정 JSON에서 생성한 파생 문서다. 각 6쪽, 총 18쪽을 Poppler로 렌더하고
텍스트 잘림·겹침·이미지 배치와 결과 표시를 확인했다. 이전 PDF나 report는 덮어쓰지 않았다.

- [Cloth QA](E:/CodexValidation/quad-authoring-20261101-run01/evidence/workspaces/quad_cloth_20261101/fidelity/qvr-20261101-01/items/cloth-v002-reuse/final_qa_pdf_v2/QA_KO.pdf)
- [Wood QA](E:/CodexValidation/quad-authoring-20261101-run01/evidence/workspaces/quad_wood_20261101/fidelity/qvr-20261101-01/items/wood-v005/observed/final_qa_pdf_v2/QA_KO.pdf)
- [Rock QA](E:/CodexValidation/quad-authoring-20261101-run01/evidence/workspaces/quad_rock_20261101/fidelity/qvr-20261101-01/items/rock-v005/observed/final_qa_pdf_v2/QA_KO.pdf)
- [기술·시각·비용과 해시 집계](E:/CodexValidation/quad-visual-revalidation-20261101-run01/evidence/asset_results.json)
- [실행 계획](E:/CodexValidation/quad-visual-revalidation-20261101-run01/evidence/run_plan.json)
- [PDF별 exact hash](E:/CodexValidation/quad-visual-revalidation-20261101-run01/evidence/pdf_outputs.json)

실행 계획 SHA-256: `b9ca59d23b1aaf98882bcddee562f634e3b28156524d2c454f22942b53249ef9`.
기존 evidence 786개 파일은 작업 전 해시와 일치한다. input, canonical source, 기존 QA·export·approval는 보존했다.
새 결과는 기존 job의 별도 `fidelity/qvr-20261101-01/`와 이번 외부 evidence 아래에만 추가했다.

## 소프트웨어 검증

전체 pytest 1회는 **4,811 passed / 68 failed / 26 errors / 166 skipped**였다.
실패·오류 중 69개는 긴 외부 임시 경로의 `WinError 206` 및 후속 artifact 접근 실패와 연결돼,
코드·검사를 바꾸지 않고 짧은 `E:\CodexTemp\qvr1101r1`에서 해당 node만 재실행했다.
**69개 모두 통과**했다. 나머지 25개는 앞선 `28b6c2c` 검증에서도 재현된 Windows symlink 권한과
열린 파일 교체 문제의 exact node 목록과 일치한다. 무조건적인 전체 suite 통과로 기록하지 않는다.

새 판정·PDF·예산 focused 검사 및 마지막 task preflight 검사 8개는 통과했다.
마지막 preflight는 전체 suite 수집 후 보완되어 해당 focused 결과를 별도로 기록한다.
의견 차이는 최종 선택을 막지만, 명확한 결함을 고치는 이미 허용된 수정 후보까지 금지하지 않는다.
인간 수용이나 추가 후보 권한으로 바꾸지는 않는다.

`uv sync --frozen --extra dev --extra vision`, ruff, doctor, Blender 5.0.1 GLB/FBX/OBJ smoke,
192개 invariant, framework literal 검사와 disabled-experimental Activation contract 검사를 확인했다.
관련 V0.7–V0.9/AQ Python 회귀는 전체 실행에 포함했고, 별도 wrapper나 캠페인은 반복하지 않았다.
최종 repository summary·ruff·whitespace 결과는 아래 마감 기록에 연결한다.

- [소프트웨어 검사 집계와 정확한 실패 분류](E:/CodexValidation/quad-visual-revalidation-20261101-run01/evidence/software_validation.json)
- [전체 pytest 원문](E:/CodexValidation/quad-visual-revalidation-20261101-run01/evidence/full-suite.log)
- [짧은 경로의 69개 재검증](E:/CodexValidation/quad-visual-revalidation-20261101-run01/evidence/short-path-recheck.log)
- [세 실제 자산의 최종 선택 거부 재확인](E:/CodexValidation/quad-visual-revalidation-20261101-run01/evidence/selection_block_audit.json)
- [마감 검사 결과](E:/CodexValidation/quad-visual-revalidation-20261101-run01/evidence/closing_checks.json)
- [최종 소스·기존 증거 보존 감사](E:/CodexValidation/quad-visual-revalidation-20261101-run01/evidence/final_audit.json)

검사 횟수나 통과 수는 시각 개선 성과가 아니다. 일반 소스 변경은 staged·미커밋 상태로 전달한다.

## 임시 자료 정리

최종 자산·실제 비교 이미지·source-bound 판정·PDF·원본 실패 재현·유한 비용 ledger와 소스 snapshot은 보존한다.
Blender compatibility의 임시 export 파일은 해시 목록과 ZIP으로 외부 evidence에 보관했다.
이번 소유 테스트 복제본·전용 cache·PDF 확인용 PNG를 exact 경로와 링크·프로세스를 확인한 뒤 정리했다.
`E:\CodexTemp\quad-visual-revalidation-20261101-run01` 및 별도 짧은 경로
`E:\CodexTemp\qvr1101r1`에서 2,607개 정리 단위를 삭제했다. 삭제 파일의 논리 크기는
**1,387,287,581 bytes (1.39 GB)**이며, 전후 드라이브 가용 공간 증가는
**1,496,313,856 bytes (1.50 GB)**로 관측됐다. 드라이브 전체 변화에는 다른 프로세스의
활동도 영향을 줄 수 있으므로 두 수치를 동일한 측정으로 취급하지 않는다.

링크·reparse point를 포함한 테스트 폴더 9개는 대상 추적 없이 보존했다.
해당 폴더의 일반 파일 합계는 510,012 bytes이며, 정확한 경로와 보존 사유는 receipt에 있다.
프로젝트의 기존 cache나 다른 작업의 자료는 삭제하지 않았다.
최종 PDF·자산·해시 검증용 원본 증거는 위 외부 evidence 경로에 보존하며,
기존 786개 파일과 reference 원본, 최종 PDF 및 compatibility ZIP을 마감 시 다시 검증한다.

- [삭제 계획·실행 결과 및 보존 항목](E:/CodexValidation/quad-visual-revalidation-20261101-run01/evidence/cleanup_receipt.json)
