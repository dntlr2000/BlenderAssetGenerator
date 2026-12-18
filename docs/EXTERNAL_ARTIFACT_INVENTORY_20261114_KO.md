# BAG 외부 산출물 현황과 보존 이유 — 2026-11-14

## 조사 결론

현재 확인한 BAG 관련 일반 파일의 논리 용량은 **56,958,233,923 bytes, 약 56.96 GB**다. `CodexTemp`에는 실제 제작·복구 작업의 입력과 상당량의 테스트 복제본이 함께 있고, `CodexValidation`에는 최종 자산·실패 재현·검증·정리 이력이 있다. **현재 남아 있는 모든 파일이 파이프라인의 필수 구성요소이거나 영구 보존 증거인 것은 아니다.**

| 위치 | 확인된 최상위 작업 폴더 | 일반 파일 | 논리 용량 |
| --- | ---: | ---: | ---: |
| `E:\CodexTemp` | 304개 | 702,350개 | **53.533 GB** |
| `E:\CodexValidation` | 50개 | 174,481개 | **3.425 GB** |
| 합계 | 354개 | 876,831개 | **56.958 GB** |

Temp 수치에는 루트에 따로 있는 `qpub01.log`, `qpub03.log`, `qpub06.log`, `qpub10.log` 4개, 42,396 bytes도 포함했다. 이번 조사 보고서와 목록 자체는 위 기존 자료 합계에서 제외했다.

GB는 1,000,000,000 bytes다. 파일 길이를 더한 값이며 NTFS 실제 할당량이나 삭제 시 회수량이 아니다. 하드링크·희소 파일의 물리 저장량을 별도로 측정하거나 내용 중복을 제거하지 않았다. 같은 workspace의 여러 복제본은 각각 차지하는 경로로 집계했다. 따라서 **56.96 GB를 그대로 확보할 수 있다는 뜻이 아니다.**

## 조사 범위와 현재 사용 중인 항목

- 실제 저장소는 `Dots`, HEAD `350b8c66ec0238f478841d64917508f64121af9e`이다. 직전 11월 7일 보고의 HEAD·staged 상태를 현재 상태로 사용하지 않았다. 조사 시작 때 staged 0개, unstaged 54개, untracked 172개였으며 기존 변경을 정리하거나 수정하지 않았다.
- 11월 8일 이후 Bazooka 제작·재질·UV·QA·source 연결 검증이 추가돼 있었다. 과거 reference-fidelity 자료와 분리해 집계했다.
- 폴더명뿐 아니라 현재 저장소의 외부 경로 참조, BAG helper의 정확한 실행 경로, BAG 테스트명, 내부 `ancient_bazooka_20261108` workspace를 대조했다. 귀속이 확인되지 않은 공용 캐시·다른 프로젝트 자료는 합계에서 제외했다. 전체 두 드라이브 루트의 모든 항목을 BAG 자료라고 주장하지 않는다.
- 일반 파일 측정에서 읽기 오류 0개. **reparse point 72개는 대상을 따라가지 않았다.** 공유 캐시, 정션 대상, 열린 파일 전체의 삭제 적격성은 조사하지 않았다.
- 조사 중 `E:\CodexTemp\bazooka_qa_resume_20261113_1640\resume_qa.py`를 실행하는 Python 프로세스 **35396·10864**가 확인됐다. 이 helper와 관련 자료는 사용 중이다. 이 조사에서는 종료·재개·개입하지 않았다.
- 연결된 `wf-20261110t110539z-8b58112c`의 읽힌 state는 `waiting_for_approval / material.approval`이었다. 프로세스 존재와 state를 구분하며, 완료했다고 추정하지 않았다. 이 관측은 사용자의 새 승인 요청이 아니다.
- 측정은 실행 중인 작업과 병행된 읽기 전용 관측이며 원자적인 전체 볼륨 스냅샷은 아니다. 이후 생성되는 파일은 수치에 반영되지 않을 수 있다.

## CodexTemp: 무엇이 있고 왜 남아 있는가

