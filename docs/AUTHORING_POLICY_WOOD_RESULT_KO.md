# 제작 우선 정책과 Wood 추가 실증 결과

2026-11-06. 정책 보완은 구현했고 Wood는 부분 개선 후 승인된 추가 예산 경계에서 종료했다. 공통 정책 구현 성공을 Wood의 전체 시각 통과나 인간 수용으로 계산하지 않는다. commit·push는 하지 않았다.

## 변경 전 기준과 백업

- 시작 branch `Dots`, HEAD `d150236be4b060df31cfde0e385905dd7b52b293`, 기존 staged 22개를 보존한 상태에서 시작했다.
- [변경 전 정책 백업](policy_backups/20261106-before-improvement-policy/README_KO.md): Git에 등록된 정책·구현·schema·검사·설정 등의 실제 작업 트리 바이트 1,531개. 사용자 workspace/reference/인증정보는 제외했다.
- `policy-source.zip`: 6,290,101 bytes. SHA-256 `3bd95715e8012d3267727bf363ce44589e41dbdf6c74dc2756a563df361312c0`.
- ZIP을 다시 열어 모든 항목의 해시를 대조했다. 기존 staged/unstaged diff와 파일별 manifest도 보존했다. 과거 AGENTS는 ZIP 내부에만 있어 활성 지침으로 탐색되지 않는다.
- 백업은 원문 CRLF와 diff 공백까지 보존하며 `.gitattributes` 예외는 이 백업 디렉터리에만 한정했다. 복원은 새 사용자 변경과 비교하는 명시적 작업이며 자동 덮어쓰기/reset 절차가 아니다.

## 실제로 줄어든 승인과 유지한 경계

[정책 계약과 예산](authoring_policy.md)의 `improvement_first_v1`이 새 제작 요청의 기본값이다. 기존 프로필 없는 작업 및 `legacy_interactive`는 원래 의미를 유지한다.

| 범위 | 실제 처리 |
|---|---|
| Standard proxy·상세 형상·swatch·QA, 범위 내 후보 수정/승격 | 별도 호스트 정책 권한과 유한 비용으로 진행. 미래 산출물의 사용자 승인 JSON을 대신 만들지 않음 |
| AQ 제작·수정·QA | additive Envelope 0.4 / budget 0.5 / funding 0.2 / loop 0.5로 같은 기존 제작·closure·promotion 경로 연결 |
| 계획·조사 요청 | 실행 권한 생성 안 함. Standard는 분석 단계, AQ는 job/session 생성 전 종료 |
| 시각 미달·추정치·검토 불일치 | source-bound finding에 따라 같은 job과 기존 소비 안에서 수정 |
| 메시 결함·명백한 회귀 | 해당 후보 채택 금지. 원인과 소비를 보존하고 예산이 있으면 수정 |
| 동일 결함·동일 전략 두 번 정체 | 남은 수정 횟수 안에서 최대 한 번 전략 전환 |
| source/reference/hash 무결성·권한 초과·복구 실패·예산 소진 | 차단 또는 종료. 과거 evidence/terminal을 고치지 않음 |
| 최적화·납품 베이크·export·package·clean import | 제작 mandate의 범위 밖. 실제 결과와 별도 실행 범위에 대한 사용자 결정 전 실행하지 않음 |

CLI/MCP 기존 계획 진입점에 같은 정책/목적 선택을 추가했다. 새 public tool이나 임의 Blender 코드 실행 권한은 추가하지 않았다. 기존 승인·CAS·rollback 경로와 생성 schema, AGENTS 및 관련 스킬 설명을 함께 맞췄다. 프로젝트 스킬을 임의로 실행하지 않았고 Computer Use도 사용하지 않았다.

## 검증과 실행 소스

[실행 소스 및 검증 영수증](E:/CodexValidation/authoring-policy-20261106-run01/evidence/execution_source.json)의 공통 실행 소스 SHA-256:

