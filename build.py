#!/usr/bin/env python3
"""把 content/ 下的 Markdown 与 static/ 下的静态资源生成到 _site/。

用法：
    python3 build.py            # 生成站点到 _site/
    python3 build.py --serve    # 生成后在 http://127.0.0.1:8000 启动本地预览
依赖：pip install markdown pygments pyyaml
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import shutil
import sys
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

import markdown
import yaml
from markdown.extensions.codehilite import CodeHiliteExtension
from markdown.extensions.toc import TocExtension
from pygments.formatters import HtmlFormatter

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
STATIC = ROOT / "static"
TEMPLATES = ROOT / "templates"
OUT = ROOT / "_site"

GITHUB_ICON = (
    '<svg class="icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" fill="currentColor">'
    '<path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49'
    '-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 '
    '1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 '
    '0 0 .67-.21 2.2.82A7.6 7.6 0 0 1 8 3.87c.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 '
    '1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 '
    '16 8c0-4.42-3.58-8-8-8Z"/></svg>'
)
EXTERNAL_ICON = '<span class="ext" aria-hidden="true">↗</span>'

KIND_LABEL = {"post": "技术博客", "demo": "Demo", "repo": "代码仓库"}
KIND_PATH = {"post": "blog", "demo": "demos", "repo": "repos"}


# ---------------------------------------------------------------- helpers
def read_front_matter(path: Path):
    text = path.read_text(encoding="utf-8")
    meta: dict = {}
    body = text
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if m:
        meta = yaml.safe_load(m.group(1)) or {}
        body = m.group(2)
    return meta, body


def parse_date(value):
    if value is None or value == "":
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(str(value).strip())


def fmt_date(d):
    return d.strftime("%Y-%m-%d") if d else ""


def e(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def slugify_unicode(value: str, sep: str) -> str:
    value = re.sub(r"[^\w\- ]+", "", value.strip().lower(), flags=re.U)
    return re.sub(r"[\s" + sep + r"]+", sep, value) or "section"


FENCE_RE = re.compile(r"^([ \t]{0,3})(`{3,}|~{3,})[ \t]*([^\n`]*?)[ \t]*\n(.*?)^\1\2[ \t]*$", re.M | re.S)


def highlight_block(code: str, lang: str) -> str:
    from pygments import highlight
    from pygments.lexers import get_lexer_by_name, TextLexer
    from pygments.util import ClassNotFound

    try:
        lexer = get_lexer_by_name(lang, stripall=False) if lang else TextLexer()
    except ClassNotFound:
        lexer = TextLexer()
    out = highlight(code, lexer, HtmlFormatter(cssclass="highlight", nowrap=False))
    label = lang or "text"
    return f'<div class="highlight" data-lang="{e(label)}">{out}</div>'


def render_markdown(text: str):
    # 先把围栏代码块取出来单独高亮，这样可以保留语言标签
    blocks: list[tuple[str, str]] = []

    def stash(m):
        info = m.group(3).strip()
        lang = info.split()[0].strip("{}.") if info else ""
        blocks.append((lang.lower(), m.group(4) + "\n"))
        return f"\n\n<p>CODEBLOCKPLACEHOLDER{len(blocks) - 1}ENDPLACEHOLDER</p>\n\n"

    text = FENCE_RE.sub(stash, text)
    md = markdown.Markdown(
        extensions=[
            "extra",
            "sane_lists",
            CodeHiliteExtension(guess_lang=False, css_class="highlight"),
            TocExtension(slugify=slugify_unicode, permalink=False, toc_depth="2-3"),
        ],
        output_format="html",
    )
    body = md.convert(text)

    def restore(m):
        lang, code = blocks[int(m.group(1))]
        return highlight_block(code, lang)

    body = re.sub(r"<p>CODEBLOCKPLACEHOLDER(\d+)ENDPLACEHOLDER</p>", restore, body)
    toc_tokens = getattr(md, "toc_tokens", [])
    return body, toc_tokens


def plain_text(fragment: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def toc_html(tokens) -> str:
    items = []
    for t in tokens:
        items.append((2, t))
        for c in t.get("children", []):
            items.append((3, c))
    if len(items) < 2:
        return ""
    lis = "".join(
        f'<li class="toc-l{lvl}"><a href="#{e(t["id"])}">{e(plain_text(t["name"]))}</a></li>'
        for lvl, t in items
    )
    return (
        '<nav class="toc" aria-label="本文目录"><p class="toc-title">目录 <span>Contents</span></p><ol>'
        + lis
        + "</ol></nav>"
    )


def reading_minutes(text: str) -> int:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    words = len(re.findall(r"[A-Za-z0-9_]+", text))
    return max(1, round(cjk / 400 + words / 200))


class Template:
    def __init__(self, name: str):
        self.src = (TEMPLATES / name).read_text(encoding="utf-8")

    def render(self, **ctx) -> str:
        def repl(m):
            key = m.group(1)
            if key not in ctx:
                raise KeyError(f"模板缺少变量: {key}")
            return str(ctx[key])

        return re.sub(r"\{\{\s*(\w+)\s*\}\}", repl, self.src)


# ---------------------------------------------------------------- content
def load_entries(kind: str):
    folder = CONTENT / {"post": "posts", "demo": "demos", "repo": "repos"}[kind]
    entries = []
    if not folder.exists():
        return entries
    for path in sorted(folder.glob("*.md")):
        if path.name.startswith("_") or path.name.lower() == "readme.md":
            continue
        meta, body = read_front_matter(path)
        slug = str(meta.get("slug") or path.stem)
        title = meta.get("title") or meta.get("name") or slug
        date = parse_date(meta.get("date"))
        tags = meta.get("tags") or []
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        is_example = bool(meta.get("example")) or path.stem.startswith("example-")
        html_body, toc_tokens = render_markdown(body)
        entry = {
            "kind": kind,
            "slug": slug,
            "title": str(title),
            "date": date,
            "tags": [str(t) for t in tags],
            "example": is_example,
            "draft": bool(meta.get("draft")),
            "summary": str(meta.get("summary") or meta.get("description") or ""),
            "body_md": body,
            "html": html_body,
            "toc": toc_tokens,
            "meta": meta,
            "source": path.name,
            "url": f"{KIND_PATH[kind]}/{slug}/",
        }
        if kind == "post":
            entry["category"] = str(meta.get("category") or "技术博客")
        if kind == "repo":
            entry["name"] = str(meta.get("name") or title)
            entry["repo_url"] = str(meta.get("url") or "")
            entry["language"] = str(meta.get("language") or "")
            entry["license"] = str(meta.get("license") or "")
            entry["platforms"] = [str(p) for p in (meta.get("platforms") or [])]
            entry["npm"] = str(meta.get("npm") or "")
        if kind == "demo":
            entry["demo_url"] = str(meta.get("demo_url") or "")
            entry["repo_url"] = str(meta.get("repo_url") or "")
            entry["cover"] = str(meta.get("cover") or "")
        if entry["draft"]:
            continue
        entries.append(entry)
    # 按日期倒序；没有日期的排在最后
    entries.sort(key=lambda x: (x["date"] is not None, x["date"] or dt.date.min), reverse=True)
    return entries


# ---------------------------------------------------------------- fragments
def rel(depth: int) -> str:
    return "../" * depth


def badge_example() -> str:
    return '<span class="badge badge-example" title="示例条目，仅用于展示版式，不是真实产出">示例</span>'


def kind_badge(kind: str) -> str:
    return f'<span class="badge badge-kind badge-{kind}">{KIND_LABEL[kind]}</span>'


def tag_list(tags, depth, link=True) -> str:
    if not tags:
        return ""
    out = []
    for t in tags:
        if t == "示例":
            continue
        out.append(f'<span class="tag">#{e(t)}</span>')
    return '<span class="tags">' + "".join(out) + "</span>" if out else ""


def date_html(d) -> str:
    if not d:
        return ""
    return f'<time datetime="{fmt_date(d)}">{fmt_date(d)}</time>'


def entry_href(entry, depth) -> str:
    return rel(depth) + entry["url"]


def list_item(entry, depth) -> str:
    """首页 / 博客列表中的一行。"""
    k = entry["kind"]
    meta_bits = []
    if entry["date"]:
        meta_bits.append(date_html(entry["date"]))
    if k == "post":
        meta_bits.append(f'<span class="cat">{e(entry["category"])}</span>')
    elif k == "repo" and entry.get("language"):
        meta_bits.append(f'<span class="lang"><i class="dot" data-lang="{e(entry["language"].lower())}"></i>{e(entry["language"])}</span>')
    meta_bits.append(kind_badge(k))
    if entry["example"]:
        meta_bits.append(badge_example())
    tags = tag_list(entry["tags"], depth)
    summary = f'<p class="item-summary">{e(entry["summary"])}</p>' if entry["summary"] else ""
    title = entry["title"] if k != "repo" else entry["name"]
    # 日期放在左侧边栏（期刊目录式）；其余信息留在标题上方
    rest = [m for m in meta_bits if not m.startswith("<time")]
    side = date_html(entry["date"]) or '<span class="nodate" aria-hidden="true">—</span>'
    meta_html = f'<div class="item-meta">{"<span class=\"sep\">·</span>".join(rest)}</div>' if rest else ""
    return f"""<li class="item{' is-example' if entry['example'] else ''}">
  <div class="item-side">{side}</div>
  <div class="item-main">
  {meta_html}
  <h3 class="item-title"><a href="{entry_href(entry, depth)}">{e(title)}</a></h3>
  {summary}
  {tags}
  </div>
