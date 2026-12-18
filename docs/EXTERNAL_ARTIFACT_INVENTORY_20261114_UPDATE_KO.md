# BAG 외부 산출물 재조회 — 2026-11-14 17시대 KST

## 현재 결론과 직전 조사와의 차이

현재 확인된 BAG 관련 산출물의 논리 용량은 **15,955,629,598 bytes, 약 15.96 GB**다. [같은 날 새벽의 조사](EXTERNAL_ARTIFACT_INVENTORY_20261114_KO.md)에 기록한 56.96 GB는 현재 값이 아니다. 이전 보고서와 측정 기록은 수정하지 않고 이 후속 보고서로 차이를 남긴다.

| 위치 | 현재 확인된 폴더 | 일반 파일 수 | 현재 논리 용량 | 이전 논리 용량 |
| --- | ---: | ---: | ---: | ---: |
| `E:\CodexTemp` | 267개 | 540,340개 | **12.525 GB** | 53.533 GB |
| `E:\CodexValidation` | 51개 | 174,571개 | **3.430 GB** | 3.425 GB |
| 합계 | 318개 | 714,911개 | **15.956 GB** | 56.958 GB |

이번 조사 자체의 새 보고서·목록은 현재 합계에서 제외했다. Temp의 루트 로그 4개는 포함한다. GB는 1,000,000,000 bytes이며 파일 길이 합계다. NTFS 실제 할당량, 하드링크·희소 파일 차이, 삭제 시 회수량을 뜻하지 않는다.

- 이전에 확인한 대형 검증 사본 **43개는 현재 원래 경로에 없다.** `s16*`, `v2cp*`, `hq14`, `cp14`, `success_alias_clone*`, `rejected_clone01` 등이 해당한다.
- `rfd928`, `rfs929-plateau`의 이전 UV 캐시 합계 약 519 MB는 현재 **일반 파일 0 bytes**다. 폴더는 남아 있다.
- 새 UV 계약·추출 검증과 시각 검토용 Temp 폴더 6개가 추가됐다. `ghp_1112_74`와 Bazooka evidence의 내용도 증가했다.
- 이전 조사 기록 `bag-external-inventory-20261114-run01` 약 4.31 MB는 이번에는 기존 BAG 자료로 포함했다.
- 두 관측 사이 논리 용량 차이는 약 **41.00 GB 감소**다. 이번 조사에서 삭제·이동하지 않았고, 경로가 사라진 항목의 삭제/이동 주체·방법·실제 회수량을 이 값으로 단정하지 않는다.

## CodexTemp에 남은 자료

