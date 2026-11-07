# 제작 우선 정책 — improvement_first_v1

2026-11-06 구현 및 제한된 Wood 실증을 완료했다. [실행 결과와 한계](AUTHORING_POLICY_WOOD_RESULT_KO.md)를 함께 읽는다. 정책 구현, 실제 자산 개선, 인간 수용은 별도 판정이며 Wood는 부분 개선 후 예산 경계에서 종료됐다.

같은 소스의 후속 [새 Rock·Cloth 실증](ROCK_CLOTH_AUTHORING_POLICY_VALIDATION_KO.md)은 QA 완료 전에 중단됐다. geometry-only build 뒤 추가 QA의 재질 모드 불일치, 메타데이터 재검토와 재질 계획에 대한 전략 전환 집계 문제가 실제 경로에서 재현됐다. 해당 작업의 실패·예약은 보존한다. 후속 하네스 보완은 아래의 추가 경계를 사용하며, 구현·회귀·새 자산의 실제 품질 판정은 각각 별도 증거가 필요하다.

## 적용과 보존

새로운 실제 제작 요청은 제작·수정·QA 범위의 유한 권한을 만든다. `AuthoringMandateV01`은 요청 원문, reference, 실행 소스 및 예산을 고정하며 `AuthoringPolicyDecisionV01`은 호스트가 수행할 정확한 동작과 소비를 기록한다. 이 기록은 사용자의 미래 산출물 승인이나 인간 품질 수용이 아니다.

기존 Standard/AQ 제작 기능과 잠금·CAS·rollback을 사용한다. 프로필 없는 과거 파일과 `legacy_interactive` 선택은 기존 의미를 유지한다. 기존 approval·terminal·package·receipt를 migration하거나 재분류하지 않는다. 분석·계획 요청에는 제작 권한을 생성하지 않는다.

변경 전 정책은 [백업 안내](policy_backups/20261106-before-improvement-policy/README_KO.md)에 보존했다. 압축본을 실제로 다시 열어 1,531개 항목의 해시를 확인했다. 복원은 이후 사용자 변경과 비교한 명시적 작업이며 자동 덮어쓰기나 reset 절차가 아니다.

## 자동 진행과 중단

관찰을 실제 부피·단면·수정 구간으로 옮기는 작성 방법은 [형상 저작·검토 안내](shape_authoring_review.md)를 따른다. 기존 필드에 보존 영역과 변경 가설을 구체화하며, 새 승인 문서나 일률적인 수치 통과 조건을 요구하지 않는다. 이 안내는 현재 종료된 회차를 다시 열거나 예산을 늘리지 않는다.

| 상황 | 새 프로필의 처리 |
|---|---|
| proxy·상세·swatch·QA 확인 | 정확한 호스트 정책 기록으로 진행; 사람의 승인 기록을 만들지 않음 |
| 시각 미달·검토 불일치·추정 카메라/치수 | source-bound finding과 남은 예산에 따른 수정·진단 |
| 메시 결함·명백한 회귀 | 해당 후보 채택 금지, 최선 후보와 실패 증거 보존 |
| 동일 전략·동일 결함의 두 후보 정체 | 남은 수정 예산 안에서 최대 한 번 전략 전환 |
| source/reference 손상·stale·권한 확장·복구 실패 | 실행 차단; 시각 품질 문제로 재분류하지 않음 |
| 예산 소진 | 최선 결과와 미달 항목을 남기고 종료; 자동 새 계약/후보 없음 |
| QA 완료 | 실제 결과와 미달 항목, 정확한 납품 범위를 사용자에게 제시 |
| 최적화·납품 베이크·export·package·clean import | 별도 사용자 결정 전 실행 금지 |

실측과 사용자 명시 요구는 고정한다. 추정값은 가설이며 수정 사실을 기록한다. 카메라 변경은 국소 수정에 포함하고, 기준 후보도 같은 조건으로 다시 검증한다. 비교용 재렌더를 무료로 처리하거나 카메라 효과를 형상 개선으로 세지 않는다. 숫자 점수만으로 실제 시각 개선을 인정하지 않는다.

## 유한 예산

새 작업은 최초 1개, 구조 수정 최대 3회, 국소/재질 합계 최대 2회로 전체 저작 버전이 최대 6개다. 전략 전환 1회와 카메라 가정 변경 1회는 이 수정 횟수 안에서만 사용한다. Canonical QA는 최대 7세트, 중립 진단은 최대 28장, 동일 입력 기술 재시도는 최대 1회다. 상한은 반드시 소진할 목표가 아니다.

