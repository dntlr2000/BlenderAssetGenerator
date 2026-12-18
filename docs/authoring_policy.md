# 제작 우선 정책 — improvement_first_v1

## 명시적인 완성·하네스 개선 요청의 유한 보충 (2026-11-08)

`StandardSupplementProposalV01`은 기존 V01/V02 continuation의 두 번째 연결이
아니라, 사용자가 중단 시 계속 제작하거나 하네스를 개선하여 자산을 완성하라고
명시한 요청을 위한 별도 요청 기반 호스트 정책이다. 요청 해시만으로 이러한
의사를 추정하지 않는다. 호출하는 에이전트는 실제 사용자 원문에서 해당 범위를
확인해야 한다. 일반적인 제작 요청이나 품질 미달만으로 자동 적용하지 않는다.

이번 보충은 같은 job/reference의 구조 수정 최대 1회, 국소·재질 수정 최대 2회,
최종 QA 1회와 명시된 native 상한으로 제한한다. 카메라 변경, 새 초기 후보,
기술 재시도, 납품·export, 설치 또는 외부 서비스 권한은 늘리지 않는다.
사용량은 기존 잔여 예산을 되살리지 않고 과거 누적 사용량에 보충 한도만 더한다.
실패·취소 비용은 환급하지 않고, 소진 후 자동 보충·새 ID로 재충전하지 않는다.

원 mandate, V02 연결, 원장 prefix, 실패·대기 상태는 그대로 유지하고 활성화 시
정확한 역사 snapshot을 별도 보존한다. 실제 이전/새 소스와 검증 증거를 연결하고,
하나의 create-once supplement 및 V04 정책 결정만 새로 기록한다. V04의
`request_authorized_host_policy`는 인간의 정확한 산출물 승인이나 beauty/package/
Activation 수용이 아니다. 기존 계약의 승인 필드를 바꾸거나 승인일을 만들지 않는다.
보충 경로를 명시하지 않은 과거 요청에는 기존 중단·예산 규칙이 그대로 적용된다.

정확한 워크플로 비용 선예약, 잠금, CAS/rollback, 동일 카메라 비교, 실제 7패스 QA,
메시·회귀 거절 규칙은 유지한다. 소스·참조·계획·원장 변조나 불확실한 실행을
시각 문제로 낮춰 취급하지 않는다. 검증용 초안의 작성/검증만으로 활성화되지는 않는다.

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

## 명시적 UV·표면 표현 후속 epoch (0.2.0)

원 요청에 작업 중단 시 계속 제작하거나 하네스를 개선하라는 명시적 위임이 있고,
실제 완료된 QA 및 native inventory가 UV 부재와 표면 표현 누락을 보여 주는 경우에만
별도 `StandardDetailEpochProposalV02`를 검증한다. 기존 mandate, V01 supplement,
활성화 영수증, 실패·취소·미완료 기록과 소비 원장은 수정하지 않는다. 부모 계약의
남은 예산은 이전하지 않으며, 전체 원장 prefix·누적 소비·부모 outcome·현재 장면·
참조·실행 소스·원 요청의 해시와 실제 근거 구절을 새 계약에 묶는다.

현재 지원 범위는 V01 supplement 뒤의 첫 UV epoch이다. UV-only 1회, 재질 2회,
최종 QA 1회에 native 최대 27회를 사용한다. UV는 V05의 `author_uv`로 별도 계량하며,
카메라 변경, 실제 구조·음각 수정, 납품, 자동 재충전은 포함하지 않는다. 표면 무늬는
`atlas_shader_appearance`이며 물리적인 음각을 완성했다는 뜻이 아니다. 부모당 자식
계약은 하나만 활성화되고, 활성화 후에는 부모의 잔여 예산을 중복 사용할 수 없다.
그다음 epoch를 자동 생성하는 API는 없으며 새 범위에는 별도의 지원·검증이 필요하다.

UV 비교는 기존 구조 개선의 점수 기준을 완화하지 않는 별도 decision 0.2.0이다.
비UV geometry·재질·카메라의 동등성과 실제 native UV inventory를 검증한다.
`unchanged`는 보이는 형상이 유지된 UV 기술 작업의 완료 의미이지, 시각 품질 향상이나
사용자의 미적 합격을 의미하지 않는다. 실제 QA의 정확한 결함·전략과 같은 workflow의
성공한 native inventory에서 대상들의 UV 부재가 확인되어야 UV intent를 사용할 수 있다.

