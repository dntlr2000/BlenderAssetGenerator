# Wood 단면·기본 부피 후속 검토

2026-11-03, `Dots` / `d150236be4b060df31cfde0e385905dd7b52b293` 기준.

## 결과와 중단 지점

**신규 모델을 만들기 전 사전 검사에서 중단했다. Wood 형상 개선은 이번에 입증하지 않았다.**
승인된 계획의 고정 카메라·정사각형에 가까운 단면·길이 비율을 함께 적용했을 때,
레퍼런스 명목 모서리 6개의 최대 오차가 물체 이미지 긴 범위의 4% 이하여야 한다는 조건을
입증하지 못했다. 따라서 후보 v006/v007, Blender build, 새 렌더·QA는 실행하지 않았다.
GLB/import, canonical promotion, package, AQ/Activation, 인간 수용도 수행하지 않았다.

사전 검사 실패는 공통 파이프라인 결함이나 형상 개선 불가능의 증명이 아니다.
현재의 **카메라와 단면 가정을 함께 고정한 계획**이 관찰을 충분히 설명하지 못한다는 뜻이다.
거친 파단면의 모서리 위치에는 불확실성이 있으며, 단일 이미지로 실제 단면을 실측할 수 없다.
오차 허용치를 사후에 늘리거나 불확실성을 잔차에서 빼서 통과시키지 않았다.

## 이번에 해결하려던 문제

이전 Wood v005는 교차가 0이고 GLB/import가 통과했지만, 단면·균열·균일한 라운딩이
레퍼런스와 달랐다. 기술적 통과와 사각형 비율을 시각적 완료로 확장해서는 안 된다.
이번 계획은 파단·마모 디테일을 늘리기 전에 주 부피와 명목 단면만 먼저 확인하려는 것이었다.

새 후보는 9개 단면 고리를 연결하는 사각형 중심 형상으로, 초기 치수
길이 1.55 / 너비 0.44 / 높이 0.42 m를 가정했다. 이는 concept 값이다.
허용 비율은 W/H 0.95–1.15, L/max(W,H) 3.4–4.2, 모서리 폭은 단면의 2–4%였다.
이 저작 단계는 사전 조건 미달로 실행하지 않았다. 실행하지 않은 재질·형상·검증 코드를
완성 기능으로 남기지 않고, 실제 사용한 읽기 전용 사전 검사만 구현했다.

## 확인된 관찰과 수치

Reference: `E:/Playground/References/item_wood.png`

SHA-256: `b1312fedd5c1cfab2c7a1c522157442b1a3c543398612e8d02d4672af7df8fc7`

기존 실제 SceneSpec의 ORTHO 카메라 `[-2.4, -3.4, 3.7] → [0, 0, 0.225]`,
ortho scale 1.95, 640×640을 그대로 읽었다. 기존 Blender `-Z` 추적 / `Y` 상향
방식과 같은 화면축을 수학적으로 사용했다. 새 Blender 검증을 실행했다는 뜻은 아니다.

별도 읽기 전용 검토자가 reference만 보고 고른 명목 모서리를 동결했다.
균일 배율과 평행 이동만 허용했고 회전·비균일 확대·이미지 왜곡은 사용하지 않았다.
오차의 분모는 1254×1254 전체 캔버스나 대각선이 아닌 물체 bbox 긴 변 약 1148 px다.

| 모서리 | Reference 좌표 px | 관찰 위치 불확실성 | 초기 가설 잔차 px |
|---|---:|---:|---:|
| 가까운 왼쪽 위 | 65, 602 | 약 18 px | 42.59 |
| 가까운 오른쪽 위 | 290, 795 | 약 22 px | 25.10 |
| 가까운 왼쪽 아래 | 81, 790 | 약 28 px | 51.63 |
| 가까운 오른쪽 아래 | 306, 968 | 약 20 px | 37.22 |
| 먼 왼쪽 위 | 938, 270 | 약 20 px | 52.96 |
| 먼 오른쪽 위 | 1194, 401 | 약 20 px | 56.75 |

| 사전 비교 | 최대 잔차 | 기준 4% / 45.92 px |
|---|---:|---|
| 초기 1.55 / 0.44 / 0.42 m | 56.75 px / 4.94% | 미달 |
| 허용 비율의 유한 격자 중 최소제곱 정렬의 최선 | 52.34 px / 4.56% | 미달 |

두 번째 계산은 W/H 0.002 간격, 길이 비율 0.01 간격의 8,181개 **수학적 투영**이다.
메시·후보·렌더 생성이 아니며 품질 성과나 실행 횟수로 계산하지 않는다.
연속 범위의 전역 최적성이나 모든 카메라에서의 불가능을 증명하지도 않는다.
핵심 판정은 현재 계획에서 통과 근거를 확보하지 못했다는 것이다.

## 기존 결과를 다시 보며 확인한 가정의 한계

기존 v003/v005의 실제 beauty와 양끝 진단을 새 렌더 없이 열람했다.
이번 한정 관찰은 과거 전체 Wood 판정·terminal·receipt를 수정하거나 대체하지 않는다.

| 기존 후보 | 명목 단면 | 기본 부피의 화면상 인상 |
|---|---|---|
| v003 | 정사각형 근접 가설에는 맞는 편 | 너무 길고 가늘며 reference의 넓고 두꺼운 덩어리와 다름 |
| v005 | 약 1.48:1로 넓어 새 정사각형 가설에는 미달 | 상부 폭과 끝단 크기는 v003보다 reference에 가까움 |

