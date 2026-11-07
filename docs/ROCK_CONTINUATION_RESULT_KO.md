# Rock 마지막 구조 수정과 실행 연결 검증

상태: 공통 코드 검증과 실행 소스 고정을 마쳤으나, Rock v004의 실제 전후 비교는 **시각적 퇴행·미채택**으로 판정됐다. 시각 review를 완료한 뒤 host가 workflow를 `cancelled`로 종료하고 예약 `0011`을 `candidate_rejected`로 닫았으며, 기존 v003을 유지했다. 전체 pytest에는 기존 환경 실패 25개가 남아 있고 새 실패는 없다. 실행 연결 검증 성공과 Rock 형상 개선 실패를 구분하며, Rock 개선 목표를 완료했다고 선언하지 않는다.

## 고정한 범위

- 시작 branch `Dots`, HEAD `d150236be4b060df31cfde0e385905dd7b52b293`; 기존 staged 113개와 unstaged/untracked 문서를 보존한다. commit/push는 하지 않는다.
- 원래 실행 소스 `0bd96b25153b5d05a34b6e347471eac70f398ad00b05ab3b4403c47b0e88b914`와 v003 SceneSpec `b087d065a07d0f3a1078b817a6b3410250cdb3036573b7f7a8547127fece58e5`를 이전 기준으로 보존한다.
- 같은 `flow_rock_20261106` 작업의 마지막 구조 수정 1개와 전략 전환 1회만 진행한다. Cloth/다른 자산, 납품·export·package·clean import는 제외한다.
- 작업 증거: `E:\CodexValidation\rock-continuation-20261107-run01\evidence`; 임시물: `E:\CodexTemp\rc071`. `entry.json`, `entry-source.zip`, 시작 staged/unstaged patch를 보존했다.

## 작업 순서와 종료 경계

1. 기존 원장의 누적 소비를 그대로 유지하는 explicit continuation을 추가한다. 새/옛 소스 연결은 한 번이며, 과거 대기 workflow는 재실행할 수 없다.
2. focused 계약·경계·CLI/MCP 검사를 수행한다. Blender 5.0.1 격리 fixture는 성공 경로와 실패/rollback 경로를 각각 검증한다. native 전체 예약은 재검증을 포함해 72회 이내이며 Rock 비용과 분리한다.
3. 전체 pytest와 관련 회귀, ruff·doctor·Blender compatibility·invariant·repository summary·whitespace를 확인한다. 기존 Windows 실패 25개는 정확한 항목과 원인을 별도로 비교한다.
4. 검증된 실행 소스와 재현 snapshot을 고정한 뒤 한 후보만 제출한다. `explicit_fracture_patch_cage_v1`은 기존 polygon_shell로 공유 정점·서로 다른 상면·국소 단차를 직접 연결한다.
5. 같은 카메라·조명·해상도에서 v003과 비교하고 주/독립 검토의 실제 이미지 finding을 남긴다. 회귀/메시 오류는 미채택하고 기존 v003을 유지한다. 채택 시 최종 canonical QA와 재열기 inventory를 확인한다.

## 비용 경계

| 항목 | 시작 예약 | 이번 회차 | 누적 예약 상한 |
|---|---:|---:|---:|
| 후보 / 구조 수정 | 3 / 2 | 1 / 1 | 4 / 3 |
| 전략 전환 | 0 | 1 | 1 |
| materialize | 3 | 1 | 4 |
| build / inventory | 11 / 12 | 4 / 4 | 15 / 16 |
| QA 세트 | 6 | 3 | 9 |
| 진단 이미지 | 22 | 8 | 30 |
| native | 50 | 18 | 68 |
| promotion | 3 | 1 | 4 |

예약과 실제 실행을 구분한다. 시작 실제 소비는 native 36, QA 5세트, 진단 22장, materialize 3, build/inventory 각 7, promotion 1이다. 이전 실패/미사용 예약을 환급하지 않는다. 전체 경로의 사전 여유 검사와 개별 예약을 중복 차감하지 않는다.

## 판정 구분

공통 기능 검증, Rock 기술적 QA, 실제 paired visual improvement, 전체 형태 충족, 인간 수용을 각각 보고한다. 자동 검사/검토가 인간 수용을 생성하지 않는다. 이번 후보가 미달이면 최선 결과와 남은 원인을 보존하고 종료하며 추가 후보/계약/예산으로 자동 연결하지 않는다.

