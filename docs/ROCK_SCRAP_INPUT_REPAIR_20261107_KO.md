# Rock·Scrap 실행/입력 오류 수정과 검증 재개

2026-11-07. 이 문서는 [앞선 신규 3자산 결과](FRESH_ROCK_SCRAP_CLOTH_RESULT_20261107_KO.md)의 후속 기록이다. 앞선 중단 보고·workflow·원장·receipt는 수정하지 않았다.

## 결과와 한계

**두 자산 모두 실제 canonical QA와 PDF 생성까지 재개했다. Scrap의 공유 bbox 오류는 수정했다. Rock은 첫 모델과 QA를 만들었으나 후속 구조 수정 연결은 아직 해결하지 못했다.** 두 모델의 레퍼런스 형태가 완성됐다는 판정은 아니다.

| 자산 | 이번에 해결한 문제 | 현재 결과 | 남은 문제 |
| --- | --- | --- | --- |
| Rock | 이미 존재하는 빈 job에 `new_asset`을 다시 요청하던 실행 순서 | 같은 job/mandate에서 첫 후보 생성·검사·7-pass QA, QA workflow completed | 형태는 규칙적인 블록에 가깝다. 후속 수정 계획은 기존 정책 binding과 새 intent의 호환 경계에서 예약 전에 거절됨 |
| Scrap | 판·관·봉 모두에 전체 reference bbox를 복사한 잘못된 관찰 입력 | 기존 guarded revision으로 관찰 정보만 정정, 실제 QA workflow completed, 공유 bbox blocker 제거 | 판 접힘이 규칙적이고 봉·관 접합이 미해결. 이번 정정은 형상 개선이 아님 |

이번 실행의 기술적 canonical QA 완료는 2/2, 실제 paired 형상 개선 입증은 0/2, 전체 형태 충족은 0/2다. 인간 beauty·package·Activation 수용은 각각 0/2다. Cloth는 전혀 재실행하거나 변경하지 않았다. export·package·clean import는 실행하지 않았다.

## 변경·권한·증거 보존

- branch `Dots`, HEAD `d150236be4b060df31cfde0e385905dd7b52b293` 유지.
- 실행 소스 `9d83b3ac6be7fcaa9e8a50ac8020033afad0e8782c5f4211d779611616e532b4` 유지.
- 공통 코드·schema·CLI/MCP·승인 정책 변경, commit·push·stage, 새 job·mandate·예산 증액·환급 없음.
- 수정한 실행 보조 파일은 이번 작업의 외부 evidence에만 있다. 기존 보조 코드와 실패 로그도 보존했다.
- [시작 상태](E:/CodexValidation/bag-rock-scrap-repair-20261107-run01/evidence/ENTRY.json), [이전 JSON 원본 압축본](E:/CodexValidation/bag-rock-scrap-repair-20261107-run01/evidence/entry_records.zip), staged/unstaged binary diff를 보존했다.
- [보존·비용·산출물 검증](E:/CodexValidation/bag-rock-scrap-repair-20261107-run01/evidence/REPAIR_RESULT.json)에서 기존 input·authoring·정책 원장·종료 workflow·후보 비교 원본의 해시 불변성을 확인했다. Cloth 전체 파일도 동일하다.
- Scrap의 canonical SceneSpec·Blender 파일·현재 inventory 등 5개 파생 경로는 정상 host 실행으로 갱신됐다. 이전 JSON은 시작 압축본에 있으며 이전 canonical `.blend`의 정확한 바이트는 원래 workflow의 `artifacts/authoring/scene.blend`와 스냅샷에 남아 있다.

## Rock: 초기 실행 오류 해결, 후속 연결 미완료

빈 job에는 원본 reference와 mandate, 이전에 소비한 복구 1회가 이미 존재했다. 새 job 생성 호출을 반복하거나 이름을 바꾸지 않았다. 기존 Standard 분석·materialize·build·검사·진단 서비스와 canonical CAS를 직접 사용해 첫 저작을 완료하고, 이후 public QA workflow로 연결했다. 첫 저작의 native 6회, materialize 1회, QA 1회를 실행 전에 같은 원장에 예약했다. 이 경로를 새 `new_asset` workflow가 성공한 것으로 기록하지 않았다.

새 후보는 과거 역사적 Rock 메시를 사용하지 않은 최초 후보다. 원본 292 quads, 실제 삼각 분할 584개, 자기교차 0쌍, companion hard failure 0·unscorable 0·warning 0이다. Blender 5.0.1의 저장·재열기 inventory와 실제 preview·네 방향 진단·QA를 확인했다.

