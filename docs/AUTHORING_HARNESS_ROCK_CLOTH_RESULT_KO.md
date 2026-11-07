# 제작 하네스 보완과 Rock·Cloth 재검증 — 2026-11-06~07

이 작업은 `improvement_first_v1`의 승인 완화 수준을 유지하면서 실제 제작 경로의 결함을 보완한다. 일반 제작 요청의 유한 권한으로 저작·수정·렌더·QA를 수행하고, 납품 준비와 인간 beauty/package/Activation 판정은 별도 경계로 남긴다. 과거 reference-fidelity 캠페인을 재개하거나 과거 소비를 환급하는 작업이 아니다.

## 시작 상태와 보존

- branch `Dots`, HEAD `d150236be4b060df31cfde0e385905dd7b52b293`.
- 시작 시 staged 94개, 별도 문서 변경과 조사 문서 2개가 존재했다. 이를 버리지 않았으며 commit·push는 하지 않았다.
- 기존 Rock·Cloth 실패 작업과 예약은 그대로 보존한다. 기존 작업에 새 mandate를 연결하는 기능은 추가하지 않는다.
- 시작 상태와 407개 기존 증거 해시는 `entry.json`, 시작 소스는 `entry-source.zip`, 기존 staged/unstaged diff는 각각 patch에 보존했다.
- 실행 소스는 commit 번호와 별개인 실제 작업 트리 digest로 고정한다. native 검증 digest: `0b04fe8a7ed96f161eefb2a89871ac39b3903d67131e69d29c6bc60036da8a58`. 이후 어댑터 보완을 포함한 실행 후보 digest: `0bd96b25153b5d05a34b6e347471eac70f398ad00b05ab3b4403c47b0e88b914`.

## 원인과 구현

| 실제 문제 | 보완한 경계 | 유지한 제한 |
|---|---|---|
| 관찰 bbox 누락을 렌더 후에 발견 | 읽기 전용 공통 QA preflight를 SceneSpec 제출·비교 양쪽 build·canonical/snapshot 렌더 전에 실행 | 관찰 자동 생성, subject 범위 확대 없음. 렌더 후 exact binding 재검사 유지 |
| geometry-only의 `scene_spec_only`와 canonical QA의 `current` provenance 불일치 | current build→inspect→validate 연결. build 1·inventory 1·native 3 추가 예약 | geometry 수정의 재질 격리와 해시 검사 유지 |
| 유효하지 않은 현재 재질 준비 상태를 일반 실패로만 표시 | 알려진 stable material ID coverage·scaffold는 material authoring으로 안내하고 native 전에 대기 | job/schema/path/hash/dependency 오류와 불명확한 오류는 무결성 경계 유지 |
| 전체 SceneSpec 해시가 같거나 metadata만 바뀌면 정체 집계 왜곡 | 예약된 저작 operation과 실제 후보 역할을 기준으로 집계 | 해시는 원본·이미지·후보 소유 관계 검증에 계속 사용 |
| QA-only 재검토가 새 수정 시도로 계산됨 | QA 관찰을 정확한 기존 저작 시도에 연결. 실제 no-op 수정은 별개 시도로 유지 | QA를 반복하여 이미 발생한 두 번의 정체를 지울 수 없음 |
| 구조 전략 전환을 재질/QA 예약이 잘못 소비 | exact 수정 의도와 종류·결함·대상·전략에 해당하는 예약에만 부여 | 기존 수정·전환 상한과 소비 유지 |
| 마지막 유료 예약이 상한 도달과 함께 실행 차단 | 현재 prepaid operation과 다음 예약 가능 여부를 분리 | 현재 작업에도 무결성·권한 stop 적용 |
| 예약 게시 직후 중단과 retry 완료 사이의 orphan 상태 | 기존 mandate·request·plan·소스·비용·attempt가 정확히 맞는 예약만 복구·종결 | 새 권한 생성, 중복 실행, 환급 없음 |
| 실행 전 정책 거절이 실제 attempt로 증가 | 정확한 다음 attempt receipt가 게시됐는지 확인해 계상 | 실제 실패 receipt와 소비는 보존 |