</li>"""


def repo_card(entry, depth) -> str:
    foot = []
    if entry["language"]:
        foot.append(f'<span class="lang"><i class="dot" data-lang="{e(entry["language"].lower())}"></i>{e(entry["language"])}</span>')
    if entry["license"]:
        foot.append(f'<span>{e(entry["license"])}</span>')
    for p in entry["platforms"]:
        foot.append(f'<span class="chip">{e(p)}</span>')
    links = [f'<a class="card-link" href="{entry_href(entry, depth)}">查看介绍 →</a>']
    if entry["repo_url"] and not entry["example"]:
        links.append(
            f'<a class="card-link" href="{e(entry["repo_url"])}" target="_blank" rel="noopener">{GITHUB_ICON}GitHub {EXTERNAL_ICON}</a>'
        )
    ex = badge_example() if entry["example"] else ""
    return f"""<article class="card repo-card{' is-example' if entry['example'] else ''}">
  <div class="card-head"><span class="card-icon" aria-hidden="true">▤</span><h3 class="card-title"><a href="{entry_href(entry, depth)}">{e(entry['name'])}</a></h3>{ex}</div>
  <p class="card-desc">{e(entry['summary'])}</p>
  <div class="card-foot">{''.join(foot)}</div>
  <div class="card-links">{''.join(links)}</div>
