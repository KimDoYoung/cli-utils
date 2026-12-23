# diary-extract

PostgreSQL(`cms.diary`)에 저장된 일기를 기간별로 추출하여 **HTML** 또는 **PDF**(Gotenberg 연동)로 저장하는 CLI 도구입니다.

## 설치

[uv](https://docs.astral.sh/uv/) 가 필요합니다.

```bash
# cli-utils 루트에서
uv tool install --editable ./diary-extract --force   # 코드 수정이 바로 반영됨
# 또는
./install.sh                                         # 메뉴에서 diary-extract 선택
```

- 실행 파일은 `~/.local/bin/diary-extract` 에 생성됩니다. (`PATH` 에 `~/.local/bin` 포함 필요)
- 제거: `uv tool uninstall diary-extract`

## 초기 설정 (`config.toml`)

전역 설치 후 어느 폴더에서 실행하든 동일하게 동작하도록 `~/.config/diary-extract/config.toml` 에 DB 및 Gotenberg 접속 정보를 관리합니다.

```bash
# 설정 파일 템플릿 생성 (권한 0600 자동 적용)
diary-extract --init-config
```

생성된 `~/.config/diary-extract/config.toml` 파일을 열어 DB 접속 정보를 입력합니다:

```toml
[database]
# url = "postgresql://user:password@jskn.iptime.org:5432/mydb"
host = "jskn.iptime.org"
port = 5432
dbname = "your_dbname"
user = "your_user"
password = "your_password"
schema = "cms"
table = "diary"

[gotenberg]
url = "http://jskn.iptime.org:3000"
timeout = 60
```

- 보안상 파일 권한은 `600`(`chmod 600 ~/.config/diary-extract/config.toml`)을 권장합니다. 그룹/기타 사용자 권한이 열려 있으면 실행 시 경고 메시지를 표시합니다.
- 환경변수 `DIARY_DB_URL`, `DIARY_GOTENBERG_URL` 또는 `--config <경로>` 옵션으로 설정을 오버라이드할 수 있습니다.

## 실행 방법

```bash
# 개발 가상환경에서 실행
uv run --package diary-extract diary-extract [옵션] <날짜> [<종료날짜>]

# 전역 설치 상태에서 직접 실행
diary-extract 202612                                  # 2026년 12월 전체(20261201~20261231) -> diary_20261201_20261231.html
diary-extract 20261225                                # 하루치(20261225) -> diary_20261225_20261225.html
diary-extract 2026                                    # 2026년 전체(20260101~20261231) -> diary_20260101_20261231.html
diary-extract 20261201 20261231                       # 기간 지정 -> diary_20261201_20261231.html
diary-extract 20261201 20261231 --type pdf            # PDF 저장 -> diary_20261201_20261231.pdf
diary-extract 202612 --out $HOME/diary_dec.pdf        # 확장자(.pdf) 기준 자동 PDF 변환 저장
diary-extract 202612 --out $HOME/1.html --overwrite true  # 기존 파일이 있을 때 덮어쓰기
```

### 주요 옵션 및 동작 규칙

| 옵션 | 기본값 | 설명 |
| :--- | :--- | :--- |
| `DATE [DATE]` | 필수 | 인자 1개(`YYYY`, `YYYYMM`, `YYYYMMDD`) 또는 시작·종료 2개(`from` `to`). 형식이 잘못되었거나 `to < from` 이면 오류 종료 |
| `-o`, `--out` | `diary_<from>_<to>.<ext>` | 출력 파일 경로. 생략 시 현재 실행 폴더에 생성 |
| `-t`, `--type` | `html` | `html` 또는 `pdf` (`--out` 확장자가 `.pdf` 이면 생략 시 자동으로 `pdf` 선택) |
| `--overwrite` | `false` | 결과 파일이 이미 존재하면 기본적으로 저장하지 않고 종료하며, `--overwrite true` 지정 시 덮어씀 |
| `--config` | `~/.config/diary-extract/config.toml` | 사용할 설정 파일 경로 지정 |
| `--init-config` | | 권한 `600` 으로 설정 파일 템플릿 생성 |
| `-h`, `--help` | | 도움말 출력 |
| `-v`, `--version` | | 버전 출력 |

- 정렬 순서: 날짜 오름차순(`2021-01-01`, `2021-01-02`, ...)으로 출력됩니다.
- 본문 처리: `cms.diary.content` 컬럼은 HTML 원문으로 간주하여 HTML 태그를 유지한 채 삽입합니다.
- PDF 생성: Gotenberg 서버(`POST /forms/chromium/convert/html`)를 통해 변환합니다.

## diary table

```sql
-- cms.diary 정의
CREATE TABLE cms.diary (
	id bigserial NOT NULL,
	ymd varchar(8) NOT NULL,
	"content" text NULL,
	summary varchar(300) NULL,
	created_at timestamptz DEFAULT CURRENT_TIMESTAMP NULL,
	updated_at timestamptz DEFAULT CURRENT_TIMESTAMP NULL,
	CONSTRAINT diary_pkey PRIMARY KEY (id),
	CONSTRAINT diary_ymd_key UNIQUE (ymd)
);
CREATE INDEX idx_diary_ymd ON cms.diary USING btree (ymd);
```
