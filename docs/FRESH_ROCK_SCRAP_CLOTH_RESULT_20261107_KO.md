# 신규 Rock·Scrap·Cloth 저작 결과 — 2026-11-07

## 결론

승인된 유한 실행과 과거 파생물 정리를 마쳤다. **Cloth는 두 번의 실제 부분 개선·atomic promotion·최종 canonical QA까지 완료했다. Rock은 초기 진입 오류, Scrap은 잘못 작성한 부품별 관찰 근거로 중단했다.** 세 자산의 전체 reference 형태를 충족했다고 선언하지 않는다.

이번 Rock·Scrap 중단의 직접 원인은 Codex의 작업별 실행/저작 보조 코드다. 공통 builder의 결함이나 예산 부족으로 돌리지 않는다. 한 자산의 실패 때문에 다음 독립 자산을 막지 않았다.

| 자산 | 기술 상태 | 실제 시각 결과 | 원본/검사 | 이번 종료 위치 |
| --- | --- | --- | --- | --- |
| Rock | Blender·QA 미실행 | 평가 불가 | 새 메시 제출 0개 | 새 job 진입 순서 오류 |
| Scrap | 2개 후보의 실제 7-pass 비교 렌더 생성, convergence 실패 | 규칙적 선반 감소와 필요한 접힘 손실이 함께 발생. 후보 미채택 | 각 부품 자기교차 0; 조립체 접촉 미해결 | v001 canonical 보존, v002 실패 후보 보존 |
| Cloth | v003 채택, 최종 canonical QA workflow completed | 깊이·처짐·층 간격/offset 부분 개선. 모서리와 전체 주름은 단순함 | 700 quads, 면 수·면적 100%, 실제 교차 0, UV 검사 가능 | 최초 1 + 수정 2 한도와 QA 예약 7세트에서 종료 |

기술적 최종 QA 완료 **1/3**, 실제 부분 개선 **1/3**, 전체 형태 충족 **0/3**이다. 인간 beauty·package·Activation 수용은 각각 **0/3**이며 export·package·clean import는 실행하지 않았다. 이 수치는 이번 새 작업만의 결과다. 과거 성공·실패는 재분류하지 않았다.

## 기준과 보존

- branch `Dots`, HEAD `d150236be4b060df31cfde0e385905dd7b52b293`.
- 실행 소스 `9d83b3ac6be7fcaa9e8a50ac8020033afad0e8782c5f4211d779611616e532b4` 유지.
- staged 129개와 이전 unstaged/untracked 내용을 보존했다. commit·push·stage·reset·공통 코드/schema/CLI/MCP/정책 변경 없음.
- 새 Standard job은 `fresh_rock_20261107`, `fresh_scrap_20261107`, `fresh_cloth_20261107`이며 workspace는 모두 외부 evidence 아래다. 과거 자산의 정점 배열·전용 변형 함수·메시를 제작에 복사하지 않았다.
- 작업 root: [실행 증거](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence). [시작 상태와 파일 해시](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/ENTRY.json), [최종 검증·비용·산출물 인덱스](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/FINAL_AUDIT.json).
- 공통 재현 소스는 중복 복사 없이 기존 [runtime snapshot](E:/CodexValidation/bag-authoring-reeval-20261107-run01/evidence/final-runtime-source.zip)을 사용한다. SHA-256 `14ae122789359b1401adf3a0c378ade5d27b8bbb838d21e1296ebda6ad92bf8e`와 압축 재열기를 확인했다.

| 입력 | SHA-256 |
| --- | --- |
| item_rock.png | `796b8b8ffdc14c9420db139cde50eaffcd5ffd3472fba1464bf14c567de8000d` |
| item_scrap.png | `5a125a3d8a0b96f6bcfb7ec1438e59cdbff82fd02358f459126838e025386576` |
| item_cloth.png | `f6bb3c910565aaab9b6b16a876e96ae2b2aee09a5cfdf1c078ed42f8c33ca023` |

## 실제 저작·검사 경로

