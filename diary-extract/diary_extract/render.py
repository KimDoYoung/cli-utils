from __future__ import annotations

import html

import httpx

from .config import GotenbergConfig
from .dates import format_ymd_hyphen, format_ymd_with_weekday
from .db import DiaryEntry


class PdfConvertError(Exception):
    """Gotenberg HTML -> PDF 변환 오류."""


_CSS = """\
@page {
  size: A4;
  margin: 18mm 16mm 18mm 16mm;
}

*, *::before, *::after {
  box-sizing: border-box;
}

body {
  margin: 0;
  padding: 2rem 1.25rem 3rem;
  font-family: "Pretendard", "Noto Sans CJK KR", "Noto Sans KR", "Malgun Gothic",
               "Apple SD Gothic Neo", system-ui, -apple-system, sans-serif;
  font-size: 15px;
  line-height: 1.72;
  color: #1f2937;
  background-color: #f8fafc;
  word-break: keep-all;
  overflow-wrap: break-word;
}

.container {
  max-width: 860px;
  margin: 0 auto;
}

.doc-header {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 1.5rem 1.75rem;
  margin-bottom: 1.5rem;
}

.doc-title {
  margin: 0 0 0.4rem 0;
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
}

.doc-meta {
  margin: 0;
  font-size: 0.92rem;
  color: #64748b;
}

.toc {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 1.25rem 1.75rem;
  margin-bottom: 1.75rem;
}

.toc-title {
  margin: 0 0 0.75rem 0;
  font-size: 1rem;
  font-weight: 700;
  color: #334155;
}

.toc-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 0.35rem;
}

.toc-list li {
  font-size: 0.92rem;
  line-height: 1.45;
}

.toc-list a {
  color: #2563eb;
  text-decoration: none;
}

.toc-list a:hover {
  text-decoration: underline;
}

.toc-summary {
  color: #475569;
  margin-left: 0.4rem;
}

.diary-entry {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 1.5rem 1.75rem;
  margin-bottom: 1.25rem;
}

.entry-header {
  border-bottom: 2px solid #f1f5f9;
  padding-bottom: 0.75rem;
  margin-bottom: 1rem;
  break-after: avoid;
  page-break-after: avoid;
}

.entry-date {
  margin: 0;
  font-size: 1.2rem;
  font-weight: 700;
  color: #0f172a;
}

.entry-summary {
  margin: 0.4rem 0 0 0;
  font-size: 0.98rem;
  font-weight: 600;
  color: #3b82f6;
}

.diary-content {
  color: #1e293b;
}

.diary-content > :first-child {
  margin-top: 0;
}

.diary-content > :last-child {
  margin-bottom: 0;
}

.diary-content img {
  max-width: 100%;
  height: auto;
  border-radius: 6px;
}

.diary-content table {
  width: 100%;
  max-width: 100%;
  border-collapse: collapse;
  margin: 1rem 0;
}

.diary-content th,
.diary-content td {
  border: 1px solid #cbd5e1;
  padding: 0.45rem 0.65rem;
  text-align: left;
}

.diary-content th {
  background: #f8fafc;
}

.diary-content pre {
  background: #f1f5f9;
  padding: 0.85rem 1rem;
  border-radius: 8px;
  white-space: pre-wrap;
  word-break: break-word;
  overflow-x: auto;
}

.diary-content code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.9em;
}

.diary-content blockquote {
  margin: 0.85rem 0;
  padding: 0.5rem 1rem;
  border-left: 4px solid #94a3b8;
  background: #f8fafc;
  color: #475569;
}

.empty-content {
  margin: 0;
  color: #94a3b8;
  font-style: italic;
}

.empty-state {
  background: #ffffff;
  border: 1px dashed #cbd5e1;
  border-radius: 12px;
  padding: 2.5rem 1.5rem;
  text-align: center;
  color: #64748b;
}

@media print {
  body {
    background: #ffffff;
    padding: 0;
    font-size: 11pt;
  }

  .container {
    max-width: none;
  }

  .doc-header,
  .toc,
  .diary-entry {
    border-radius: 6px;
    box-shadow: none;
  }

  .diary-entry {
    margin-bottom: 1rem;
    padding: 1.1rem 1.25rem;
  }
}
"""


