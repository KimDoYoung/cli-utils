import argparse
import os
import re
import shutil
import sys
import tempfile
import time
import webbrowser
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import NoReturn

from .render import available_styles, render_html_files, render_markdown_files
from .resources import CopyResources, EmbedResources, LinkResources

try:
    __version__ = version("md-viewer")
except PackageNotFoundError:
    __version__ = "0.1.0"

MD_SUFFIXES = {".md", ".markdown"}
HTML_SUFFIXES = {".html", ".htm"}
TEMP_PREFIX = "md-viewer-"
TEMP_MAX_AGE = 24 * 60 * 60

EXAMPLES = """\
사용 예:
  md-viewer 1.html                  HTML 1개를 기본 브라우저로 열기
  md-viewer 1.md                    변환해서 기본 브라우저로 열기
  md-viewer 1.md 2.md               여러 문서를 한 페이지로 합쳐서 열기
  md-viewer *.md --sort natural     1, 2, 10 순서로 합치기
  md-viewer *.html                  여러 HTML 을 위에서 아래로 이어서 보기
  md-viewer *.html --index          왼쪽 파일 목록에서 골라 하나씩 보기 (md 도 가능)
  md-viewer 1.md -o out.html        파일로만 저장 (이미지는 out_files/ 에 복사)
  md-viewer 1.md -o out.html --embed  이미지까지 파일 하나에 담아 저장

md 와 html 은 함께 지정할 수 없습니다.
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="md-viewer",
        description="Markdown/HTML 파일을 하나의 HTML 페이지로 보여줍니다.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("files", nargs="*", type=Path, metavar="FILE", help="md 또는 html 파일")
    parser.add_argument("--style", choices=available_styles(), help="문서 스타일 (기본: basic)")
    parser.add_argument("--index", action="store_true", help="왼쪽 파일 목록에서 골라 한 문서씩 보기")
    parser.add_argument(
        "--sort",
        choices=["none", "name", "natural"],
        default="none",
        help="문서 순서: none=인자 순서(기본), name=이름순, natural=숫자를 고려한 이름순",
    )
    parser.add_argument("-o", "--output", type=Path, metavar="OUT.html", help="지정한 파일로 저장만 하고 브라우저는 열지 않음")
    parser.add_argument("--open", action="store_true", help="-o 로 저장한 뒤 브라우저도 열기")
    parser.add_argument("--embed", action="store_true", help="로컬 이미지를 HTML 안에 base64 로 포함")
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def warn(message: str) -> None:
    print(f"경고: {message}", file=sys.stderr)


def fail(message: str, parser: argparse.ArgumentParser | None = None) -> NoReturn:
    """에러를 출력하고 종료한다. parser 를 넘기면 사용법도 함께 보여준다."""
    print(f"에러: {message}", file=sys.stderr)
    if parser:
        print(file=sys.stderr)
        parser.print_help(sys.stderr)
    sys.exit(2)


def natural_key(path: Path) -> list[tuple[int, int, str]]:
    parts = re.split(r"([0-9]+)", path.name.lower())
    return [(0, int(p), "") if i % 2 else (1, 0, p) for i, p in enumerate(parts)]


def collect_files(args: argparse.Namespace, parser: argparse.ArgumentParser) -> list[Path]:
    unsupported = [p for p in args.files if p.suffix.lower() not in MD_SUFFIXES | HTML_SUFFIXES]
    if unsupported:
        fail(f"지원하지 않는 파일 형식입니다: {', '.join(map(str, unsupported))}", parser)
    if len({p.suffix.lower() in MD_SUFFIXES for p in args.files}) > 1:
        fail("md 와 html 파일은 함께 지정할 수 없습니다.", parser)
    missing = [p for p in args.files if not p.is_file()]
    if missing:
        fail(f"파일을 찾을 수 없습니다: {', '.join(map(str, missing))}")

    files = list(dict.fromkeys(p.resolve() for p in args.files))
    if args.sort == "name":
        files.sort(key=lambda p: p.name.lower())
    elif args.sort == "natural":
        files.sort(key=natural_key)
    return files


def open_browser(path: Path) -> None:
    if not webbrowser.open(path.resolve().as_uri()):
        warn(f"브라우저를 열지 못했습니다. 직접 여세요: {path}")


def make_temp_dir() -> Path:
    """이번 실행용 폴더를 만들고, 하루 지난 이전 실행 폴더는 정리한다.

    브라우저가 아직 읽는 중일 수 있으므로 종료 시점에는 지우지 않는다.
    """
    limit = time.time() - TEMP_MAX_AGE
    for old in Path(tempfile.gettempdir()).glob(f"{TEMP_PREFIX}*"):
        try:
            info = old.lstat()
            mine = not hasattr(os, "getuid") or info.st_uid == os.getuid()
            if mine and old.is_dir() and not old.is_symlink() and info.st_mtime < limit:
                shutil.rmtree(old, ignore_errors=True)
        except OSError:
            continue
    return Path(tempfile.mkdtemp(prefix=TEMP_PREFIX))


def open_single_html(path: Path, args: argparse.Namespace) -> None:
    given = {"--style": args.style, "--index": args.index, "--output": args.output, "--embed": args.embed}
    ignored = [name for name, value in given.items() if value]
    if ignored:
        warn(f"HTML 1개에는 적용되지 않는 옵션입니다: {', '.join(ignored)}")
    open_browser(path)


def view_page(files: list[Path], args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    is_html = files[0].suffix.lower() in HTML_SUFFIXES
    if args.output:
        # `-o *.md` 같은 실수로 원본을 덮어쓰지 않도록 확장자를 강제한다.
        if args.output.suffix.lower() not in HTML_SUFFIXES:
            fail(f"-o 에는 .html 파일을 지정해야 합니다: {args.output}", parser)
        if not args.output.parent.is_dir():
            fail(f"저장할 폴더가 없습니다: {args.output.parent}")
        output = args.output.resolve()
        if output in files:
            fail(f"-o 가 입력 파일과 같습니다: {args.output}")
    else:
        output = make_temp_dir() / f"{files[0].stem}.html"

    if is_html and args.embed:
        warn("--embed 는 md 에만 적용됩니다.")
    if args.embed and not is_html:
        resources = EmbedResources(output)
    elif args.output:
        resources = CopyResources(output)
    else:
        resources = LinkResources(output)

    render = render_html_files if is_html else render_markdown_files
    page = render(files, args.style or "basic", resources, warn, index=args.index)
    output.write_text(page, encoding="utf-8")
    print(output)
    if is_html and args.output:
        warn("결과 파일은 원본 HTML 의 위치를 참조합니다. 원본과의 상대 위치가 바뀌면 깨집니다.")
    if args.open or not args.output:
        open_browser(output)


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if not args.files:
        parser.print_help()
        return

    files = collect_files(args, parser)
    try:
        if len(files) == 1 and files[0].suffix.lower() in HTML_SUFFIXES:
            open_single_html(files[0], args)
        else:
            view_page(files, args, parser)
    except OSError as e:
        fail(str(e))


if __name__ == "__main__":
    main()