실제 이미지는 넓은 상부와 충분한 앞면 두께가 있으나 얕은 격자 요철이 체크무늬 같은 음영을 만들고, 필요한 파단 덩어리가 부족하다. 수치 직접 점수 약 0.849를 형태 통과로 사용하지 않았다. source-bound finding은 `regular_block_missing_local_fracture_volume`이다.

첫 QA의 binding에는 기존 호환 의미에 따라 `routing_version=operation_v1`이 없다. 이때 `authoring_policy.workflow.continuation()`은 `service.route_findings()`의 기존 결과를 반환하는데, 그 결과에는 `defect`가 없다. 다음 구조 수정의 `intent_action()`은 실제 intent의 defect와 route.defect 일치를 요구하므로 다음 오류가 발생한다.

```text
correction intent does not address the active finding
```

이는 예산 소진이나 Blender 실패가 아니다. 앞선 수동 job 초기화와 이번 직접 Standard 진입을 연결한 작업 어댑터가 이 호환 경계를 충분히 처리하지 못한 문제다. **첫 QA까지 연결됐다는 사실과 이후 수정도 연결된다는 사실을 구분한다.**

- 완료 QA workflow: `wf-20261107t090329z-59c28739`.
- 실패한 미실행 계획: `wf-20261107t090647z-2e922c29`. binding·state·수정 예약·Blender 실행 없음.
- [최소 재현과 잔여량](E:/CodexValidation/bag-rock-scrap-repair-20261107-run01/evidence/ROCK_CONTINUATION_BOUNDARY.json). 읽기 전용 재현에서도 같은 예외가 발생하고 소비는 증가하지 않았다.
- `authoring/resume_v002`에는 잠정 데이터 검사만 통과한 수정 초안이 있다. 이를 제출 후보·실제 개선으로 세지 않았다.
- 공통 소스 변경 금지 범위를 유지했다. 기존 binding에 버전 표식을 추가하거나 intent 검사를 생략해 강행하지 않았다. 수정 2회는 남아 있지만 이 연결 경계가 해결되기 전에는 실행 가능하다고 주장하지 않는다.

Rock의 재개 검토 지점은 `authoring_policy/workflow.py:bind_workflow`, `revision_intent.py:intent_action`, 기존 `route_findings` 반환값의 호환 처리다. 기존 기록을 migration하지 않고 현재의 명시적 intent를 어떻게 검증할지 좁혀 검토해야 한다. 이번에는 그 공통 변경을 수행하지 않았다.

## Scrap: 관찰 입력만 정정

실제 1254×1254 reference를 다시 보고 보이는 부품별 범위를 기록했다. 약 12px 불확실성을 남겼으며 관의 가려진 아래쪽이나 실제 접합 위치를 관찰 사실로 만들어 넣지 않았다.

| 부품 | 관찰 bbox, pixel 좌표 `[left, top, right, bottom]` |
| --- | --- |
| 판 | `[147, 320, 1134, 1105]` |
| 관 | `[750, 158, 1021, 427]` |
| 앞쪽 봉·보이는 끝단 | `[204, 589, 941, 851]` |

`candidate_review`는 evidence 편집을 허용하지 않고 잘못된 기준 쪽 점수도 비교할 수 없으므로, 기존 `manual_guarded`의 `technical_metadata` 수정으로 처리했다. 기존 QA나 과거 SceneSpec을 직접 고치지 않았다. 새 intent·RevisionPlan·CAS 교체·이전 소스 보존·현재 모드 build·QA 경로를 사용했다.

`metadata_only_change()`와 메시별 SHA-256 대조로 관찰 evidence와 revision note 외에는 동일함을 확인했다. 실제 재빌드의 evaluated-mesh companion에서도 hard failure·unscorable·warning은 모두 0이다. 부품 내부 자기교차 0과 부품 간 접촉 적절성은 별도다.

과거 실패 비교 보고서의 `direct_evidence_requires_review()`는 계속 true이며, 정정 후 QA 보고서는 false다. 과거 예외를 통과로 재분류하지 않았다. 새 QA는 부품별 위치·크기 차이를 정상적으로 보고한다. 기준 평가 영역이 바뀌었으므로 점수 변화를 형상 개선으로 계산하지 않는다.

이 작업의 초기 준비 입력에서 `technical_metadata`에 허용되지 않는 `previous_strategy`를 넣어 schema 검사가 거절한 기록도 보존했다. 실제 schema대로 해당 값을 비워 수정했다. 이 준비 실패들은 workflow 예약·Blender 실행 전에 발생했으며, 이미 소비한 기술 재시도나 후보 비용을 환급한 사건이 아니다.