선택적인 appearance metadata 작업은 계약에 고정된 기존/후보 ModelingPlan 해시와
추가 detail ID만 사용한다. 실제 UV 승격 증명 뒤에 기존 결정을 보존하는 append-only
변경을 native 0회의 별도 V05 동작으로 기록하고, CAS·아카이브·중단 복구 영수증을
검증한다. 기존 `manual_guarded` 승인이나 인간 승인 필드를 재사용하지 않는다.
모든 새 권한은 `request_authorized_host_policy`, `human_approval=false`이며, 대기 중인
proposal과 실제 create-once 활성화 영수증은 구분한다. 패키지·Activation·인간 품질
승인을 대신하지 않는다.

범위 ID는 구분한다. `uv_targets`와 `surface_detail_targets` 및 metadata append의
`target_ids`는 SceneSpec **객체 ID**이고, `material_targets`는 SceneSpec **재질 ID**다.
재질 수정 intent의 객체 ID는 현재 장면의 객체→재질 할당을 통해 허용된 재질 범위와
대조한다. 재질 ID를 객체 ID 자리에 넣거나 반대로 넣어 권한을 넓힐 수 없다.

### 소비 전 소스 결함 수정

활성화 후 실제 예약을 하나도 소비하지 않은 epoch의 실행 코드 결함은
`DetailEpochSourceRepairV01`로 한 번만 보완할 수 있다. 기존 proposal과 activation,
원장 prefix, 범위와 한도는 그대로 보존하고 `source_repair.json`을 create-once로
추가한다. 수정 전후 소스 해시 및 통과한 검증 자료를 정확히 결속하며, 기록 시
원장 무소비와 baseline SceneSpec·ModelingPlan 불변을 확인한다. 이후에는 검증된
`effective_source`를 사용한다. 이는 예산 갱신이나 인간 승인·품질 합격이 아니며,
소비 후 재수정이나 기존 실패 기록 덮어쓰기를 허용하지 않는다.

### 실제 UV 실패 뒤의 명시적 후속 계약 (0.3.0)

`StandardDetailEpochProposalV03`은 실패가 종료된 UV 실행에 한해 별도로 작성하는
유한 후속 계약이다. `DetailEpochParentOutcomeV03`의 `native_authoring_failed`,
실제 실패 workflow state·attempt, 해당 부모의 과금된 V05 UV 예약과 실패 종료
결과, 수정된 candidate의 정확한 해시를 함께 검증한다. 부모와 동일한 작업 범위,
참조, baseline 및 appearance metadata 계약만 허용하며 기존 proposal·activation·
실패 기록을 바꾸지 않는다. 이는 자동 발급이나 실패한 작업의 무상 재시도가 아니다.

기존 누적 예약과 소비는 전부 보존하며 실패한 native 예약도 환불하지 않는다.
부모의 남은 예산을 자식과 중복 사용하지 않으며, 자식의 UV 1회·재질 2회·최종 QA
1회, native 최대 27회는 별도 유한 계약으로 계산한다. 이전 실패 비용을 포함한
누적 비용과 새 계약 한도를 구분해 보고한다. 후속 계약은 정확한 실패 및 수정
근거와 검증을 거쳐 명시적으로 활성화해야 하며, 자동 재발급·예산 초기화·인간
품질 합격이나 승인 기록 생성을 뜻하지 않는다.

### UV 완료 지점의 소스 결함 수정

`DetailEpochSourceRepairV02`는 UV 작업·승격이 모두 성공 종료된 정확한 원장 지점에
별도로 추가하는 소스 수정 기록이다. 완료 workflow 상태, 실제 승격 attempt와
receipt, UV inventory 및 canonical scene, 기본 UV 예약과 승격 결과를 결속한다.
검증 중에는 명시된 과거 소스로 증거를 읽고 새 예약·쓰기 권한을 주지 않는다.
기존 유료 실행은 그 당시 소스와 해시로 계속 검증하며, 체크포인트 이후의 실행만
검증된 새 소스를 사용한다. 추가 native·역할 예산은 모두 0이고, 이전 기록 재작성,
진행 중 작업의 무단 재개, 실패 비용 환불은 허용하지 않는다.

