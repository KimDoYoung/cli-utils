# srt-time-change

CLI utility for srt-time-change.

## 설치

[uv](https://docs.astral.sh/uv/) 가 필요하다.

```bash
# cli-utils 루트에서
uv tool install --editable ./srt-time-change   # 코드 수정이 바로 반영됨
# 또는
./install.sh                       # 메뉴에서 srt-time-change 선택
```

- 실행 파일은 `~/.local/bin/srt-time-change` 에 생긴다. `PATH` 에 `~/.local/bin` 이 있어야 한다.
- 제거: `uv tool uninstall srt-time-change`

## 실행 방법

```bash
# 개발 가상환경에서 실행
uv run srt-time-change

# 전역 설치 상태에서 직접 실행
srt-time-change

uv run srt-time-change a.srt 0327 0355 -o /home/tmp/b.srt
uv run srt-time-change a.srt 0355 0327

```
