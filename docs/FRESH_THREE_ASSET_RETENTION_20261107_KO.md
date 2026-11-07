# Rock·Scrap·Cloth 과거 파생물 정리 — 2026-11-07

사용자의 신규 저작·기존 자료 정리 요청에 따른 실행 기록이다. 과거 모델을 새 자산의 출발점으로 사용하지 않으며, 과거 소비·실패·인간 승인 기록을 초기화하지 않는다.

## 정확한 범위

현재 원본 `item_rock.png`, `item_scrap.png`, `item_cloth.png`의 SHA-256으로 연결된 독립 workspace 9개, 3,117개 파일, 약 503.29 MiB를 조사했다. 중첩 shadow workspace는 중복 집계하지 않았다. 이 전체가 삭제 대상은 아니다.

- [원본 파일별 inventory](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/retention/INVENTORY.json)
- [검증된 기록 보관소](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/retention/immutable_records.zip): 1,910개 원본 바이트, 18,424,057 bytes. SHA-256 `2d1a14322605886d3f813d4c736ecd7efbe1f2c683c87853083b0c9627748d98`.
- [압축본 재열기·개별 해시 검증](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/retention/ARCHIVE_VERIFICATION.json).
- [최종 정확한 삭제 목록과 보존 목록](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/retention/DELETE_PLAN_FINAL.json): SHA-256 `d64b74e2e88c25e4da3bb5343a265cd7bed8c311fe5d981c520d28c30705bd35`, 후보 571개, 127,529,423 bytes(121.62 MiB).

## 보존과 재실행 한계

원본 input/reference, 모든 machine JSON·요청·승인·mandate·원장·attempt·receipt·terminal·history, 재현 스크립트·메시 데이터·삼각 분할 기록은 보존한다. canonical `.blend`, 대표 preview, 최근 최종 QA와 마지막 후보 비교, 기존 문서가 직접 가리키는 파일, 실제 납품물·텍스처도 보존한다. Rock v003 교차 재현의 메시·삼각 분할·검사 소스 및 이 범위 밖의 공통 실행 소스 스냅샷은 삭제하지 않는다.

삭제 후보는 대체된 build/diagnostic `.blend`, 중복 또는 이전 렌더·PDF다. reference 해석용 mask와 analysis 이미지는 최종 목록에서 추가 제외했다. 파일별 해시·절대경로·정션·열린 파일·관련 프로세스를 검사하고 변경/잠금/소유권 불명 항목은 건너뛴다. 루트 재귀 삭제나 ACL 변경은 하지 않는다.

과거 기록은 변경하지 않는다. 삭제한 중간 이미지/모델을 참조하는 과거 locator는 이력이며, 그 회차 전체의 바이트 단위 재실행/재열기는 더 이상 보장하지 않는다. 보존된 소스·대표 결과로 원인과 소비를 확인하는 최소 기록이다. 이 정리는 schema migration이나 과거 성공 재분류가 아니다.

## 실행 결과

삭제 전 계획을 먼저 기록하고, [호스트 파일 삭제 receipt](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/retention/DELETE_RECEIPT.json)와 [삭제 후 검증](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/retention/POST_DELETE_VERIFICATION.json)을 남겼다.

- 실제 삭제: **571개, 127,529,423 bytes = 121.62 MiB**. 건너뜀 0개, ACL 변경 0회, 루트 재귀 삭제 0회.
- 원위치 보존 2,546개 파일의 SHA-256 일치. 압축본 1,910개 항목 재열기·해시 일치. 과거 machine 기록 변경 0개.
- 새 압축 기록 17.57 MiB를 차감한 정리 순효과는 약 **104.05 MiB**다. 이번 신규 자산과 증거 생성량을 포함한 E: 전체 여유 공간 변화와는 다르다.
- 삭제한 파생물의 정확한 경로는 [개별 삭제 journal](E:/CodexValidation/bag-fresh-three-20261107-run01/evidence/retention/DELETE_JOURNAL.jsonl)에 있다. 목록 밖 파일은 삭제하지 않았다.