| 위치·분류 | 용량 | 무엇이 있는가 | 왜 남아 있는가 / 현재 판단 |
| --- | ---: | --- | --- |
| [ancient_bazooka_20261108](E:/CodexTemp/ancient_bazooka_20261108) | **5.613 GB** | 재질 atlas·UV 입력·테스트·실행 스크립트·소스 snapshot·재현 로그와 내부 workspace 복제본 | 제작·실패 재현·복구 입력이 섞인 작업 묶음이다. 전체가 필수 증거인 것은 아니며 내부 중복 사본과 필수 입력을 구분해야 한다. |
| [qa_source_succession_20261110_01](E:/CodexTemp/qa_source_succession_20261110_01) | **2.221 GB** | 실제 Bazooka workspace와 소스 복제본, source successor·partial workflow reconcile 결과 | 원본 작업을 변경하지 않고 기존 비용·기록을 유지한 재개 경로를 검증한 사본이다. 검증 목적은 확인되지만 전체 사본의 지속 보존 필요성까지 입증한 것은 아니다. |
| [uv_diag_copy01](E:/CodexTemp/uv_diag_copy01) | **1.348 GB** | Bazooka workspace·UV 관련 비교/진단용 사본 | 원본과 분리한 UV 진단 및 parent 검증에 사용됐다. 현재 전체 사본이 실행 필수요소인지는 별도 참조 확인이 필요하다. |
| [bazooka_snap_1108](E:/CodexTemp/bazooka_snap_1108) | **1.826 GB** | 격리 저장소·가상환경·pytest 출력·작은 workspace | 소스/환경을 고정한 회귀 검증용 사본이다. `.t/full-gate-final`만 약 1.353 GB이며 재생성 가능한 테스트 자료 비중이 크다. |
| 기타 BAG 테스트·소스 검증 223개 폴더 | **1.508 GB** | `qa_*`, `epoch_*`, `metadata_*`, `verified_bytes_*`, 새 `uv_*` 테스트·합성 fixture·작은 소스 사본 | 반복 회귀와 결함 재현에 사용됐다. 각 회차를 모두 영구 보존해야 하는 근거는 확인되지 않았다. |
| 과거 실행 스크립트·빈 작업 폴더 22개 | **7.09 MB** | `bag-rf-*`, `rf1001-*` 등의 후보 준비·전송·진단 helper | 일부 과거 receipt는 당시 승인 대기, 원래 스크립트 경로/hash 의존을 보존 이유로 명시한다. 그 당시 메모를 현재 실행 대기 상태로 읽으면 안 된다. |
| 링크·보존 예외 5개 | **2.45 MB** | `af061`, `ar071`, `rc071`, `quad-authoring-*`, `quad-visual-revalidation-*`의 잔여 fixture | 이전 정리에서 링크 경계나 보호된 재현 파일을 제외했다. 대용량의 주원인이 아니다. |
| 최근 저작·검토·재개 helper 11개 | **32.8 KB** | `bazooka_*`, `bag_host_review_20261114_01` 등의 실행 스크립트 | 정확한 workflow·소스에 연결된 작업용 코드다. 프로세스가 종료됐다는 이유만으로 재개용 사본까지 불필요하다고 단정하지 않는다. |
| 이전 UV 캐시 2개 | **0 bytes** | `rfd928`, `rfs929-plateau`의 빈 디렉터리 구조 | 이전 캐시 용량은 현재 남아 있지 않다. |

세부적으로 `ancient_bazooka_20261108/material_source_copy01`·`02`에는 **각각 약 1.544 GB**의 사본이 남아 있다. 두 사본은 위 5.613 GB 안에 포함된다. 이를 별도 용량으로 다시 더하지 않는다. 같은 상위 폴더에서는 PNG 약 2.345 GB, `.blob` 약 1.705 GB, JSON 약 1.095 GB가 큰 비중을 차지한다. 모델 `.blend`만 큰 것이 아니다.

`bazooka_snap_1108/.t/full-gate-final`의 `test_oversized_binary_rejected0/scene.blend`·`...rejected1/scene.blend`는 각각 536,870,913 bytes인 **크기 제한 거절 테스트 입력**이다. 실제 완성 모델 두 개가 아니다. 실제 디스크 할당량은 별도로 측정하지 않았다.

새로 확인된 자료:

- `uv_contract_candidate_20261114_01`: UV 관련 변경 후보를 분리해 검토하는 소스·schema·테스트 사본.
- `uv_extraction_native_20261114_01`: 실제 Blender 5.0.1의 합성 UV 추출 smoke 기록. `result02.json`은 합성 검증 통과와 별도로 `asset_repair_verified=false`, `production_execution_enabled=false`를 명시한다.
- `uv_lifecycle_authorized_20261114_03`, `uv_resume_regression_20261114_02`: lifecycle·재개·권한/해시 부정 사례의 회귀 fixture.
- `bazooka_visual_review_20261114_0440`, `bag_host_review_20261114_01`: 실제 QA 검토 준비와 공개 host 연결용 helper. 이번 조사에서는 실행하지 않았다.

## CodexValidation에 남은 자료

