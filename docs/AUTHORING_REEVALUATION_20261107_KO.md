# 현재 제작 변경 재평가와 최소 보완 — 2026-11-07

후속 상태: 아래 재평가 종료 후 사용자가 국소 실증 scope를 승인했다. 준비 중 기존 v003 바닥의 실제 삼각형 겹침을 발견해 native 0회에서 중단했다. [승인 후 실증 결과와 검사 범위 누락](ROCK_FRONT_LOCAL_RESULT_20261107_KO.md)을 함께 읽는다. 아래의 승인 대기 표현은 재평가 종료 당시의 상태다.

조사와 최소 변경 계획을 먼저 외부 증거에 고정한 뒤 구현했다. 이 유지 문서에는 실제 수정·검증 결과를 반영했다. 최초 조사 원본은 덮어쓰지 않았다. 규칙·테스트·렌더 수는 품질 성과로 계산하지 않는다.

## 1. 비교 기준과 확인된 개선·퇴행·미입증

실제 기준은 로컬 `Dots`, 최신 commit `d150236be4b060df31cfde0e385905dd7b52b293`(2026-11-01, “사각화 적용”)과 작업 시작 시 트리다. staged 123개, `docs/README.md`의 기존 unstaged 한 줄, untracked 문서 두 개를 확인했다. 비교 시작 runtime은 `f0561a99c7273e2ea96a8020ef195605e8c46e890633f7edd3797dad9b1568d9`다. 관련 Blender/Python/uv 프로세스는 발견되지 않았다. 실제 서버 main과 저장된 `origin/main`은 모두 `634de794d7694457b5e6a5bfd4a24ea75f1bc4b6`이며 로컬 HEAD가 3 commit 앞선다. 서버를 fetch하거나 branch/index를 되돌리지 않았다.

시작 diff·소스 snapshot·파일별 해시를 `E:\CodexValidation\bag-authoring-reeval-20261107-run01\evidence`의 `entry.json`, `staged.patch`, `unstaged.patch`, `head-to-worktree.patch`, `entry-worktree.zip`, `head-source.zip`에 보존했다. 기존 Rock 440개 파일의 해시도 기록했다. 이전 문서에 적힌 개수나 결과를 현재 상태로 가정하지 않았다.

**핵심 결론:** 최신 commit에 이미 polygon_shell, 삼각형 검사 표현 분리, MeshPayload 0.2와 사각형 통계가 있었다. 현재 변경의 중심은 새 모델링 알고리즘이 아니라 제작 권한·수정 경로·시각 검토·실행 관리다. 잘못된 후보를 찾고 보존하는 효과는 확인됐다. 기존 방식보다 전반적으로 더 좋은 모델을 더 적은 비용에 만든다는 주장은 아직 입증되지 않았다.

### 실제 파이프라인과 역할

```mermaid
flowchart TD
 A[사용자 요청·reference] --> B[Codex 관찰·카메라·추정 치수]
 B --> C[ModelingPlan·SceneSpec·형상 데이터 저작]
 C --> D[Host 범위·해시·입력 검사]
 D --> E[Blender build·inventory·메시 검사]
 E --> F[실제 렌더와 Codex 시각 finding]
 F --> G{수정 또는 후보 채택}
 G -->|구조·국소·재질 수정| C
 G -->|개선·무회귀·정확한 권한| H[Host atomic promotion·실패 시 rollback]
 H --> I[현재 canonical 최종 QA]
 I --> J[결과·미달 항목 제시]
 J --> K[납품 준비에 대한 사용자 결정]
```

| 단계 | 실제 입력·출력 / 담당 | 수정 시 돌아갈 위치 |
|---|---|---|
| 요청·reference | 사용자가 목적과 이미지를 제공. host가 immutable input과 scope를 연결 | reference 변경은 기존 요청의 조용한 교체로 처리하지 않음 |
| 관찰·카메라·치수 | 기본/OpenCV 분석은 bbox·edge·색 등의 진단. Codex가 관찰과 보이지 않는 면의 가정을 구분 | 카메라 가정 문제는 같은 조건 비교와 구분하여 보완 |
| 형상 가설·저작 | Codex가 semantic 구성, 실제 단면, 정점·면 또는 recipe를 작성. host가 좋은 형상을 자동 발명하지 않음 | 목표 결함의 위치·방향·깊이에 해당하는 저작 데이터 |
| build·검사 | 공유 builder를 Blender가 실행. host가 provenance·닫힘·winding·퇴화·assembly 등을 검사 | 메시 결함은 해당 후보 보완, 무결성 문제는 차단 |
| 재질 | 필요한 경우 MaterialPlan·ShaderRecipe·Texture와 closure를 V0.5 경로로 작성·검증. 단순 SceneSpec 재질도 가능 | 색·거칠기·마모는 재질 경로, 구조 부족은 형상 경로 |
| 렌더·검토 | V0.6의 정확한 7-pass와 부가 진단. host 점수와 Codex의 실제 이미지 finding은 별개 | 구조·국소·재질·카메라 원인에 맞는 수정 |
| 후보 비교·채택 | Standard candidate-review는 분리된 기준/후보를 생성·비교. 정책은 실제 개선·무회귀와 정확한 source를 요구 | 회귀 후보는 보존하고 최선 canonical 유지 |
| 최종 QA·사용자 결정 | 현재 canonical을 검증한 뒤 납품 범위를 제시. 자동 판단은 인간 수용이 아님 | 미달이면 허용된 수정, 권한·실제 자원이 없으면 종료 |

