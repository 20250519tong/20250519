import re

import bleach
import markdown as md

# 白名单与设计文档 12 节逐字一致；不含 img / script / style / 事件属性
ALLOWED_TAGS = [
    "p", "h1", "h2", "h3", "h4", "h5", "h6",
    "ul", "ol", "li", "blockquote", "pre", "code",
    "strong", "em", "del", "hr",
    "table", "thead", "tbody", "tr", "th", "td", "br", "a",
]
ALLOWED_ATTRS = {"a": ["href", "title"]}
ALLOWED_PROTOCOLS = ["http", "https", "mailto"]

_ANCHOR_RE = re.compile(r"<a\s+(?![^>]*\brel=)", re.IGNORECASE)


def render(text):
    """Markdown 原文 → 白名单过滤后的 HTML。全站唯一使用 bleach 的地方。"""
    if not text:
        return ""
    html = md.markdown(
        text,
        extensions=["fenced_code", "tables", "sane_lists"],
        output_format="html",
    )
    cleaned = bleach.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
    )
    return _ANCHOR_RE.sub('<a rel="noopener noreferrer" ', cleaned)
