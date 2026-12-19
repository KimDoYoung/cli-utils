import html
import os
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

from jinja2 import Environment, PackageLoader
from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.front_matter import front_matter_plugin
from mdit_py_plugins.tasklists import tasklists_plugin
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

from .resources import LinkResources

STYLE_DIR = Path(__file__).parent / "styles"
CODE_STYLE = "github-dark"

TAG_RE = re.compile(r"<([a-zA-Z][\w-]*)\b[^<>]*>")
ATTR_RE = re.compile(r"""(?<=\s)(src|poster|href|id|name)\s*=\s*("[^"]*"|'[^']*')""", re.IGNORECASE)


@dataclass
class Heading:
    id: str
    text: str
    level: int


@dataclass
class Document:
    """body 는 변환된 md 본문, url/srcdoc 은 iframe 으로 보여줄 원본 HTML 이다."""

    id: str
    name: str
    title: str
    body: str = ""
    headings: list[Heading] = field(default_factory=list)
    url: str = ""
    srcdoc: str = ""


@dataclass
class TocNode:
    """목차 트리의 한 줄. parents 는 최상위부터 바로 위까지의 id 목록이다."""

    id: str
    text: str
    parents: list[str]
    is_file: bool = False
    has_children: bool = False


def available_styles() -> list[str]:
    return sorted(p.stem for p in STYLE_DIR.glob("*.css"))