워크플로 생성 시 native 호출 비용을 선계상한다. 실패·보류·중단된 예약도 환급하지 않는다. 같은 job의 새 workflow나 resume는 같은 mandate를 사용한다. 같은 요청/reference를 다른 job 이름으로 복제하여 새 mandate를 만드는 경로도 차단한다.

Standard의 legacy 다중 시점 검사는 5뷰 × 4패스이며 새 정책의 4장 진단과 동일하지 않다. 새 프로필은 저작 원본을 저장하지 않는 고정 네 방향 중립 진단을 사용한다. Canonical QA의 정확한 7패스는 유지한다. 기본 새 제작은 proxy의 중복 다중 시점 검사를 만들지 않으며 상세 형상에서 실제 4뷰와 assistant visual finding을 요구한다. 후보 비교는 양쪽 4뷰(8장)와 양쪽 canonical QA(2세트)를 계상한다.

AQ는 기존 Approval Envelope 실행 경로를 사용하되 `AuthoringApprovalEnvelopeV04`로 요청 기반 권한을 구분한다. 구버전 Envelope의 `explicit_autonomy_delegation_observed`를 거짓으로 true 처리하지 않는다. 새 공유 예산 `AuthoringFundingV02` / `AuthoringAutonomyBudgetV05` / `AuthoringQualityRevisionLoopV05`는 두 국소 수정의 종류를 미리 재질로 고정하지 않고, 더 비싼 경로의 비용을 예약한다. 기존 0.1 funding 및 0.2–0.4 budget/loop는 그대로 읽는다. 기본 object 상한 7에서 AQ build 계수는 최대 60, 별도 closure Blender 호출은 36이다. QA 세트 수와 IQ 내부 평가 최대 18회를 혼동하지 않는다.

## 사용 경계

CLI `workflow-plan`과 `autonomy-v2-one-prompt-plan`, MCP `plan_short_workflow`와 `plan_autonomy_v2_one_prompt`에 동일한 `authoring_policy` / `request_purpose` 선택을 제공한다. 기존 엄격한 동작은 `legacy_interactive`로 선택한다. `automatic_revision` 전역 설정은 변경하지 않는다. AQ의 기존 실험 opt-in 및 현재 태스크 한정 실행 경계도 유지한다.

호출자는 실제 사용자 의도에 맞춰 `request_purpose=analysis/planning/production`을 전달한다. 기본값을 생략했더라도 명확한 계획·조사 전용 문구는 추가로 차단한다. “생성할 계획을 작성”을 실제 생성 지시로 취급하지 않는다. 이 문구 검사는 모든 자연어 의도를 대신 판별하는 장치가 아니며, 실제 제작 요청 없이 production을 지정할 권한을 주지 않는다.

명시적인 `exterior_geometry_review_v3`의 20장 계약은 4장 진단으로 조용히 대체하지 않는다. 이 전문 검사에는 `legacy_interactive`를 선택한다. 새 정책의 카메라 변경은 `candidate_review` 경로에서 기준과 후보를 모두 새 카메라로 렌더하며 `camera_recalibrated`로 구분한다. `manual_guarded`의 카메라 변경은 이 비교·예산 경계를 우회할 수 없다.

AQ의 총 native 예약은 materialize 42회 + geometry 6슬롯×5회 + material/closure 6슬롯×10회 + rollback 3회 = 135회이며, 별도 QA 7회와 진단 7회까지 합친 상한은 149회다. 이는 실행된 소비가 아닌 사전 유한 예약이다. 메시 검사가 실제 nonpass인 경우 실패 후보와 사용량을 남기고 같은 세션의 구조 수정으로 연결한다. 예약·거절 기록·정책 receipt 사이에서 중단되면 정확한 기존 기록을 재검증하여 재개한다. 무결성 오류를 메시 수정으로 바꾸지는 않는다.

상태 조회는 과거 workflow/state를 조작하지 않고 별도 authoring 정보를 표시한다. 계속 제작, 수정 필요, 기술 복구, 납품 결정 대기와 예산 종료를 구분한다. Codex/ChatGPT가 실제 이미지를 보고 가설과 후보를 작성하고, host가 바이트·범위·예산·native 실행을 검증한다. host가 시각 판단을 대신하는 것은 아니다.

## 제작 하네스의 추가 경계

새 workflow의 `routing_version=operation_v1`은 실제 예약된 수정 시도 단위의 판단을 선택한다. 기존 companion이 없거나 이 표식이 없는 과거 파일을 자동 변경하지 않는다. 실제 소스 해시는 무결성 검증에 계속 사용한다.