| 분류 | 폴더 수 / 용량 | 실제 내용과 남은 이유 | 현재 판단 |
| --- | --- | --- | --- |
| Bazooka workspace 복제·실자산 기반 fixture | **45개 / 44.195 GB** | 원본 작업을 건드리지 않고 source 연결, material 수정, promotion, 과거 QA 읽기, crash/recovery를 확인한 사본. `s16*`, `v2cp*`, `cp14`, `hq14`, `success_alias_clone*` 등이 해당한다. | 가장 큰 정리 검토 대상. 각 사본 전체가 계속 필요하다는 개별 보존 근거까지 확인된 것은 아니다. |
| [ancient_bazooka_20261108](E:/CodexTemp/ancient_bazooka_20261108) | **1개 / 5.613 GB** | 재질 atlas·UV·geometry 입력, 소스 수정 전 자료, 실행 helper·로그·성능 프로파일, 합성 fixture, 실제 자산 복제본이 섞여 있다. | 현재 제작 계보와 연결돼 있어 통째로 일회용 캐시라고 취급할 수 없다. 내부 복제·중간 재질과 필수 재현 입력을 분리해야 한다. |
| [bazooka_snap_1108](E:/CodexTemp/bazooka_snap_1108) | **1개 / 1.826 GB** | 격리된 저장소·가상환경과 `.t/full-gate-final` 테스트 출력. `.t/full-gate-final`만 약 1.353 GB다. | 검증 환경 사본. 테스트 결과를 보존한 뒤 재생성 가능한 부분을 선별할 여지가 크다. |
| 기타 BAG 테스트·소스 검증 잔여 | **219개 / 1.369 GB** | `qa_*`, `epoch_*`, `normalpromo_*`, `metadata_*`, `verified_bytes_*` 등의 반복 pytest, 합성 workspace, 작은 소스 사본. | 존재 이유는 회귀·실패 재현이다. 모든 회차를 영구 보존해야 하는 근거는 확인하지 못했다. |
| UV 패키지 캐시 | **2개 / 0.519 GB** | [rfd928](E:/CodexTemp/rfd928), [rfs929-plateau](E:/CodexTemp/rfs929-plateau)의 `uv-cache`. 이전 정리에서 공유·사용 여부를 확인하지 못해 남겼다. | 모델·QA 결과물이 아니다. 공유 관계와 현재 사용 여부 확인 후 별도로 판단할 자료다. |
| 과거 RF 실행 helper·빈 작업 폴더 | **22개 / 7.09 MB** | `bag-rf-*`, `rf1001-*`, 전송·후보 준비·검증 스크립트. 일부 당시 receipt는 승인 대기와 원래 helper의 exact 경로/hash 의존을 보존 이유로 기록한다. | 그 당시 보존 사유이며 오늘도 회차가 열려 있다는 뜻은 아니다. 외부 보존본과 동일한지 확인 후 정리 검토 가능. |
| 이전 정리의 링크·보존 예외 | **5개 / 2.45 MB** | `af061`, `ar071`, `rc071`, `quad-authoring-20261101-run01`, `quad-visual-revalidation-20261101-run01`. 링크 테스트와 보호된 작은 재현 파일이 남았다. | 기존 정리 기록과 일치한다. 용량의 주요 원인이 아니며 링크 대상을 따라 지우면 안 된다. |
| 최근 Bazooka 실행 helper | **9개 / 24.3 KB** | `bazooka_author_*`, `bazooka_build_*`, `bazooka_resume_*`, `bazooka_qa_resume_*` 등. | 그중 QA 재개 helper는 조사 시 실제 사용 중이다. 다른 작은 helper도 출처·재현용 사본을 확인해야 한다. |

용량이 큰 복제본의 대표 위치:

| CodexTemp 하위 폴더 | GB | 검증 용도·주요 내용 |
| --- | ---: | --- |
| [qa_source_succession_20261110_01](E:/CodexTemp/qa_source_succession_20261110_01) | 2.221 | source successor와 partial workflow의 실제 사본 reconcile 검증. 내부 workspace 약 2.109 GB. |
| [qsr_phase_benchmark01](E:/CodexTemp/qsr_phase_benchmark01) | 2.109 | 같은 자산 사본을 이용한 검증 단계 성능 측정. 결과 기록에는 native 실행·publication 없음. |
| [promotion_repaired_cp01](E:/CodexTemp/promotion_repaired_cp01) | 2.104 | 수정한 promotion/material context의 사본 검증. |
| `s16recoverycp01/02/04`, `s16diagnosticcp03` | 각각 약 2.080–2.082 | QA strategy·재개·진단용 실제 workspace 복제본. |
| `s16cp`, `s16cp02` | 각각 약 1.962 | structural16 관련 사본 검증. |
| `m15cp`, `v2cp`, `v2cp02`, `hq14` | 각각 약 1.728–1.744 | 재질 source/과거 QA 증거의 실제 사본 검증. |
| `cp14`, `normal_promotion_copy01`, `spiral12_admission_clone01`, `uv_diag_copy01` | 각각 약 1.348–1.555 | 재질14·정상 승격·형상/UV 진입 검증. |
| `success_alias_clone02/03/04/05`, `rejected_clone01`, `armor_frozen_public_clone01` | 각각 약 1.062–1.201 | 성공 alias·거절·고정된 source의 공개 host 경로 검증. |