```mermaid
flowchart LR
    A[원본 reference·관찰·카메라 가정] --> B[새 데이터 기반 polygon shell]
    B --> C[닫힘·winding·부피·잠정 교차 검사]
    C --> D[Blender 5.0.1 materialize·실제 삼각 분할 검사]
    D --> E[preview·네 방향 진단·평가 메시 companion]
    E --> F[실제 source-bound finding]
    F --> G[같은 조건의 후보 비교]
    G --> H{실제 개선·회귀 없음·검사 충족}
    H -->|충족| I[기존 atomic promotion·canonical QA·PDF]
    H -->|미달/입력 오류| J[기준·실패·소비 보존]
    J --> K[독립된 다음 자산]
```

관찰·단면 가설은 각 job의 ModelingPlan, `authoring/observations.json`, 후보별 intent·geometry data에 기록했다. 실측이 없는 크기·뒤쪽·숨은 접힘은 가정이다. 독립적인 사전 관찰 도면 파일은 만들지 않았으며, 실제 중립 뷰와 원본 면 데이터가 구조 확인 자료다. 이 점은 계획의 도면 항목을 완전히 이행한 것으로 간주하지 않는다.

### Rock

작업 보조 스크립트가 public `new_asset` planner 전에 빈 job과 mandate를 생성했다. planner는 기존 job에 `new_asset`을 허용하지 않았다. 초기 sandbox hardlink 실패에 대한 동일 job 복구 1회는 원장에 남았지만, 이후의 진입 순서 문제를 다른 이름의 job으로 우회하지 않았다. native 0, 후보 0, QA 0이다.

[Rock 중단 원본](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/ROCK_STOP.json)은 task outcome이며 host terminal을 위조한 파일이 아니다. 새 제작 데이터나 `.blend`가 없으므로 Rock 결과 모델/PDF가 있다고 주장하지 않는다.

### Scrap

새 판·속 빈 관·굽은 봉을 별도 semantic 부품으로 저작했다. 초기 얇은 판의 앞/뒤 nonplanar quad가 서로 다른 대각선으로 분할되는 데이터 오류를 native 실행 전에 발견했다. 실패 draft를 보존하고, 같은 셀의 뒤쪽 winding 시작점을 맞춰 대각선 일관성을 수정했다. 공통 builder를 고치지 않았다. 이후 실제 Blender 삼각형 검사에서도 각 부품 교차 0을 확인했다.

초기 실제 진단에서 규칙적인 판 접힘, 떠 있는 봉, 판/관 접합 불확실성이 보였다. v002에서 판 단면·봉 끝·관 위치를 수정했다. 같은 조건의 실제 렌더는 생성됐지만, 제가 세 부품 모두에 동일한 전체 reference bbox를 넣어 convergence가 `semantic part evidence requires review before convergence scoring`으로 차단됐다. 이 수치들은 부품별 관찰 근거가 아니므로 통과 판정에 사용하지 않았다.

실제 이미지에서도 v002는 굵은 중간 접힘을 과도하게 줄였다. v001을 보존하고 v002를 채택하지 않았다. 초기 판/관 BVH 88쌍과 봉/판 최소 거리 약 0.029m는 미해결 접합 finding이다. 부품 내부 자기교차 0과 조립체 접촉의 타당성을 구분한다.

- [편집 가능한 보존 기준 .blend](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_scrap_20261107/blender/scene.blend)
- [실패 비교 검토 PDF](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/review/SCRAP_FAILED_COMPARISON_KO.pdf): 실제 reference/양쪽 렌더와 중단 원인. host 성공 receipt를 대신하지 않는다.
- [정확한 중단 기록](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_scrap_20261107/authoring/SCRAP_STOP.json)

### Cloth

하나의 연속 표면을 네 층과 세 둥근 반환 접힘으로 연결했다. 최초 v001은 2,052 quads였고 실제 교차는 없었으나 앞뒤 길이가 짧고 뻣뻣했다. UV 겹침은 한도 초과로 **검사 불가**였으며 통과로 처리하지 않았다.

v002는 앞뒤 길이를 늘리고 공통 처짐을 넣었다. 불필요한 격자를 줄여 700 quads로 만들고 접힘의 끝점과 둥근 연결을 유지했다. 실제 UV 검사가 가능해졌으며 전후 렌더에서 깊이·처짐의 부분 개선을 확인해 채택했다. 이어 실제 canonical QA를 실행했다.