### 재질만 마무리하는 명시적 후속 계약 (0.4.0)

`StandardMaterialEpochProposalV04`는 실제 재질 QA의 시각적 퇴행 검토와 마지막
재질 workflow의 종료 증거를 요구하는 별도 유한 계약이다. 정확한
`basis_review`, `parent_material_workflow_state`, `retained_modeling_plan`을 결속하고
현재 UV·canonical scene·모델링 메타데이터를 그대로 유지한다.
`DetailEpochParentOutcomeV04`는 `material_visual_regression`을 기록하며, 이전
실패나 미완료 상태를 합격으로 바꾸지 않는다.

`MaterialFinishLimitsV01`의 추가 범위는 국소 재질 1회와 최종 QA 1회, native
최대 6회뿐이다. UV·구조·카메라 변경과 metadata append는 모두 0회다. 기존
원장·실패 기록·누적 소비와 V02/V03 한도를 변경하거나 환불하지 않으며, 이전
계약의 잔여 예산을 중복 사용하지 않는다. 원래 요청에 근거한
`request_authorized_host_policy`, `human_approval=false` 계약으로서 정확한 근거를
명시적으로 검증·활성화해야 한다. 자동 갱신이나 인간 품질 합격을 의미하지 않는다.


## Explicit finite exterior-quality successor (V05)

`StandardQualityEpochProposalV05` binds a fresh completed native QA with unresolved
structural and material findings, the literal original completion/repair request,
current source/scene/ModelingPlan, and the complete cumulative ledger. Each issuance
selects S=0..1 exterior topology-and-UV candidates, M=0..2 material candidates and one
final QA. S+M must be positive and only funded roles require fresh unresolved findings.
Every resource counter is exactly priced; native calls equal 16*S+5*M+1 (at most 27).
Material-only scopes cannot change geometry, UV or a paired ModelingPlan. Failed attempts remain fully charged;
prior residual capacity is held, not transferred. Issuing another instance requires
another explicit bounded scope and fresh completed evidence: loading or exhaustion
never creates or activates a successor. One immutable child per predecessor remains.

`AuthoringQualityEpochDecisionV06` records `revise_structure`, not UV-only or material
work. Visible plates, bolts, layered decoration and muzzle rims are explicit targets;
hidden chambers/interiors, camera changes, delivery and user quality acceptance remain
outside authority. Legacy decisions and the legacy +0.001 structural score gate retain
their meaning. The separate exterior-detail comparison records fixed-camera canonical
nonregression, actual paired visual improvement and native inventory proof, not a
fabricated silhouette improvement. Exact optional paired ModelingPlan/evidence fields
can describe a new current representation while retaining the old archived plan.

### 구조 비교용 SceneSpec-only QA

외형 구조 비교가 `material_plan_mode="scene_spec_only"`를 명시한 경우에만 기존
material plan·atlas recipe를 사용하지 않는 SceneSpec 재질 QA를 수행한다. 같은 모드를
빌드 provenance, native render manifest와 QA request에 결속하며 서로 다른 모드는
거절한다. 기본 `current` 경로와 과거 직렬화는 유지된다. 이는 구조·실루엣 비교용
증거이며 authored material fidelity 검증이나 재질 품질 합격이 아니다. Native
호출 수를 늘리거나 기존 QA 예약을 갱신하지 않는다.


### Exact pre-native dependency recovery (source repair V03)

`DetailEpochSourceRepairV03` is separate from zero-consumption V01 and completed-UV
V02. It preserves one pending paid V06 structural reservation, the first failed
`revision.evaluate` attempt, exact baseline/candidate SceneSpecs, input fingerprint,
request/plan and restored dependency hashes. A typed FileNotFoundError prefix with
exactly those two scene files and no native output is required. All old charges remain;
added native/role allowance is zero. Flat immutable snapshots preserve the failed
prefix when the same workflow later progresses. Source resolution keeps the paid
reservation's old source and binds later gates to the tested repaired source.

An explicit single-use permit may adopt this exact prefix for attempt 2 only.
Cancelled work, a second failed attempt, a native output, changed bytes, or an already
consumed permit cannot use this path. Ordinary retries and other failures retain
their existing boundaries. This is neither a new epoch nor an automatic budget renewal.