Standard와 AQ는 builder·재질·QA·promotion/rollback을 공유한다. AQ는 controller 할당, 단계 정책, 추가 예산·재개 관리를 덧붙이는 opt-in 경로다. `improvement_first_v1`은 새 제작 요청에서 QA까지 routine 승인을 host 판단으로 대체한다. 과거 companion 없는 작업은 legacy 의미를 유지한다. 사용자 beauty·package·Activation 판정 및 납품 준비 결정은 여전히 별도다.

현재 `improvement_first_v1`의 compact candidate-review는 **양쪽 build/inspect/validate 후 7-pass 두 세트와 진단 8장을 모두 만들고 나서** 시각 검토를 받는다. legacy 비교의 구조 검사는 별도 분기다. public `render_preview(job_id)`는 canonical blend를 대상으로 하므로, 이를 호출하면 격리 후보의 저비용 preview가 된다고 설명해서는 안 된다. 이 실제 순서가 낭비 분석의 핵심이다.

### 변경을 사용자 가치로 분류

| 주요 변경 | 출발 문제 / 이전→현재 | 효과와 근거 | 비용·부작용·권고 |
|---|---|---|---|
| guarded custom-mesh 후보 교체 | HEAD candidate-review의 제한된 값 수정에서, 새 funded 저작의 geometry path 교체로 확장 | v003·v004 실제 후보 평가 가능. 새 builder 자체의 효과는 아님 | 원본 보존·atomic 채택 경로와 함께 유지 |
| source-bound 시각 finding·미채택 | 기술 검사·높은 점수가 구조 충족으로 오인됨 | v004는 메시가 유효해도 주/독립 검토에서 회귀로 거절 | 평가 효과 확인. 좋은 후보 작성 능력과 혼동하지 않음 |
| QA 입력 preflight | 관찰 bbox/역할/mask 누락을 비싼 실행 뒤 발견 | 기존 의미의 검사를 build/render 전으로 이동 | 가치 높은 조기 검출. 관찰을 자동 생성하거나 새 절대 시각 기준을 넣지 않음 |
| QA 재질 모드 bridge | geometry-only의 scene_spec_only와 QA의 current provenance 불일치 | 구조 검사를 유지하면서 QA 전에 current build 연결 | 실패 감소, 대신 build/inspect/validate 3 native 추가. 정확한 재질 격리 필요성을 없애지 않고 비용 명시 |
| 시도·전략·예약/재개 보완 | metadata 재검토를 형상 정체로 계산, 구조 switch를 재질에 할당, 마지막 예약을 소비 상한으로 차단 | 이 오류들의 회귀 fixture와 제한된 실제 경로 확인 | 첫 정책 도입의 회귀를 수리한 효과이며 HEAD보다 형상이 좋아졌다는 증거는 아님 |
| mandate·결정·funding·continuation | 반복 exact 질문을 줄이면서 유한 실행·source 보존 | routine 단계 자동화와 실제 같은-job 연결은 작동 | 관리 코드·schema·재검증·소스 변경 중단 부담이 큼. 범용 확장과 새 계약은 보류 |
| reference validation·PDF | 서로 다른 기술/시각/인간 결과를 같은 통과로 표현 | 미달 항목·source·검토 자료를 분리할 수 있음 | 보존·설명 기능. 실제 형상 평가의 대체물로 쓰지 않음 |
| 실험 recipe·검증 scripts | Wood/Rock/Cloth를 실제 저작해 검증하려 함 | Wood는 단면 부분 개선과 남은 중대 finding, Rock v003 부분 개선·v004 회귀 | 일반 자산 생성 성능 개선은 미입증. 실험 결과를 제품 기본 능력으로 표시하지 않음 |
| 테스트·문서·생성 schema/목록·백업 | 호환성·보존·재현 필요 | 특정 경계 동작과 결과를 추적 가능 | 유지비 증가. 개수로 품질을 정당화하지 않고 확인된 실패에 검사를 한정 |