`1f40bf9e706c6a6ec07b6a6441786834255a6738d51eff90196e3ce362cb00fb`

| 검증 | 결과와 한계 |
|---|---|
| 전체 pytest | 4,925 passed / 167 skipped / 25 failed. 실패 25개는 기존 Windows symlink 권한 및 열린 파일 교체/삭제 제한과 정확히 일치. 새 미해결 회귀 0, 전체 무조건 통과 아님 |
| 전체 실행 후 요청 분류 보완 | Standard·AQ·스킬·dispatch·archive 관련 229 passed / 2 skipped; 최종 요청 분류/정책 29 passed. 단순 계획 문장에 create/build가 들어 있다고 제작 권한을 만들지 않도록 보완 |
| 실제 Blender 정책 경계 | 카메라 기준/후보 실제 QA·4뷰·canonical CAS 승격·중복 방지·납품 차단 통과. 같은 테스트 파일의 rollback/crash 등 포함 6 passed 중 1개가 실제 Blender 검사 |
| 기존 AQ native 호환성 | 실제 geometry candidate promotion 2개와 structural promotion → material closure 1개 통과 |
| Blender compatibility | 외부 검증 복사본에서 Blender 5.0.1 GLB/FBX/OBJ export probe 통과 |
| 기타 | ruff, doctor, schema/CLI/MCP 관련 Python 회귀, invariant 192개, repository summary, incident-literal/Activation contract 검사, Git whitespace 검사 수행 |

native 검사에서 드러난 새 4뷰 스크립트의 EEVEE `cpu` 설정은 지원되는 `auto`로 한 줄 수정하고 실제 검사로 확인했다. 그 밖의 초기 native 실패는 새 테스트 fixture의 reference mask/scaffold/전경 준비 문제였으며, 해당 실패 기록을 보존하고 수정한 검사만 재실행했다.

전체 pytest 이후 실제 runtime 차이는 요청 분류 함수와 새 4뷰의 장치 설정이다. 각각 관련 회귀와 실제 native 검사로 검증한 뒤 위 소스 해시를 고정했다. 과거 전체 suite를 수정 후 동일 소스의 무조건 pass로 바꾸어 표시하지 않았다.

V0.6–V0.9/AQ의 Python 회귀와 영향을 받는 native 경로는 수행했다. 기존 wrapper들은 같은 전체 pytest를 다시 실행하고 알려진 Windows 실패로 멈추므로 wrapper 전체 실행/통과로 주장하지 않는다. 정확한 실패 목록과 원래 기준은 [분류 기록](E:/CodexValidation/authoring-policy-20261106-run01/evidence/pytest-final-classification.json)에 있다.

## Wood의 실제 결과

reference SHA-256은 `b1312fedd5c1cfab2c7a1c522157442b1a3c543398612e8d02d4672af7df8fc7`이다. v005의 주 부피·카메라·기본 재질을 사용했다. 기존 관찰의 “거의 정사각형” 해석은 이번 명시 지시인 “정사각형을 강제하지 않는다”에 맞춰 후보 제작 전에 새 companion으로 명시했으며 과거 관찰·판정은 수정하지 않았다.

| 후보 | 실제 관찰 |
|---|---|
| v005 | 보존된 기존 기준. 큰 계단식 끝단 절개와 넓은 모서리 둥글림 |
| v006 | 모서리 둥글림은 감소했지만 계단식 단면 결함 지속. 고정 관찰 항목 해소 기준 `unchanged` |
| v007 | 균열 경로에 맞춘 면 배치로 전략 전환. 큰 계단식 돌출 제거와 끝단 연결 개선. `partially_improved`, 전체 판정 `needs_revision` |

미해결은 `connected_fissure`와 `worn_edges`다. 균열 폭·분기가 규칙적이고, 국소 파손·풍화 외곽이 부족하다. 갈색 무광 기본 재질만 유지했으며 목리·색 얼룩을 추가하지 않았다. 단일 Codex 시각 검토이며 독립 검토나 사람의 판단을 만들지 않았다.