## 실행 연결의 실제 검증

최종 실행 source는 `f0561a99c7273e2ea96a8020ef195605e8c46e890633f7edd3797dad9b1568d9`다. 재현 snapshot은 `verification-source.zip`(SHA-256 `1c6faf87373965e3e48e83d8b5745e32489d813bdb70ba88fafdfbe96c451560`)이다. 이는 clean commit 주장이 아니라 기존 변경을 보존한 작업 트리의 실행 소스 고정이다.

- 첫 source `45e0ec…`에서 성공 시나리오를 실행했다. 이후 새 optional 인수가 기존 CLI/MCP 위치 인수를 밀어내는 회귀를 4개 검사로 재현하고 인수를 마지막으로 이동했다. 수정 후 관련 22개 검사가 통과했다.
- 최종 source `f0561a…`에서 성공 경로와 강제 promotion 실패→정확한 rollback 경로를 모두 실제 Blender 5.0.1로 검증했다. 실패 후보 뒤 최종 QA 예약이 차단됐다.
- 3개 fixture 실행의 총 예약은 63/72, 실제 native 호출은 53이다. 남은 9회는 완결된 21회 시나리오를 추가 실행할 권한이 아니다. Rock 소비와 별도다.
- 첫 pytest basetemp 상위 경로 누락은 테스트 본문 이전 오류로 보존했다. 그 호출에서는 예약·Blender 실행이 모두 0회였다. sandbox hardlink WinError 5와 검증 중 source 변경으로 차단된 검사도 별도 보존했으며 통과로 바꾸지 않았다.
- Blender GLB/OBJ/FBX 호환성과 AQ 8/8·10/10 계약 검사는 `45e0ec…`에서 실행했다. 이후 runtime 976개 파일을 대조해 CLI/MCP 인수 위치 외 Blender·QA·build·export·schema·AQ 구현은 같음을 확인했다. 호환성 검사를 새 source에서 재실행했다고 주장하지 않는다.
- 기존 schema 468개는 시작 상태와 바이트가 같고, workflow request에는 optional continuation 입력·정의만 추가됐다. source validation·continuation·decision V02는 별도 schema다.

[Native 검증 요약](E:/CodexValidation/rock-continuation-20261107-run01/evidence/native-verification-summary.json), [호환성 소스 차이](E:/CodexValidation/rock-continuation-20261107-run01/evidence/compatibility/source-delta.json)를 확인할 수 있다. 합성 상자의 성공은 Rock 품질이나 인간 수용의 증거로 계산하지 않는다.

## 공통 회귀 결과와 한계

최종 소스에서 전체 pytest 결과는 **5,057 passed, 172 skipped, 25 failed**다. 실패 25개는 이전 실행과 정확한 항목·Windows 오류 유형을 대조한 기존 환경 실패이며, 새 실패는 0개다. 권한·파일 교체·공유 잠금 관련 WinError 1314/5/32를 코드 검증 통과로 바꾸지 않았다. 따라서 “전체 pytest 무조건 통과”로 표시하지 않는다. 실행 전후 소스 해시는 동일했다.

ruff, doctor, 192개 invariant, repository summary, Git whitespace 검사도 확인했다. 이미 통과한 검사와 Blender 호환성은 변경 범위에 따라 적용 근거를 연결했으며, Rock 실행을 위해 전체 검증을 반복하지 않았다.

- [전체 회귀 분류](E:/CodexValidation/rock-continuation-20261107-run01/evidence/pytest-full-classification.json): 기존 실패와 새 실패를 분리한 원본 목록.
- [검증 증거 연결](E:/CodexValidation/rock-continuation-20261107-run01/evidence/source-validation-evidence.json): 제한 사항을 포함한 실행 허용 근거와 개별 증거 해시.
- [실행 소스 고정](E:/CodexValidation/rock-continuation-20261107-run01/evidence/execution-source.json): 최종 runtime, 재현 snapshot, 작업 범위. 기존 commit이나 승인 이력을 바꾸지 않는다.

## Rock 실제 결과 기록

v004는 `explicit_fracture_patch_cage_v1`으로 작성한 마지막 구조 후보다. 후보 SceneSpec은 `6c1c9e3944f27bfe525cf65049173721364173975805609ed6280c8bbfccd435`이며, v003과 같은 실제 QA 카메라·reference mask·640×640 해상도에서 비교했다. 재질, 기록된 카메라·조명 객체의 위치·방향, 렌더러와 색 관리도 같았다. 자동 프레이밍되는 중립 뷰는 서로 카메라가 달라 단면 확인에만 사용했다.