중복처럼 보이는 기록 중 request/mandate/decision/attempt/receipt는 서로 권한·예약·실행·결과를 구분한다. 이를 일괄 합치면 과거 의미가 바뀐다. 반면 비용 표의 hard-coded 복제와 한 번의 상태 조회에서 여러 원본을 반복 검증하는 구조는 부담이다. 이번에는 무결성 cache나 원장 재설계를 추가하지 않고, 실제 오판 분기만 수정한다.

원래 Standard의 제작 기능은 대체로 유지되지만, 새 기본 정책에 도입된 상태 분기는 별도의 회귀 위험이다. 현재 원본 로그에서 **회귀·승격 불가 후보를 legacy 사용자 승인 대기로 안내하는 문제**가 확인됐다. 별도 branch 재현에서는 **구조 수정 상한이 찼다는 이유로 잔여 QA 실행까지 차단**하고, **전략 전환 여유가 없어도 일반 수정이 가능한 경우를 불가능으로 표시**하는 문제도 확인했다. 승인 완화 개념 자체가 나쁜 형상을 만들었다는 결론은 성립하지 않는다.

HEAD 대 현재 트리를 같은 reference·카메라·예산으로 실제 제작 비교한 자료는 없다. 일반 생성 성공률·총 수정 시간·사용자 만족도 우월성은 **미입증**이다. 지난 한 회차에서는 실제 Rock native 11회보다 격리 host 검증 53회(+호환성 1회)가 컸다. 이는 비용 배분 사실이지 품질 성과가 아니다.

## 2. Rock 실패의 직접 원인과 기여 요인

reference는 `item_rock.png`, SHA-256 `796b8b8ffdc14c9420db139cde50eaffcd5ffd3472fba1464bf14c567de8000d`다. v003 canonical은 `b087d065…`, v004 후보는 `6c1c9e39…`다. 실제 beauty·silhouette·중립 뷰와 생성 데이터, decision·review·원장을 대조했다.

| 원인 층 | 확인된 사실 / 판단 |
|---|---|
| 관찰·가설 | “상면 6개·앞면 3개·왼쪽 2개”라는 수량 설명을 실제 이미지의 파단 끝점·면적·단면 위치에 대응시키지 못함. 개수는 형상 가설이지 참조 재현 조건이 아니었음 |
| 정점·면 저작 | v003의 position(u,v,t) 단면 함수 대신 explicit patch로 실제 표현은 바뀌었음. 그러나 v004 측벽은 전체 upper boundary를 순회해 MIDDLE/BOTTOM으로 **두 띠**를 생성. 국소 앞면 3덩어리를 연결하는 topology는 없음 |
| 앞면 손실 | front MIDDLE의 p0/p1/p2는 y 방향으로 각각 0.015m만 돌출하고 z만 달라짐. 이것은 연속된 한 굴곡을 만들며, 두꺼운 서로 다른 앞면 부피를 만들지 못함. 선반을 없애면서 필요한 층상 덩어리까지 제거 |
| 긴 직선 홈 | 상면 내부 anchor가 a,b 두 개뿐이고 p0→a→p4의 방향 차이는 약 1.9°. 나머지 긴 사선과 비슷한 얕은 경사, 모든 공유 경계의 3.5% inset이 규칙적인 길쭉한 riser를 만듦. 전략 명칭만이 아니라 실제 데이터를 보아도 국소 파단 목표에 미달 |
| 보존 실패 | 전체 mesh를 1002정점/1012면에서 57정점/57면으로 교체. 실제 높이 약 9.6% 감소·깊이 약 9.9% 증가. nominal size를 그대로 둔 것만으로 실제 외곽·단면·좋은 부피를 보존한 것은 아님 |
| builder·Blender | recipe와 MeshPayload의 면 배열이 같고 좌표 차이는 float 변환 약 3e−8 이하. 5.0.1 build/검사가 작성 데이터를 충실히 구현. 이번 나쁜 모양의 builder 결함 증거 없음 |
| 비교 조건 | actual camera/light inventory와 색 관리·640×640 조건이 동일. 부가 진단은 자동 framing이라 엄밀한 같은 framing 비교로 쓰지 않음 |
| QA·시각 검토 | v004 회귀를 최종 검토에서 찾고 미채택한 것은 성공. 그러나 비싼 paired QA 전에 거친 patch 배치를 검토하는 중간 단계가 없어 실패 후보에 전체 비용을 쓴 점은 비효율 |
| 정책·예산 | 제출 후보의 평가가 끝날 때까지 허용됐음. 예산 부족이 v004를 나쁘게 만든 직접 원인은 아님. 마지막 1회 미달 종료는 승인 조건대로였으나, 미채택 후 승인 대기·수동 종결 부담은 별도 host 결함 |

