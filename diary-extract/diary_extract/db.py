from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import psycopg
from psycopg import sql

from .config import DatabaseConfig


class DatabaseError(Exception):
    """DB 연결 또는 쿼리 실행 오류."""


@dataclass(frozen=True)
class DiaryEntry:
    id: int
    ymd: str
    summary: str | None
    content: str | None
    created_at: datetime | None
    updated_at: datetime | None


def fetch_diaries(
    db_cfg: DatabaseConfig,
    from_ymd: str,
    to_ymd: str,
) -> list[DiaryEntry]:
    query = sql.SQL(
        """
        SELECT id, ymd, summary, "content", created_at, updated_at
        FROM {table}
        WHERE ymd >= %s AND ymd <= %s
        ORDER BY ymd ASC, id ASC
        """
    ).format(table=sql.Identifier(db_cfg.schema, db_cfg.table))

    connect_params = db_cfg.connect_kwargs()
    try:
        with psycopg.connect(**connect_params, connect_timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute(query, (from_ymd, to_ymd))
                rows = cur.fetchall()
    except psycopg.OperationalError as exc:
        raise DatabaseError(f"DB 연결에 실패했습니다: {exc}") from exc
    except psycopg.Error as exc:
        raise DatabaseError(f"DB 조회 중 오류가 발생했습니다: {exc}") from exc

    return [
        DiaryEntry(
            id=int(row[0]),
            ymd=str(row[1]),
            summary=row[2],
            content=row[3],
            created_at=row[4],
            updated_at=row[5],
        )
        for row in rows
    ]