특히 다음을 혼동하지 않아야 한다.

- `ancient_bazooka_20261108/material_source_copy01`·`02` 안의 자산 사본이 **각각 약 1.544 GB**, 둘 합계 약 3.087 GB다. 위 5.613 GB 안에 포함되므로 합계에 다시 더하지 않는다.
- 같은 작업 폴더의 큰 비중은 PNG 약 2.345 GB, content-addressed `.blob` 약 1.705 GB, JSON 약 1.095 GB다. `.blend`만 큰 것이 아니다.
- `bazooka_snap_1108/.t/full-gate-final/test_oversized_binary_rejected0/scene.blend` 및 `...rejected1/...`는 각각 **536,870,913 bytes**인 크기 제한 거절 테스트 입력이다. 실제 완성 에셋 두 개가 아니다. 물리 할당량은 이번에 검증하지 않았다.
- `bag-fresh-three-20261107-run01`, `bag-rock-scrap-repair-20261107-run01` 등 **9개 폴더는 일반 파일이 없는 빈 껍데기**다. 목록은 SUMMARY.json에 있다. 폴더가 보인다는 사실만으로 큰 산출물이 남아 있다고 해석하지 않는다.
- 현재 실행 중인 helper 외 모든 복제본에 대해 ‘사용 중이 아님’이나 ‘안전하게 전체 삭제 가능’을 검증한 조사는 아니다.

## CodexValidation: 무엇이 있고 왜 남아 있는가

| 분류 | 폴더 수 / 용량 | 주요 위치·내용 | 보존 이유 |
| --- | --- | --- | --- |
| 과거 scratch 외부 보관소 | **1개 / 969.43 MB** | [bag-v091-residual-cleanup-20260930-run01](E:/CodexValidation/bag-v091-residual-cleanup-20260930-run01): `payload` 905.75 MB와 압축 inventory·removal plan·receipt | 프로젝트 `.b/.t` 등 48개 루트 제거 당시 비캐시 파일을 외부 복사하고 중복 통합했다. 과거 임시자료 복원을 위해 남긴 보관소이며 현재 BAG 런타임은 아니다. |
| 사각형 저작·최근 자산 검증 | **12개 / 986.75 MB** | `quad-authoring-*`, `quad-visual-*`, `wood-volume-*`, `authoring-policy-*`, `authoring-flow-fix-*`, `rock-continuation-*`, `bag-authoring-reeval-*`, `bag-fresh-three-*`, `bag-rock-*` | 편집 `.blend`·reference·재현 메시·SceneSpec·QA 이미지/PDF·소비·실패 finding·소스/검증 snapshot을 보존한다. 테스트 합격과 실제 형상 미달을 구분하기 위한 자료다. |
| 과거 reference-fidelity | **19개 / 612.92 MB** | `bag-rf-*`, `bag-rust-outline-*`, `rf1001-*`, `rf-winding-fix-*`, `rf-supersedes-*`, `rf-mandate-*`, `bag-cloud-evidence-*` | 관찰·후보·전후 비교·승인·소비·실패 및 공통 결함 재현. 종료된 회차의 기록이며 현재 baseline의 성공 실적으로 자동 승계할 자료가 아니다. |
| 과거 5자산 전달 묶음 | **1개 / 384.04 MB** | [bag-five-assets-20260930-5f74dbca](E:/CodexValidation/bag-five-assets-20260930-5f74dbca): Plastic/Rust/Wood/Crystal/Laser ZIP, reference ZIP, transfer index·hash receipt | 원래 receipt의 `cloud_download_integrity`가 `pending`이다. 이번에 클라우드 사본을 검증하지 않았으므로 업로드 기록만으로 로컬 ZIP이 중복이라고 단정할 수 없다. |
| v0.9.1 종료·릴리스·문서 이전 | **5개 / 212.29 MB** | `bag-v091-archive-*`, `bag-v091-tidy-*`, `rf-closeout-*`, `rf-reassessment-*`, `rf-release-*` | 릴리스/종료 증거, 소스 식별정보, 원경로→보존경로 매핑. 프로젝트 HANDOFF와 보존 안내에서 참조한다. |
| 과거 삭제·분류·최소 이력 | **6개 / 159.06 MB** | `bag-history-cleanup-*`, `bag-completed-retirement-*`, `bag-workspace-*`, `bag-archive-retirement-*` | 무엇을 왜 삭제했는지와 최소 원본 reference·이력을 남긴다. 삭제한 모델·production package 전체를 복원하는 백업은 아니다. |
| 최근 Bazooka source·재개 증거 | **2개 / 82.54 MB** | [ancient_bazooka_20261108](E:/CodexValidation/ancient_bazooka_20261108), [ancient_bazooka_prebinding_20261110_01](E:/CodexValidation/ancient_bazooka_prebinding_20261110_01) | 변경 전 소스 ZIP/bundle·수정 전 파일·실제 명령/검증·reconcile 결과·진행 중 재개 로그. 작은 evidence 폴더와 Temp의 대형 workspace 사본이 연결돼 있다. |
| 업그레이드·CI 회귀 | **3개 / 17.34 MB** | `bagcp-261008-5a25f0af`, `ci-b59094c-*`, `ci-png-fix-*` | 수정 전 source/index, 실제 회귀·Blender 결과, 환경 실패와 복원 자료. 과거 결과를 오늘 HEAD의 신규 합격으로 바꾸지 않는다. |
| 개별 방패 제작 | **1개 / 0.90 MB** | [magicshield-261031-faa166fc](E:/CodexValidation/magicshield-261031-faa166fc) | BAG로 수행한 authoring 명령·로그. Rock/Cloth 작업과는 별개의 작은 증거다. |