v003의 사각형 비율은 면 수 97.63%·면적 99.35%, v004는 92.98%·99.80%였다. 둘 다 닫힘·winding·퇴화 검사를 통과한다. 전체 signed volume은 오히려 0.345679→0.358175m³로 약 3.61% 증가했다. 문제는 “총 부피가 부족하다”가 아니라 **부피가 필요한 위치에 없고 단면·파단 배치가 달라진 것**이다. 높은 quad 비율이나 총 부피 수치로 이 문제를 대신 판정하면 안 된다.

직접 확인한 원본: [reference](E:/Playground/References/item_rock.png), [보존한 v003 beauty](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/qa/candidate_reviews/cr-190904z-67fabf3d/baseline/qa/passes/beauty.png), [미채택 v004 beauty](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/qa/candidate_reviews/cr-190904z-67fabf3d/candidate/qa/passes/beauty.png), [기존 비교 PDF](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/qa/candidate_reviews/cr-190904z-67fabf3d/candidate_review_report.pdf). PDF와 점수는 원본 이미지·machine evidence의 보조다.

좌표·face 연결·원본 해시를 포함한 [독립 형상 원인 조사](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/rock_audit/ROCK_CAUSE_AUDIT_KO.md)와 [변경 가치 조사](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/audit-change-value/VALUE_AUDIT_KO.md)를 함께 보존했다.

## 3. 구현 전 최소 변경 계획

승인 완화 수준을 유지하며 다음만 고친다. 새 계약·schema·builder·원장·public tool을 기본 해법으로 추가하지 않는다.

1. **확인된 미채택의 정상 종결:** 새 프로필의 명시적인 current visual-reading 완료/진행 경계에서 exact decision·review를 검증하고, 회귀·미개선 후보의 현재 예약을 `candidate_rejected`로 닫으며 기존 취소 상태로 남은 승격 단계를 취소한다. 읽기 전용 조회나 과거 terminal에는 쓰지 않는다. 무결성·권한 실패를 보통 품질 거절로 바꾸지 않는다. routine correction에 필요 없는 사용자 승인을 안내하지 않는다.
2. **수정 상한과 최종 QA 분리:** 현재 source를 실제로 채택한 정확한 promotion과 아직 남은 QA/native 비용이 있을 때만 정상 Standard의 마지막 QA를 허용한다. 새 형상 수정·납품·미채택 후보 QA를 허용하는 예외로 넓히지 않는다. 기존 continuation 전용 경계와 과거 요청은 유지한다.
3. **실행 가능 상태 표시 수정:** 일반 구조 수정과 전략 전환이 필요한 수정을 구분한다. 전환을 다 썼다는 이유만으로 정상 같은 전략 수정의 비용 여유까지 없다고 표시하지 않는다. 상태 표시는 실행 권한을 새로 만들지 않는다.
4. **저작 지침의 구체화:** 새 funded custom-mesh 경로에 남은 legacy 설명을 바로잡고, 기존 ModelingPlan/RevisionIntent/관찰 필드에 참조 위치→형상 가설→변경 위치→보존 영역→확인 뷰를 적도록 안내한다. 새로운 승인 문서나 자동 hard quality threshold를 만들지 않는다. “메시 유효·면 개수”와 “해결한 실제 결함”은 따로 기록한다.

수정 전에 작은 fixture로 잘못된 분기를 재현하고 focused 검사부터 수행한다. 실제 Blender 검증은 작은 격리 fixture에서 정상 마지막 수정→최종 QA와 실제 미채택→종결을 확인하며, 각 최초 1회·구체적인 코드 실패 수정 후 1회까지로 제한한다. 실행할 실제 계획의 native 비용을 먼저 기록하고, fixture 합계 상한은 48회로 둔다. 자산 제작 소비와 섞지 않는다. 공통 상태 전이를 바꾸므로 전체 관련 회귀는 변경 후 한 번 수행하고 기존 Windows 실패와 새 실패를 구분한다.

### 실제 구현과 검증 중 교정

