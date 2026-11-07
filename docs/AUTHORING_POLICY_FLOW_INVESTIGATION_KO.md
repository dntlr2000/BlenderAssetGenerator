# 새 제작 정책 흐름 조사와 최소 보완안

2026-11-06. 요청 범위는 조사다. 공통 소스 수정, 자산 실행, 예산 변경, commit/push를 하지 않았다. 기존 보고서·workflow·receipt를 덮어쓰지 않았다.

## 결론

`improvement_first_v1`의 취지인 “유한 예산 안에서 제작과 수정을 진행하고 납품 전에 사용자 결정을 받는다”는 유지할 수 있다. 이번 실패는 더 많은 후보가 필요하다는 증거가 아니다. **QA 선행조건, build와 QA의 재질 모드, 정체 판별, 전략 전환 예약, 현재 작업 상태를 연결하는 구현에 문제가 있다.** 이 연결을 먼저 좁게 보완하는 편이 합리적이다.

정책을 고쳐도 Rock의 규칙적인 파단층이나 Cloth의 딱딱한 접힘이 자동으로 좋아지지는 않는다. 정상적인 수정·비교 경로 복구와 실제 형상 개선은 별도 완료 조건이다.

## 조사 기준과 읽기 전용 확인

- branch `Dots`, HEAD `d150236be4b060df31cfde0e385905dd7b52b293`.
- 정책 구현은 아직 작업 트리의 staged 변경에 포함된다. HEAD만을 새 정책 전체의 소스라고 부르지 않는다. 기존 staged 파일 94개와 앞선 문서 변경을 보존했다.
- 실제 실행 소스 SHA-256: `1f40bf9e706c6a6ec07b6a6441786834255a6738d51eff90196e3ce362cb00fb`.
- 두 job의 352개 파일을 조사 전후 해시로 대조했고 변경이 없었다. 직전 감사에 연결된 SceneSpec·blend·mesh·preview도 일치했다.
- 새 build·render·QA·후보·mandate는 모두 0회다. 기존 전체 테스트를 반복하지 않았다.
- [읽기 전용 조사 기록](E:/CodexValidation/authoring-policy-flow-audit-20261106-run01/evidence/investigation.json).
- [직전 자산 작업 결과](E:/Playground/BlenderAssetGenerator/docs/ROCK_CLOTH_AUTHORING_POLICY_VALIDATION_KO.md).

현재 상태는 두 job 모두 `workflow=waiting_for_agent / material.author`, `authoring_policy=budget_exhausted`다. `next_action`에는 동시에 “Continue within this same job…”가 들어 있다. **자동 terminal 종료가 아니다. 직전에는 Codex가 소진 표시를 보고 더 진행하지 않았다.** 이 조사 기록은 이전 설명을 정확히 보완하며 과거 state 자체를 수정하지 않는다.

## 실제 실패 순서

```mermaid
flowchart TD
    A[새 제작 요청과 유한 예약] --> B[초기 형상·실제 렌더·구조 finding]
    B --> C[수정 후보 v002 생성]
    C --> D[기준 쪽 7-pass 렌더]
    D --> E[관찰 bbox 누락으로 평가 실패]
    E --> F[같은 형상의 관찰 메타데이터 보완]
    F --> G[geometry-only build]
    G --> H[다른 재질 모드를 요구하는 QA에서 실패]
    H --> I[기존 재질 준비 경로 계획]
    I --> J[구조 switch가 재질 계획에 예약됨]
    J --> K[실행 전 소진 표시·Codex 중단]
```

v002의 build·inspect·validate는 완료됐지만 후보 쪽 실제 QA 이미지와 전후 평가는 없다. “두 번의 형상 수정이 정체했다”는 실증이 있는 상태가 아니다.

## 확인된 문제와 최소 수정 방향

### 1. 누락된 관찰 범위를 렌더가 끝난 뒤 발견한다

최초 bbox 누락은 **Codex의 저작 오류**다. `primary_object_only` 평가에 필요한 observed evidence를 넣지 않았다. 한편 host는 이 누락을 값비싼 렌더 이전에 알 수 있는데, 실제로는 기준 7-pass를 만든 뒤 실패했다.

