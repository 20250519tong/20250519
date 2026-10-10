"""个人主页蓝图：四个 tab 壳、修改资料、上传 / 移除头像、我的笔记、收藏与回收站。

四个 tab（个人信息 / 我的笔记 / 我的收藏 / 回收站）共用 `profile.html` 壳。
所有列表只查询当前登录用户的数据（user_id 取自会话，绝不接受 URL 参数指定用户）。
"""

from flask import Blueprint, current_app, g, render_template, request, url_for

import config
from db import get_db
from repositories import collections as collections_repo
from repositories import notes as notes_repo
from repositories import shares as shares_repo
from repositories import tags as tags_repo
from repositories import users as users_repo
from utils import uploads as uploads_util
from utils import validators as v
from utils.auth import api_login_required, current_user, hash_password, login_required
from utils.responses import fail, ok

bp = Blueprint("profile", __name__)

# tab 定义：(标题, 路由, key)；key 与 active_tab 比对用于高亮
TABS = [
    ("我的笔记", "/profile/notes", "notes"),
    ("我的收藏", "/profile/collections", "collections"),
    ("回收站", "/profile/trash", "trash"),
    ("个人信息", "/profile/info", "info"),
]


def _avatar_url(user):
    if not user["avatar_path"]:
        return None
    return url_for("static", filename=config.UPLOAD_URL_PREFIX + user["avatar_path"])


def _avatar_meta(user):
    """首字占位所需：首字与 6 色取色下标（sum(码位) % 6）。"""
    username = user["username"]
    return {
        "initial": username.strip()[:1] or "?",
        "hue": sum(ord(ch) for ch in username) % 6,
    }


def _render_profile(tab_template, active, **extra):
    user = current_user()
    stats = users_repo.count_stats(get_db(), user["id"])
    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        avatar_url=_avatar_url(user),
        avatar_meta=_avatar_meta(user),
        tabs=TABS,
        active_tab=active,
        tab_template=tab_template,
        **extra,
    )


# ---------- 页面 ----------

@bp.get("/profile")
@login_required
def profile_page():
    return _render_profile("profile_info.html", "info")


@bp.get("/profile/info")
@login_required
def profile_info_page():
    return _render_profile("profile_info.html", "info")


def _copy_with_tags(conn, rows):
    """给每篇笔记附上标签数组与两行摘要（内容切片为纯文本，模板中直接插值）。"""
    tag_map = tags_repo.list_for_notes(conn, [row["id"] for row in rows])
    return [
        {"note": row, "tags": tag_map.get(row["id"], []), "excerpt": row["content"][:120]}
        for row in rows
    ]


def _collection_items(conn, rows, uid):
    """收藏列表条目：补标签、摘要、是否本人笔记，以及他人笔记的分享 token。

    收藏是用户自己的数据，分享关闭后仍保留在列表里，此时 token 为 None，
    「查看」链接会落到 404 页面（模板用 title 属性提示）。
    """
    tag_map = tags_repo.list_for_notes(conn, [row["note_id"] for row in rows])
    is_own = {row["note_id"]: row["author_id"] == uid for row in rows}
    tokens = {}
    for row in rows:
        if not is_own[row["note_id"]]:
            share = shares_repo.get_by_note(conn, row["note_id"])
            tokens[row["note_id"]] = share["token"] if share else None

    return [
        {
            "note": row,
            "tags": tag_map.get(row["note_id"], []),
            "excerpt": row["content"][:120],
            "is_own": is_own[row["note_id"]],
            "token": tokens.get(row["note_id"]),
        }
        for row in rows
    ]