| 분류 | 용량 | 주요 위치·내용 | 보존 이유 |
| --- | ---: | --- | --- |
| 사각형 저작·Wood/Rock/Scrap/Cloth 검증 | **986.75 MB** | `quad-authoring-*`, `quad-visual-*`, `authoring-policy-*`, `authoring-flow-fix-*`, `rock-continuation-*`, `bag-authoring-reeval-*`, `bag-fresh-three-*`, `bag-rock-*` | 실제 `.blend`·재현 메시/SceneSpec·reference·QA 이미지/PDF·실패 finding·소비 원장·소스/검증 snapshot. 성공과 형태 미달을 원본 근거로 확인하기 위한 자료다. |
| [bag-v091-residual-cleanup-20260930-run01](E:/CodexValidation/bag-v091-residual-cleanup-20260930-run01) | **969.43 MB** | 프로젝트 `.b/.t` 등 제거 시 외부로 보존한 payload 905.75 MB와 inventory·삭제 매핑·receipt | 과거 임시자료를 복원하거나 당시 삭제를 추적하기 위해 보관했다. 현재 BAG 일반 실행의 필수 구성요소는 아니다. |
| 과거 reference-fidelity 후보·검증 | **612.92 MB** | `bag-rf-*`, `bag-rust-outline-*`, `rf1001-*`, `rf-winding-fix-*`, `rf-supersedes-*` 등 | 과거 관찰·후보·비교·승인·소비·실패와 winding 결함 재현. 종료된 과거 회차의 이력이며 현재 baseline 성공으로 승계하지 않는다. |
| [bag-five-assets-20260930-5f74dbca](E:/CodexValidation/bag-five-assets-20260930-5f74dbca) | **384.04 MB** | Plastic/Rust/Wood/Crystal/Laser ZIP·reference ZIP·transfer index·hash receipt | 과거 전달/보존 묶음이다. 원래 receipt의 클라우드 다운로드 무결성은 pending이며, 이번에도 클라우드 대체본을 검증하지 않았다. |
| v0.9.1 종료·릴리스·문서 이전 기록 | **212.29 MB** | `bag-v091-archive-*`, `bag-v091-tidy-*`, `rf-closeout-*`, `rf-reassessment-*`, `rf-release-*` | HANDOFF에서 연결하는 릴리스·종료·원경로→보존경로 매핑과 소스 증거. |
| 과거 삭제·분류·최소 이력 | **159.06 MB** | `bag-history-cleanup-*`, `bag-completed-retirement-*`, `bag-workspace-*`, `bag-archive-retirement-*` | 무엇을 왜 제거했는지, 어떤 reference·소비·최소 증거를 남겼는지 기록한다. 전체 모델/package의 복원본은 아니다. |
| 최근 Bazooka 검증·재개 증거 | **83.22 MB** | [ancient_bazooka_20261108](E:/CodexValidation/ancient_bazooka_20261108), [ancient_bazooka_prebinding_20261110_01](E:/CodexValidation/ancient_bazooka_prebinding_20261110_01) | 소스 ZIP/bundle·수정 전 원본·실행/검증 로그·실제 QA 검토·현재 UV 변경 후보의 증거. |
| 업그레이드·CI 회귀 | **17.34 MB** | `bagcp-261008-5a25f0af`, `ci-b59094c-*`, `ci-png-fix-*` | 이전 source/index·patch·회귀/Blender 증거·미통과 원인. |
| 이전 산출물 조사 기록 | **4.31 MB** | `bag-external-inventory-20261114-run01` | 직전 측정값·폴더 귀속·보존 이유·프로세스 관측. 오늘 달라진 상태와 비교하기 위해 유지한다. |
| 개별 방패 제작 | **0.90 MB** | `magicshield-261031-faa166fc` | BAG를 이용한 별도 방패 authoring 명령·로그. |

Rock·Scrap·Cloth의 실제 결과는 [bag-fresh-three-20261107-run01](E:/CodexValidation/bag-fresh-three-20261107-run01)에 있다. 전체 약 **120.94 MB**, 그 안의 workspace는 약 **82.26 MB**다. [bag-rock-scrap-repair-20261107-run01](E:/CodexValidation/bag-rock-scrap-repair-20261107-run01)은 별도의 **10.64 MB** 오류 수정·QA 재개·소비·보존 검사 기록이며 모델 전체를 옮긴 장소가 아니다.