위 첫 계획은 외부 `INVESTIGATION_BEFORE_IMPLEMENTATION_KO.md`에 원본 해시와 함께 보존했다. 실제 공통 수정은 `authoring_policy/service.py`, `authoring_policy/workflow.py`, `orchestration/service.py` 세 파일이다. 새 계약·schema·CLI/MCP 도구·builder·실행 권한은 추가하지 않았다.

- 현재 visual-reading 완료·명시적 resume/cancel 경계에서만 미채택을 기존 결과/취소 상태로 종결한다. 결과 게시 뒤 상태 게시 전에 중단돼도 동일 결과를 사용하며 비용을 돌려주지 않는다. 과거 상태 조회는 읽기 전용이다.
- 정상 승격의 최종 QA는 완료 workflow, 현재 source, 원장, 기존 promotion receipt와 그 완료 단계에 기록된 파일 해시, blend/inventory/validation, build dependency를 확인한다. 새 수정이나 이미 예약한 QA에 이 권한을 재사용하지 않는다.
- 같은 전략의 정상 수정에 쓸 수 있는 비용과, 전략 전환이 필요한 수정의 비용을 구분한다. positive 검토 직후 안내도 사용자 승인 대신 같은 workflow의 host 검증 재개를 가리킨다. legacy·납품 경계는 유지한다.
- 기존 저작 설명에 남은 custom-mesh 금지 안내를 실제 funded 경로와 맞추고, [관찰·저작·보존 지침](shape_authoring_review.md)을 추가했다. 전략명·면 수 대신 실제 변경 영역과 보존할 부피를 설명하도록 했다.

검증 과정에서 **이번에 작성한 검사와 fixture의 오류도 발견했다.** 첫 native 실행은 fixture가 relative-path API에 절대경로를 넣어 4회 뒤 중단됐다. 두 번째는 승격까지 성공했지만 새 최종 QA guard가 기존 host의 `result_sha256`을 잘못 해석해 17회 뒤 중단됐다. 기존 writer는 성공 결과에 canonical SceneSpec 해시를 기록한다. 이를 receipt 파일 해시로 기대한 새 guard와 단위 fixture를 바로잡았으며, 기존 영수증 의미를 바꾸지 않았다. 이는 원래 프로젝트의 추가 결함으로 세지 않는다.

이 구체적 실패 때문에 **코드 검증에 한해서** 최초 계획의 48회를 53회로 조정했다(4 + 17 + 수정 후 성공 18 + 거절 최초 14). 기존 두 실행은 환급하거나 덮어쓰지 않는다. 최종 두 경로 뒤에는 추가 native 재시도를 하지 않는다. 자산 후보·자산 예산 증액과는 별개이며 새 Rock 실행은 여전히 승인 전 0회다.

거절 경로의 실제 14회 실행에서는 비교와 `candidate_rejected` 결과 기록까지 진행했지만, 이번에 추가한 helper가 datetime 필드에 문자열을 넣어 latest pointer 게시에 실패했다. 이를 `datetime.now(UTC)`와 기존 idempotent 상태 게시 호출로 고쳤다. helper만 확인한 검사가 놓친 문제이므로 실제 공개 workflow의 complete/resume/cancel·crash/replay 경로 검사로 보완했다. 최종 코드에서 이 검사는 통과했으며, 추가 Blender 실행은 하지 않았다. 실패한 native 회차를 성공으로 재분류하지 않는다. [실패·교정 원본](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/host-audit/STATE_PUBLICATION_CORRECTION_KO.md).

## 4. 이번에 바꾸지 않는 것과 제작 방식 보완

- polygon_shell과 Blender의 일반 메시 builder는 이번 실패에서 결함이 확인되지 않았으므로 바꾸지 않는다.
- 승인 정책을 legacy 수준으로 다시 강화하지 않는다. 자동 시각 검토를 인간 수용으로 바꾸지도 않는다.
- source/reference/hash·CAS·rollback·납품 경계를 약화하지 않는다. 과거 회차·원장·증거는 읽기 전용으로 유지한다.
- continuation을 여러 번 증액하는 새 부모 계약이나 자동 source 재연결을 만들지 않는다.
- 기존 candidate-review를 새 제작 파이프라인으로 분할하는 기능은 바로 추가하지 않는다. 저비용 checkpoint의 가치부터 좁은 실증으로 확인한다. 현재 public preview는 canonical 대상이라는 제약을 숨기지 않는다.
- 현재 후보 채택에는 direct score 증가와 silhouette 비회귀 조건도 남아 있다. 시각 검토는 수치 통과를 거부할 수 있지만 수치 미달을 덮어써 채택할 수 없다. 이번 v004는 수치와 실제 형태가 함께 나빠졌으므로 이 제한이 오거절의 직접 원인이었다는 증거는 없다. 이번에는 점수 조건을 완화하지 않았다. 앞으로 국소 형태는 개선됐으나 점수가 정체한다면 후보·불일치를 보존하고 멈추며, 점수 조작이나 임의 promotion으로 해결하지 않는다.
- global 실행 source hash와 기존 mandate의 결합은 소스 변경마다 검증·연결 비용을 만든다. 코드 안정화 후 자산을 만드는 순서를 지키되, 이번에 자동 재연결·cache·추가 원장을 만들지 않았다.