최근 Rock·Scrap 결과의 위치를 특히 구분한다.

- [bag-fresh-three-20261107-run01](E:/CodexValidation/bag-fresh-three-20261107-run01)은 **120.94 MB**이며 실제 Rock·Scrap·Cloth workspace가 있다. 그 안의 workspace 부분은 약 **82.26 MB**다. 별도로 과거 기록 ZIP·정리 계획·보고가 있다.
- [bag-rock-scrap-repair-20261107-run01](E:/CodexValidation/bag-rock-scrap-repair-20261107-run01)은 **10.64 MB**이며 앞선 입력 오류 수정·QA 재개·비용·보존 검사와 미해결 Rock 연결 문제를 기록한다. 모델 전체가 여기로 옮겨진 것은 아니다.
- [quad-authoring-20261101-run01](E:/CodexValidation/quad-authoring-20261101-run01)은 **104.99 MB**이며 Cloth/Rock/Wood의 저작 원본·QA·후속 관찰이 남는다. 과거 성공/미달 판정은 해당 원본 기록의 의미를 유지한다.

모델과 무관하게 큰 조사 목록도 남아 있다.

| 예 | 현재 논리 용량 | 왜 남겼는가 |
| --- | ---: | --- |
| `bag-authoring-reeval-20261107-run01/evidence/audit-change-value/retention/inventory-after-full03.json` + `inventory-fixture-roots.json` | **153.44 MB** | 당시 정리 전후 파일 목록·참조 대조. 해당 작업 폴더 전체 325.85 MB의 상당 부분이다. |
| `rf-winding-fix-20260929-run01/evidence/cleanup-plan.json` | **94.49 MB** | 정확한 정리 계획. winding 결함 재현 그 자체의 크기가 아니다. |
| `rock-continuation-20261107-run01/evidence/cleanup/inventory-01.json` + `delete-journal-*.jsonl` | **78.55 MB** | 정리 대상·실제 처리의 원본 목록. 해당 폴더 전체는 210.92 MB다. |
| `bag-five-assets-20260930-5f74dbca/evidence/asset-inventory*.json` 중 두 대형 목록 | **71.12 MB** | 전달 묶음 선정과 원본 식별. 실제 asset ZIP과 별개다. |

이 목록은 무손실 압축·중복 조사 여지가 있지만, 이번에 압축하거나 경로를 바꾸지는 않았다.

## ‘남겨둔 이유’의 구분과 현재 판단