`AuthoringRevisionIntentV01`은 frozen baseline, 근거 reading/실패, 대상 semantic ID, 수정 종류, 이전·계획 전략과 가설을 연결한다. 기존 WorkflowRequest에 optional artifact로 추가했고 CLI/MCP는 같은 job-relative 경로를 받는다. 새 `operation_v1` binding에만 새 판단을 적용하며 과거 evidence를 자동 변경하지 않는다. 빈 candidate finding 또는 회귀와 성공을 동시에 주장하는 신규 reading은 채택하지 않는다.

```mermaid
flowchart TD
  A[실제 제작 요청과 유한 mandate] --> B[관찰·모델링·SceneSpec 작성]
  B --> C[읽기 전용 QA 입력 검사]
  C --> D[기존 build·inspect·validate]
  D --> E[실제 QA 7-pass와 source-bound reading]
  E --> F{형태와 외관 충족 여부}
  F -->|미달과 잔여 예산| G[정확한 RevisionIntent와 전체 비용 예약]
  G --> H[기존 guarded 또는 paired 수정]
  H --> C
  F -->|충족| I[QA 결과 검토·납품 결정 대기]
  F -->|예산·권한·무결성 경계| J[최선 후보와 남은 finding 보존]
```

## 코드와 실제 Blender 검증

집중 통합 검사에서는 새 입력 전달·정체 집계·마지막 예약·복구·기존 Standard 경로를 함께 검증했다. `integration-03.xml`은 166 passed/1 skipped, 추가 보완 후 `integration-04.xml`은 159 passed다. 마지막 QA-only 집계 수정은 `strategy-focused-06.log`의 67 passed/1 skipped와 실제 재현 로그에 연결된다.

Blender native fixture는 각각 최초 1회와 실패/수정에 따른 재검증 최대 1회라는 상한을 유지했다.

1. MaterialPlan 없는 guarded 수정 → current build → canonical QA.
2. 유효한 MaterialPlan이 있는 동일 경로.
3. 실제 새 작업 생성 → 실제 QA reading → camera 비교 → 정책 promotion → 최종 QA → 납품 차단.

최종 `native-final.xml`은 3 passed다. 세 번째 최초 fixture는 setup validation 보고서가 없어 실패했다. 그 뒤 공개 `new_asset` 진입과 inspect·validate 준비를 갖춘 fixture를 비실행 사전 검사 후 한 번 재검증했다. 최초 실패·사용하지 않은 예약도 보존한다. 마지막 fixture의 예약은 native 25·QA 4세트·진단 9장이다.

합성 box·camera fixture는 실제 Blender 경로와 권한·소스 무결성을 검증한다. 예술적 품질, Rock·Cloth 개선이나 인간 수용을 입증하지 않는다. 같은 카메라의 baseline/candidate 픽셀 일치는 카메라 비교 경계의 증거이며 형상 개선으로 계산하지 않는다.

Blender 5.0.1 GLB/FBX/OBJ compatibility, ruff, 192개 invariant, incident-literal 검사, Activation contract 검사 및 생성 목록 검사는 통과했다. AQ 계약 benchmark는 v0.1 8/8, v0.2 10/10이며 Blender 실행 없이 계약만 검사했다.

첫 전체 pytest는 5,004 passed / 170 skipped / 29 failed였다. 기존과 동일한 Windows 환경 실패 25개 외에 Standard skill 어댑터의 intent 전달 누락 4개가 드러났다. 과거 시나리오는 legacy 선택을 명시하고, 새 정책에는 optional intent 전달·자료 대기·후속 child 정책 계승을 구현했다. 새 정책 검사와 전체 skill 검사 50개, CLI/MCP 전달 검사 10개가 통과했다. native 검증 이후 바뀐 runtime 파일은 CLI·MCP·skill adapter 세 개뿐이며 공통 Blender 실행 경로는 그대로다. 구체적인 새 회귀 수정에 따라 전체 pytest를 한 번 재실행했다. 후속 전체 결과는 **5,022 passed / 170 skipped / 25 failed**이며, 실패 25개 모두 기존 Windows 환경 node와 오류 코드에 일치했다. 새 실패와 원인 불명 실패는 0개다. 전체 무조건 통과로 표기하지 않는다. V0.6–V0.9/AQ의 전체 wrapper 통과와 개별 검사 통과를 혼동하지 않는다. wrapper는 전체 pytest를 반복하므로 이미 수행한 전체 회귀를 불필요하게 반복하지 않는다.

## 새 자산 검증 경계

