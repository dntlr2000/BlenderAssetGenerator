# Rock 앞면 국소 실증 — 기존 기준 메시 결함으로 실행 전 중단

2026-11-07. 사용자가 exact scope `ea66df744a6f7c3c0ef6ded31ef8150454a14f2e6ebc66f61104f1c37924a6b1`을 승인한 뒤 준비를 수행했다. **기존 v003의 바닥 면 겹침을 발견해 새 job·Blender 실행 전에 중단했다.** 앞면 수정의 실제 시각 개선 여부는 검증하지 못했다. 새 렌더·QA PDF·편집용 blend는 생성되지 않았다.

## 승인 범위와 실제 시작 상태

기준은 `Dots / d150236be4b060df31cfde0e385905dd7b52b293`, 실행 소스는 `9d83b3ac6be7fcaa9e8a50ac8020033afad0e8782c5f4211d779611616e532b4`다. 시작 시 staged 128개, 기존 `docs/README.md` 한 줄 unstaged, 기존 untracked 문서 두 개가 직전 종료 기록과 같았다. 관련 Python/Blender/uv 프로세스는 없었다. scope·reference·원본 Rock 파일 440개 해시를 대조했다.

승인 내용은 기존 reference와 v003을 사용해 앞면 C1/C2 30정점만 수정하고, 다른 972정점·faces·UV·상부·카메라·조명·재질을 보존하는 한 회차였다. 기준 재현 1개와 새 구조 수정 1개, QA 총 4세트·진단 8장·native 예약 최대 22회이며 추가 retry·전략 전환·Cloth·납품은 포함하지 않았다. [실제 사용자 승인 기록](E:/CodexValidation/bag-rock-front-local-20261107-run01/evidence/USER_AUTHORIZATION_KO.md)을 남겼으며 승인 대상 JSON을 수정하지 않았다.

새 job identity로만 바뀐 기준 SceneSpec·ModelingPlan과 경로만 바뀐 분석 자료를 **staging에만** 준비했다. 원본 job을 복제해 실행하거나 canonical을 바꾸지 않았다. 앞면을 국소적으로 메우고 선반 돌출을 줄이는 단일 저작 가설은 작성했지만, 제출용 후보 recipe·materialization 전에 데이터 검사에서 멈췄다.

## 확인한 결함과 중단 이유

실제 과거 Blender 5.0.1이 저장한 v003 MeshPayload의 원래 삼각형 두 개를 대조했다.

| 항목 | 원본 확인값 |
|---|---|
| mesh SHA-256 | `01bc8fedf4fe0ab9bcf66038685636cf993219e4d66309eb60d3e5e174aaba83` |
| polygon ID (0부터 시작) | 780, 794 |
| 정점 ID | `[616,819,806]`, `[627,319,308]` |
| 위치 | 뒤쪽 바닥, Z 약 0.018m |
| 공유 정점 | 없음 |
| 실제 겹친 면적 | 약 **27.70mm²** |
| 승인된 30정점과 교집합 | 없음 |

두 면은 원래부터 삼각형이므로 quad 대각선 선택의 문제가 아니다. 과거 `materialize.json`의 실제 Blender `loop_triangles`에서도 각각 1551·1578번째 삼각형과 일치한다. 별도의 면 582·583도 공유 edge 밖에서 약 153.32mm² 겹친다.

기존 exact 교차 검사에 과거 실제 Blender 분할을 입력하면 72개 교차 pair가 나온다. 이는 72개 독립 결함이라는 뜻은 아니다. 최소한 위 두 면에는 명확한 양의 면적 겹침이 있다. 준비 가설과 원본을 동일 분할로 비교했을 때 **새 교차 0·해소 교차 0**, 변경한 30정점을 포함한 교차 pair도 0이었다. 이번 국소 수정이 만든 결함이 아니다.

이 결함을 고치려면 보존하기로 한 972정점이나 faces를 바꿔야 한다. 따라서 승인된 범위를 넓히지 않고 중단했다. 예산 소진이나 새로운 품질 점수 기준 때문에 멈춘 것이 아니다.

## 기존 검증이 놓친 부분

기존 polygon 데이터·MeshPayload 검사는 인덱스·퇴화·폐합·edge winding·연결성·양의 부피·UV/재질/소스 계약을 확인한다. 이것만으로 비인접 면의 자기 교차가 없다는 보장은 되지 않는다.

Standard의 `validate_scene`와 compact candidate-review는 build·inventory·기본 validation·실제 QA·네 방향 진단을 수행한다. 정확한 자기 교차 검사는 별도 IQ/AQ companion 경로에 있으며 이 Standard 경로에는 연결되지 않는다. 원본 v003의 `validation.json`은 `ok=true`였지만 assembly relationship/evaluated check가 모두 0개였고 자기 교차 검사 결과가 없었다.