근거: [reference_mask.py:153](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/qa/reference_mask.py:153)의 observed/source/confidence 조건과 [444](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/qa/reference_mask.py:444)의 subject 범위 검사. [qa/service.py:270](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/qa/service.py:270)과 [534](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/qa/service.py:534)는 canonical 및 snapshot 렌더를 먼저 실행한다.

**보완:** SceneSpec/candidate 작성 완료와 QA 실행 직전에 같은 읽기 전용 preflight를 사용한다. primary role, reference binding, observed bbox 또는 유효한 V0.3 subject-extent 경로를 검증한다. 누락은 데이터 보완으로 돌린다. observation을 발명하거나 full_reference로 자동 확대하지 않는다. 기존 실패 비용은 환급하지 않는다.

### 2. 새 정책이 QA를 붙이면서 build의 재질 모드를 맞추지 않는다

[adapt_plan:73](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/authoring_policy/workflow.py:73)은 guarded geometry revision 뒤 canonical QA를 추가한다. 기존 geometry build는 [planner.py:189](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/orchestration/planner.py:189)의 `scene_spec_only`이고, canonical QA는 [blender_artifact_runner.py:139](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/blender_artifact_runner.py:139)의 기본 `current` provenance를 요구한다.

두 job 모두 이 두 모드로 읽기 전용 계산한 해시가 실제 Blender 5.0.1 오류와 일치했다. 다른 항목은 `material_plan_mode`와 그에 따른 `fingerprint`뿐이다. 무결성 검사가 잘못된 연결을 차단한 것이다.

**보완:** 새 정책이 canonical QA를 추가하는 경우, 적합한 current-mode build와 필요한 inspect/validation을 계획에 명시하고 비용을 먼저 계산한다. 이미 올바른 build가 있다면 중복하지 않는다. 현재 MaterialPlan이 부적합하면 bounded material repair로 연결한다.

기존 geometry-only build 전체를 current로 바꾸지 않는다. [test_build_provenance.py:157](E:/Playground/BlenderAssetGenerator/tests/test_build_provenance.py:157)의 “잘못된 downstream 재질 계약과 격리된 geometry build” 계약을 유지해야 한다. provenance 필드 삭제나 stale 검사 무시는 해결책이 아니다. QA에 새 mode를 공개하는 대안은 CLI/MCP·request·receipt 범위를 넓히므로 우선안으로 권하지 않는다.

최초 candidate-review의 isolated build는 기본 current를 사용한다. 최초 실패는 bbox 누락이고, 후속 manual_guarded 실패가 mode 불일치다. 둘을 한 원인으로 합치지 않는다.

### 3. 전체 SceneSpec 해시 변경을 새로운 시각 수정 시도로 센다

[route_findings:351](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/authoring_policy/service.py:351)은 서로 다른 `candidate_sha256`을 두 후보로 판단한다. [validate_review:234](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/authoring_policy/diagnostics.py:234)는 이를 전체 SceneSpec 해시에 묶는다.

이번 두 검토 사이의 변경은 `objects[0].evidence`와 `revision_notes`였다. 형상·카메라·기본 재질은 같고 네 방향 진단의 RGB 픽셀도 동일하다. 그런데 같은 defect/strategy의 두 번째 정체로 집계됐다.

**보완:** 무결성용 전체 해시는 그대로 유지한다. 정체 집계에는 완료된 실제 저작 시도와 형상·외관 내용, 비교 조건을 사용한다. 메타데이터 재검토와 같은 후보의 반복 조회는 새 형상 시도가 아니다. 실제 수정했는데 개선이 없었던 시도는 계속 집계한다. 카메라·조명·mask 등 평가 조건이 달라졌다면 동일 조건 비교인지부터 구분한다. 과거 finding을 수정하거나 과거 사용량을 다시 계산하지 않는다.

### 4. 구조 switch를 재질 계획에 붙이고, 이미 예약한 현재 작업을 소진으로 표시한다

[bind_workflow:254](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/authoring_policy/workflow.py:254)은 material_authoring을 local/material action으로 만들면서 [272](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/authoring_policy/workflow.py:272)에서 구조 finding의 switch 플래그를 그대로 복사한다. Rock 결정 0009, Cloth 결정 0008에 실제로 기록됐다.