v003은 두꺼운 층 간격을 줄이고 폭에 따른 간격과 layer offset을 조금 다르게 만들었다. 같은 카메라·조명·해상도에서 부분 개선을 확인했다. 실제 staged 메시의 자기교차 0, 닫힘·winding·UV 검사 가능, hard failure 0을 확인하고 기존 atomic promotion으로 채택했다. 얇은 측벽의 derived triangle aspect ratio 경고 1건은 그대로 남겼다. 원본은 700 사각형, 702정점이며 최종 재열기 inventory에서 크기는 약 `[1.008611, 0.927046, 0.198972]m`다. 이 크기는 가정이다.

최종 표면은 여전히 종이나 정돈된 접힘처럼 단순하게 보이는 부분이 있다. reference의 부드러운 모서리·비대칭 주름을 모두 충족하지 못했다. 기본 베이지 재질만 적용했으므로 직조 무늬 재현도 주장하지 않는다.

- [최선 v003 편집용 .blend](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_cloth_20261107/blender/scene.blend): SHA-256 `97ec900acde31aeacbf0247faf61744fba3a5fa4eff2e55163810747d1b1605b`.
- [재현 SceneSpec](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_cloth_20261107/analysis/scene_spec.json): SHA-256 `accf2d99f3ca38db315169e6eea68e3a12fee54c73dd76dc61164a3b9858d7ec`.
- [최종 실제 QA PDF](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_cloth_20261107/workflows/wf-20261107t080821z-8fce99e2/artifacts/pdf/640930982b3e.pdf)
- [최종 beauty](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_cloth_20261107/qa/runs/v08-8fce99e2-qa/passes/beauty.png)
- [최종 assistant QA finding](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_cloth_20261107/workflows/wf-20261107t080821z-8fce99e2/artifacts/authoring/qa_review.json)
- [최종 자산 결과·중단 이유](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_cloth_20261107/authoring/CLOTH_RESULT.json)

기존 PDF의 `직접 비교 통과`는 수치 보고 생성 상태이며 전체 형태 충족을 뜻하지 않는다. `수정 계획 승인 대기`라는 일반 템플릿 문구도 새 인간 승인 요청이 아니다. 정책 원장·실제 finding·이번 결과 문서가 해당 자동 생성 PDF와 함께 읽혀야 한다. PDF 생성기를 바꾸지는 않았다.

## 비용과 실행상 한계

| 이번 자산 | 제출 버전 | 수정 | materialize | QA 예약 / 실제 세트 | 진단·preview | native 예약 / 실제 증거상 실행 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rock | 0 | 0 | 0 | 0 / 0 | 0 | 0 / 0 |
| Scrap | 2 | 1 | 5 | 3 / 2 | 14 | 36 / 25 |
| Cloth | 3 | 2 | 3 | 7 / 6 | 22 | 54 / 43 |
| 합계 | 5 | 3 | 8 | 10 / 8 | 36 | 90 / 68 |

실제 native 수는 성공 attempt, 실제 생성된 비교 양쪽의 build/inventory/validation/QA/진단, materialize 및 companion 원본과 변경 없는 host 실행 경로를 대조해 계산했다. 독립적인 OS subprocess 계측은 아니다. 예약은 미사용 rollback 예비분·초기 미사용 단계도 포함하며 환급하지 않았다. strategy switch·카메라 변경·납품은 0회다.

Rock·Cloth에서 task helper 복구를 각 1회 기록했다. Cloth의 Path 타입 오류는 native 전에 같은 후보 준비를 이어간 것이다. QA 비용 검사에서 빠뜨렸던 evaluation 1회는 실제 host 원장을 따라 확인했으며 비용 확대·재렌더가 없었다. 마지막 Cloth intent의 세부 defect가 host의 활성 broad finding과 맞지 않아 한 계획이 실행 전 거절됐다. 그 계획은 unbound/unexecuted 상태로 보존하고, 실제 미해결 강성 finding에 연결한 새 intent로 동일 세 번째 후보를 실행했다. 이런 보조 실행 코드의 오류와 절차 비용은 제작 성과가 아니다.