@bp.get("/profile/notes")
@login_required
def profile_notes_page():
    user = current_user()
    conn = get_db()

    keyword = (request.args.get("q") or "").strip()
    # 非数字的 tag 视为「全部」；page 非法或 <1 归 1（范围校验，非法值不报错）
    current_tag = request.args.get("tag", type=int)
    page = request.args.get("page", type=int) or 1
    if page < 1:
        page = 1

    rows, total = notes_repo.list_by_user(
        conn, user["id"], keyword or None, current_tag, page, config.PAGE_SIZE
    )
    total_pages = max(1, -(-total // config.PAGE_SIZE))
    if page > total_pages:
        page = total_pages
        rows, total = notes_repo.list_by_user(
            conn, user["id"], keyword or None, current_tag, page, config.PAGE_SIZE
        )

    return _render_profile(
        "profile_notes.html",
        "notes",
        notes=_copy_with_tags(conn, rows),
        tag_list=tags_repo.list_by_user(conn, user["id"], only_used=True),
        current_tag=current_tag,
        q=keyword,
        page=page,
        total=total,
        total_pages=total_pages,
    )


@bp.get("/profile/trash")
@login_required
def profile_trash_page():
    user = current_user()
    conn = get_db()
    rows = notes_repo.list_deleted(conn, user["id"])
    return _render_profile(
        "profile_trash.html",
        "trash",
        notes=_copy_with_tags(conn, rows),
        total=len(rows),
    )


@bp.get("/profile/collections")
@login_required
def profile_collections_page():
    user = current_user()
    conn = get_db()

    page = request.args.get("page", type=int) or 1
    if page < 1:
        page = 1

    rows, total = collections_repo.list_by_user(conn, user["id"], page, config.PAGE_SIZE)
    total_pages = max(1, -(-total // config.PAGE_SIZE))
    if page > total_pages:
        page = total_pages
        rows, total = collections_repo.list_by_user(conn, user["id"], page, config.PAGE_SIZE)

    return _render_profile(
        "profile_collections.html",
        "collections",
        notes=_collection_items(conn, rows, user["id"]),
        page=page,
        total=total,
        total_pages=total_pages,
    )


# ---------- 接口 ----------

@bp.put("/api/profile")
@api_login_required
def update_profile():
    user = current_user()
    data = request.get_json(silent=True) or {}

    raw_username = data.get("username")
    raw_password = data.get("password")
    raw_confirm = data.get("password_confirm")

    username_to_set = None
    if raw_username is not None and str(raw_username).strip() != "":
        username, err = v.validate_username(raw_username)
        if err:
            return fail(*err)
        if username != user["username"]:
            username_to_set = username

    password_to_set = None
    if raw_password not in (None, ""):
        password, err = v.validate_password(raw_password)
        if err:
            return fail(*err)
        err = v.validate_password_pair(raw_password, raw_confirm)
        if err:
            return fail(*err)
        password_to_set = password

    if username_to_set is None and password_to_set is None:
        return fail("INVALID_PARAMS", "没有需要修改的内容")

    conn = get_db()
    if username_to_set is not None and users_repo.get_by_username(conn, username_to_set):
        return fail("USERNAME_EXISTS")

    if username_to_set is not None:
        users_repo.update_username(conn, user["id"], username_to_set)
    if password_to_set is not None:
        users_repo.update_password(conn, user["id"], hash_password(password_to_set))
    conn.commit()

    user = users_repo.get_by_id(conn, user["id"])
    g.current_user = user          # 刷新本请求缓存的用户
    return ok(
        {"id": user["id"], "username": user["username"], "avatar_url": _avatar_url(user)},
        "保存成功",
    )


@bp.post("/api/profile/avatar")
@api_login_required
def upload_avatar():
    user = current_user()
    file = request.files.get("avatar")

    ext, err = uploads_util.validate_avatar(file)
    if err:
        return fail(*err)

    old = user["avatar_path"]
    filename = uploads_util.save_avatar(file, user["id"], ext)

    conn = get_db()
    users_repo.update_avatar(conn, user["id"], filename)
    conn.commit()

    # 新头像已落盘并入库后再删除旧文件，避免误删导致头像丢失
    if old and old != filename:
        uploads_util.delete_avatar(old)

    user = users_repo.get_by_id(conn, user["id"])
    g.current_user = user
    return ok({"avatar_url": _avatar_url(user)}, "头像已更新")


@bp.delete("/api/profile/avatar")
@api_login_required
def remove_avatar():
    user = current_user()
    conn = get_db()

    if user["avatar_path"]:
        uploads_util.delete_avatar(user["avatar_path"])
        users_repo.update_avatar(conn, user["id"], None)
        conn.commit()
        g.current_user = users_repo.get_by_id(conn, user["id"])

    return ok({"avatar_url": None}, "已移除头像")