1. **명시적 보존 근거가 있다:** 최종/최선 모델과 QA, 실패 재현, 실행 source, 이전 승인·소비·terminal, 삭제 영수증과 필수 매핑. 원본 기록과 프로젝트 문서에서 이유를 확인했다.
2. **당시 정리 예외다:** 링크를 포함한 작은 fixture, 공유 여부가 확인되지 않은 cache, 승인 대기 당시 exact helper 의존. 옛 보존 메모가 오늘도 실행 대기 상태라는 뜻은 아니다.
3. **최근 제작의 진행 중 자료다:** Bazooka 재개 프로세스와 그 helper·입력·원본/rollback 관계. 이번에는 읽기만 했고 실행에 개입하지 않았다.
4. **테스트 후 남은 사본이다:** Temp에 다수의 전체 workspace 복제본·회차별 pytest가 존재한다. 만들 때의 검증 목적은 확인되지만 전체 사본을 모두 계속 보존할 필요성은 입증되지 않았다. 이를 모두 ‘필수 증거라서 못 지운다’고 설명하는 것은 부정확하다.

과거에 폐기 요청한 **`E:\CodexValidation\bag-v091-scratch-archive-20260930-run01`은 현재 존재하지 않는다.** 현재 969.43 MB인 `bag-v091-residual-cleanup-20260930-run01`은 이름이 비슷한 별도 보관소다. 두 개를 혼동하지 않았다.

새 작업을 시작하는 BAG의 일반 실행에 이 모든 과거 검증 폴더가 필요한 것은 아니다. 다만 기존 작업을 정확한 source·hash·비용으로 재개하거나 과거 결과를 검증할 때는 외부 참조가 필요할 수 있다. 이번 조사만으로 개별 파일의 모든 inbound 참조와 현재 사용 관계를 검증한 것은 아니므로, 삭제 가능 여부와 실제 회수량은 별도 선별 대상이다.

용량을 고려한 후속 검토 순서는 **진행 중 작업과 분리한 Temp 복제본 → 큰 pytest/가상환경 사본 → 재생성 가능한 cache → 보존 기록의 무손실 압축**이 합리적이다. 최종 자산·현재 소비/승인·미해결 재현·현재 재개 입력을 먼저 버리는 순서는 권하지 않는다. 이번 요청으로 이 계획을 실행하지 않았다.

## 전체 목록·근거와 이번 작업의 변경

- [폴더별 전체 목록과 보존 이유 CSV](E:/CodexValidation/bag-external-inventory-20261114-run01/evidence/DIRECTORY_PURPOSES.csv): 354개 폴더, 정확한 절대경로·bytes·파일 수·귀속 근거·분류.
- [집계 JSON](E:/CodexValidation/bag-external-inventory-20261114-run01/evidence/SUMMARY.json), [분류된 상세 JSON](E:/CodexValidation/bag-external-inventory-20261114-run01/evidence/CLASSIFIED_ROOTS.json).
- 원측정은 같은 evidence의 `INVENTORY.json`, `SUPPLEMENT.json`, `ADDITIONAL_VERIFIED.json`. 상위 용량 항목·확장자·문서/receipt 후보·스킵한 링크를 포함한다. 전체 파일별 SHA-256 무결성 감사나 삭제 계획은 아니다.
- 이전 보존 근거: [외부 보관 안내](E:/Playground/BlenderAssetGenerator/docs/reference_fidelity_closeout/STORAGE_ORGANIZATION_KO.md), [이전 정리 후보](E:/Playground/BlenderAssetGenerator/docs/reference_fidelity_closeout/CLEANUP_CANDIDATES_20261010_KO.md), [신규 3자산 과거 파생물 정리](E:/Playground/BlenderAssetGenerator/docs/FRESH_THREE_ASSET_RETENTION_20261107_KO.md), [Rock·Scrap 재검증](E:/Playground/BlenderAssetGenerator/docs/ROCK_SCRAP_INPUT_REPAIR_20261107_KO.md).

**기존 파일 삭제·이동·압축·내용 수정 0회, 자산/Blender/QA 재실행 0회, commit·push 0회다.** 새로 만든 것은 이 보고서와 이번 읽기 전용 조사 도구·목록·검증 기록뿐이다. 별도 임시 모델·복제본·렌더·cache를 생성하지 않았고 확보 용량은 **0 bytes**다. 기존 잔여물은 보고 요청의 범위에 따라 그대로 두었다. 이번 측정 원본은 목록의 출처와 측정 범위를 확인하기 위해 보존한다.
