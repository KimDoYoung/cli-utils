from __future__ import annotations

import argparse
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .config import ConfigError, default_config_path, init_config_file, load_config
from .dates import DateParseError, format_ymd_hyphen, resolve_date_range
from .db import DatabaseError, fetch_diaries
from .render import PdfConvertError, convert_html_to_pdf, render_html

try:
    __version__ = version("diary-extract")
except PackageNotFoundError:
    __version__ = "0.1.0"


def _parse_bool(value: str | bool) -> bool:
    if isinstance(value, bool):
        return value
    normalized = value.strip().lower()
    if normalized in ("true", "1", "yes", "y"):
        return True
    if normalized in ("false", "0", "no", "n"):
        return False
    raise argparse.ArgumentTypeError(
        f"올바른 불리언 값이 아닙니다: '{value}' (true 또는 false 를 사용하세요)"
    )


def build_parser() -> argparse.ArgumentParser:
    cfg_default = default_config_path()
    epilog = f"""\
사용 예시:
  diary-extract --init-config
      설정 파일 템플릿 생성 ({cfg_default}, 권한 600)

  diary-extract 202612
      2026년 12월 전체(20261201 ~ 20261231)를 diary_20261201_20261231.html 로 저장

  diary-extract 20261225
      하루치(20261225) 일기를 diary_20261225_20261225.html 로 저장

  diary-extract 20261201 20261231 --type pdf
      기간 일기를 Gotenberg 서버를 통해 diary_20261201_20261231.pdf 로 저장

  diary-extract 20261201 20261231 --out ~/diary.pdf --overwrite true
      기존 파일이 있어도 덮어쓰며 PDF 로 저장
"""
    parser = argparse.ArgumentParser(
        prog="diary-extract",
        description="PostgreSQL(cms.diary)에서 기간별 일기를 추출하여 HTML 또는 PDF 파일로 저장합니다.",
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "dates",
        nargs="*",
        metavar="DATE",
        help=(
            "조회할 날짜 1개(YYYY, YYYYMM, YYYYMMDD) 또는 "
            "시작일·종료일 2개(from_yyyymmdd to_yyyymmdd)"
        ),
    )
    parser.add_argument(
        "-o",
        "--out",
        metavar="FILENAME",
        help="저장할 파일 경로 (생략 시 현재 폴더에 diary_<from>_<to>.<html|pdf> 생성)",
    )
    parser.add_argument(
        "-t",
        "--type",
        dest="doc_type",
        type=str.lower,
        choices=("html", "pdf"),
        help="출력 형식: html 또는 pdf (생략 시 --out 확장자 또는 기본값 html 적용)",
    )
    parser.add_argument(
        "--overwrite",
        dest="overwrite",
        type=_parse_bool,
        nargs="?",
        const=True,
        default=False,
        metavar="BOOL",
        help="출력 파일이 이미 존재할 때 덮어쓰기 여부: true | false (기본값: false)",
    )
    parser.add_argument(
        "--overwite",
        dest="overwrite",
        type=_parse_bool,
        nargs="?",
        const=True,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--config",
        type=Path,
        metavar="PATH",
        help=f"설정 파일 경로 지정 (기본값: {cfg_default})",
    )
    parser.add_argument(
        "--init-config",
        action="store_true",
        help="기본 경로(또는 --config 경로)에 권한 600 설정 파일 템플릿을 생성하고 종료",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def resolve_output(
    out_arg: str | None,
    type_arg: str | None,
    from_ymd: str,
    to_ymd: str,
) -> tuple[Path, str]:
    if type_arg:
        doc_type = type_arg
    elif out_arg and Path(out_arg).suffix.lower() == ".pdf":
        doc_type = "pdf"
    else:
        doc_type = "html"

    if out_arg:
        out_path = Path(out_arg).expanduser()
    else:
        out_path = Path.cwd() / f"diary_{from_ymd}_{to_ymd}.{doc_type}"

    return out_path, doc_type


def write_output_bytes(out_path: Path, data: bytes, *, overwrite: bool) -> None:
    if out_path.exists() and out_path.is_dir():
        raise IsADirectoryError(f"출력 경로가 디렉터리입니다: {out_path}")

    parent = out_path.parent
    if not parent.exists():
        raise FileNotFoundError(f"출력 파일을 저장할 상위 폴더가 존재하지 않습니다: {parent}")

    mode = "wb" if overwrite else "xb"
    with out_path.open(mode) as f:
        f.write(data)


def run(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.init_config:
        try:
            created = init_config_file(args.config, overwrite=args.overwrite)
        except (FileExistsError, OSError) as exc:
            print(f"오류: {exc}", file=sys.stderr)
            return 1
        print(f"설정 파일 템플릿을 생성했습니다 (권한 0600): {created}")
        print("파일을 열어 [database] 접속 정보를 입력한 뒤 실행하세요.")
        return 0

    if not args.dates:
        parser.print_usage(sys.stderr)
        print(
            "오류: 조회할 날짜 인자를 입력해 주세요. (예: diary-extract 202612 또는 diary-extract 20261201 20261231)\n"
            "도움말을 보려면 'diary-extract --help' 를 실행하세요.",
            file=sys.stderr,
        )
        return 1

    if len(args.dates) > 2:
        print(
            f"오류: 날짜 인자가 너무 많습니다 ({len(args.dates)}개 입력됨). "
            "1개(예: 202612) 또는 2개(예: 20261201 20261231)만 입력하세요.",
            file=sys.stderr,
        )
        return 1

    try:
        from_ymd, to_ymd = resolve_date_range(args.dates)
    except DateParseError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1

    out_path, doc_type = resolve_output(args.out, args.doc_type, from_ymd, to_ymd)

    if out_path.exists():
        if out_path.is_dir():
            print(f"오류: 출력 경로가 디렉터리입니다: {out_path}", file=sys.stderr)
            return 1
        if not args.overwrite:
            print(
                f"오류: 파일이 이미 존재하여 저장하지 않습니다: {out_path}\n"
                "기존 파일을 덮어쓰려면 '--overwrite true' 옵션을 지정하세요.",
                file=sys.stderr,
            )
            return 1

    if not out_path.parent.exists():
        print(
            f"오류: 출력 파일을 저장할 폴더가 존재하지 않습니다: {out_path.parent}",
            file=sys.stderr,
        )
        return 1

    try:
        cfg = load_config(args.config)
    except ConfigError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1

    try:
        entries = fetch_diaries(cfg.database, from_ymd, to_ymd)
    except DatabaseError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1

    html_text = render_html(entries, from_ymd, to_ymd)

    if doc_type == "pdf":
        try:
            output_bytes = convert_html_to_pdf(html_text, cfg.gotenberg)
        except PdfConvertError as exc:
            print(f"오류: {exc}", file=sys.stderr)
            return 1
    else:
        output_bytes = html_text.encode("utf-8")

    try:
        write_output_bytes(out_path, output_bytes, overwrite=args.overwrite)
    except FileExistsError:
        print(
            f"오류: 파일이 이미 존재하여 저장하지 않습니다: {out_path}\n"
            "기존 파일을 덮어쓰려면 '--overwrite true' 옵션을 지정하세요.",
            file=sys.stderr,
        )
        return 1
    except OSError as exc:
        print(f"오류: 파일 저장에 실패했습니다 ({out_path}): {exc}", file=sys.stderr)
        return 1

    period_label = (
        format_ymd_hyphen(from_ymd)
        if from_ymd == to_ymd
        else f"{format_ymd_hyphen(from_ymd)} ~ {format_ymd_hyphen(to_ymd)}"
    )
    print(
        f"완료: {period_label} 일기 {len(entries)}건을 {doc_type.upper()} 파일로 저장했습니다 -> {out_path}"
    )
    return 0


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