def read_text(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "cp949"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def highlight_code(code: str, lang: str, _attrs: str) -> str:
    try:
        lexer = get_lexer_by_name(lang, stripnl=False) if lang else None
    except ClassNotFound:
        lexer = None
    body = highlight(code, lexer, HtmlFormatter(nowrap=True)) if lexer else html.escape(code)
    label = f' data-lang="{html.escape(lang)}"' if lang else ""
    return f'<pre class="highlight"{label}><code>{body}</code></pre>'


def build_markdown() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": True, "linkify": True, "highlight": highlight_code})
    md.enable(["table", "strikethrough", "linkify"])
    # 끄지 않으면 본문의 "README.md" 가 .md 도메인 링크로 바뀐다.
    md.linkify.set({"fuzzy_link": False})
    md.use(front_matter_plugin).use(footnote_plugin).use(tasklists_plugin)
    return md


def slugify(text: str) -> str:
    """GitHub 과 같은 규칙으로 제목의 앵커 이름을 만든다."""
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


class DocumentRenderer:
    """문서 하나를 변환한다. 합쳤을 때 겹치지 않도록 모든 id 앞에 문서 id 를 붙인다."""

    def __init__(
        self,
        path: Path,
        name: str,
        doc_ids: dict[Path, str],
        resources: LinkResources,
        warn: Callable[[str], None],
    ) -> None:
        self.path = path
        self.name = name
        self.doc_ids = doc_ids
        self.doc_id = doc_ids[path]
        self.resources = resources
        self.warn = warn

    def render(self, md: MarkdownIt) -> Document:
        env = {"docId": self.doc_id}
        tokens = md.parse(read_text(self.path), env)
        headings = self._assign_heading_ids(tokens)
        for token in tokens:
            self._rewrite(token)
        title = next((h.text for h in headings if h.level == 1 and h.text), self.path.stem)
        body = md.renderer.render(tokens, md.options, env)
        return Document(self.doc_id, self.name, title, body, headings)

    def _assign_heading_ids(self, tokens: list[Token]) -> list[Heading]:
        headings: list[Heading] = []
        used: set[str] = set()
        for token, inline in zip(tokens, tokens[1:]):
            if token.type != "heading_open":
                continue
            text = "".join(
                " " if c.type == "softbreak" else c.content
                for c in inline.children or []
                if c.type in ("text", "code_inline", "softbreak")
            ).strip()
            base = slug = slugify(text) or "section"
            n = 0
            while slug in used:
                n += 1
                slug = f"{base}-{n}"
            used.add(slug)
            heading = Heading(f"{self.doc_id}-{slug}", text, int(token.tag[1]))
            token.attrSet("id", heading.id)
            headings.append(heading)
        return headings

    def _rewrite(self, token: Token) -> None:
        if token.type == "image":
            token.attrSet("src", self._media_url(str(token.attrGet("src") or "")))
        elif token.type == "link_open":
            token.attrSet("href", self._link_url(str(token.attrGet("href") or "")))
        elif token.type in ("html_block", "html_inline"):
            token.content = TAG_RE.sub(self._rewrite_tag, token.content)
        for child in token.children or []:
            # 이미지의 children 은 alt 텍스트라서 건드릴 필요가 없다.
            if token.type != "image":
                self._rewrite(child)

    def _rewrite_tag(self, match: re.Match[str]) -> str:
        tag = match[1].lower()

        def replace(attr: re.Match[str]) -> str:
            name = attr[1].lower()
            value = html.unescape(attr[2][1:-1])
            if name in ("src", "poster"):
                value = self._media_url(value)
            elif name == "href":
                value = self._link_url(value)
            elif name == "id" or tag == "a":
                value = f"{self.doc_id}-{value}"
            else:
                return attr[0]
            return f'{name}="{html.escape(value)}"'

        return ATTR_RE.sub(replace, match[0])

    def _local_path(self, url: str) -> Path | None:
        """문서 기준 로컬 경로면 Path, 웹 주소 등이면 None."""
        try:
            parts = urlsplit(url)
        except ValueError:
            return None
        if parts.scheme or parts.netloc or not parts.path:
            return None
        return (self.path.parent / unquote(parts.path)).resolve()

    def _media_url(self, url: str) -> str:
        path = self._local_path(url)
        if path is None:
            return url
        if not path.is_file():
            self.warn(f"{self.name}: 파일을 찾을 수 없습니다: {unquote(url)}")
            return url
        return self.resources.media(path)

    def _link_url(self, url: str) -> str:
        if url.startswith("#"):
            # "#" 만 있으면 문서 맨 위로 보낸다.
            return f"#{self.doc_id}-{unquote(url[1:])}" if len(url) > 1 else f"#{self.doc_id}"
        path = self._local_path(url)
        if path is None:
            return url
        fragment = unquote(urlsplit(url).fragment)
        if path in self.doc_ids:
            target = self.doc_ids[path]
            return f"#{target}-{fragment}" if fragment else f"#{target}"
        if not path.exists():
            return url
        return self.resources.link(path) + (f"#{fragment}" if fragment else "")


def display_names(files: list[Path]) -> list[str]:
    """파일 이름. 겹치는 이름이 있으면(a/index.html, b/index.html) 공통 폴더 기준 경로."""
    names = [p.name for p in files]
    if len(set(names)) == len(names):
        return names
    root = os.path.commonpath([p.parent for p in files])
    return [p.relative_to(root).as_posix() for p in files]


def insert_base(source: str, base: str) -> str:
    """HTML 안의 상대경로가 원본 폴더를 기준으로 풀리도록 <base> 를 넣는다."""
    own = re.search(r"""<base\b[^>]*?\shref\s*=\s*["']?([^"'\s>]+)""", source, re.IGNORECASE)
    if own:
        base = urljoin(base, html.unescape(own[1]))
    tag = f'<base href="{html.escape(base)}">'
    for pattern in (r"<head(\s[^>]*)?>", r"<html(\s[^>]*)?>", r"<!doctype[^>]*>"):
        if match := re.search(pattern, source, re.IGNORECASE):
            return source[: match.end()] + tag + source[match.end() :]
    return tag + source


def render_markdown_files(
    files: list[Path],
    style: str,
    resources: LinkResources,
    warn: Callable[[str], None],
    index: bool,
) -> str:
    md = build_markdown()
    doc_ids = {path: f"d{i}" for i, path in enumerate(files, 1)}
    docs = [
        DocumentRenderer(path, name, doc_ids, resources, warn).render(md)
        for path, name in zip(files, display_names(files))
    ]
    return render_page(docs, style, index)


def render_html_files(
    files: list[Path],
    style: str,
    resources: LinkResources,
    warn: Callable[[str], None],
    index: bool,
) -> str:
    docs = []
    for i, (path, name) in enumerate(zip(files, display_names(files)), 1):
        source = read_text(path)
        found = re.search(r"<title[^>]*>(.*?)</title>", source, re.IGNORECASE | re.DOTALL)
        title = " ".join(html.unescape(found[1]).split()) if found else ""
        # 이어 보기는 높이를 재야 해서 srcdoc(부모와 같은 origin)을 쓰고,
        # --index 는 높이가 필요 없으므로 원본을 그대로 연다.
        srcdoc = "" if index else insert_base(source, resources.link(path.parent) + "/")
        docs.append(Document(f"d{i}", name, title or path.stem, url=resources.link(path), srcdoc=srcdoc))
    return render_page(docs, style, index)


def build_toc(docs: list[Document]) -> list[TocNode]:
    """파일 > h1 > h2 > h3 트리를 화면 순서대로 펼친 목록. 문서가 하나면 파일 줄은 뺀다."""
    nodes: list[TocNode] = []
    for doc in docs:
        stack: list[tuple[int, TocNode]] = []
        if len(docs) > 1:
            root = TocNode(doc.id, doc.name, [], is_file=True)
            nodes.append(root)
            stack.append((0, root))
        for heading in doc.headings:
            if heading.level > 3 or not heading.text:
                continue
            while stack and stack[-1][0] >= heading.level:
                stack.pop()
            for _, parent in stack:
                parent.has_children = True
            node = TocNode(heading.id, heading.text, [parent.id for _, parent in stack])
            nodes.append(node)
            stack.append((heading.level, node))
    return nodes


def render_page(docs: list[Document], style: str, index: bool) -> str:
    title = docs[0].title if len(docs) == 1 else f"{docs[0].title} 외 {len(docs) - 1}개"
    env = Environment(loader=PackageLoader("md_viewer"), autoescape=True, trim_blocks=True, lstrip_blocks=True)
    return env.get_template("page.html.j2").render(
        title=title,
        docs=docs,
        toc=build_toc(docs),
        index=index,
        accordion=len(docs) > 1 and not index,
        framed=bool(docs[0].url),
        has_mermaid=any('data-lang="mermaid"' in doc.body.lower() for doc in docs),
        style_css=(STYLE_DIR / f"{style}.css").read_text(encoding="utf-8"),
        code_css=HtmlFormatter(style=CODE_STYLE).get_style_defs(".highlight"),
    )