같은 실제 카메라·조명·640×640 해상도·renderer 구현의 비교 조건을 호스트가 대조했다. 기존 v005 렌더를 재사용할 수 있어 기준 재렌더 비용은 0이다. 중립 진단은 bbox에 따른 프레이밍이 달라질 수 있으므로 별도의 입체 일관성 증거다.

v007 원본은 1,118 vertices / 1,120 faces(quad 1,112 / tri 8)이며 사각형 면 비율 99.29%, 면적 비율 99.99%다. 추가 세분화는 없다. 닫힌 외향 메시, 퇴화·winding·비다양체·경계 0, 실제 평가 삼각형 자기 교차 0, 편집 후 정확한 복원과 원본 보존을 확인했다. 이 수치들은 시각 유사성 점수가 아니다.

## 소비와 종료

| 항목 | 이번 사용 | 이번 상한 |
|---|---:|---:|
| 추가 후보 | 2 | 2 |
| materialize/build/inventory | 각각 2 | 각각 2 |
| Canonical QA | 2세트 | 2세트 |
| 중립 진단 | 8장 | 8장 |
| 전략 전환 | 1 | 1 |
| 동일 입력 기술 재시도 | 0 | 1 |
| 자산 native 호출 | 10 | 10 |
| canonical promotion / 납품 / IQ 0.2 호출 | 0 / 0 / 0 | 이번 실증에 포함 안 됨 |

기존 Wood 5개·전체 12개를 그대로 유지한 누적은 **Wood 7개 / 전체 14개**(Cloth 2, Rock 5)다. 실패·보류 소비를 환급하지 않았다. v007은 최선 결과로 보존하되 남은 구조 finding 때문에 채택/인간 수용으로 처리하지 않았다. 호스트 `budget_exhausted` 경계에서 종료했고 추가 후보·새 계약·예산 확대를 발행하지 않았다.

인간 beauty 수용, package 수용, Activation 수용은 모두 미기록이다. 이번 결과물은 편집용 blend와 QA 자료이며 export/package/clean import 납품은 실행하지 않았다.

## 보존 위치와 재개

- [Wood QA PDF](E:/CodexValidation/authoring-policy-20261106-run01/evidence/Wood_QA_KO.pdf): 6쪽을 실제 렌더해 모두 검토. SHA-256 `7c7602c8c8710f862f49f03d21e2bb77e5e09c175ad2e383df9cde55d1a1f014`.
- [편집 원본 v007](E:/CodexValidation/quad-authoring-20261101-run01/evidence/workspaces/quad_wood_20261101/fidelity/ap061/v007/author.blend).
- [기계 판정·소비·artifact hash](E:/CodexValidation/quad-authoring-20261101-run01/evidence/workspaces/quad_wood_20261101/fidelity/ap061/result.json). 같은 `ap061/`에 recipe·MeshPayload·SceneSpec·실제 7-pass·4뷰·검토·comparison·ledger가 있다.
- [공통 소스·native 검증 보존](E:/CodexValidation/authoring-policy-20261106-run01/evidence/preservation-final.json). source ZIP과 실제 성공 native fixture ZIP은 항목별 해시를 다시 확인했다. 원경로를 포함한 과거 bytes는 바꾸지 않았다.
- [정리 기록](E:/CodexValidation/authoring-policy-20261106-run01/evidence/cleanup-receipt.json): 이번 작업의 소유 임시 경로만 정리하고 필수 증거를 보존한다.

재개 시 원본 job과 `authoring_policy/mandate.json`, `fidelity/ap061/ledger`, 이전 소비와 현재 source를 먼저 읽는다. 새 이름으로 소비를 초기화하지 않는다. 이 기록은 후속 Wood 후보나 납품 실행 승인이 아니다. 기존 immutable evidence와 사람의 판단은 그대로 유지한다.
