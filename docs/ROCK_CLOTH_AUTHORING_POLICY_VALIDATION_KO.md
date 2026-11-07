# 새 Rock·Cloth 제작 우선 정책 실증 - 2026-11-06

## 결과와 현재 경계

새 Rock·Cloth job에서 최초 형상과 구조 수정 후보를 각각 하나씩 만들었다. 최초 후보의 실제 preview·네 방향 진단에서 구조 미달을 확인했고, 개별 사용자 품질 승인 없이 수정 계획으로 넘어가는 것은 확인했다. 그러나 **두 자산 모두 QA 평가와 수정 전후 비교를 완료하지 못했다**. 수정 후보의 실제 시각 개선, 최종 편집성·교차 검사, 완성 재질, 납품은 미입증이다.

마지막 시각 검토 결과는 두 자산 모두 `needs_revision`이다. 수정 후보는 build·inspect·validate까지 생성됐지만 후보 쪽 QA에는 도달하지 않았다. 이를 최선 후보나 개선 성공으로 선정하지 않았다. 원래 형상을 유지하는 관찰 메타데이터 보완만 guarded host를 통해 canonical에 반영했다.

호스트는 현재 두 job 모두 `budget_exhausted`로 표시한다. 물리적인 모든 자원이 소진된 것은 아니며, 아래 전략 전환 집계 문제에 따른 경계다. 마지막 material workflow는 `waiting_for_agent / material.author` 상태로 남아 있다. 그 상태를 terminal로 직접 고치거나, 미사용 예약을 환급하거나, 새 job/mandate로 우회하지 않았다. 경계 확인 후 자산 실행을 중단했다.

이번 작업의 목표인 “새 자산 두 개를 제작해 변경 정책의 전체 흐름을 검증”은 **미완료**다. 이전 Wood 실증이나 과거 자산의 결과를 이 두 새 job의 성공으로 승계하지 않는다.

## 시작 상태와 범위

- branch `Dots`, HEAD `d150236be4b060df31cfde0e385905dd7b52b293`.
- 시작 시 staged 94개를 보존했다. 이번 자산 작업에서 공통 코드·schema·설정·스킬을 바꾸거나 commit/push하지 않았다.
- 공통 실행 소스 SHA-256: `1f40bf9e706c6a6ec07b6a6441786834255a6738d51eff90196e3ce362cb00fb`.
- 실제 사용자 요청에 따라 새 Standard `improvement_first_v1` 작업을 생성했다. 기존 장기 reference-fidelity 캠페인과 기존 Cloth/Rock job은 재개하지 않았다.
- 참조 Rock SHA-256: `796b8b8ffdc14c9420db139cde50eaffcd5ffd3472fba1464bf14c567de8000d`.
- 참조 Cloth SHA-256: `f6bb3c910565aaab9b6b16a876e96ae2b2aee09a5cfdf1c078ed42f8c33ca023`.
- 크기·숨은 면·카메라는 concept 가정이다. 사용자 원본 이미지와 과거 evidence는 변경하지 않았다.
- 작업 증거: `E:/CodexValidation/rock-cloth-authoring-policy-20261106-run01/evidence`.
- workspace: 위 evidence의 `workspaces/policy_rock_20261106`, `workspaces/policy_cloth_20261106`.
- 임시 경로: `E:/CodexTemp/rc062`. TEMP/TMP도 이 경로를 사용했다.

## 실제 진행과 책임 구분