Rock·Cloth는 전체 회귀와 소스 고정이 끝난 뒤 새 Standard job으로 시작한다. 과거 작업은 중단 증거이며 이번 결과로 재분류하지 않는다. 실제 제작 요청 원문과 선택한 두 reference를 새 권한의 근거로 남긴다.

- Rock reference SHA-256: `796b8b8ffdc14c9420db139cde50eaffcd5ffd3472fba1464bf14c567de8000d`.
- Cloth reference SHA-256: `f6bb3c910565aaab9b6b16a876e96ae2b2aee09a5cfdf1c078ed42f8c33ca023`.
- 각 자산: 초기 1·구조 수정 3·local/material 2·전체 6·전환 1·camera 변경 1·QA 7세트·진단/preview 28장·기술 재시도 1·native 예약 115 상한.
- 수정 전 비교와 승격·남은 QA까지 전체 비용을 확보하지 못하면 시작하지 않는다.
- Rock의 정상 QA와 고정 관찰 조건 충족 후 Cloth로 진행한다. 새로운 공통 결함이나 복구/예산 중단이면 증거를 보존하고 원인을 보고하며 자동 추가 개발·재시작을 하지 않는다.
- 결과는 편집용 quad 중심 blend, 재현 소스, QA 이미지와 PDF다. 최적화·export·package·clean import는 이번 자산 범위에 없다.

## 검증 비용과 기존 소비

실제 native fixture의 비용은 처음 두 경로 16 예약/16 실행, 첫 세 번째 경로 2 예약/1 실행, 최종 세 경로 41 예약/38 실행으로 합계 **native 59 예약/55 실행**이다. 사용하지 않은 QA와 rollback 예약을 환급하지 않았다. Blender compatibility 검사는 별도이며 이 합계를 모든 Blender 실행의 총계로 확대하지 않는다.

기존 실제 형상 후보는 Cloth 4·Rock 7·Wood 7, 합계 18개다. 직전 Rock·Cloth 정책 배치에서는 각 2개 후보를 실제 작성했고 각 4개 버전과 native 43회를 예약했다. 예약과 실제 실행을 혼동하지 않으며 새 요청에 따른 비용은 별도로 합산한다.

## 실제 자산 결과

Rock의 최종 QA workflow `wf-20261106t150924z-dba4f84c`는 정상 `completed`다. 그러나 정책 판정은 `revision_required`이며, reference 형태 충족은 실패했다. Cloth는 Rock의 품질 조건이 충족되지 않아 job을 생성하지 않았다. 두 자산 완료 또는 전체 목표 달성으로 보고하지 않는다.

| 후보 | 실제 관찰 | 처리 |
|---|---|---|
| v001 | 평면 상부의 길고 가는 절개, 넓게 이어지는 층, 평면 측벽 | 초기 기준 보존·구조 수정 |
| v002 | 넓은 외곽·비대칭 상부 부피는 부분 개선. 깊은 함몰과 얇은 삼각 돌출은 회귀 | 점수상 promotable이지만 시각 검토로 미채택. canonical 변경 없음 |
| v003 | v001 대비 외곽·상부 부피 개선, v002의 과한 함몰·돌출 해소. 긴 평행 층과 단순한 상부 파단은 여전히 미달 | 부분 최선으로 정책 승격·최종 QA 완료, 다음 제작은 중단 |

주 검토와 독립 검토가 일치했다. v001→v003과 v002→v003의 실제 주 QA는 카메라·조명·해상도·reference/mask·기본 재질이 같았다. 중립 뷰는 후보별 auto-frame이 달라 형상 관찰에만 사용했고, 픽셀 크기 변화의 개선 근거로 사용하지 않았다. v003의 직접 점수 0.901116과 silhouette IoU 0.866704는 외곽과 bbox 수치이며 내부 파단 형태를 검증하지 않는다.

실제 재열기 inventory의 원본은 사각형 988개·삼각형 24개·n-gon 0개로 사각형 면 수 97.63%, 면적 99.35%다. modifier 평가 뒤도 같은 값이다. 닫힌 메시와 사각형 비율이 바위의 형태 충족을 뜻하지 않는다. QA wireframe은 파생 삼각형 표현이다. 기본 회색 재질만 사용했고 복잡한 texture·마모 충실도는 입증하지 않았다.

### 중단 이유와 남은 경로 제한