</article>"""


def demo_placeholder() -> str:
    return ('<div class="card demo-card demo-placeholder" aria-hidden="false">'
            '<div class="demo-cover demo-cover-empty"><span>&lt;demo /&gt;</span></div>'
            '<div class="demo-body"><div class="card-head"><h3 class="card-title placeholder-title">更多 Demo</h3></div>'
            '<p class="card-desc">新的 Demo 发布后会显示在这里。</p></div></div>')


def demo_grid(items, depth, limit=None) -> str:
    items = items[:limit] if limit else items
    if not items:
        return empty_state("Demo 即将上线。", "这里会展示可以在线体验或运行的 AI 相关 Demo。")
    cards = [demo_card(x, depth) for x in items]
    if len(cards) % 2 == 1:
        cards.append(demo_placeholder())
    return '<div class="grid grid-2">' + "".join(cards) + "</div>"


def demo_card(entry, depth) -> str:
    ex = badge_example() if entry["example"] else ""
    cover = ""
    if entry["cover"]:
        src = entry["cover"] if re.match(r"^https?://", entry["cover"]) else rel(depth) + entry["cover"].lstrip("/")
        cover = f'<a class="demo-cover" href="{entry_href(entry, depth)}"><img src="{e(src)}" alt="{e(entry["title"])} 截图" loading="lazy"></a>'
    else:
        cover = f'<a class="demo-cover demo-cover-empty" href="{entry_href(entry, depth)}" aria-hidden="true" tabindex="-1"><span>&lt;demo /&gt;</span></a>'
    links = [f'<a class="card-link" href="{entry_href(entry, depth)}">详情 →</a>']
    if entry["demo_url"]:
        links.append(f'<a class="card-link" href="{e(entry["demo_url"])}" target="_blank" rel="noopener">在线体验 {EXTERNAL_ICON}</a>')
    if entry["repo_url"] and not entry["example"]:
        links.append(f'<a class="card-link" href="{e(entry["repo_url"])}" target="_blank" rel="noopener">{GITHUB_ICON}代码 {EXTERNAL_ICON}</a>')
    meta = date_html(entry["date"])
    return f"""<article class="card demo-card{' is-example' if entry['example'] else ''}">
  {cover}
  <div class="demo-body">
    <div class="card-head"><h3 class="card-title"><a href="{entry_href(entry, depth)}">{e(entry['title'])}</a></h3>{ex}</div>
    <p class="card-desc">{e(entry['summary'])}</p>
    <div class="card-foot">{meta}{tag_list(entry['tags'], depth)}</div>
    <div class="card-links">{''.join(links)}</div>
  </div>