- QA preflight는 reference·분석 mask 가독성, primary/supporting 역할, 관찰 bbox의 출처 또는 명시적 V0.3 extent를 읽기 전용으로 검사한다. 새 SceneSpec 제출, 후보 양쪽의 첫 build, canonical/snapshot QA 렌더 전에 사용한다. 누락된 관찰을 만들어 넣지 않으며 렌더 후 binding 검사를 대체하지 않는다.
- geometry-only의 `scene_spec_only` build는 보존한다. 새 정책이 그 뒤 canonical QA를 추가하면 `current` build·inspect·validate를 연결하고 build 1회·inventory 1회·native 3회를 추가 예약한다. build가 없는 임의 QA-only 요청을 자동 복구한다는 의미는 아니다.
- `AuthoringRevisionIntentV01`은 수정 전에 고정된 기준 SceneSpec snapshot, 근거 검토/실패, 대상 semantic ID, 수정 종류, 이전·예정 전략과 변경 가설을 연결한다. CLI `workflow-plan --authoring-revision-intent-path`와 MCP `plan_short_workflow(authoring_revision_intent_path=...)`는 같은 job-relative 입력을 받는다. 정확한 바이트를 request 소유의 immutable 입력에 복사하며 새 프로필의 수정에서만 요구한다.
- technical_metadata는 실제 허용 diff(관찰 evidence·revision notes)까지 확인한다. 같은 시도의 재검토, 평가되지 못한 기술 실패와 검증된 관찰 보완은 형상 정체 횟수를 늘리지 않는다. 실제 no-op 수정과 평가 후 미채택 후보는 집계한다. 비교 조건이 다르면 같은 정체로 합산하지 않는다.
- 구조 finding의 전략 전환은 해당 구조 수정 intent에만 부여한다. 재질 준비 작업이 그 전략 전환을 소비할 수 없다. 각 수정 비용은 기존 mandate 원장에 남으며 별도 무료 원장을 만들지 않는다.
- 마지막 수정이나 전환을 이미 정확하게 예약했다면 그 작업의 실행·평가를 마칠 수 있다. 다음 수정 예약의 허용 여부는 별도 표시한다. 무결성·권한 중단은 현재 작업에도 적용된다.
- 예약 게시 뒤 binding 게시 전에 중단된 경우 기존 mandate·request·plan·source·비용이 모두 같은 미사용 예약만 복구한다. 기존 권한이 없으면 새 mandate를 만들지 않는다. retry는 정확한 terminal attempt receipt로 종결하며 성공 receipt가 있으면 재실행하지 않는다.

명시적인 현재 후보의 시각 검토를 완료했을 때, exact decision·review에서 회귀·미개선·메시 결함이 확인되면 기존 예약을 `candidate_rejected`로 닫고 남은 승격 단계를 취소한다. 기준 canonical과 소비는 보존하며 인간 승인으로 전환하지 않는다. 읽기 전용 조회가 과거 terminal을 고치는 동작은 없다. 무결성·권한·복구 실패는 일반 시각 거절로 바꾸지 않는다.

마지막 수정 상한과 그 결과의 최종 QA 비용은 구분한다. 일반 Standard에서도 정확한 완료 workflow·promotion receipt·현재 canonical/build가 일치하고 남은 QA/native 비용이 있을 때 해당 소스의 QA 1회만 허용한다. 미채택 후보나 이미 예약한 같은 소스 QA에는 이 예외가 적용되지 않는다. 완결 가능 비용 표시는 해당 수정에 전략 전환이 필요한 경우에만 남은 전환 횟수를 요구한다. 새 수정 권한이나 소비 환급을 만드는 기능은 아니다.

위 경계의 계약 검증은 실제 자산의 시각 성공이나 인간 수용을 대신하지 않는다. 현재 source와 연결되지 않는 과거 작업은 기본적으로 차단한다. 아래의 명시적 1회 continuation 외에는 자동 재연결하지 않는다.

## 명시적인 같은 작업의 1회 연결

`AuthoringContinuationV01`은 기존 mandate와 원장 마지막 결정, 누적 사용량, 변경 전 SceneSpec snapshot·의존성·reference, 이전/새 실행 소스, 이전 소스 archive와 새 검증 증거, 실제 사용자 요청을 정확한 해시로 연결한다. 과거 mandate·결정·receipt를 고치거나 소비를 환급하지 않는다. 새 결정만 `AuthoringPolicyDecisionV02`로 같은 원장에 추가하고, 0.1 결정은 원래 의미로 읽는다.