따라서 **v005를 정사각형에 가깝게 만들면 기본 부피까지 반드시 개선된다는 가정은 미입증**이다.
v005의 화면상 부피가 상대적으로 가까운 점은 기존 전체 시각 성공을 의미하지 않는다.
거친 파단면, 큰 갈라짐, 국소 마모, 재질은 여전히 별개 미달 항목이다.
독립 자동 검토는 인간 beauty/package/Activation 수용이 아니다.

## 소비·변경·검증

기존 candidate consumption: Cloth 2 / Rock 5 / Wood 5, 합계 12.
실패·보류 예약도 기존 회계대로 보존했고 환급하거나 이름으로 초기화하지 않았다.

| 이번 승인 상한 | 상한 | 실제 추가 소비 |
|---|---:|---:|
| Wood 후보 | 2 (v006, 필요 시 v007) | 0 |
| materialize / build / inventory | 각각 2 | 모두 0 |
| 중립 진단 | 2세트 / 8장 | 0 |
| canonical QA | 2세트 / 14장 | 0 |
| 동일 입력 기술 재시도 | 1 | 0 |
| Blender 단계 | 정상 10 / 재시도 포함 11 | 0 |
| export / import / promotion / package | 모두 0 | 모두 0 |

실제 변경은 `scripts/validate_wood_volume.py`, 직접 관련 테스트와 이 문서,
authoritative generator의 저장소 요약 투영뿐이다. common host/builder/CLI/MCP/schema/
registry/allowlist는 변경하지 않았다. 이전 staged 19개 변경은 보존하며 commit/push하지 않는다.

- 사전 검사 focused test: 18 passed. 잘못된 카메라·좌표, 회전/비균일 변형,
  stale hash, receipt 혼합, 실패·보류 소비 보존을 포함한다.
- 전체 ruff 및 기존 192개 invariant 통과.
- source-bound 사전 요청/결과를 실제 실행해 `blocked_preflight`를 확인했다.
- 전체 pytest·Blender 회귀를 반복하지 않았다. 공통 코드 변경이 없으며 새 자산 실행 전 중단했다.
  과거 전체 검사의 알려진 실패를 이번 focused 통과로 덮어쓰지 않는다.
- 최종 Git whitespace와 repository summary 결과는 외부 `completion_checks.json`에 보존한다.

## 보존 자료와 재개 조건

필수 증거: `E:/CodexValidation/wood-volume-study-d150236-run01/evidence/`

- `entry_state.json`, `entry_source.patch`: 시작 HEAD·기존 staged diff·기존 1,554개 파일 해시.
- `reference_observation.json`, `independent_review.json`: 실제 reference 관찰과 독립 검토.
- `run_request.json`, `camera_preflight.json`: 입력·기존 ledger·소스 해시에 연결된 사전 검사.
- `WOOD_PREFLIGHT_KO.pdf`: 기존 이미지와 투영 잔차를 보여 주는 사전 검토 보고서.
  새 7-pass QA 또는 새 자산 완료 보고서가 아니다.
- `software_validation.json`, `focused.xml`, `completion_checks.json`, `final_audit.json`:
  실제 검사와 기존 증거 불변성, 새 소비 0회, 임시 정리 확인.

재현 명령은 프로젝트 루트에서 다음과 같다. 기존 결과 경로는 덮어쓰지 말고 새 고유 출력 경로를 사용한다.

```powershell
$env:TEMP = 'E:/CodexTemp/<new-run>'
$env:TMP = $env:TEMP
$env:PYTHONDONTWRITEBYTECODE = '1'
.venv/Scripts/python.exe scripts/validate_wood_volume.py `
  --request E:/CodexValidation/wood-volume-study-d150236-run01/evidence/run_request.json `
  --request-sha256 f6fab30665ea151e6cf713d716ae03c67611f8a47a52cfcad442a596b1487e25 `
  --output E:/CodexValidation/<new-run>/evidence/camera_preflight.json
```

**다음에는 후보 예산을 늘리기보다 카메라와 명목 단면 가정 중 무엇을 바꿀지 먼저 결정해야 한다.**
레퍼런스의 동일한 여섯 관찰점과 불확실성, 기존 v005를 활용해 가정을 검토해야 하며,
통과하도록 landmark를 옮기거나 카메라 변경을 같은 조건의 전후 개선으로 계산하면 안 된다.
가정 변경은 이번 고정 계획을 넘어가므로 자동 진행하지 않는다. 새 후보나 공통 프레임워크
개발을 기본 해법으로 삼지 않는다. 이후 실행한다면 기존 Wood 5 / 전체 12의 소비를 계승하고,
미사용 상한을 새 이름의 무제한 권한으로 해석하지 않는다.

참조: [앞선 시각 재검증](QUAD_VISUAL_REVALIDATION_KO.md),
[사각형 저작 검증](QUAD_AUTHORING_VALIDATION_KO.md).

## 후속 기록 - 2026-11-06

위 문서는 당시의 분석 전용 중단 기록으로 보존한다. 이후 사용자의 별도 구현 지시에 따라 4% 추정 기준을 진단으로 유지하고, 정사각형을 강제하지 않는 해석을 후보 전에 고정해 v006/v007을 실행했다. [새 정책과 Wood 실증 결과](AUTHORING_POLICY_WOOD_RESULT_KO.md)에 실제 부분 개선, 남은 결함과 Wood 7 / 전체 14의 누적 소비를 기록했다. 기존 preflight와 v005 결과는 재분류하지 않았다.