</article>"""


def empty_state(text: str, hint: str = "") -> str:
    h = f'<p class="empty-hint">{e(hint)}</p>' if hint else ""
    return f'<div class="empty"><p class="empty-text"><span class="empty-mark" aria-hidden="true">§</span> {e(text)}</p>{h}</div>'


def example_note(entries) -> str:
    if any(x["example"] for x in entries):
        return '<p class="example-note"><span class="badge badge-example">示例</span> 标记的条目仅用于展示版式，不是真实产出，正式发布前可以删除。</p>'
    return ""


# ---------------------------------------------------------------- pages
def build():
    site = yaml.safe_load((CONTENT / "site.yaml").read_text(encoding="utf-8")) or {}
    posts = load_entries("post")
    demos = load_entries("demo")
    repos = load_entries("repo")

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    shutil.copytree(STATIC, OUT / "static")
    # 代码高亮样式（Pygments）
    (OUT / "static/css/pygments.css").write_text(
        HtmlFormatter(style="xcode").get_style_defs(".highlight"), encoding="utf-8"
    )

    base = Template("base.html")
    nav = [("home", "", "首页"), ("blog", "blog/", "技术博客"), ("demo", "demos/", "Demo"), ("repo", "repos/", "代码仓库")]

    def page(*, title, description, body, depth, active, body_class="", path=""):
        nav_html = []
        for key, href, label in nav:
            cur = ' aria-current="page"' if key == active else ""
            nav_html.append(f'<a href="{rel(depth)}{href}"{cur}>{label}</a>')
        full_title = site["title"] if title is None else f"{title} · {site['title']}"
        canonical = ""
        if site.get("url"):
            canonical = f'<link rel="canonical" href="{e(site["url"].rstrip("/") + "/" + path)}">'
        return base.render(
            lang="zh-CN",
            title=e(full_title),
            description=e(description or site.get("description", "")),
            root=rel(depth),
            site_title=e(site["title"]),
            nav="".join(nav_html),
            github=e(site.get("github", "")),
            github_icon=GITHUB_ICON,
            body=body,
            body_class=body_class,
            canonical=canonical,
            year=dt.date.today().year,
            tagline=e(site.get("tagline", "")),
        )

    def write(path: str, content: str):
        p = OUT / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    # ---------------- home
    all_entries = posts + demos + repos
    all_entries.sort(key=lambda x: (x["date"] is not None, x["date"] or dt.date.min), reverse=True)
    latest = all_entries[: int(site.get("latest_count", 6))]
    real_posts = [p for p in posts if not p["example"]]
    real_demos = [d for d in demos if not d["example"]]

    counts = (
        f'<span><b>{len(real_posts)}</b> 篇博客</span><span class="sep">·</span>'
        f'<span><b>{len(real_demos)}</b> 个 Demo</span><span class="sep">·</span>'
        f'<span><b>{len([r for r in repos if not r["example"]])}</b> 个仓库</span>'
    )

    home_tpl = Template("home.html")
    latest_html = (
        '<ol class="list">' + "".join(list_item(x, 0) for x in latest) + "</ol>"
        if latest
        else empty_state("还没有发布任何产出。")
    )
    blog_html = (
        '<ol class="list">' + "".join(list_item(x, 0) for x in posts[:4]) + "</ol>"
        if posts
        else empty_state("技术博客即将开始更新。", "这里会发布 AI 相关的工程实践与研究发现。")
    )
    demo_html = demo_grid(demos, 0, 2)
    repo_html = (
        '<div class="grid grid-2">' + "".join(repo_card(x, 0) for x in repos[:4]) + "</div>"
        if repos
        else empty_state("还没有收录代码仓库。")
    )
    home_body = home_tpl.render(
        site_title=e(site["title"]),
        tagline=e(site.get("tagline", "")),
        description=e(site.get("description", "")),
        github=e(site.get("github", "")),
        github_icon=GITHUB_ICON,
        counts=counts,
        latest=latest_html,
        latest_note=example_note(latest),
        blog=blog_html,
        blog_note=example_note(posts[:4]),
        demos=demo_html,
        repos=repo_html,
    )
    write("index.html", page(title=None, description=site.get("description"), body=home_body, depth=0, active="home"))

    # ---------------- blog list
    cats = []
    for p in posts:
        if p["category"] not in cats:
            cats.append(p["category"])
    cat_html = ""
    if cats:
        cat_html = '<div class="filters"><span class="mono muted">分类</span>' + "".join(
            f'<span class="chip">{e(c)}</span>' for c in cats
        ) + "</div>"
    blog_list = (
        '<ol class="list list-lg">' + "".join(list_item(x, 1) for x in posts) + "</ol>"
        if posts
        else empty_state("技术博客即将开始更新。", "这里会发布 AI 相关的工程实践与研究发现。")
    )
    body = f"""<section class="page-head">
  <p class="eyebrow">栏目 <span class="eyebrow-en">Journal</span></p>
  <h1>技术博客</h1>
  <p class="lead">AI 相关的工程实践与研究发现。</p>
  {cat_html}