이어 [route_findings:365](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/authoring_policy/service.py:365)은 switch 예약 수가 상한에 도달하면, 그 예약을 실행하기도 전에 소진으로 표시한다. 현재 정확히 예약한 작업과 미래의 추가 작업을 구분하지 않는다.

**보완:** 계획이 해결할 결함·전략·대상 소스와 예약을 일치시킨다. 기술적 재질 준비는 구조 전략 전환을 소비하지 않아야 한다. 이미 정확히 예약한 현재 작업의 완료 가능 여부와 추가 예약 가능 여부를 별도로 계산한다. 다른 operation, stale source, 권한 확장에는 적용하지 않는다. 선예약·유한 상한·실패 예약 보존은 유지한다.

### 5. 기술 실패·진행 대기·소진 표시가 섞인다

- [describe_state:451](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/authoring_policy/workflow.py:451)은 수정 필요, 소진, 중단에 같은 계속 진행 문구를 붙인다.
- [service.status:386](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/authoring_policy/service.py:386)은 결과 receipt가 없는 예약을 모두 technical_recovery로 본다. 정상적인 agent 작성 대기도 여기에 포함된다.
- [get_workflow_status:2774](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/orchestration/service.py:2774)는 과거 시각 finding의 route 때문에 현재 failed QA를 technical_recovery로 표시하지 않을 수 있다.

**보완:** 현재 workflow 실행 상태, 현재 예약의 진행 가능성, 다음 수정의 여유, 남은 시각 finding을 별도 정보로 표시한다. 기술 실패가 확인되면 먼저 그 실패를 해결할 수 있는지 판정한다. 소진·완전 중단에 계속 진행 문구를 붙이지 않는다. 표시와 실행 가드가 같은 예약 문맥을 사용하게 한다.

`budget_exhausted`가 모든 native 실행을 막는 guard인 것은 아니다. 새 계획은 bind에서 차단하고, 기존 예약 실행은 [guard_host_step:432](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/authoring_policy/workflow.py:432)에서 별도로 검사한다. **이번 조사로 예산 초과 실행 취약점이 입증됐다고 말하지 않는다.** 새 비용에는 reserve의 상한 검사가 남아 있다.

## 비용과 수정 후 재개의 제약

각 자산의 현재 예약은 다음과 같다. 실제 호출 수와 혼동하지 않는다.

| 항목 | 예약 / 상한 | 산술상 미예약 여유 |
|---|---:|---:|
| 전체 저작 버전 | 4 / 6 | 2 |
| 구조 수정 | 2 / 3 | 1 |
| 국소/재질 수정 | 1 / 2 | 1 |
| 전략 전환 | 1 / 1 | 0 |
| QA | 5 / 7 | 2 |
| 진단/preview | 19 / 28 | 9 |
| native 호출 | 43 / 115 | 72 |

Rock 기술 retry는 1/1, Cloth는 0/1이다. 이 여유는 실행 허가가 아니다. 형상 후보는 실제 2개씩, 정책 버전 예약은 4개씩이다. 실패·미작성 재질 예약도 그대로 남긴다.

소스 변경 후 기존 mandate를 바로 재개할 수 있는지도 별도 제약이다. [load_mandate:192](E:/Playground/BlenderAssetGenerator/src/codex_blender_modeler/authoring_policy/service.py:192)은 고정 소스가 달라지면 차단한다. 현행 authoring 경로에서 명시적인 source 재연결 기능을 찾지 못했다. `previous_consumption`은 기록이며 reserve가 자동으로 합산·차감하는 이전 예산 장치가 아니다.

따라서 “버그를 고치면 지금 job을 즉시 계속할 수 있다”고 약속할 수 없다. 우선 격리된 테스트 자료로 수정 효과를 검증해야 한다. 기존 job의 재개 가능성은 고정 source·소비·권한을 보존하는 지원 경로를 확인한 뒤 판단한다. 새 이름·새 baseline·새 계약으로 예산을 초기화하거나 이 제약을 이유로 공통 프레임워크 개발을 자동 확대하지 않는다.

