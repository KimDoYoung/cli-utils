# kakao-emoticon

## 개요

- 카카오 이모티콘을 웹에서 스크래핑해서 PCMS에 gif이미지로 변환해서 스티커로 사용
- uv 사용, python 으로 개발
- kakao-emoticon <url> 
- ffmpeg를 이용하여 gif로 변환한다.

## 동작

1. uv 사용
2. command line에서 사용, no-gui
3. argument 1개 url 사용
4. url에서 html 소스를 get,
5. ''<section aria-label="상세 이모티콘"'  > ul > li 의 이미지 tag추출 리스트로 갖고 있는다.
6. 이미지리스트를 looping돌면서 이미지 다운로드 
7. wait시간은 1~10 random동안 wait후 다음 이미지 다운로드
8. 파일은 현재폴더에 저장하면 됨.

## 설치

[uv](https://docs.astral.sh/uv/) 가 필요하다.

```bash
# cli-utils 루트에서
uv tool install --editable ./kakao-emoticon   # 코드 수정이 바로 반영됨
# 또는
./install.sh                       # 메뉴에서 kakao-emoticon 선택
```

- 실행 파일은 `~/.local/bin/kakao-emoticon` 에 생긴다. `PATH` 에 `~/.local/bin` 이 있어야 한다.
- 제거: `uv tool uninstall kakao-emoticon`

## 사용법
- [kakao 이모티지](https://e.kakao.com/?t_obj=item_homebtn) 에서 맘에 드는 것을 찾아서 url을 취득한다.

```bash
kakao-emoticon --help
kakao-emoticon --index <url>

```