</section>
<section class="section">
  {example_note(posts)}
  {blog_list}
</section>"""
    write("blog/index.html", page(title="技术博客", description="AI 相关的工程实践与研究发现。", body=body, depth=1, active="blog", path="blog/"))

    # ---------------- demos list
    demo_list = demo_grid(demos, 1)
    body = f"""<section class="page-head">
  <p class="eyebrow">栏目 <span class="eyebrow-en">Demos</span></p>
  <h1>Demo</h1>
  <p class="lead">可以在线体验或运行的 AI 相关 Demo。</p>
</section>
<section class="section">
  {example_note(demos)}
  {demo_list}
</section>"""
    write("demos/index.html", page(title="Demo", description="AI 相关 Demo。", body=body, depth=1, active="demo", path="demos/"))

    # ---------------- repos list
    repo_list = (
        '<div class="grid grid-2">' + "".join(repo_card(x, 1) for x in repos) + "</div>"
        if repos
        else empty_state("还没有收录代码仓库。")
    )
    body = f"""<section class="page-head">
  <p class="eyebrow">栏目 <span class="eyebrow-en">Repositories</span></p>
  <h1>代码仓库</h1>
  <p class="lead">开源的代码与工具。全部公开仓库见 <a href="{e(site.get('github', ''))}" target="_blank" rel="noopener">GitHub @Yorossi {EXTERNAL_ICON}</a>。</p>
</section>
<section class="section">
  {example_note(repos)}
  {repo_list}
