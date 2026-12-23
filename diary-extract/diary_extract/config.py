from __future__ import annotations

import os
import stat
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "diary-extract"
DEFAULT_GOTENBERG_URL = "http://jskn.iptime.org:3000"
DEFAULT_GOTENBERG_TIMEOUT = 60.0

CONFIG_TEMPLATE = """\
# diary-extract 설정 파일
# 보안을 위해 파일 권한을 600 으로 유지하세요:
#   chmod 600 ~/.config/diary-extract/config.toml

[database]
# url 을 직접 지정하거나, 아래 개별 항목(host, port, dbname, user, password)을 입력하세요.
# url = "postgresql://user:password@jskn.iptime.org:5432/mydb"
host = "jskn.iptime.org"
port = 5432
dbname = ""
user = ""
password = ""
schema = "cms"
table = "diary"

[gotenberg]
url = "http://jskn.iptime.org:3000"
timeout = 60
"""


class ConfigError(Exception):
    """설정 파일 누락·형식 오류·필수 항목 누락 예외."""


@dataclass(frozen=True)
class DatabaseConfig:
    dsn: str | None
    host: str
    port: int
    dbname: str
    user: str
    password: str
    schema: str = "cms"
    table: str = "diary"

    def connect_kwargs(self) -> dict[str, object]:
        if self.dsn:
            return {"conninfo": self.dsn}
        return {
            "host": self.host,
            "port": self.port,
            "dbname": self.dbname,
            "user": self.user,
            "password": self.password,
        }


@dataclass(frozen=True)
class GotenbergConfig:
    url: str = DEFAULT_GOTENBERG_URL
    timeout: float = DEFAULT_GOTENBERG_TIMEOUT


@dataclass(frozen=True)
class AppConfig:
    database: DatabaseConfig
    gotenberg: GotenbergConfig
    config_path: Path | None = None


def default_config_path() -> Path:
    xdg_config = os.environ.get("XDG_CONFIG_HOME", "").strip()
    base_dir = Path(xdg_config).expanduser() if xdg_config else Path.home() / ".config"
    return base_dir / APP_NAME / "config.toml"


def init_config_file(path: Path | None = None, *, overwrite: bool = False) -> Path:
    target = (path or default_config_path()).expanduser()
    if target.exists() and not overwrite:
        raise FileExistsError(
            f"설정 파일이 이미 존재합니다: {target}\n"
            "덮어쓰려면 '--init-config --overwrite true' 옵션을 사용하세요."
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(target.parent, 0o700)
    except OSError:
        pass

    fd = os.open(
        target,
        os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
        0o600,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(CONFIG_TEMPLATE)
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        raise

    os.chmod(target, 0o600)
    return target


def warn_if_permissions_too_open(config_path: Path) -> None:
    try:
        st_mode = config_path.stat().st_mode
    except OSError:
        return

    perms = stat.S_IMODE(st_mode)
    if perms & 0o077:
        print(
            f"[경고] 설정 파일 권한이 너무 열려 있습니다 (현재: {perms:04o}): {config_path}\n"
            f"       보안을 위해 'chmod 600 {config_path}' 실행을 권장합니다.",
            file=sys.stderr,
        )


def load_config(path: Path | None = None) -> AppConfig:
    config_path = (path or default_config_path()).expanduser()
    env_db_url = os.environ.get("DIARY_DB_URL", "").strip()
    env_gotenberg_url = os.environ.get("DIARY_GOTENBERG_URL", "").strip()

    raw: dict[str, object] = {}
    used_path: Path | None = None

    if config_path.exists():
        if config_path.is_dir():
            raise ConfigError(f"설정 파일 경로가 디렉터리입니다: {config_path}")
        warn_if_permissions_too_open(config_path)
        try:
            with config_path.open("rb") as f:
                raw = tomllib.load(f)
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"설정 파일 TOML 문법 오류 ({config_path}): {exc}") from exc
        except OSError as exc:
            raise ConfigError(f"설정 파일을 읽을 수 없습니다 ({config_path}): {exc}") from exc
        used_path = config_path
    elif path is not None:
        raise ConfigError(f"지정한 설정 파일을 찾을 수 없습니다: {config_path}")
    elif not env_db_url:
        raise ConfigError(
            f"설정 파일을 찾을 수 없습니다: {config_path}\n"
            "먼저 아래 명령으로 설정 파일 템플릿을 생성한 뒤 DB 접속 정보를 입력해 주세요:\n"
            "  diary-extract --init-config"
        )

    db_sec = raw.get("database", {})
    if not isinstance(db_sec, dict):
        raise ConfigError("[database] 섹션 형식이 올바르지 않습니다.")

    gt_sec = raw.get("gotenberg", {})
    if not isinstance(gt_sec, dict):
        raise ConfigError("[gotenberg] 섹션 형식이 올바르지 않습니다.")

    dsn = env_db_url or str(db_sec.get("url", "")).strip() or None
    host = str(db_sec.get("host", "localhost")).strip()
    try:
        port = int(db_sec.get("port", 5432))
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"[database].port 값이 올바른 숫자가 아닙니다: {db_sec.get('port')!r}") from exc

    dbname = str(db_sec.get("dbname", "")).strip()
    user = str(db_sec.get("user", "")).strip()
    password = str(db_sec.get("password", ""))
    schema = str(db_sec.get("schema", "cms")).strip() or "cms"
    table = str(db_sec.get("table", "diary")).strip() or "diary"

    if not dsn:
        missing = [
            key
            for key, val in (("host", host), ("dbname", dbname), ("user", user))
            if not val
        ]
        if missing:
            target_msg = str(used_path or config_path)
            raise ConfigError(
                f"DB 접속 정보가 비어 있습니다 ({', '.join(missing)}).\n"
                f"설정 파일을 확인해 주세요: {target_msg}"
            )

    gotenberg_url = (
        env_gotenberg_url
        or str(gt_sec.get("url", DEFAULT_GOTENBERG_URL)).strip()
        or DEFAULT_GOTENBERG_URL
    ).rstrip("/")

    try:
        timeout = float(gt_sec.get("timeout", DEFAULT_GOTENBERG_TIMEOUT))
        if timeout <= 0:
            raise ValueError("timeout must be > 0")
    except (TypeError, ValueError) as exc:
        raise ConfigError(
            f"[gotenberg].timeout 값이 올바른 양수가 아닙니다: {gt_sec.get('timeout')!r}"
        ) from exc

    return AppConfig(
        database=DatabaseConfig(
            dsn=dsn,
            host=host,
            port=port,
            dbname=dbname,
            user=user,
            password=password,
            schema=schema,
            table=table,
        ),
        gotenberg=GotenbergConfig(
            url=gotenberg_url,
            timeout=timeout,
        ),
        config_path=used_path,
    )