1. 호스트로 job·mandate·유한 예약을 생성했다. Rock의 첫 원자적 hardlink 게시가 샌드박스에서 거부되어 같은 미완료 계획의 기존 host binding을 복구했다. technical retry 1회를 기록했으며 native 재생성은 하지 않았다.
2. 참조 관찰·단면 가정·사각형 중심 `polygon_shell`을 작성하고 두 초기 후보를 materialize/build했다. proxy 승인 경계는 인간 승인 JSON 없이 host policy로 진행했다.
3. 실제 초기 이미지에서 Rock의 평행 홈·둘레 전체의 규칙적인 층, Cloth의 날카로운 앞 자유단·평평한 겹침을 발견했다. 기술 통과를 시각 통과로 기록하지 않았다.
4. 같은 mandate에서 구조 수정 후보를 준비했다. Rock은 국소 경사진 파단층, Cloth는 앞을 향한 상부 U 접힘을 시도했다. 현재 이미지로 개선되었다는 주장은 하지 않는다.
5. **Codex 저작 데이터 누락:** 초기 SceneSpec의 주 대상에 observed bbox를 넣지 않았다. 두 비교 실행 모두 기준의 7-pass 렌더 뒤 mask/평가 단계에서 `primary_object_only QA requires observed subject evidence bounds`로 실패했다. 자동으로 범위를 넓히지 않고, 기존 guarded revision으로 실제 참조에서 읽은 전체 대상 bbox만 보완했다. 이 보완도 버전·예약 비용으로 계상했다.
6. 메타데이터 보완 뒤 geometry-only build와 QA의 재질 모드 해시 불일치가 두 job에서 발생했다. 파일 손상으로 추정하지 않고 아래 읽기 전용 재현으로 원인을 구분했다.
7. 기존 material/current-mode build 경로를 준비했으나 material 계획 생성 시 전략 전환 1회가 예약되었고, 아직 그 전환을 실행하지 않았는데 `budget_exhausted`가 나타났다. 이 경계에서 추가 제작·QA를 멈췄다.

## 공통 실행 경로에서 재현한 문제

### Geometry-only에서 추가 QA로 이어지는 재질 모드 불일치

`authoring_policy/workflow.py:adapt_plan`은 geometry-only guarded revision 뒤 QA를 추가한다. 기존 geometry build는 `scene_spec_only`로 생성되지만 `run_job_visual_qa`의 canonical QA 경로는 `current` provenance를 요구한다.

현재 파일로 두 mode의 provenance를 읽기 전용으로 다시 계산했다. 차이는 `material_plan_mode`와 그에 따른 `fingerprint`뿐이며, 실제 Blender 5.0.1 오류에 나온 두 해시와 정확히 일치했다. SceneSpec·카메라·메시·재질 바이트를 손상시킨 사건은 아니다. 그래도 stale 검사를 제거하거나 hash를 덮어쓰지 않았다.

최소 보완 방향은 새 정책이 QA를 추가할 때 **같은 재질 모드로 실제 build와 QA를 연결하고 필요한 비용을 먼저 예약하는 것**이다. 구버전 receipt를 다시 해석하거나 provenance 검사를 무시하는 방식은 허용하지 않는다. 이번에는 구현하지 않았다.

### 구조 정체의 전략 전환이 재질 계획에서 소비되고 즉시 소진으로 표시됨

`route_findings`는 서로 다른 전체 SceneSpec 해시를 별도 후보로 판단한다. observed bbox만 추가한 두 번째 검토는 형상·카메라·재질과 실제 네 방향 픽셀이 동일한데도 두 번의 구조 정체로 집계됐다.

`bind_workflow`는 이 구조 수정 경로의 `strategy_switch=True`를 `material_authoring` 계획에도 전달했다. 따라서 실제 재질 저작이나 구조 전략 변경 전에 `revise_local_material / strategy_switch=true`가 예약됐다. 다음 상태 조회는 같은 구조 finding의 switch 요구와 이미 소비된 상한을 조합해 바로 `budget_exhausted`로 표시했다.

최소 보완 방향은 **정체를 실제 형상/외관 시도와 연결하고, 제안된 결함 종류에 맞는 전략을 실행하는 예약에만 switch를 부여하며, 이미 예약한 현재 전환과 미래의 추가 전환을 구분하는 것**이다. 이름 변경으로 이력을 리셋하지 않아야 한다. 이번에는 구현하거나 소비를 되돌리지 않았다.

## 비용: 예약과 실제 실행을 구분

