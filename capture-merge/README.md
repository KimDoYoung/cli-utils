# capture-merge

CLI utility for capture-merge.

## 설치

[uv](https://docs.astral.sh/uv/) 가 필요하다.

```bash
# cli-utils 루트에서
uv tool install --editable ./capture-merge   # 코드 수정이 바로 반영됨
# 또는
./install.sh                       # 메뉴에서 capture-merge 선택
```

- 실행 파일은 `~/.local/bin/capture-merge` 에 생긴다. `PATH` 에 `~/.local/bin` 이 있어야 한다.
- 제거: `uv tool uninstall capture-merge`

## 실행 방법

```bash
# 개발 가상환경에서 실행
uv run capture-merge

# 전역 설치 상태에서 직접 실행
capture-merge
```

## 프롬프트

- python으로 ‘capture-merge’ 작성한다.

- pc에서 영화를 보면서 capture한 이미지들 여러장을 1개의 이미지로 만드는 커맨드라인 명령어 프로그램 cli 명령어로 동작한다.

- 파일명을 입력받는다.

- capture-merge Snake 라고 하면 ls Snake 로 나타나는 이미지를 대상으로 한다.
- 여러가지 옵션이 있다.
```
    –version
    –help
    –width=1200 (만들어지는 target image의 width 를 지정) default 1200, 500-2800 의 크기를 갖는다. 넘어가면 오류
    –columns-per-row=2 ( 1 row에 몇장의 이미지를 배치할지 결정 default 2)
    –x-gap=5 (x 축으로 각 이미지 사이의 공간 default 5)
    –y-gap=5 (y 축으로 각 이미지 사이의 공간 default 5)
    –out abc.png (만들어질 파일명을 지정한다. 확장자 생략 가능(--out=abc), 다른 이미지 확장자를 줘도 항상 png로 저장한다.out옵션이 없다면 catpure-merged-1.png 와 같이 만들어지고 이미 있다면 
    번호를 올린다. 즉 catpure-merged-2.png … 이런식으로 한다.
    –split=2 (전체 이미지를 N개의 출력 파일로 분할한다. 각 파일의 이미지 수는 --columns-per-row 의 배수(행이 꽉 참)가 되고, 나머지는 마지막 파일에만 생긴다. --out merg.png 지정 시 merg-1.png, merg-2.png 로 생성)
    –max-images=10 (출력 파일 1개당 최대 이미지 수를 지정하고 초과 시 자동 분할한다. --split 과 동시 사용 불가)
```
-소스 이미지는 옵션값 width의 값과 x-gap , columns-per-row의 값에 따라서 각 이미지의 width를 계산하고 ratio비율을 맞추어서 계산한다. 단 소스이미지를 확대하지는 말고 소스이미지를 축소를 한다.
- 마지막 행이 덜 찬 경우(예: columns=2 에 1장, columns=3 에 1~2장) 남은 이미지들이 전체 width 를 나눠 갖는다. (columns=3, 2장 → 2칸 + 1칸, 1장 → 전체 width) 원본이 할당 width 보다 크면 축소, 작으면 원본 크기로 left align.