완료 workflow는 `wf-20261107t091026z-c32733da`다. 최초 형상 1개·앞선 형상 수정 1개·이번 관찰 수정 1개로 사용자 상한 3개를 소비했다. 현재 host의 더 큰 기본값을 추가 권한으로 사용하지 않는다. 남은 QA/native 자원이 있어도 새 형상 수정은 자동 실행하지 않는다.

## 실제 산출물

| 자산 | 편집 원본 | 실제 QA PDF | 실제 beauty |
| --- | --- | --- | --- |
| Rock | [scene.blend](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_rock_20261107/blender/scene.blend) | [첫 canonical QA](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_rock_20261107/workflows/wf-20261107t090329z-59c28739/artifacts/pdf/640930982b3e.pdf) | [렌더](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_rock_20261107/qa/runs/v08-59c28739-qa/passes/beauty.png) |
| Scrap | [scene.blend](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_scrap_20261107/blender/scene.blend) | [관찰 정정 후 canonical QA](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_scrap_20261107/workflows/wf-20261107t091026z-c32733da/artifacts/pdf/640930982b3e.pdf) | [렌더](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/workspaces/fresh_scrap_20261107/qa/runs/v08-c32733da-qa/passes/beauty.png) |

SceneSpec SHA-256:

- Rock: `6ee61d60d91a25195a1cff0f13c201eeff59299fa67f8945fec64db71395c4ce`.
- Scrap: `01f8df742a2a231f1935d7aa002d60ec58202498b59c3a90a9d51c0f55f38916`.

모든 최종 파일의 전체 해시와 경로는 `REPAIR_RESULT.json`에 있다. QA PDF 각 3페이지를 실제 raster로 열어 확인했다. PDF의 일반 `직접 비교 통과`는 형태 완성을 의미하지 않으며, `수정 계획 승인 대기`는 이번에 인간 승인을 요청했다는 뜻이 아니다. standalone QA의 companion unavailable 문구와 별도로 이번 실제 companion 보고서를 보존했다. 공통 PDF 생성기는 변경하지 않았다.

## 비용·검증·정리

| 항목 | Rock 기존 → 현재 | Scrap 기존 → 현재 |
| --- | ---: | ---: |
| 저작 버전 원장 | 0 → 1 | 2 → 3 (이번은 관찰 정정) |
| 구조 수정 원장 | 0 → 0 | 1 → 2 |
| materialize | 0 → 1 | 5 → 5 |
| build | 0 → 1 | 7 → 9 |
| inventory | 0 → 2 | 9 → 12 |
| QA 예약 세트 | 0 → 1 | 3 → 4 |
| 진단·preview | 0 → 5 | 14 → 19 |
| native 예약 | 0 → 8 | 36 → 46 |
| 기술 재시도 | 1 → 1 | 0 → 0 |

이번 추가 native 실행은 Rock 8회·Scrap 10회, 합계 18회다. Scrap의 이전 36회 예약 중 실제 실행은 25회였으며 그 차이를 환급하지 않았다. 이번 10회는 실제 실행과 일치한다. Cloth를 포함한 기존 세 자산 native 예약 90회는 108회가 됐고, 실제 실행 증거 기준 68회는 86회가 됐다. 이전 회차·다른 baseline 전체를 이 합계로 환산하지 않는다.

공통 소스가 동일하므로 전체 pytest·Blender compatibility 회귀를 반복하지 않았다. 대신 실제 native receipt, QA 7패스 해시, 새로운 입력 오류 제거, metadata-only diff, 원장 prefix, 이전 terminal, 새 workflow 정상 완료와 source digest를 검증했다. 작업 준비 중 발생한 오류와 Rock의 미해결 연결 제약을 통과로 계산하지 않았다.

[임시 정리 receipt](E:/CodexValidation/bag-rock-scrap-repair-20261107-run01/evidence/CLEANUP_RECEIPT.json): 이번 PDF 검토 이미지 6개 **746,621 bytes(0.71 MiB)**를 삭제했다. 새 task 임시 폴더는 비어 있으며 관련 Blender/Python/uv 프로세스와 실제 lock/quarantine은 없다. 지속적인 `.lock.guard`는 잠금 장애로 오인해 삭제하지 않았다.

실제 모델·재현 입력·실패 초안·과거 원장·현재 QA/PDF·핵심 로그는 각각 기존 workspace와 [이번 evidence](E:/CodexValidation/bag-rock-scrap-repair-20261107-run01/evidence)에 남겼다. 이번에는 이전 작업 산출물을 추가 삭제하지 않았다.