예약 잔여는 QA 1세트·진단 6장·구조 수정 1회·native 65회다. 다음 안전한 candidate_review는 비교 QA 2세트와 진단 8장, 채택 후 최종 QA 1세트를 요구하므로 완결할 수 없다. **모든 예산이 소진된 것은 아니다.** 구조 수정과 전략 전환 슬롯이 남아도 전체 수정·비교를 완료할 자원이 없으면 시작하지 않는 조건을 적용했다. 같은 조건의 정체 2회를 억지로 기록해 전략 전환을 소비하지 않았다.

기존 manual_guarded는 비용상 materialize 1·build 2·inventory 2·QA 1·진단 5·native 10으로 잔여량에 들어간다. 그러나 canonical 적용이 실제 검사보다 먼저이고, 시각 회귀 시 최선 후보로 돌아갈 exact 복원 경로가 이 권한 안에 없다. 네 번째 구조 수정으로 되돌리면 상한을 넘으며 시각 회귀를 기술 retry로 바꿔 부를 수도 없다. 따라서 더 싼 경로로 사전 채택 검토를 우회하지 않았다. 이 한계는 읽기 전용 코드 조사 결과이며 이번 실행에서 새로 재현된 host exception이라고 주장하지 않는다. 일반 상태의 `new_reservation_allowed` 역시 특정 전체 작업의 비용 충족을 보장하지 않는다.

### 원인 분리

- 저작 데이터: 규칙적인 공유 단면 격자와 하나의 상면 높이 함수가 실제 파단 덩어리 관계를 홈·띠로 치환했다. v002에서 큰 횡방향 변위가 짧은 높이 간격에서 뒤집혀 깊은 함몰과 얇은 돌출을 만들었다. v003은 이를 완화했지만 표현 자체의 규칙성은 남았다.
- 공통 하네스: 이번 자산 실행에는 새 native/host 실패가 없었고, v002의 수치상 통과를 실제 시각 회귀 때문에 차단했다. 단 manual_guarded의 시각 검사 전 채택/시각 rollback 제한과 자동 PDF의 기술 통과 표시 한계는 남는다.
- 정책: 최근 승인 완화 수준을 유지했다. 루틴 제작·수정·QA·부분 개선 승격에 개별 사용자 승인 질문을 만들지 않았다. 지적된 구조 미달을 인간 승인으로 덮지 않았다.
- 환경/실행기: 전체 테스트의 기존 Windows 실패 25개는 보존했다. 최종 QA 실행기의 비용 assertion에서 `qa_evaluations`를 누락한 오류는 native 전에 발생했다. 기존 예약을 다시 읽어 정확한 카운터로 이어 실행했으며 재계획·추가 예약·native 실패·retry 소비는 없었다.

재개한다면 큰 파단면의 3D 관계를 기존 `polygon_shell` 데이터로 먼저 저작하는 방향이 필요하다. 홈 진폭·층 간격만 반복 조절하거나 재질로 구조를 가리는 방향은 적합하지 않다. 이는 차후 별도 결정용 제안이며 이번에 새 계약·예산 확대·추가 공통 개발·전체 재시작을 하지 않았다. 현재 후보와 예산은 그대로 이어 검토해야 한다.

## 이번 자산 비용과 인간 판정

| 항목 | 이번 Rock 예약 | 실제 성공 실행 | 상한 |
|---|---:|---:|---:|
| 저작 후보 | 3 | 3 | 6 |
| 구조 수정 | 2 | 2 | 3 |
| materialize | 3 | 3 | 6 |
| build | 11 | 7 | 24 |
| inventory | 12 | 7 | 18 |
| QA 7-pass 세트 | 6 | 5 | 7 |
| QA 평가 | 6 | 5 | 18 |
| 진단·preview 이미지 | 22 | 22 | 28 |
| native 호출 | 50 | 36 | 115 |
| promotion | 3 | 1 | 12 |
| 기술 retry | 0 | 0 | 1 |

Cloth의 이번 추가 비용은 0이다. 과거 실제 후보 Rock 7·Cloth 4·Wood 7 합계 18개와 이번 Rock 3개를 구분한다. 기존 소비를 환급하지 않아 누적 실제 후보는 Rock 10·Cloth 4·Wood 7, 합계 21개다. 최초 workflow의 미실행 QA와 v002의 미실행 승격·rollback 예약도 그대로 남는다. 예약과 실제 실행은 서로 다른 수치다. 실행하지 않은 기존 operation을 완료된 것처럼 바꾸지 않았다.