def render_html(entries: list[DiaryEntry], from_ymd: str, to_ymd: str) -> str:
    from_disp = format_ymd_hyphen(from_ymd)
    to_disp = format_ymd_hyphen(to_ymd)
    period_disp = from_disp if from_ymd == to_ymd else f"{from_disp} ~ {to_disp}"
    title_escaped = html.escape(f"일기 모음 ({period_disp})")

    toc_html = ""
    if len(entries) > 1:
        toc_items: list[str] = []
        for entry in entries:
            anchor = f"diary-{html.escape(entry.ymd)}"
            date_label = html.escape(format_ymd_with_weekday(entry.ymd))
            summary_part = ""
            if entry.summary and entry.summary.strip():
                summary_part = (
                    f'<span class="toc-summary">— {html.escape(entry.summary.strip())}</span>'
                )
            toc_items.append(f'<li><a href="#{anchor}">{date_label}</a>{summary_part}</li>')
        toc_html = (
            '<nav class="toc" aria-label="목차">\n'
            '  <h2 class="toc-title">목차</h2>\n'
            '  <ul class="toc-list">\n    '
            + "\n    ".join(toc_items)
            + "\n  </ul>\n</nav>"
        )

    if entries:
        article_blocks: list[str] = []
        for entry in entries:
            anchor = f"diary-{html.escape(entry.ymd)}"
            date_heading = html.escape(format_ymd_with_weekday(entry.ymd))
            summary_html = ""
            if entry.summary and entry.summary.strip():
                summary_html = (
                    f'\n    <p class="entry-summary">{html.escape(entry.summary.strip())}</p>'
                )

            # content 컬럼은 이미 HTML 형식이므로 태그를 이스케이프하지 않고 그대로 삽입
            raw_content = (entry.content or "").strip()
            body_html = (
                raw_content
                if raw_content
                else '<p class="empty-content">(내용 없음)</p>'
            )

            article_blocks.append(
                f'<article class="diary-entry" id="{anchor}">\n'
                f'  <header class="entry-header">\n'
                f'    <h2 class="entry-date">{date_heading}</h2>{summary_html}\n'
                f'  </header>\n'
                f'  <div class="diary-content">\n{body_html}\n  </div>\n'
                f'</article>'
            )
        content_section = "\n\n".join(article_blocks)
    else:
        content_section = (
            '<div class="empty-state">해당 기간에 저장된 일기가 없습니다.</div>'
        )

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title_escaped}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;600;700&display=swap" rel="stylesheet">
  <style>
{_CSS}  </style>
</head>
<body>
  <main class="container">
    <header class="doc-header">
      <h1 class="doc-title">일기 모음</h1>
      <p class="doc-meta">기간: {html.escape(period_disp)} · 총 {len(entries)}건</p>
    </header>
    {toc_html}
    {content_section}
  </main>
</body>
</html>
"""


def convert_html_to_pdf(html_text: str, gotenberg_cfg: GotenbergConfig) -> bytes:
    endpoint = f"{gotenberg_cfg.url.rstrip('/')}/forms/chromium/convert/html"
    files = {
        "files": ("index.html", html_text.encode("utf-8"), "text/html; charset=utf-8"),
    }
    data = {
        "printBackground": "true",
        "preferCssPageSize": "true",
    }

    try:
        response = httpx.post(
            endpoint,
            files=files,
            data=data,
            timeout=gotenberg_cfg.timeout,
        )
    except httpx.TimeoutException as exc:
        raise PdfConvertError(
            f"Gotenberg 서버 응답 시간이 초과되었습니다 ({gotenberg_cfg.timeout}초): {endpoint}"
        ) from exc
    except httpx.RequestError as exc:
        raise PdfConvertError(
            f"Gotenberg 서버에 연결할 수 없습니다 ({endpoint}): {exc}"
        ) from exc

    if response.status_code != 200:
        detail = response.text.strip()[:300]
        raise PdfConvertError(
            f"Gotenberg PDF 변환 실패 (HTTP {response.status_code}): {detail or '응답 본문 없음'}"
        )

    pdf_bytes = response.content
    if not pdf_bytes.startswith(b"%PDF"):
        raise PdfConvertError("Gotenberg 서버가 유효한 PDF 데이터를 반환하지 않았습니다.")

    return pdf_bytes