</section>"""
    write("repos/index.html", page(title="代码仓库", description="开源的代码与工具。", body=body, depth=1, active="repo", path="repos/"))

    # ---------------- detail pages
    for group, kind in ((posts, "post"), (demos, "demo"), (repos, "repo")):
        for i, x in enumerate(group):
            depth = 2
            banner = ""
            if x["example"]:
                banner = '<div class="example-banner" role="note"><span class="badge badge-example">示例</span> 本条目仅用于展示版式，不是真实产出。</div>'
            toc = toc_html(x["toc"]) if kind != "repo" or True else ""
            prev_next = ""
            if kind == "post":
                newer = group[i - 1] if i > 0 else None
                older = group[i + 1] if i + 1 < len(group) else None
                parts = []
                if older:
                    parts.append(f'<a class="pn" href="{entry_href(older, depth)}"><span class="pn-label">← 较早一篇</span><span class="pn-title">{e(older["title"])}</span></a>')
                else:
                    parts.append("<span></span>")
                if newer:
                    parts.append(f'<a class="pn pn-next" href="{entry_href(newer, depth)}"><span class="pn-label">较新一篇 →</span><span class="pn-title">{e(newer["title"])}</span></a>')
                prev_next = '<nav class="prev-next" aria-label="相邻文章">' + "".join(parts) + "</nav>"

            if kind == "post":
                meta = [date_html(x["date"]), f'<span class="cat">{e(x["category"])}</span>',
                        f'<span>{reading_minutes(x["body_md"])} 分钟阅读</span>']
                if x["example"]:
                    meta.append(badge_example())
                head = f"""<header class="article-head">
  <p class="eyebrow"><a href="{rel(depth)}blog/">技术博客</a> / {e(x['category'])}</p>
  <h1>{e(x['title'])}</h1>
  <div class="article-meta">{'<span class="sep">·</span>'.join(m for m in meta if m)}</div>
  {tag_list(x['tags'], depth)}
</header>"""
                back = f'<p class="back"><a href="{rel(depth)}blog/">← 返回技术博客</a></p>'
                layout_cls = "article-layout" + (" has-toc" if toc else "")
                body = f"""{banner}
<div class="{layout_cls}">
  <article class="article">
    {head}
    <div class="prose">{x['html']}</div>
    {prev_next}
    {back}
  </article>
  {toc}
</div>"""
                write(x["url"] + "index.html", page(title=x["title"], description=x["summary"], body=body, depth=depth, active="blog", body_class="page-article", path=x["url"]))

            elif kind == "demo":
                meta = [date_html(x["date"])]
                if x["example"]:
                    meta.append(badge_example())
                actions = []
                if x["demo_url"]:
                    actions.append(f'<a class="btn btn-primary" href="{e(x["demo_url"])}" target="_blank" rel="noopener">在线体验 {EXTERNAL_ICON}</a>')
                if x["repo_url"] and not x["example"]:
                    actions.append(f'<a class="btn" href="{e(x["repo_url"])}" target="_blank" rel="noopener">{GITHUB_ICON}查看代码 {EXTERNAL_ICON}</a>')
                head = f"""<header class="article-head">
  <p class="eyebrow"><a href="{rel(depth)}demos/">Demo</a></p>
  <h1>{e(x['title'])}</h1>
  <div class="article-meta">{'<span class="sep">·</span>'.join(m for m in meta if m)}</div>
  {f'<p class="lead">{e(x["summary"])}</p>' if x['summary'] else ''}
  {f'<div class="actions">{"".join(actions)}</div>' if actions else ''}
</header>"""
                body = f"""{banner}
<div class="article-layout{' has-toc' if toc else ''}">
  <article class="article">
    {head}
    <div class="prose">{x['html']}</div>
    <p class="back"><a href="{rel(depth)}demos/">← 返回 Demo</a></p>
  </article>
  {toc}