따라서 직접 원인은 기존 저작 데이터의 바닥 중첩이고, 기여 원인은 **Standard 검사 범위의 공백과 기본 통과를 전체 메시 무결성으로 확대 해석한 것**이다. 승인 완화 수준이나 현재 builder가 이 겹침을 새로 만들었다는 근거는 없다. 지난 재평가에서 v003을 후속 실증 기준으로 제안하기 전에 이 검사를 먼저 하지 못한 점도 이번 조사 준비의 한계다.

이번에 공통 코드를 수정하거나 검사 체계를 확장하지 않았다. 기존 검사 함수를 데이터에 적용해 원인을 확인했으며 과거 통과 기록을 실패로 덮어쓰거나 terminal을 재분류하지 않았다.

## 성과·소비·보존

| 구분 | 이번 실제 결과 |
|---|---|
| 기준 identity 파생 준비 | staging 1세트, host 게시 없음 |
| 형상 수정 가설 | 1개, 미제출 delta만 보존 |
| 새 job / mandate / materialized candidate | 0 / 0 / 0 |
| 새 native 예약 / 실제 실행 | 0 / 0 |
| 새 QA / 진단 렌더 / promotion | 0 / 0 / 0 |
| 시각 개선 / 전체 형태 충족 | 미검증 / 미달 상태 유지 |
| 인간 beauty / package / Activation 수용 | 0 / 0 / 0 |

기존 같은 Rock job의 후보 4개·구조 수정 3회·전환 1회, native 예약 67회·실제 47회는 그대로다. 이번 승인 상한 22회를 실제 예약·실행한 것으로 기록하지 않으며, 과거 소비를 환급하거나 다른 job 이름으로 초기화하지 않았다. 이번 요청의 준비·조사에 소요된 노력은 있었으나 새로운 모델 품질 성과는 없다.

원본 reference·job·후보·QA·원장·receipt·terminal 440개 파일의 해시가 변하지 않았고, 공통 runtime도 그대로다. 기존 v003은 시각적으로 보존된 최선 결과이지만 이번에 확인한 메시 결함 때문에 완성·납품 가능 자산으로 보증하지 않는다.

필수 증거는 `E:\CodexValidation\bag-rock-front-local-20261107-run01\evidence`에 있다.

- [독립 재계산·원본 보존·실행 0 확인](E:/CodexValidation/bag-rock-front-local-20261107-run01/evidence/STOP_VERIFICATION.json)
- [정확한 좌표와 겹침 면적](E:/CodexValidation/bag-rock-front-local-20261107-run01/evidence/staging/existing_nonadjacent_triangle_intersection.json)
- [과거 실제 Blender 분할 대조](E:/CodexValidation/bag-rock-front-local-20261107-run01/evidence/staging/existing_actual_blender_triangle_view_check.json)
- [데이터 저작 중단 원인](E:/CodexValidation/bag-rock-front-local-20261107-run01/evidence/staging/STOP_CAUSE_KO.md)
- [기존 validation의 적용 범위 조사](E:/CodexValidation/bag-rock-front-local-20261107-run01/evidence/BASELINE_VALIDATION_COVERAGE_KO.md)

## 재개 위치

이번 앞면 실증을 자동 재개하지 않는다. 먼저 다뤄야 할 지점은 **v003의 바닥 폐합·삼각형 연결이 겹치는 원인과 그 자산 데이터 수정 범위**다. 앞면 색·디테일이나 실행 예산부터 늘려 해결할 문제가 아니다. 공통 검사 연결의 누락은 별도 확인된 한계로 남기되, 이를 이유로 공통 프레임워크 개발이나 전체 자산 재시작을 자동 시작하지 않는다.

이후 작업에는 보존된 원본 면·정점 ID와 실제 분할 증거를 사용할 수 있다. 이번 scope 밖의 바닥 수리나 새 실행 권한은 발행하지 않았고 추가 승인을 자동 요청하지 않았다. commit·push는 수행하지 않았다.

## 정리

작업 소유의 미실행 runner 초안 16,275바이트와 비어 있는 `E:\CodexTemp\bag-rock-front-local-20261107-run01`을 제거했다. 볼륨 여유 증가는 16,384바이트로 관측됐다. [정리 기록](E:/CodexValidation/bag-rock-front-local-20261107-run01/evidence/CLEANUP.json). 기준 파생 준비 자료, 단일 미제출 가설의 delta와 재현 스크립트, 정확한 교차 증거·검토 기록은 원인 확인과 재개 판단을 위해 evidence에 보존했다. 과거 작업 임시물은 이번 정리 대상에 넣지 않았다.