저작 순서는 다음과 같이 바꾼다. reference의 앞면 주요 덩어리·상면 파단이 **어디에 있고 어디서 끝나는지** 이미지 위치와 기준 mesh 영역으로 먼저 대응시킨다. 보이지 않는 면·깊이는 가정으로 명시한다. v003의 좋은 외곽·기본 높이·모서리와 비대상 영역은 재사용하고, 긴 선반의 일부 연결부를 국소 파단으로 끊는 변경부터 검토한다. “전략 전환”은 이름 변경이 아니라 경계 연결·단면·정점 배치가 이전과 어떻게 다른지로 설명한다.

제출 전 pure-data 검사에서는 실제 world extent, 고정 카메라 투영, 단면과 수정 영역, 참조 경계 대응을 확인한다. 이런 검사는 메시의 건전성과 회귀 위험을 찾는 보조이며 시각 성공의 증거가 아니다. 격리 후보 preview에는 기존 host가 검증하는 source·권한·예약·실행 경로가 필요하다. 고정 renderer가 있다는 이유만으로 내부 함수를 직접 호출해 정책 회계를 우회하지 않는다. 지원하는 preview 경로가 있을 때만 실제 이미지를 먼저 보고, 주요 부피·단면이 이미 틀렸으면 full QA로 넘어가지 않는다. preview native/이미지도 실제 비용에 포함한다. 최종 채택은 여전히 기존 paired QA·실제 finding·atomic promotion 경로를 사용한다.

## 5. 기술 검증과 실제 시각 결과

최종 실행 소스는 `9d83b3ac6be7fcaa9e8a50ac8020033afad0e8782c5f4211d779611616e532b4`다. commit을 새로 만들지 않고 `final-runtime-source.zip`과 파일별 해시를 보존했다. 이 runtime 식별자는 문서와 테스트를 포함한 전체 archive 해시와 별개다.

| 검증 | 실제 결과와 한계 |
|---|---|
| focused 정책·상태 회귀 | 관련 142개 통과·native opt-in 1개 건너뜀. 마지막 상태 게시 교정 후 guard 18개와 실제 공개 workflow 경로 6개 통과. native 부분만 fixture로 대체한 공개 경로 검증이며 실제 Rock 렌더가 아님 |
| 전체 pytest | 최종 소스에서 수집한 **5,282개를 누락·중복 없이 실행: 5,083 통과 / 174 건너뜀 / 25 실패**. 네 독립 임시 루트로 파일별 분할했고 모든 원래 node ID를 대조. 실행 전후 runtime 동일 |
| 25개 실패 분류 | 이전 회차와 정확한 test node·Windows 오류 코드·해당 테스트 파일 bytes를 비교. 모두 기존 WinError 1314/5/32의 권한·열린 파일 문제, 새 실패 0. 전체 무조건 통과로 표기하지 않음 |
| Blender 5.0.1 정상 수정→승격→최종 QA | `891f2440…`에서 실제 18 native 호출 성공. 중복 QA 차단과 반복 완료/재개 시 추가 호출 없음 확인 |
| 실제 미채택→종결 | 같은 `891f2440…`에서 14회 뒤 상태 게시 오류. 최종 `9d83b3ac…`는 datetime·latest 게시만 교정했고 공개 경로 회귀로 검증. **최종 소스의 양쪽 native end-to-end를 모두 다시 통과했다고 주장하지 않음** |
| Blender 호환성 | 앞선 `15bcef7f…` 고정 검증본에서 GLB/FBX/OBJ 실제 검사 1회 통과. 이후 바뀐 것은 host 정책·상태 게시이며 builder/export 코드가 아님. 최종 runtime으로 재실행한 결과로 표시하지 않음 |
| public surface | 468개 생성 model schema 비교와 기존 public surface 476개 파일 동일 확인. 이번 수정에서 CLI/MCP·registry·allowlist·schema 추가 없음 |
| 기타 | frozen dev+vision 의존성 확인, ruff·doctor·192 invariant·repository summary·Git whitespace 통과. 관련 V0.6–V0.9/Standard/AQ 검사를 전체 suite에 포함. AQ 계약·Activation 계약 검사는 통과했으나 캠페인 실행/Activation 수용은 아님 |