새 planner의 원래 host 기본값 6버전과 이번 사용자 상한 3버전을 혼동하지 않았다. task scope와 실행 전 검사로 더 작은 3버전 상한을 적용했으며, 호스트 기본값을 과거 mandate 수정으로 바꾸지 않았다. Cloth는 QA 7세트 예약까지 소진해 다음 완결 수정 경로도 불가능하다.

과거 비용은 [원장 원문별 보존 등록](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/retention/HISTORICAL_COSTS.json)에 있다. 동일 형식의 과거 원장에서 `flow_rock`은 4버전/native 예약 67, `policy_rock`은 4버전/43, `policy_cloth`는 4버전/43을 확인했다. 이 153회는 이번 90회와 별개다. 나머지 legacy AQ/Standard 자료는 서로 다른 build/evaluation/후보 단위이므로 단일 native 합계나 0으로 환산하지 않았다. 원래 budget·receipt·소비는 보존했으며 이 표가 누적량의 초기화가 아니다.

## 검증·정리·재개 위치

- 기존 자기교차 focused 검사 **85 passed, 1 skipped**. Blender 실제 검증과 이 Python 검사를 구분했다.
- 보존한 Rock v003의 실제 triangle view에서 **72 교차쌍**, 새 Cloth v003은 **0쌍**으로 구분됨을 확인했다. [보존·대조 근거](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/retention/KNOWN_INTERSECTION_PRESERVATION.json). 과거 메시를 새 자산 저작에 재사용하지 않았다.
- Blender 5.0.1에서 실제 materialize·저장·재열기 inventory·render·candidate promotion을 실행했다. canonical 해시와 promotion receipt 일치, rollback 필요 사건 0회.
- invariant 192개, repository summary의 기존 index projection, whitespace 확인. 공통 소스가 바뀌지 않아 기존 전체 pytest/Blender compatibility 회귀는 반복하지 않았다.
- QA PDF 3페이지와 Scrap 실패 PDF 2페이지를 실제 raster로 열어 배치·이미지·글자 표시를 확인했다. 읽기 가능한 PDF와 인간 품질 수용은 별개다.
- 기존 자료: [정리 결과](FRESH_THREE_ASSET_RETENTION_20261107_KO.md). 정확한 파생물 571개 **121.62 MiB** 삭제, 보존 원본 2,546개·압축 기록 1,910개 해시 일치. 원본·납품물·과거 machine JSON은 변경하지 않았다.
- 이번 임시 PDF 검토 이미지 5개를 삭제해 **1,112,427 bytes(1.06 MiB)**를 정리했다. 작업 임시 폴더는 빈 상태이며 최종 PDF·모델·실패 재현·소비 기록은 evidence에 보존했다. [원본 삭제 receipt](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/TEMP_CLEANUP_RECEIPT.json)의 파일별 크기는 정확하나 PowerShell 집계가 0으로 기록되어, 원본을 덮어쓰지 않고 [합계 정정 기록](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/TEMP_CLEANUP_ACCOUNTING_CORRECTION.json)을 추가했다. 실제 삭제 파일의 논리 크기이며 새 자산 생성까지 포함한 전체 드라이브 순증감 수치가 아니다.
- [종료 시 보존 검증](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/EXIT_VERIFICATION.json)은 실행 소스·reference·최종 산출물·staged diff의 불변성, 기존 README 내용 보존과 새 문서 링크 두 줄만의 추가, whitespace 및 임시 폴더 정리를 확인한다.

추가 실행은 예약하지 않는다. Rock은 빈 job 초기화 문제와 기록된 복구 한도, Scrap은 부품별 관찰 근거 및 실제 판 접힘·접촉, Cloth는 소진된 3버전/QA 상한과 남은 모서리·주름이 정확한 재개 검토 지점이다. 기존 terminal/원장/실패를 고치거나 이름을 바꿔 소비를 초기화하지 않는다. 공통 프레임워크 개발, 예산 증액, 새 계약, 다른 자산 또는 납품은 자동 제안·실행하지 않는다.