인간 beauty·package·Activation 수용은 모두 미기록이다. 최적화·납품용 bake·export·package·clean import는 이번 자산에서 0회이며, 코드 compatibility 검증을 자산 납품으로 계산하지 않는다.

## 보존 자료와 재개 위치

외부 증거 루트: `E:\CodexValidation\authoring-flow-fix-20261106-run01\evidence`.

- [시각 검토 PDF](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/ROCK_QA_REVIEW_KO.pdf): 기술 QA와 주요 구조 미달을 나란히 표시한다. 원본 자동 PDF의 상태를 덮어쓰지 않는다. PDF 4쪽의 native 검증과 자산 실행 소스는 같지 않으므로 [소스 출처 보충](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/PDF_PROVENANCE_ADDENDUM_KO.md)을 함께 읽는다.
- [최선 편집용 blend](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/blender/scene.blend): v003, 인간 수용/납품 아님.
- [최종 QA JSON](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/qa/runs/v08-dba4f84c-qa/visual_qa_report.json), [실제 비교·소스](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/qa/candidate_reviews/cr-145719z-800a7f72/decision_manifest.json), [독립 검토](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/independent/rock-v003/REVIEW_KO.md).
- [최종 비용 감사](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/accounting/ROCK_COST_AUDIT_FINAL_02_KO.md), `task-closeout.json`, `asset-entry-verification.json`, `pytest-final-classification.json`을 함께 읽는다.
- 실행 소스 digest: `0bd96b25153b5d05a34b6e347471eac70f398ad00b05ab3b4403c47b0e88b914`; 재현 ZIP `validated-source-03.zip` SHA-256 `15a9a6bc957c37e1e5885530cb78cd031e6faecbda632d75bef23b9b716ad7f7`.
- v003 SceneSpec SHA-256: `b087d065a07d0f3a1078b817a6b3410250cdb3036573b7f7a8547127fece58e5`.
- native 원본 증거는 `native-evidence.zip`(601개 파일, SHA-256 `ef35a21f62b06970a63a97f8b7186d53ec22fb35c800b59224c3f4a1eb114d4c`)에 보존한다. 절대 경로를 수정하지 않았으므로 재현 시 manifest의 원래 `E:\CodexTemp\af061` 하위 위치로 복원해야 한다. 바로 다른 경로에서 재개 가능한 archive라고 주장하지 않는다.

## 임시 자료 정리

정확한 소유 작업과 사용 중 프로세스를 확인한 뒤 `E:\CodexTemp\af061`의 정리 계획 SHA-256 `af62d9294a5ae4fa1ad61489a2f07787337961b0813a196b89a4b8a5f8d8e624`에 따라 실행했다. 보존 archive 601개 member와 원본은 삭제 직전에 크기·SHA-256·CRC가 일치했다.

이번 임시 파일 142,703개와 빈 디렉터리 147,864개를 삭제했다. 삭제한 논리 크기는 **2,792,061,527 bytes (2.792 GB / 2.600 GiB)**다. 해당 드라이브의 관측 여유 공간 증가는 **3,023,118,336 bytes (3.023 GB)**이며 다른 작업 활동·파일 시스템 할당의 영향이 있으므로 논리 크기와 구분한다.

삭제 실패 기록은 0개다. 사후 검사에서 링크 18개와 일반 파일 1개(0 bytes), 그 부모 디렉터리를 남겼다. 링크 대상은 따라가지 않았고 루트 uv 잠금 파일은 보수적으로 보존했다. `cleanup-after-inventory.json`과 `cleanup-receipt.json`에 정확한 경로·사유가 있다. 공유 임시 루트나 프로젝트를 지우지 않았다.

필수 보존 이유: 시작 사용자 변경과 407개 과거 증거의 불변성, 재현 가능한 소스 스냅샷, 실제 Blender native/회귀 결과, 실패·미채택 후보 및 최선 Rock의 소스·blend·QA·독립 검토·소비 이력이다. 현재 자산 evidence는 이동·삭제하지 않아 참조 경로가 그대로 유지된다. Git HEAD·branch를 변경하거나 commit·push하지 않았다.
