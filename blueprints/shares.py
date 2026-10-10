"""分享蓝图：分享页、密码解锁、分享管理接口，以及评论的增删查。

分享有效性判定集中复用 `utils/share_access.py`，蓝图内不重复实现「分享失效」与
「需要密码」两类判定；本模块不出现任何 SQL，响应体一律由 `utils/responses.py`
构造，密码哈希统一走 `utils/auth.py`。
"""

import secrets

from flask import Blueprint, redirect, render_template, request, url_for

import config
from db import get_db, now_iso
from repositories import collections as collections_repo
from repositories import comments as comments_repo
from repositories import notes as notes_repo
from repositories import shares as shares_repo
from repositories import tags as tags_repo
from repositories import users as users_repo
from utils import markdown_renderer
from utils import validators as v
from utils.auth import (
    api_login_required,
    current_user,
    hash_password,
    is_share_unlocked,
    login_required,
    unlock_share,
    verify_password,
)
from utils.responses import fail, ok
from utils.share_access import resolve_share_for_note, resolve_share_target

bp = Blueprint("shares", __name__)


def _not_found_page():
    return render_template("errors/404.html"), 404


def _avatar_url(avatar_path):
    if not avatar_path:
        return None
    return url_for("static", filename=config.UPLOAD_URL_PREFIX + avatar_path)


def _tags_for(conn, note_id):
    return [row["name"] for row in tags_repo.list_for_note(conn, note_id)]


def _comment_base(row, note, user):
    """评论的对外字段（接口与页面共用）；`can_delete` 覆盖评论作者与笔记作者。"""
    return {
        "id": row["id"],
        "content": row["content"],
        "created_at": row["created_at"],
        "username": row["username"],
        "avatar_url": _avatar_url(row["avatar_path"]),
        "can_delete": row["user_id"] == user["id"] or note["user_id"] == user["id"],
    }


def _avatar_meta(username):
    """首字占位所需：首字与 6 色取色下标（sum(码位) % 6）。"""
    name = (username or "").strip()
    return {"initial": name[:1] or "?", "hue": sum(ord(ch) for ch in name) % 6}


def _comment_page_item(row, note, user):
    item = _comment_base(row, note, user)
    item["avatar_meta"] = _avatar_meta(row["username"])
    return item


# ---------- 页面 ----------

@bp.get("/share/<token>")
@login_required
def share_page(token):
    conn = get_db()
    # 先做不含密码锁的失效判定：失效 → 404 页面；锁定 → 跳转解锁页。
    share, note, error = resolve_share_target(conn, token)
    if error:
        return _not_found_page()
    if share["password_hash"] and not is_share_unlocked(token):
        return redirect(f"/share/{token}/unlock")

    user = current_user()
    return render_template(
        "share.html",
        note=note,
        tags=_tags_for(conn, note["id"]),
        rendered=markdown_renderer.render(note["content"]),
        author=users_repo.get_by_id(conn, note["user_id"]),
        comments=[
            _comment_page_item(row, note, user)
            for row in comments_repo.list_by_note(conn, note["id"])
        ],
        is_collected=collections_repo.exists(conn, user["id"], note["id"]),
        is_author=user["id"] == note["user_id"],
    )


@bp.get("/share/<token>/unlock")
@login_required
def share_unlock_page(token):
    conn = get_db()
    share, _note, error = resolve_share_target(conn, token)
    if error:
        return _not_found_page()
    if not share["password_hash"] or is_share_unlocked(token):
        return redirect(f"/share/{token}")
    return render_template("share_unlock.html", token=token)


# ---------- 接口：分享管理 ----------

@bp.post("/api/notes/<int:note_id>/share")
@api_login_required
def create_share(note_id):
    conn = get_db()
    note = notes_repo.get(conn, note_id)
    if note is None:
        return fail("NOTE_NOT_FOUND")
    if note["user_id"] != current_user()["id"]:
        return fail("FORBIDDEN")
    if note["status"] != "published":
        return fail("NOTE_NOT_PUBLISHED")

    data = request.get_json(silent=True) or {}
    password, err = v.validate_share_password(data.get("password"))
    if err:
        return fail(*err)

    existing = shares_repo.get_by_note(conn, note_id)
    # 已有分享保留原 token（仅更新密码），避免旧链接在改密码时失效。
    token = existing["token"] if existing else secrets.token_urlsafe(16)
    password_hash = hash_password(password) if password else None
    shares_repo.upsert(conn, note_id, token, password_hash, now_iso())
    conn.commit()

    return ok(
        {"token": token, "url": f"/share/{token}", "has_password": bool(password_hash)},
        "分享设置已更新" if existing else "分享已开启",
    )


@bp.delete("/api/notes/<int:note_id>/share")
@api_login_required
def close_share(note_id):
    conn = get_db()
    note = notes_repo.get(conn, note_id)
    if note is None:
        return fail("NOTE_NOT_FOUND")
    if note["user_id"] != current_user()["id"]:
        return fail("FORBIDDEN")

    shares_repo.delete_by_note(conn, note_id)      # 删行而非置标志，确保旧链接彻底失效
    conn.commit()
    return ok(None, "分享已关闭")


@bp.post("/api/shares/<token>/verify")
@api_login_required
def verify_share(token):
    conn = get_db()
    share, _note, error = resolve_share_target(conn, token)
    if error:
        return fail(error)

    if not share["password_hash"]:
        return ok({"redirect": f"/share/{token}"})

    password = (request.get_json(silent=True) or {}).get("password") or ""
    if not verify_password(password, share["password_hash"]):
        return fail("SHARE_PASSWORD_INVALID")

    unlock_share(token)
    return ok({"redirect": f"/share/{token}"}, "已解锁")


# ---------- 接口：评论 ----------

@bp.get("/api/notes/<int:note_id>/comments")
@api_login_required
def list_comments(note_id):
    conn = get_db()
    _share, note, error = resolve_share_for_note(conn, note_id)
    if error:
        return fail(error)

    user = current_user()
    return ok({
        "comments": [
            _comment_base(row, note, user)
            for row in comments_repo.list_by_note(conn, note_id)
        ]
    })


@bp.post("/api/notes/<int:note_id>/comments")
@api_login_required
def create_comment(note_id):
    conn = get_db()
    _share, note, error = resolve_share_for_note(conn, note_id)
    if error:
        return fail(error)

    data = request.get_json(silent=True) or {}
    content, err = v.validate_comment(data.get("content"))
    if err:
        return fail(*err)

    comment_id = comments_repo.create(
        conn, note["id"], current_user()["id"], content, now_iso()
    )
    conn.commit()
    return ok({"id": comment_id}, "评论成功")


@bp.delete("/api/comments/<int:comment_id>")
@api_login_required
def delete_comment(comment_id):
    conn = get_db()
    comment = comments_repo.get(conn, comment_id)
    if comment is None:
        return fail("COMMENT_NOT_FOUND")

    note = notes_repo.get(conn, comment["note_id"], include_deleted=True)
    user = current_user()
    is_comment_author = comment["user_id"] == user["id"]
    is_note_author = note is not None and note["user_id"] == user["id"]
    if not (is_comment_author or is_note_author):
        return fail("FORBIDDEN", "无权删除该评论")

    comments_repo.delete(conn, comment_id)
    conn.commit()
    return ok(None, "评论已删除")
