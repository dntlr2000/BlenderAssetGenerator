# 제작 정책 변경 전 백업

2026-11-06. 이 디렉터리는 활성 정책이 아닌 변경 전 보존본이다.

`policy-source.zip`은 파일의 작업 트리 원본 바이트를 보존한다. `manifest.json`은 각 파일의 SHA-256, 시작 HEAD·branch·status·index와 압축 파일 검증을 기록한다. staged/unstaged patch를 따로 보존했다. 사용자 workspace·reference·대형 산출물·인증정보는 포함하지 않았다.

복원 시 먼저 manifest와 ZIP을 재검증하고 현재 사용자 변경을 비교한다. 별도 검토 디렉터리에 필요한 파일만 추출하여 변경 전·현재·후속 사용자 변경을 대조한 뒤 요청된 소스 범위만 복원한다. Git reset/clean이나 전체 덮어쓰기를 사용하지 않는다. 새 정책으로 만들어진 작업의 증거·소비·승인은 복원하거나 재분류하지 않는다.
