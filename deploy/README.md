# deploy/ — 손으로 옮겨야 하는 워크플로 초안

이 저장소에 `.github/workflows/` 쓰기 권한이 있는 쪽(에이전트 daeguru 또는 저장소 관리자)이 아래 파일을 그대로 옮겨 주세요.

- `deploy/ci.yml` → `.github/workflows/ci.yml` (push/PR마다 pytest·문법 검사·갤러리 검증)

`scripts/check_gallery.py`는 이미 저장소에 들어 있으므로, 워크플로만 옮기면 바로 돕니다. GitHub 웹 편집기에서 파일을 열어 경로만 바꿔 저장해도 됩니다.
