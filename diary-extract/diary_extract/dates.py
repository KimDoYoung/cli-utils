from __future__ import annotations

import calendar
from datetime import date

WEEKDAYS_KO = ("월", "화", "수", "목", "금", "토", "일")


class DateParseError(ValueError):
    """날짜 인자 형식 또는 범위 오류."""


def _parse_single_token(token: str) -> tuple[date, date]:
    """
    토큰 하나를 (시작일, 종료일) 로 변환한다.
    지원 형식:
      - YYYY     (4자리): YYYY-01-01 ~ YYYY-12-31
      - YYYYMM   (6자리): YYYY-MM-01 ~ YYYY-MM-<말일>
      - YYYYMMDD (8자리): YYYY-MM-DD ~ YYYY-MM-DD
    """
    s = token.strip()
    if not s.isdigit():
        raise DateParseError(
            f"날짜 형식이 올바르지 않습니다: '{token}' "
            "(YYYY, YYYYMM 또는 YYYYMMDD 숫자 형식으로 입력하세요. 예: 202612, 20261201)"
        )

    if len(s) == 4:
        year = int(s)
        if year < 1:
            raise DateParseError(f"유효하지 않은 연도입니다: '{token}'")
        return date(year, 1, 1), date(year, 12, 31)

    if len(s) == 6:
        year = int(s[:4])
        month = int(s[4:6])
        if not (1 <= month <= 12):
            raise DateParseError(f"유효하지 않은 월(01~12)입니다: '{token}'")
        last_day = calendar.monthrange(year, month)[1]
        return date(year, month, 1), date(year, month, last_day)

    if len(s) == 8:
        year = int(s[:4])
        month = int(s[4:6])
        day = int(s[6:8])
        try:
            d = date(year, month, day)
        except ValueError as exc:
            raise DateParseError(f"존재하지 않는 날짜입니다: '{token}'") from exc
        return d, d

    raise DateParseError(
        f"날짜 자리수가 올바르지 않습니다: '{token}' "
        "(YYYY 4자리, YYYYMM 6자리, 또는 YYYYMMDD 8자리여야 합니다)"
    )


def resolve_date_range(date_args: list[str]) -> tuple[str, str]:
    """
    1개 또는 2개의 날짜 인자를 받아 ('YYYYMMDD', 'YYYYMMDD') 튜플로 반환한다.
    - 1개 인자:
        2026     -> ('20260101', '20261231')
        202612   -> ('20261201', '20261231')
        20261223 -> ('20261223', '20261223')
    - 2개 인자 (from, to):
        각 인자가 YYYY/YYYYMM/YYYYMMDD 일 때 from 은 구간 시작일, to 는 구간 종료일로 해석.
        to < from 이면 DateParseError 발생.
    """
    if len(date_args) == 1:
        start_d, end_d = _parse_single_token(date_args[0])
        return start_d.strftime("%Y%m%d"), end_d.strftime("%Y%m%d")

    if len(date_args) == 2:
        start_d, _ = _parse_single_token(date_args[0])
        _, end_d = _parse_single_token(date_args[1])
        if end_d < start_d:
            raise DateParseError(
                f"종료일({end_d.strftime('%Y%m%d')})이 시작일({start_d.strftime('%Y%m%d')})보다 과거입니다."
            )
        return start_d.strftime("%Y%m%d"), end_d.strftime("%Y%m%d")

    raise DateParseError("날짜 인자는 1개(예: 202612) 또는 2개(예: 20261201 20261231)로 입력해야 합니다.")


def format_ymd_hyphen(ymd: str) -> str:
    """'20261201' -> '2026-12-01'"""
    s = ymd.strip()
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return s


def format_ymd_with_weekday(ymd: str) -> str:
    """'20261201' -> '2026-12-01 (화)'"""
    s = ymd.strip()
    if len(s) == 8 and s.isdigit():
        try:
            d = date(int(s[:4]), int(s[4:6]), int(s[6:8]))
            return f"{d.strftime('%Y-%m-%d')} ({WEEKDAYS_KO[d.weekday()]})"
        except ValueError:
            pass
    return format_ymd_hyphen(s)