중간 소스에서 시작한 첫 전체 검사는 상태 게시 오류 발견으로 중단했고, 통과 결과로 쓰지 않았다. 수정 후 전체를 한 번 완주했다. 원본 로그와 중단 이유도 보존했다. [전체 범위 대조](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/full-regression-03/coverage.json), [실패 분류](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/full-regression-03/pytest-full-classification.json), [실제 native 소비와 소스별 결과](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/native-verification-summary.json).

이를 묶은 [최종 코드 검증 기록](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/FINAL_CODE_VALIDATION.json)의 SHA-256은 `93f51e757c1f29bdd1bf32f360bfb7e20c7ff70399496988befe88fced1560ba`다. 이 기록은 실행 권한이나 품질 수용이 아니다. [최종 독립 소스 검토](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/host-audit/FINAL_RUNTIME_REVIEW_KO.md)에는 정상 복구 경계와 기존 cancelled/reconcile 표시의 남은 한계도 구분했다.

**실제 자산 시각 결과는 추가되지 않았다.** 기존 reference·v003·v004를 다시 읽어 원인을 분석했으며, 새 Rock 후보/렌더는 0회다. v003은 보존된 최선 후보지만 참조 형태 전체 충족 상태가 아니다. 이번 host fixture의 성공을 Rock 품질 개선, 사람의 beauty·package·Activation 수용으로 계산하지 않는다.

## 6. 소비·승인 부담과 추가 자산 실증 경계

기존 같은 Rock job의 후보 4개·구조 수정 3회·전환 1회, 누적 예약 native67/QA8/진단30, 실제 native47/QA7/진단30을 보존한다. v004 회차만 실제 native11/QA2/진단8이며 promotion은 0이었다. 이전 별도 요청의 Rock7·Cloth4·Wood7 후보도 지우거나 환급하지 않는다.

이 조사와 코드 수리는 새 자산 제작 권한을 만들지 않는다. 종료된 Rock과 한 번 소비한 continuation은 다시 열지 않는다. 코드 수정 후 추가 실증이 필요하면 고정 소스, 기존 reference·v003, 한 수정 가설, 후보·preview·paired QA·후속 QA·promotion/rollback의 실제 완결 비용, 기존 소비와 추가 비용, 종료 조건을 하나의 구체적 실행안으로 준비해 **한 번 질문**한다. 먼저 현재 public host가 그 범위·권한·소비를 표현할 수 있는지 확인한다. 불가능하면 실행 가능한 승인안인 것처럼 제시하지 않는다. 승인 전 후보·렌더·수정 실행은 0회다. 같은 승인 범위의 단계마다 다시 질문하지 않는다.

이번 코드 검증은 실제 fixture native 53회, 호환성 1회로 **총 54회**다. fixture 원장의 예약 합계는 65회로 실제 53회와 다르다. 실패한 실행도 포함했고 비용을 환급하지 않았다. 새 Rock 제작 소비는 0이다. 이 검증 비용 역시 실제 모델 제작보다 실행 관리에 많은 비용이 들어간 사례이며, 테스트 수를 이득으로 내세울 수 없다.

추가 실증안은 기존 v003 앞면 두 연결부의 30정점만 조정하고 다른 972정점·모든 face·UV·상면·카메라·조명·재질을 보존하는 한 회차다. 현재 host가 지원하지 않는 저비용 격리 preview는 예산에서 빼고 실행하는 방식으로 우회하지 않는다. 새 권한이 필요하며 기존 Rock을 재개하지 않는다. 새 격리 job의 기준 재현 1개와 구조 수정 1개를 모두 계상한다. native 예약 22회(정상 경로 실제 19회, 미채택 경로 실제 15회), QA 4세트·진단 8장·materialize 1회·build/inventory 각 5회·promotion 최대 1회다. 추가 수정·재시도·전략 전환·다른 자산·납품은 0이다. 과거 예약 67회에 이 상한을 더하면 89회이며, 과거 실제 47회와 이번 추가 실제 사용은 별도 누적으로 보고한다. 미래 승인 문서는 기술·시각 완료나 인간 수용을 선기록하지 않는다.

