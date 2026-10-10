"""Markdown 预览蓝图：唯一的服务端渲染入口，供编辑器实时预览调用。"""

from flask import Blueprint, request

import config
from utils.auth import api_login_required
from utils.markdown_renderer import render
from utils.responses import fail, ok

bp = Blueprint("markdown_api", __name__)


@bp.post("/api/markdown/preview")
@api_login_required
def preview():
    data = request.get_json(silent=True) or {}
    content = data.get("content") or ""
    if not isinstance(content, str):
        return fail("INVALID_PARAMS", "正文格式不正确")
    if len(content) > config.CONTENT_MAX:
        return fail("CONTENT_TOO_LONG", f"正文最多 {config.CONTENT_MAX} 字")
    return ok({"html": render(content)})