| 구분 | 실제 확인 결과 | 근거·한계 |
|---|---|---|
| 이전 최선 결과 | v003 유지 | 실행 전 archive와 이번 baseline 렌더를 보존; v003 자체가 전체 요구를 충족했다는 뜻은 아님 |
| 마지막 수정 후보 | v004 한 후보 작성·실제 비교 완료, 미채택 | 후보 소스·편집용 `.blend`·QA·finding을 실패 원인 분석용으로 보존 |
| 기술적 형상·QA | Blender 5.0.1 메시 검사 통과, baseline/candidate의 7-pass QA와 진단 8장 완료 | 사각형 53개·삼각형 4개, 사각형 면 수 92.98%·면적 99.80%; 비율 달성을 시각 성공으로 계산하지 않음 |
| 실제 paired 개선 | **퇴행, 개선 입증 없음** | 주 검토와 독립 검토 모두 앞면 부피 손실·긴 상면 홈·단순화된 외곽을 확인 |
| 전체 형태 충족 | **미충족** | 상면 파단과 불규칙한 앞면 덩어리 요구가 미달; 넓고 낮은 연결 부피는 남음 |
| canonical 채택·무결성 | v004 promotion 0회, v003 canonical 유지 | 시각 review 완료 후 host cancel·`candidate_rejected` 기록으로 안전하게 종료; 성공 terminal로 재분류하지 않음 |
| 최종 canonical QA | 이번 회차 0회 | v004가 미채택되어 최종 QA로 진행하지 않음; paired QA와 구분 |
| 인간 beauty 수용 | 기록 없음 | 별도 사용자의 실제 판정 |
| package·clean import·Activation | 이번 범위에 없음 | 제작·QA 결과와 분리하며 자동 실행·수용하지 않음 |

[사전 시각 판정 항목](E:/CodexValidation/rock-continuation-20261107-run01/evidence/visual-review-criteria.json)은 새 후보 제출 전에 고정했다. 상면의 서로 다른 경사와 국소적으로 끝나는 파단, 전폭 평행 선반을 대신하는 두꺼운 앞면 덩어리, 새로운 깊은 함몰·칼날형 돌출·관통의 부재, 넓고 낮은 주 부피 유지를 각각 판단한다. 앞면 구조를 모두 없앤 것만으로 개선으로 인정하지 않는다. 자동으로 프레이밍되는 중립 진단은 형상 확인용이며 동일 프레이밍의 전후 비교를 대체하지 않는다.

직접 점수는 **0.901116 → 0.885400**, silhouette IoU는 **0.866704 → 0.839079**였다. 이 수치는 실제 이미지에서 확인한 퇴행을 뒷받침하는 보조 근거다. 주·독립 검토는 점수나 사각형 비율만으로 채택 여부를 정하지 않았다.

### 미달 원인과 유지할 판단

- **자산 데이터의 공간 배치가 맞지 않았다.** 상면을 여섯 평면으로 나누었다는 사실만으로 레퍼런스의 파단 위치·면적·경사를 재현한 것은 아니다. 실제 렌더에서는 넓은 평면과 거의 평행한 긴 대각선 홈이 가공된 뚜껑처럼 읽혔다.
- **불필요한 선반과 필요한 덩어리를 함께 제거했다.** 긴 높이별 고리는 없어졌지만, 앞면의 세 주요 덩어리를 불규칙한 두꺼운 파단으로 연결하지 못하고 매끈한 두 개의 큰 면 띠로 대체했다. 이는 기존 결함만 남은 것이 아니라 v003의 층상 부피 표현이 추가로 사라진 퇴행이다.
- **모서리를 과도하게 잘라 외곽을 단순화했다.** 낮고 넓은 연결 부피는 유지됐지만, 사각 덩어리의 국소 돌출과 계단이 규칙적인 다각형 외곽으로 바뀌었다. 새로운 깊은 함몰·칼날형 돌출이 보이지 않는다는 사실은 이 손실을 상쇄하지 않는다.
- **이번 관찰에서 새 host 결함은 확인되지 않았다.** 작성한 후보가 실제로 생성·검사·렌더됐고, 회귀를 채택하지 않는 경계가 작동했다. 이번 실패의 직접 원인은 후보 형상 설계이며, 추가 공통 기능 개발이나 예산 증액을 기본 후속 조치로 제안하지 않는다.

