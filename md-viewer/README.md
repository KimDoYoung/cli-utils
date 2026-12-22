# md-viewer

마크다운 파일 또는 html 파일 여러개를 1개의 html로 보기


## 프롬프트

1. markdown viewer를 만들고 싶어.
2. md-viewer  라고 프로젝트명을 만들자.
3. 기능 : 인자로 받은 html, markdown을 1개의 html페이지로 보여준다.
4. 사용법
    1.html은 1개의 html을 의미함
    - md-viewer 1.html -> 1.html을 단순히 기본브라우저로 오픈해서 보여준다.
    - md-viewer 1.md -> 1.html로 변환하여 기본브라우저로 오픈해서 보여준다.
    - md-viewer 1.md 2.md --style basic -> 1.html 로 1.md,2.md를 합쳐서 스타일을 basic으로 해서 보여준다.
      * style은 추후에 다양하게 변환한다.
    - md-viewer *.md --style basic -> 1.html 로 여러개의 합쳐서 스타일을 basic으로 해서 보여준다.
    - md-viewer *.html -> 1.html로 ifraem등을 이용해서 1개의 html로 보여준다. --index 등으로 왼쪽에 파일명 클릭하여 보여주기도 가능, defaults 1페이지로 밑으로 쭉 보여주기
    - md-viewer 
5. md-viewer 1.md 1.html -> 이것은 수용하지 않는다. error메세지 후 사용법
6. --help 옵션을 둔다.
7. source는 color를 사용하여 보여준다.
8. tailwindcss, alphine등을 이용하여 최대한 멋지면서도 기능적으로 동작하게 페이지를 디자인한다.cdn사용
9. 템플릿 jinja2 사용
10. -o output.html 사용, 필요시 출력파일만듬


## 설치

[uv](https://docs.astral.sh/uv/) 가 필요하다.

```bash
# cli-utils 루트에서
uv tool install --editable ./md-viewer   # 코드 수정이 바로 반영됨
# 또는
./install.sh                       # 메뉴에서 md-viewer 선택
```

- 실행 파일은 `~/.local/bin/md-viewer` 에 생긴다. `PATH` 에 `~/.local/bin` 이 있어야 한다.
- 제거: `uv tool uninstall md-viewer`

## 실행 방법

```bash
# 개발 가상환경에서 실행
uv run md-viewer 1.md

# 전역 설치 상태에서 직접 실행
md-viewer 1.html                      # HTML 1개를 기본 브라우저로 열기
md-viewer 1.md                        # 변환해서 열기
md-viewer *.md --sort natural         # 1, 2, 10 순서로 합쳐서 열기
md-viewer 1.md 2.md --style basic     # 스타일 지정
md-viewer *.html                      # 여러 HTML 을 위에서 아래로 이어서 보기
md-viewer *.html --index              # 왼쪽 파일 목록에서 골라 하나씩 보기 (md 도 가능)
md-viewer 1.md -o out.html            # 저장만 (브라우저도 열려면 --open)
md-viewer 1.md -o out.html --embed    # 이미지까지 파일 하나에 저장
```

## 단축키

| 키 | 동작 |
|---|---|
| `+` / `-` | 글자 크기 (80~200%) |
| `]` / `[` | 본문 폭 (좁게, 보통, 넓게, 전체) |
| `D` | 테마 (자동, 밝게, 어둡게) |
| `0` | 보기 설정 초기화 |
| `T` | 목차 열기/닫기 |
| `E` / `C` | 모두 펼치기 / 모두 접기 |
| `?` | 단축키 도움말 |

## 동작 방식

- `-o` 가 없으면 `/tmp/md-viewer-*/` 에 만들고, 이미지는 원본 위치를 그대로 참조한다. 하루 지난 폴더는 다음 실행 때 정리한다.
- `-o out.html` 은 이미지를 `out_files/` 에 복사한다. 함께 옮겨야 한다.
- 함께 지정한 문서끼리의 링크(`[링크](2.md#제목)`)는 페이지 안 이동으로 바뀐다.
- 상단 바와 목차는 CDN(Tailwind, Alpine)이 필요하다. 오프라인에서도 본문과 코드 색상은 정상으로 보인다.
- 왼쪽 목차는 파일 > 제목 트리이고, 본문은 파일 단위로 접을 수 있다. 접힌 문서로 이동하거나 인쇄하면 자동으로 펼쳐진다. (`--index` 는 트리만)
- HTML 여러 개는 각각 iframe 으로 보여준다. 이어 보기는 내용 높이에 맞추고, `100vh` 처럼 창 높이를 쓰는 페이지만 고정 높이 + 내부 스크롤로 보여준다.
- HTML 여러 개를 `-o` 로 저장하면 원본 위치를 참조한다. 원본과의 상대 위치가 바뀌면 깨진다.
- 코드 블록 오른쪽 위의 "복사" 버튼으로 코드를 클립보드에 복사한다.
- ` ```mermaid ` 블록은 그림으로 보여준다. 그릴 내용이 있을 때만 CDN 에서 라이브러리를 불러오고, 오프라인이면 코드로 보여준다.
- 글자 크기, 본문 폭, 테마 설정은 브라우저(localStorage)에 저장된다. Firefox 는 파일마다 저장소가 달라 다음 실행 때 유지되지 않는다.
- HTML 파일에는 폭 조절만 적용된다(`--index` 는 제외). 원본 디자인을 지키기 위해 글자 크기와 색은 바꾸지 않는다.
- 스타일 추가: `md_viewer/styles/basic.css` 를 복사해 `이름.css` 로 저장하면 `--style 이름` 으로 쓸 수 있다.

## 예정

- 수식, `--watch`