### Exact post-native topology inspection checkpoint (source repair V04)

A V05 exterior-quality operation that completed both native builds, inventories and validations
but stopped because the inventory producer omitted `polygon_topology` may retain those exact six
stages. Its failed attempts, pending sixteen-call reservation, canonical assets and prior V03
source repair remain immutable. A separate source-repair V04 binds all checkpoint artifacts,
source tests and original request authority. It is not a pre-native retry or a new asset revision.

One V07 `inspect_topology_recovery` decision charges **inventory 1 / native 1** before a separate
candidate inspection with explicit topology output. The previous inventories remain unchanged.
The ten unexecuted calls within the original reservation remain prepaid, not refunded or charged
again. The exact third attempt has a single-use permit; another failure stops it. No role allowance,
human approval, quality pass, acceptance, unlimited renewal or hidden geometry authority is added.
Old decisions retain their original source identities; only post-checkpoint decisions use the
new tested runtime. A structural quality gate still requires actual nondegenerate topology proof.

The source-only native-alias amendment preserves V04 itself. It applies only to an exact third
attempt that failed before the inspection reservation because a same-hash staged proposal path
was emitted as canonical authority. The amendment archives that failure, frozen request, both
proposal identities and the unconsumed permit. Additional native, revision and role allowances are
zero. A separate fourth-attempt permit can use the same single inspection reservation; previous
attempts and permits are not rewritten. All earlier decisions retain their original source binding.

A V05 successor can explicitly use `QualityNativeFailureBasisV01` instead of a successful visual
review. It requires the latest structural attempt and inspection reservation to be closed as real
failures, exact native topology evidence, and an unchanged canonical scene/model/material baseline.
Retained material work is justified by the prior actual unresolved QA and its exact promoted material
snapshot; the failed structural run is never called successful QA. A separate no-save diagnostic is
recorded as one independent native diagnostic, not silently treated as a successful authored asset.

Only this failed-native branch can declare `bevel_width_reductions`. It permits the exact positive,
nonincreasing width of one existing bevel at each declared structural target; no reorder, modifier
replacement, segment changes, hidden interiors or general settings authority is added. Empty scope
serializes identically to existing V05 records. Existing finite S/M pricing and cumulative paid usage
remain unchanged; failed reservations are never refunded.

Historical semantic validation may be memoized only inside one read-only validation phase. Every
reuse still rehashes declared artifacts and live immutable policy/reference identities. Current
scene/source checks, mutation guards and CAS checks run normally. The phase ends before native work
or writes; no persistent trust based on filename, size or modification time is introduced.


### Postpromotion host reconciliation (source-only)

An exact V05 native promotion may commit the paired SceneSpec/ModelingPlan and native outputs,
then fail solely in host snapshot binding. `PostPromotionSourceAmendmentV01` preserves the failed
attempt, successful paid promotion result and every prior reservation. It authorizes no new role
or native call. Source evidence and archived receipt, pair, validation, inventory, blend, request,
plan and failed host attempt must agree. A separate reconciliation record binds exact workflow
output snapshots; it never relabels the attempt successful or claims human acceptance.
`reconcile_workflow` can adopt those snapshots without running Blender. Prior decisions retain
their original source; only future decisions use the tested amendment. The three canonical native
output aliases may supersede old history only at exact receipt paths and hashes, with predecessor
bytes archived. Generic mutable-file bypasses and replaying promotion are prohibited.

Subsequent material-native output succession is likewise explicit: a current epoch's paid
`revise_local_material` workflow must bind the exact request, plan, source and geometry; a
successful native attempt must retain the matching immutable output snapshot and fingerprint.
New material build plans snapshot inventory and validation alongside the blend, without adding
native calls. Unrelated paths, failed attempts, altered snapshots and different epochs cannot
supersede canonical history.

### Direct paid topology failure evidence V02