현재 범위에서는 v003과 미채택 v004, 남은 finding을 보존하고 종료한다. 이후 사용자가 다시 개선을 선택한다면 앞면 주요 덩어리의 실제 위치·두께와 상면 파단의 끝나는 위치를 먼저 검토할 수 있지만, 이 문서는 추가 후보 실행 권한이나 개선 성공을 보장하지 않는다.

### 실제 결과물과 검토 자료

- [v004 QA 비교 PDF](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/qa/candidate_reviews/cr-190904z-67fabf3d/candidate_review_report.pdf): 미채택 결과를 보여 주는 검토 문서이며 production package가 아니다. SHA-256 `d4d71990933768e2cad9cc22d9b9e4b680a3f59faee098169c0cf28531e2ed2c`.
- [미채택 v004 편집용 Blender 원본](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/qa/candidate_reviews/cr-190904z-67fabf3d/candidate/build/scene.blend), [v003 비교용 Blender 원본](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/qa/candidate_reviews/cr-190904z-67fabf3d/baseline/build/scene.blend).
- [v003 실행 전 전체 보존 archive](E:/CodexValidation/rock-continuation-20261107-run01/evidence/rock-before-continuation.zip), [보존 검증 기록](E:/CodexValidation/rock-continuation-20261107-run01/evidence/rock-before-preservation.json): 과거 canonical 원본과 QA·receipt를 유지한다.
- [수정 전 실제 beauty](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/qa/candidate_reviews/cr-190904z-67fabf3d/baseline/qa/passes/beauty.png), [수정 후 실제 beauty](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/qa/candidate_reviews/cr-190904z-67fabf3d/candidate/qa/passes/beauty.png), [미채택 후보 진단 이미지 manifest](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/qa/candidate_reviews/cr-190904z-67fabf3d/candidate/diagnostics/manifest.json).
- [주 검토](E:/CodexValidation/rock-continuation-20261107-run01/evidence/main-rock-review.json), [독립 시각 검토](E:/CodexValidation/rock-continuation-20261107-run01/evidence/independent-rock-review.json), [host paired decision](E:/CodexValidation/authoring-flow-fix-20261106-run01/evidence/workspaces/flow_rock_20261106/qa/candidate_reviews/cr-190904z-67fabf3d/decision_manifest.json): 실제 소스·이미지 해시와 미달 판단을 연결한다. 자동 판정은 인간 수용이 아니다.
- [안전한 미채택 종료 기록](E:/CodexValidation/rock-continuation-20261107-run01/evidence/rock-safe-stop.json): host가 닫은 workflow·예약·결과와 v003 canonical 해시를 연결한다. 상태 JSON을 직접 편집하지 않았으며 소비를 환급하지 않았다.

### 이번 회차의 실제 비용

상단 비용 경계는 채택과 최종 QA까지 포함한 완결 경로의 사전 상한이다. 미채택 이후 최종 QA 1세트·native 1회는 예약하거나 실행하지 않았다. 실제 원장 소비는 다음처럼 구분한다.

| 항목 | 이번 예약 | 이번 실제 | 누적 예약 | 누적 실제 |
|---|---:|---:|---:|---:|
| native 호출 | 17 | 11 | 67 | 47 |
| materialize | 1 | 1 | 4 | 4 |
| build | 4 | 2 | 15 | 9 |
| inventory | 4 | 2 | 16 | 9 |
| QA 세트 | 2 | 2 | 8 | 7 |
| QA 평가 | 2 | 2 | 8 | 7 |
| 진단 이미지 | 8 | 8 | 30 | 30 |
| promotion | 1 | 0 | 4 | 1 |

이번 native 예약 17회 중 실행하지 않은 6회와 promotion 예약 1회는 환급하지 않는다. 새 후보 1개·구조 수정 1회·전략 전환 1회도 소비 이력에 남는다. 구조 수정과 전략 전환의 허용 횟수는 모두 사용했으므로, 다른 자원이 남아 있다는 이유로 추가 후보를 시작하지 않는다. 격리된 공통 코드 검증 fixture의 예약 63·실제 53은 이 표의 Rock 소비에 합산하거나 혼용하지 않는다.

