from __future__ import annotations

import os
import stat
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from diary_extract.config import ConfigError, GotenbergConfig, init_config_file, load_config
from diary_extract.dates import DateParseError, resolve_date_range
from diary_extract.db import DiaryEntry
from diary_extract.main import run
from diary_extract.render import convert_html_to_pdf, render_html


class TestDateParsing(unittest.TestCase):
    def test_single_arg_month(self) -> None:
        self.assertEqual(resolve_date_range(["202612"]), ("20261201", "20261231"))
        self.assertEqual(resolve_date_range(["202402"]), ("20240201", "20240229"))
        self.assertEqual(resolve_date_range(["202502"]), ("20250201", "20250228"))

    def test_single_arg_day_and_year(self) -> None:
        self.assertEqual(resolve_date_range(["20261223"]), ("20261223", "20261223"))
        self.assertEqual(resolve_date_range(["2026"]), ("20260101", "20261231"))

    def test_two_args_valid(self) -> None:
        self.assertEqual(
            resolve_date_range(["20261201", "20261231"]),
            ("20261201", "20261231"),
        )
        self.assertEqual(
            resolve_date_range(["202601", "202603"]),
            ("20260101", "20260331"),
        )

    def test_invalid_dates_and_order(self) -> None:
        for bad in (["202613"], ["20260230"], ["2026-12-01"], ["2026123"], ["abc"]):
            with self.subTest(bad=bad):
                with self.assertRaises(DateParseError):
                    resolve_date_range(bad)

        with self.assertRaises(DateParseError):
            resolve_date_range(["20261231", "20261201"])


class TestConfigAndCli(unittest.TestCase):
    def test_init_config_permissions_and_warning(self) -> None:
        with TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "diary-extract" / "config.toml"
            rc = run(["--init-config", "--config", str(cfg_path)])
            self.assertEqual(rc, 0)
            self.assertTrue(cfg_path.exists())
            self.assertEqual(stat.S_IMODE(cfg_path.stat().st_mode), 0o600)

            # 이미 존재할 때 overwrite 없이 재생성하면 실패
            self.assertEqual(run(["--init-config", "--config", str(cfg_path)]), 1)
            # --overwrite true 이면 성공
            self.assertEqual(
                run(["--init-config", "--config", str(cfg_path), "--overwrite", "true"]),
                0,
            )

            # 비어있는 기본 템플릿은 DB 정보 미입력 오류 발생
            with self.assertRaises(ConfigError):
                load_config(cfg_path)

            # DB 정보를 채우고 권한을 644로 열었을 때 경고 출력 확인
            cfg_path.write_text(
                '[database]\nhost="localhost"\ndbname="test"\nuser="tester"\npassword="pw"\n',
                encoding="utf-8",
            )
            os.chmod(cfg_path, 0o644)
            with patch("sys.stderr") as mock_stderr:
                cfg = load_config(cfg_path)
                self.assertEqual(cfg.database.dbname, "test")
                self.assertTrue(mock_stderr.write.called)

    def test_overwrite_protection_and_extraction(self) -> None:
        fake_entries = [
            DiaryEntry(
                id=1,
                ymd="20210101",
                summary="새해 첫날 <요약>",
                content="<p>첫날 <strong>HTML</strong> 본문입니다.</p>",
                created_at=None,
                updated_at=None,
            ),
            DiaryEntry(
                id=2,
                ymd="20210102",
                summary="둘째 날",
                content="<div>둘째 날 내용</div>",
                created_at=None,
                updated_at=None,
            ),
        ]

        with TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.toml"
            cfg_path.write_text(
                '[database]\nhost="localhost"\ndbname="test"\nuser="tester"\npassword="pw"\n',
                encoding="utf-8",
            )
            os.chmod(cfg_path, 0o600)

            out_file = Path(tmp) / "out.html"

            with patch("diary_extract.main.fetch_diaries", return_value=fake_entries):
                rc = run(["202101", "--out", str(out_file), "--config", str(cfg_path)])
                self.assertEqual(rc, 0)
                text = out_file.read_text(encoding="utf-8")
                self.assertIn("2021-01-01", text)
                self.assertIn("2021-01-02", text)
                self.assertLess(text.index("2021-01-01"), text.index("2021-01-02"))
                # HTML content 는 그대로 보존, summary 의 특수문자는 이스케이프
                self.assertIn("<p>첫날 <strong>HTML</strong> 본문입니다.</p>", text)
                self.assertIn("새해 첫날 &lt;요약&gt;", text)

                # 이미 파일이 있으면 기본값(false)에서 실패하고 원본 보존
                out_file.write_text("KEEP_ME", encoding="utf-8")
                rc_no_ow = run(["202101", "--out", str(out_file), "--config", str(cfg_path)])
                self.assertEqual(rc_no_ow, 1)
                self.assertEqual(out_file.read_text(encoding="utf-8"), "KEEP_ME")

                # --overwrite false 도 실패
                rc_false_ow = run(
                    [
                        "202101",
                        "--out",
                        str(out_file),
                        "--overwrite",
                        "false",
                        "--config",
                        str(cfg_path),
                    ]
                )
                self.assertEqual(rc_false_ow, 1)
                self.assertEqual(out_file.read_text(encoding="utf-8"), "KEEP_ME")

                # --overwrite true 이면 덮어쓰기 성공
                rc_true_ow = run(
                    [
                        "202101",
                        "--out",
                        str(out_file),
                        "--overwrite",
                        "true",
                        "--config",
                        str(cfg_path),
                    ]
                )
                self.assertEqual(rc_true_ow, 0)
                self.assertIn("첫날 <strong>HTML</strong> 본문입니다.", out_file.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