`QualityNativeFailureBasisV02` binds a genuine V06 candidate-build failure without
inventing a V07 reinspection or independent diagnostic. It requires the closed paid
result, exact failed attempt/trial/source, known-clean baseline native provenance,
unchanged canonical scene/model, and complete cumulative history. A sole-bevel reduction
to 0.001 m is an unverified finite candidate hypothesis, not a success claim. Only
objects with authored zero and evaluated positive degenerate faces may be targeted.
The next bounded S1/M0..2 epoch pays for normal native build/inventory/QA; failures remain
charged. No independent diagnostic call, refund, automatic renewal, or human approval
is inferred. V01 reinspection and diagnostic evidence retains its original meaning.


### Settled exterior candidate rejection (explicit evidence)

`QualityRejectedCandidateBasisV01` is a separate evidence kind, not a native failure
or a successful completion. A V05 successor may bind the exact latest paid V06
candidate, its successful evaluator output, unchanged nonpromotable decision,
regressed paired visual review, `candidate_rejected` result and cancelled state.
Canonical scene/model and all charged history are preserved. The inherited direct
native failure basis and the rejected candidate's actual healthy authored/evaluated
topology must prove the existing armor 1mm correction; this grants no other modifier
change. Exact corrected revision and guarded candidate bytes are bound before
admission and checked again on public author submission. The original silhouette,
comparison, native health and promotion gates do not change.

The finite S1/M2/final-QA1 cap remains 27, with no refund or automatic renewal.
Unresolved material work must still be supported by the exact retained native QA
and unchanged material snapshot. Fresh admission uses current canonical evidence;
already-paid historical intents use exact inherited archives for superseded scene
and ModelingPlan references. No human acceptance or asset-completion claim is implied.


### Completed promotion source succession (no additional execution)

`SuccessPromotionSourceAmendmentV01` is separate from failed-wrapper recovery. It
requires a genuinely completed V05 workflow, successful exact promotion attempt,
matching output snapshots/fingerprint, settled base/promotion decisions, paired
scene/model receipt and healthy native validation. The old source, complete ledger
prefix, native outputs and machine state are archived without rewriting any attempt.
Only the known post-finalization display annotation may differ from the paid state
digest; it is never interpreted as execution or budget authority. Tested new source
is append-only, with zero added role/native allowance and human_approval=false.
Only the three exact native receipt paths and hashes can supersede historical
outputs. No companion means no alias; conflicting success/failure companions fail.
The append operation performs no native work and never replays promotion.


### Exact one-shot evaluated-UV inspection

`EvaluatedUVDiagnosticContractV01` is a separate read-only host contract grounded in
completed paid material QA and actual evaluated UV defects. It binds the original
request, reference, current Blend/SceneSpec/model/material, exact inspected targets,
full predecessor history, tested source and the fixed diagnostic script. No model
save, render, arbitrary script, delivery or automatic retry is authorized. A V08
`inspect_evaluated_uv` decision reserves inventory1/native1 before side effects.
The started receipt is single-use, and failures retain the reservation without refund.
Old epoch role limits are not expanded; the independent charge remains in cumulative
history for the next explicit V05. Successor geometry/material funding stays separate.
The host-only Python API is `reserve_diagnostic` / `run_diagnostic`; no broad CLI,
MCP, agent callback or controller execution capability is added. A completed plan or
fixture test is not actual Blender inspection evidence.

## Exact prebinding source successor

A `PrebindingSourceSuccessorV01` is an explicit create-once host companion after
an existing successful-promotion source amendment. It binds that amendment, the
same activated quality epoch, the exact paid prefix, current paired SceneSpec and
ModelingPlan, immutable QA correction and source tests, and exactly five original
material workflow files (request, plan, routing, epoch input and revision intent).
The host API `append_prebinding_source_successor` rejects an existing reservation,
binding, state, attempt, completion, gate or any additional workflow artifact at
initial admission. It verifies source tests against the actual runtime digest.
It creates no decision, state, native execution, role allowance or budget.

The historical correction remains immutable. Historical source succession is
accepted only through the validated original promotion amendment and the explicit
new successor; source tests alone are never authority. The original paid prefix
keeps its original source. Later decisions use the successor source and still
pass the original epoch limits and reservation checks. Immutable checkpoint bytes
are archived and checked on every read, including future history snapshots.
Simultaneous later material checkpoint repairs are rejected rather than guessed.
Exact publication retry returns the same companion; altered payload or runtime
fails closed. Separate public unbound-plan recovery reuses the same preserved
workflow and charges its first reservation through the existing binding path.