[최종 소비·보존 감사](E:/CodexValidation/rock-continuation-20261107-run01/evidence/accounting/rock-continuation-final-02.json)(SHA-256 `a7cb5c55a9fbc6b9637b4fccd03112002eb4ca6662387fa690a19758036ad5df`)와 [감사 설명](E:/CodexValidation/rock-continuation-20261107-run01/evidence/accounting/ROCK_CONTINUATION_COST_FINAL_KO.md)에 실제 명령·산출물 기준을 연결했다. 시작 원본 315개 중 314개는 바이트가 같고, 변경된 한 파일은 새 workflow를 가리키는 `workflows/latest.json` 편의 포인터다. 누락과 예상 밖 변경은 없으며 기존 canonical·reference·QA·receipt·decision chain은 그대로다.

## 보존과 종료 후 임시 정리

안전한 종료 후 이번 작업의 `E:\CodexTemp\rc071`만 정리했다. 프로세스 사용 여부, 정확한 경로·파일 ID·수정 시각·SHA-256과 외부 보존본을 검사했다. 프로젝트·기존 workspace·원본 reference는 정리 대상에 넣지 않았다. 정션이나 심볼릭 링크의 대상을 따라가지 않았으며 권한·속성을 변경하지 않았다.

- 삭제: 이번 검증 복사본 `compat`, 외부 보존을 검증한 `native01`, 종료된 pytest fixture·전용 cache·PDF 확인용 PNG·보존한 helper 임시본 등 **69,365개 파일, 1,488,955,438바이트(약 1.387GiB)**. 확인된 빈 디렉터리 69,703개도 제거했다.
- 여유 공간 실측: E:에서 **1,583,632,384바이트(약 1.475GiB)** 증가했다. 할당 단위·하드링크·파일시스템 기록·다른 프로세스 영향이 있어, 이 차이를 삭제 파일의 논리 용량이나 BAG만의 배타적 확보량과 같다고 보지 않는다.
- 보존: 링크가 포함된 테스트 fixture 9개 전체(일반 파일 144개·456,766바이트, 링크 9개)를 유지해 재현 문맥과 대상 바이트를 보존했다. 삭제가 거절된 읽기 전용 테스트 Git 객체 48개·3,434바이트도 강제 삭제하지 않았다. 남은 일반 파일 합계는 **192개·460,200바이트**다.
- 사후 확인: 삭제된 파일 모두 부재, 보호 fixture와 링크 텍스트 불변, native archive·소스 snapshot·호환성 evidence 해시 일치를 확인했다. 새 runtime 변경이나 추가 Blender 실행은 없었다.

필수 증거는 `E:\CodexValidation\rock-continuation-20261107-run01\evidence`에 남겼다. `native-evidence.tar.xz`와 `native-evidence.manifest.json`은 제거한 격리 fixture의 원래 경로·바이트를 연결한다. `verification-source.zip`, `entry-source.zip`, `rock-before-continuation.zip`은 실행 소스와 기존 Rock의 재현·복원 근거다. 실제 v003/v004 편집 원본·QA 이미지·PDF와 원장은 같은 기존 job 아래 유지하며 위 결과물 링크로 연결한다. 기존 증거의 원래 경로·receipt를 수정하지 않았다.

[정리 receipt](E:/CodexValidation/rock-continuation-20261107-run01/evidence/cleanup/delete-receipt-20261106T1926460528749Z.json), [정리 후 검증](E:/CodexValidation/rock-continuation-20261107-run01/evidence/cleanup/post-cleanup-verification.json)에 정확한 삭제·보존 목록과 이유를 기록했다. receipt SHA-256은 `905660226e2d61f31b2f48c87de6273ef1651f04848fba8df3c1bbe2a9161691`이다.

[비교 조건 추가 감사](E:/CodexValidation/rock-continuation-20261107-run01/evidence/comparison-conditions-audit.json)에서는 실제 재열기 inventory의 카메라·조명 객체와 색 관리 설정이 기준/후보에서 같음을 확인했다. 새 렌더를 추가하지 않았으며, 자동 프레이밍 진단을 엄밀한 동일 조건 비교로 바꾸지 않았다.

이번 승인 범위의 구현·실증·안전한 종료·임시 정리는 마쳤다. **Rock의 시각 개선 목표는 미달**이며, v003과 미채택 원인을 보존한 상태로 종료한다. 추가 후보·예산·다른 자산·납품으로 자동 진행하지 않는다. commit·push는 수행하지 않았다.