이 제한된 연결은 새 Standard candidate-review 구조 수정 한 번과 그 수정의 최종 QA에만 사용할 수 있다. AQ, 납품, 다른 job/reference, 과거 대기 workflow에는 권한을 주지 않는다. 같은 job에 두 번째 연결·자동 source 갱신·추가 기술 retry를 만들 수 없다. workflow 계획은 CLI `workflow-plan --authoring-continuation-path` 또는 MCP `plan_short_workflow(authoring_continuation_path=...)`로 job-relative 파일을 명시한다. resume의 동일 optional 입력은 이미 고정된 계약과 일치하는지 확인할 뿐 새 권한을 만들지 않는다. 경로를 생략한 과거 요청의 의미와 바이트는 유지한다.

이번 추가 상한은 canonical QA 7→9세트, 진단 28→30장뿐이다. materialize 1 + 후보 비교/승격 native 16 + 최종 QA 1 = 전체 native 예약 18회이며, build/inventory 각각 4회, QA/evaluation 각각 3회, 진단 8장, promotion 1회가 포함된다. 전체 경로를 끝낼 잔여량을 먼저 검사하고, 실제 단계 비용만 기존 원장에 한 번씩 예약한다. promotion의 실패/rollback 여유는 16회에 포함되며 사용하지 않은 예약도 환급하지 않는다. 후보 비교에서 거절되면 final QA 권한을 새 후보나 재시도로 바꾸지 않는다.

연결이 요구하는 공통 검증은 형상 개선 증명이 아니다. 실제 렌더의 source-bound 검토와 canonical promotion의 기존 CAS/rollback 경계가 계속 적용되며, 자동 판단은 인간 beauty·package·Activation 수용이 아니다. Rock 실행 및 결과는 [이번 작업 기록](ROCK_CONTINUATION_RESULT_KO.md)에서 기술/시각/전체 충족을 구분한다.

Standard composite 어댑터도 `standard-asset-cycle-plan/run/resume`와 대응 MCP 진입점에서 `authoring_revision_intent_path`를 받는다. 최초 수정에 자료가 없으면 child·예약 생성 전에 작성 보완을 안내한다. 실행 중 후속 수정이 필요한 경우에는 기존 child를 보존한 `waiting_for_agent`로 대기하며, exact intent를 제출한 뒤 기존 V0.8 planner가 다음 child와 비용을 검증한다. 자동으로 intent나 사용자 승인을 작성하지 않는다. `plan`의 `authoring_policy` 선택은 명시적인 legacy 작업을 유지하며, 후속 child는 기존 child의 정책 권한을 계승한다.

## Wood 실증의 별도 상한

기존 Wood 5개와 전체 12개 소비를 유지한다. 추가는 v006과 필요 시 v007까지 최대 2개이며 materialize/build/inventory 각각 2회, QA 2세트, 진단 8장, 기술 재시도 1회의 기존 추가 범위를 넘지 않는다. v005의 주 부피·카메라·기본 재질을 재사용하고 끝단 외곽, 모서리 둥글림, 단면 연결을 수정한다. 4% 모서리 오차는 진단 지표로 남기며 새 후보 제작의 절대 시작 조건으로 사용하지 않는다. 기존 실패 preflight를 수정하지 않는다.

v006의 실제 QA와 중립 진단, source-bound finding을 본 뒤에만 v007을 준비한다. 필요해진 기준 재검증도 같은 예산에서 차감한다. 결과는 편집용 blend, 재현 소스, 실제 비교 이미지와 QA PDF까지이며 납품 단계는 없다.

## 추가 검증 규칙

- CBM-AUTH-001: mandate와 실행 소스/reference가 다르면 정책 권한을 사용하지 않는다.
- CBM-AUTH-002: 정책 결정은 인간 approval/acceptance에 합산하지 않는다.
- CBM-AUTH-003: 예약은 side effect 전에 게시하며 실패·재개로 환급하지 않는다.
- CBM-AUTH-004: 반복·새 이름·여러 회차 receipt로 단일 mandate의 상한을 우회하지 않는다.
- CBM-AUTH-005: 실제 이미지와 source-bound assistant reading 없이 시각 개선을 주장하지 않는다.
- CBM-AUTH-006: 새 프로필은 납품 준비 경계에서 멈춘다.
- CBM-AUTH-007: CBM-INV-001..192와 과거 schema/evidence의 의미·바이트는 보존한다.

실행 근거는 [source/검증 binding](E:/CodexValidation/authoring-policy-20261106-run01/evidence/execution_source.json), [과거 증거 보존 확인](E:/CodexValidation/authoring-policy-20261106-run01/evidence/preservation-final.json), [Wood 결과](E:/CodexValidation/quad-authoring-20261101-run01/evidence/workspaces/quad_wood_20261101/fidelity/ap061/result.json)에 있다. 전체 pytest의 기존 Windows 환경 실패 25개를 전체 통과로 표시하지 않는다. 카메라·장치 경계의 실제 native 검증과 QA-only 종료 결과는 별도 기록했다.