## 기존 검사가 놓친 부분

1. [test_authoring_policy.py:111](E:/Playground/BlenderAssetGenerator/tests/test_authoring_policy.py:111)은 switch를 예약한 직후 exhaustion이 되는 것을 128행에서 통과 조건으로 둔다. 예약 → 실제 실행 → 완료 → 다음 finding의 연속 동작을 검사하지 않았다.
2. 같은 파일의 [168행](E:/Playground/BlenderAssetGenerator/tests/test_authoring_policy.py:168)은 QA terminal과 gate 구성을 검사하지만 실제 geometry-only build → QA를 수행하지 않는다.
3. [test_authoring_promotion.py:46](E:/Playground/BlenderAssetGenerator/tests/test_authoring_promotion.py:46)의 실제 Blender 검사는 camera candidate-review 경로다. 실제 검사가 없었던 것은 아니지만 이번에 실패한 manual_guarded 경로와 다르다.
4. Wood의 별도 추가 후보 실증과 AQ의 native 검사 역시 새 Standard 작업 전체의 성공 증거로 확대할 수 없다.

추가로 Standard retry의 예약 직후 crash/resume와 결과 receipt 종결은 좁은 테스트가 필요하다. `guard_host_step`이 retry를 예약한 뒤 attempt를 만들고, reserve는 같은 operation의 재예약을 거부한다. 그 사이 crash 시 기존 예약을 재사용하는 경로와 성공 retry receipt 연결이 불명확하다. **이는 코드상 추가 위험이며 이번 Rock·Cloth 중단 원인으로 실증한 항목은 아니다.** 재현 후 필요한 경우에만 수정한다.

## 권장 보완 순서와 완료 기준

1. 기존 중단 자료에서 작은 회귀 fixture를 만들고, preflight가 native 0회로 누락 입력을 잡는지 확인한다. valid bbox, V0.3 extent, full_reference 의미도 보존한다.
2. 새 정책의 guarded geometry → current-mode build → canonical QA를 맞추고 정확한 비용을 사전 예약한다. MaterialPlan 없음·정상·오류 세 경우와 geometry 격리 계약을 확인한다.
3. 실제 시도 기반 정체, 결함 종류에 맞는 switch 예약, 현재 예약 완료와 추가 예약 차단을 함께 수정·검증한다. 기존 비용은 그대로 둔다.
4. 상태 요약과 실제 실행 판단을 맞춘다. 기술 실패가 시각 finding에 가려지지 않는지, 마지막 허용 작업과 crash/resume가 추가 소비 없이 정확히 이어지는지 확인한다.
5. 변경 영향에 맞는 Python 회귀와 Blender 5.0.1의 **실패했던 정확한 경로**를 검증한다. 첫째로 작은 격리 fixture 1개에서 guarded QA 연결을 확인하고, 이어 계획·finding·수정·실제 비교·채택·QA·납품 전 중단까지 연결된 경로를 확인한다. 테스트 통과를 자산 품질 향상으로 세지 않는다.

검증에는 stale/reference 변경, duplicate promotion, rollback, failed reservation 보존, 마지막 수정 예약, pending switch, 메타데이터-only 재검토, wrong-defect 재질 계획, 기술 retry 1회 경계, 기존 schema/CLI/MCP/legacy 해석을 포함한다. 공개 도구·새 실행 권한·전면 정책 재설계는 우선 필요하지 않다. 새 schema 필드가 꼭 필요하다면 과거 자료를 재해석하지 않는 명시적 추가 버전으로만 검토한다.

이 단계의 성공은 **“유효한 현재 예약이 정상 완료되고, 추가 작업·무결성 위반은 정확히 멈추는 것”**이다. 그 후에만 보존된 Rock/Cloth 수정 후보의 실제 렌더와 개선 여부를 평가한다. 완성 후보를 처음부터 다시 만들거나 무조건 예산을 늘리는 계획은 권하지 않는다.

현재 수행한 것은 이 조사까지다. [종료·보존 확인](E:/CodexValidation/authoring-policy-flow-audit-20261106-run01/evidence/closeout.json)에 원본과 임시 경로 확인을 남긴다.