큰 용량 중에는 모델이 아닌 조사 목록도 있다. `bag-authoring-reeval-*`의 두 inventory는 합계 약 **153.44 MB**, `rf-winding-fix-*`의 `cleanup-plan.json`은 약 **94.49 MB**, `rock-continuation-*`의 주요 cleanup inventory/journal은 약 **78.55 MB**다. 정확한 목록을 남기려는 보존 목적이 있으나 압축·중복 점검 여지는 별도 검토할 수 있다.

이미 폐기했던 **`bag-v091-scratch-archive-20260930-run01`은 현재도 없다.** 현재 969.43 MB인 `bag-v091-residual-cleanup-20260930-run01`은 별개 보관소다.

## 지금 무엇을 보존해야 하는가

모든 잔여물을 ‘필수 증거라서 남겼다’고 설명하는 것은 부정확하다. 다음 세 경우를 구분한다.

1. **보존 이유가 확인된 결과·이력:** 최종/최선 모델, 실제 QA, 재현 source, 승인·소비·terminal, 실패 재현, 삭제 receipt와 매핑. 과거 결과의 의미와 미해결 지점을 유지하는 데 필요하다.
2. **검증 목적은 확인되나 전체 보존 필요성은 미확인인 사본:** Temp의 반복 workspace·pytest·환경 복제본. 현재 파이프라인의 일반 제작에 모두 필요한 자료는 아니다. 최소 증거와 중복 payload를 구분할 정리 여지가 있다.
3. **원래 보류/예외로 남긴 자료:** exact 경로 의존 helper, 링크 fixture, 공유 여부가 불명확했던 cache. 이전 메모를 현재 권한·실행 상태로 해석하지 않는다. 이번에는 두 UV 캐시가 비어 있음을 확인했다.

**17:26 KST 프로세스 조회에서 BAG 관련 Blender/Python/uv 프로세스는 0개였다.** 앞선 QA 재개 helper의 로그에는 종료 시각이 있다. 다만 workflow는 `waiting_for_agent / qa.visual_reading`이므로 자산 제작이 완성됐다고 말할 수 없다. 재개에 필요한 원본·원장·QA 검토 자료는 보존 대상이다. 이 조사로 workflow를 재개하거나 인간 수용을 기록하지 않았다.

## 조사 근거와 변경 범위

- [현재 상세 inventory](E:/CodexValidation/bag-external-inventory-20261114-run02/evidence/CURRENT_INVENTORY.json): 현재 크기, 이전 대비 변화, 없어진 43개 경로, 새 폴더와 관측 상태.
- [현재 폴더 상태·보존 이유 CSV](E:/CodexValidation/bag-external-inventory-20261114-run02/evidence/CURRENT_DIRECTORY_STATUS.csv): 현재 존재하는 318개와 원위치에서 없어진 43개를 명시적으로 구분한다.
- [현재 프로세스 관측](E:/CodexValidation/bag-external-inventory-20261114-run02/evidence/PROCESS_OBSERVATION.json).
- 현재 HEAD `350b8c66ec0238f478841d64917508f64121af9e`, branch `Dots`. 공통 소스나 기존 staged/unstaged 변경을 수정하지 않았다.
- 기존에 귀속을 확인한 폴더를 전부 재측정하고 새 BAG 관련 폴더 6개를 추가 확인했다. 다른 프로젝트와 귀속 불명 공용 cache는 BAG 합계에서 제외했다. 신규 `placed-items-20261114-8c71f2`는 Unity 검증 자료로 제외했다.
- 읽기 오류 0개, reparse point 72개 대상 미추적. 전체 파일의 hash 재검증, 모든 inbound 참조 또는 삭제 적격성 검사가 아니다. 실행 중 변경 가능성이 있는 순차 관측이며 원자적 볼륨 snapshot은 아니다.

이번에는 **기존 파일 삭제·이동·압축·내용 변경 0회, 자산/QA 실행 0회, commit·push 0회**다. 새로 만든 것은 이 문서와 재조회 도구·측정 기록뿐이다. 임시 모델·렌더·검증 복제본·cache를 만들지 않았으므로 이번 작업의 확보 용량은 **0 bytes**다. 기존 자료는 보고 요청 범위에 따라 그대로 두었다. 새 조사 증거는 이전/현재 수치와 보존 이유의 근거로 남긴다.