| 항목 | Rock | Cloth | 해석 |
|---|---:|---:|---|
| 실제 새 형상 후보 | 2 | 2 | 최초 1 + 구조 후보 1 |
| 호스트 저작 버전 예약 | 4 | 4 | 최초·구조 후보·메타데이터 보완·미작성 재질 단계 |
| 구조 수정 예약 | 2 / 3 | 2 / 3 | 메타데이터 보완 포함, 환급 안 함 |
| 국소/재질 수정 예약 | 1 / 2 | 1 / 2 | 재질 작성은 시작하지 않음 |
| 전략 전환 예약 | 1 / 1 | 1 / 1 | 위 오류의 재질 계획에서 예약됨 |
| QA 예약 | 5 / 7 | 5 / 7 | 실패·미실행 예약 포함 |
| 실제 완성된 7-pass 렌더 | 1 | 1 | 기준 쪽만 렌더, QA 평가 완료는 0 |
| 실제 중립 진단 | 8장 | 8장 | 최초 4 + 메타데이터 보완 뒤 4 |
| 실제 preview | 3장 | 3장 | proxy·detail·metadata revision |
| 진단/preview 예약 | 19 / 28 | 19 / 28 | 실패한 비교의 예약도 유지 |
| native 호출 예약 | 43 / 115 | 43 / 115 | 실제 실행 횟수로 표시하지 않음 |
| 동일 입력 기술 복구 예약 | 1 / 1 | 0 / 1 | Rock 최초 immutable 게시 복구 |
| 형상 후보 canonical promotion | 0 | 0 | 메타데이터 guarded apply 1회씩은 별도 |
| 납품·인간 수용 | 0 | 0 | export/package/clean import 미실행 |

기존 실제 형상 후보 이력은 Cloth 2·Rock 5·Wood 7 = 14개였다. 이번 새 형상 네 개를 더한 누적은 Cloth 4·Rock 7·Wood 7 = 18개다. 호스트 예약 8개를 실제 새 모델 8개로 합산하지 않는다. 후보·렌더·중단 횟수는 품질 성과가 아니다.

## 보존 자료와 다음 작업의 전제

- [기계 결과와 누적 이력](E:/CodexValidation/rock-cloth-authoring-policy-20261106-run01/evidence/RESULT.json).
- [Rock 재현·예산 감사](E:/CodexValidation/rock-cloth-authoring-policy-20261106-run01/evidence/rock-stop-audit.json).
- [Cloth 재현·예산 감사](E:/CodexValidation/rock-cloth-authoring-policy-20261106-run01/evidence/cloth-stop-audit.json).
- `audit_stop.py`: 보존 job을 읽기만 하여 provenance 차이·예약·동일 픽셀을 재검증하는 스크립트. 출력은 create-once이므로 기존 감사 파일을 덮어쓰지 않는다.
- 각 job의 `authoring/v001`, `authoring/v002`, `qa/candidate_reviews`, `workflows`, `authoring_policy`에 레시피·MeshPayload·편집 blend·실제 렌더·실패 기록·소비 체인이 있다.
- [Rock QA 중단 보고서](E:/CodexValidation/rock-cloth-authoring-policy-20261106-run01/evidence/Rock_QA_KO.pdf), [Cloth QA 중단 보고서](E:/CodexValidation/rock-cloth-authoring-policy-20261106-run01/evidence/Cloth_QA_KO.pdf)는 통과 증서가 아니다.
- [정리 및 보존 확인](E:/CodexValidation/rock-cloth-authoring-policy-20261106-run01/evidence/cleanup-receipt.json).

현재 코드에 대한 추가 전체 회귀는 실행하지 않았다. 공통 소스를 바꾸지 않았고 실제 요청의 Standard 경로에서 문제를 재현했기 때문이다. 이번 결과는 이전 소프트웨어 검사나 Wood 결과를 무효로 덮어쓰지 않지만, 새 정책의 전 과정 실증이 아직 충분하지 않다는 추가 근거다.

다음에 진행한다면 위 두 공통 경로를 좁게 수정·검증하는 일이 먼저다. 소스가 바뀌면 현재 mandate의 고정 소스와 맞지 않으므로 기존 승인을 새 소스에 재사용해서는 안 된다. 현재 작업에서 새 계약·추가 예산·새 baseline·전체 재시작을 발행하지 않았다. 미사용 예약까지 기존 회계 규칙대로 보존한 상태에서 재개 가능 범위를 별도로 판단해야 한다.