</div>"""
                write(x["url"] + "index.html", page(title=x["title"], description=x["summary"], body=body, depth=depth, active="demo", body_class="page-article", path=x["url"]))

            else:  # repo
                facts = []
                if x["language"]:
                    facts.append(f'<div><dt>语言</dt><dd><span class="lang"><i class="dot" data-lang="{e(x["language"].lower())}"></i>{e(x["language"])}</span></dd></div>')
                if x["license"]:
                    facts.append(f'<div><dt>许可</dt><dd>{e(x["license"])}</dd></div>')
                if x["date"]:
                    facts.append(f'<div><dt>创建</dt><dd>{date_html(x["date"])}</dd></div>')
                if x["platforms"]:
                    facts.append('<div><dt>支持平台</dt><dd>' + " ".join(f'<span class="chip">{e(p)}</span>' for p in x["platforms"]) + "</dd></div>")
                if x["npm"]:
                    facts.append(f'<div><dt>npm</dt><dd><a href="https://www.npmjs.com/package/{e(x["npm"])}" target="_blank" rel="noopener">{e(x["npm"])} {EXTERNAL_ICON}</a></dd></div>')
                actions = []
                if x["repo_url"] and not x["example"]:
                    actions.append(f'<a class="btn btn-primary" href="{e(x["repo_url"])}" target="_blank" rel="noopener">{GITHUB_ICON}在 GitHub 查看 {EXTERNAL_ICON}</a>')
                ex = badge_example() if x["example"] else ""
                head = f"""<header class="article-head">
  <p class="eyebrow"><a href="{rel(depth)}repos/">代码仓库</a></p>
  <h1 class="mono-title">{e(x['name'])} {ex}</h1>
  {f'<p class="lead">{e(x["summary"])}</p>' if x['summary'] else ''}
  <dl class="facts">{''.join(facts)}</dl>
  {f'<div class="actions">{"".join(actions)}</div>' if actions else ''}
  {tag_list(x['tags'], depth)}
</header>"""
                body = f"""{banner}
<div class="article-layout{' has-toc' if toc else ''}">
  <article class="article">
    {head}
    <div class="prose">{x['html']}</div>
    <p class="back"><a href="{rel(depth)}repos/">← 返回代码仓库</a></p>
  </article>
  {toc}
</div>"""
                write(x["url"] + "index.html", page(title=x["name"], description=x["summary"], body=body, depth=depth, active="repo", body_class="page-article", path=x["url"]))

    # ---------------- 404
    body = f"""<section class="page-head">
  <p class="eyebrow">404 <span class="eyebrow-en">Not found</span></p>
  <h1>页面不存在</h1>
  <p class="lead">这个地址没有对应的内容。<a href="/">返回首页</a></p>
</section>"""
    write("404.html", page(title="页面不存在", description="", body=body, depth=0, active=""))

    # ---------------- RSS（只包含非示例的博客文章）
    site_url = (site.get("url") or "").rstrip("/")
    items = []
    for p in real_posts:
        link = f"{site_url}/{p['url']}" if site_url else p["url"]
        pub = ""
        if p["date"]:
            pub = f"<pubDate>{format_datetime(dt.datetime.combine(p['date'], dt.time(0, 0), dt.timezone.utc))}</pubDate>"
        items.append(
            f"<item><title>{xml_escape(p['title'])}</title><link>{xml_escape(link)}</link>"
            f"<guid>{xml_escape(link)}</guid><description>{xml_escape(p['summary'])}</description>{pub}</item>"
        )
    rss = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
        f"<title>{xml_escape(site['title'])}</title>"
        f"<link>{xml_escape(site_url + '/' if site_url else './')}</link>"
        f"<description>{xml_escape(site.get('description', ''))}</description>"
        "<language>zh-CN</language>" + "".join(items) + "</channel></rss>\n"
    )
    write("feed.xml", rss)
    write(".nojekyll", "")

    print(f"已生成：{len(posts)} 篇博客、{len(demos)} 个 Demo、{len(repos)} 个仓库 → {OUT}")


def serve(port: int):
    import functools
    import http.server

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        print(f"本地预览：http://127.0.0.1:{port}/  （按 Ctrl+C 停止）")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="生成 Yorossi 个人站点")
    ap.add_argument("--serve", action="store_true", help="生成后启动本地预览服务器")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    try:
        build()
    except ModuleNotFoundError as exc:  # pragma: no cover
        sys.exit(f"缺少依赖 {exc.name}，请先运行：pip install markdown pygments pyyaml")
    if args.serve:
        serve(args.port)