검토할 [정확한 실행안과 중단 조건](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/rock_audit/ROCK_FRONT_SCOPE_REVIEW_KO.md), [승인 대상 JSON](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/rock_audit/rock-front-local-scope-20261107.json)의 SHA-256은 `ea66df744a6f7c3c0ef6ded31ef8150454a14f2e6ebc66f61104f1c37924a6b1`이다. 전체 QA 4세트는 기준 canonical 1 + paired 기준/후보 2 + 채택 시 최종 canonical 1이다. 실제 host 계획과 현재 비용 표를 대조했다. 승인 대기 상태이며 미래 job·mandate·후보는 아직 만들지 않았다.

## 7. 완료 여부와 재개 위치

조사·최소 구현·회귀 검증을 마쳤다. 확인된 효과는 정상 수정 가능 상태를 잘못 막거나, 미채택 후보를 불필요한 사용자 승인 대기로 남기거나, 마지막 수정 뒤 최종 QA를 막는 분기를 줄인 것이다. 최신 commit보다 일반 모델 제작 품질·시간·성공률이 우월하다는 실증은 아직 없다. 기술 수리가 실제 Rock 개선 성공을 뜻하지 않는다.

권고는 새 공통 프레임워크 개발이나 전체 재시작이 아니라, 보존된 v003의 제한된 영역을 고쳐 **좋은 부분을 보존하는 저작 방식 자체**를 한 번 확인하는 것이다. 추가 실행은 완성 보장이 아니라 구체적 가설 검증이다. 별도 사용자 결정을 받기 전에는 멈춰 있으며, 미승인 시 이 코드·조사 결과에서 종료한다. 승인되더라도 Cloth·다른 자산·납품으로 확장하지 않는다. 형태 미달·회귀·수치/시각 판정 불일치·기술 복구 또는 예산 한계이면 최선 결과와 원인을 보존하고 종료한다.

작업 임시 루트는 `E:\CodexTemp\ar071`, 증거 루트는 `E:\CodexValidation\bag-authoring-reeval-20261107-run01\evidence`다. 이번 코드 검증에 쓰인 복제본·pytest 임시 workspace·전용 cache 중 정확한 소유권·프로세스·파일 해시를 확인한 **2,611개 경로, 81,871개 파일, 1,464,911,414바이트(약 1.46GB / 1.364GiB)**를 삭제했다. 볼륨 여유 공간은 실행 전후 1,601,716,224바이트(약 1.60GB) 증가했으며, 파일 할당 단위와 다른 프로세스의 쓰기 영향을 포함할 수 있으므로 논리 파일 용량과 구분한다.

링크가 있는 보안 검사 fixture 9개는 따라가지 않고 보존했다. 남은 일반 파일은 144개·456,838바이트와 링크 9개다. 이는 새 Rock 실행 자료가 아니며, 불확실한 링크를 일괄 삭제하지 않는 정리 규칙에 따른 예외다. 프로젝트의 기존 공유 cache와 다른 작업 자료는 건드리지 않았다.

네 실제 Blender fixture의 원본 510개는 `native-fixtures-preserved.zip`과 파일별 원래 위치·해시 manifest로 대조 후 보존했다. 실패 재현, 성공 경로, 소스별 검증 범위를 다시 확인하기 위한 자료다. 실제 명령·핵심 로그·전체 XML/환경 실패 분류·최초/최종 소스와 diff·원본 Rock 해시도 evidence에 유지한다. 과거 receipt의 임시 절대경로는 바꾸지 않았으며 보존 manifest로 원본 위치와 archive member를 찾는다. 복원 시 새 외부 경로에 추출하며 원래 작업을 자동 덮어쓰지 않는다.

[정리 exact 목록](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/audit-change-value/retention/cleanup-fixture-roots-plan.json), [실제 삭제 영수증](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/audit-change-value/retention/cleanup-receipt-20261107T041715735Z-1809e730715c45b5936ad31ff70be4a8.json), [볼륨 관측](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/cleanup-volume-observation.json)을 남겼다. commit·push·전체 rollback·과거 evidence migration은 수행하지 않았다. 기존 staged 변경과 사용자 문서의 unstaged/untracked 상태를 보존하며, 이번 파일의 index 반영은 저장소 목록 생성기의 추적 파일 검증을 위한 것이고 commit은 아니다.

[정리 후 독립 검증](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/audit-change-value/retention/cleanup-final-verification.json)에서 삭제 대상 전부 부재, 보존 파일 144개의 해시·링크 9개의 대상 문자열·필수 보존본 해시 불변을 확인했다. 추가 unknown 항목과 읽기 오류는 없었다.
