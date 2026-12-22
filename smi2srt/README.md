# smi2srt

CLI utility for smi2srt.

## 개요

- smi 파일을 srt형식으로 바꾸어 새로운 파일로 만든다.

## 설치

[uv](https://docs.astral.sh/uv/) 가 필요하다.

```bash
# cli-utils 루트에서
uv tool install --editable ./smi2srt   # 코드 수정이 바로 반영됨
# 또는
./install.sh                       # 메뉴에서 smi2srt 선택
```

- 실행 파일은 `~/.local/bin/smi2srt` 에 생긴다. `PATH` 에 `~/.local/bin` 이 있어야 한다.
- 제거: `uv tool uninstall smi2srt`

## 실행 방법

```bash
# 개발 가상환경에서 실행
uv run smi2srt

# 전역 설치 상태에서 직접 실행
smi2srt
```

