"""笔记蓝图：笔记增删改查接口、回收站接口与写笔记 / 详情 / 编辑页面。

归属校验集中在本模块的 `_owned_note()`：所有笔记接口与页面都必须经过它，
非作者返回 FORBIDDEN 而非 404（设计文档 5.4 节）。
本模块不出现 SQL，事务统一由蓝图 commit 收口。
"""

from datetime import datetime, timezone

from flask import Blueprint, render_template, request

from db import get_db, now_iso
from repositories import collections as collections_repo
from repositories import notes as notes_repo
from repositories import tags as tags_repo
from utils import markdown_renderer
from utils import validators as v
from utils.auth import api_login_required, current_user, login_required
from utils.responses import fail, ok
from utils.share_access import resolve_collectable_note

bp = Blueprint("notes", __name__)

# 草稿 / 已发布两种状态对应的成功提示
_STATUS_MESSAGES = {"draft": "已保存草稿", "published": "发布成功"}


@bp.app_template_filter("localtime")
def _localtime(value, fmt="%m-%d %H:%M"):
    """UTC ISO 字符串 → 服务器本地时间。单机部署下即用户本地时间。"""
    if not value:
        return ""
    try:
        dt = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return value
    return dt.astimezone().strftime(fmt)


def _owned_note(conn, note_id, include_deleted=False):
    """返回 (note, error)；error 为 None 或已构造的响应对象。"""
    note = notes_repo.get(conn, note_id, include_deleted=include_deleted)
    if note is None:
        return None, fail("NOTE_NOT_FOUND")
    if note["user_id"] != current_user()["id"]:
        return None, fail("FORBIDDEN")
    return note, None


def _parse_note_payload(data, require_status=True):
    """返回 (payload, error)。"""
    title, err = v.validate_title(data.get("title"))
    if err: return None, fail(*err)
    content, err = v.validate_content(data.get("content"))
    if err: return None, fail(*err)
    tags, err = v.validate_tags(data.get("tags"))
    if err: return None, fail(*err)
    status = data.get("status", "draft")
    if require_status and status not in ("draft", "published"):
        return None, fail("INVALID_PARAMS", "笔记状态不正确")
    return {"title": title, "content": content, "tags": tags, "status": status}, None


def _note_json(note, tags):
    return {
        "id": note["id"],
        "title": note["title"],
        "content": note["content"],
        "status": note["status"],
        "tags": tags,
        "created_at": note["created_at"],
        "updated_at": note["updated_at"],
        "deleted_at": note["deleted_at"],
    }


def _tags_for(conn, note_id):
    return [row["name"] for row in tags_repo.list_for_note(conn, note_id)]


def _not_found_page():
    return render_template("errors/404.html"), 404


# ---------- 接口：笔记增删改查 ----------

@bp.post("/api/notes")
@api_login_required
def create_note():
    data = request.get_json(silent=True) or {}
    payload, err = _parse_note_payload(data)
    if err:
        return err

    conn = get_db()
    user_id = current_user()["id"]
    now = now_iso()
    note_id = notes_repo.create(
        conn, user_id, payload["title"], payload["content"], payload["status"], now
    )
    tags_repo.replace_note_tags(conn, note_id, user_id, payload["tags"], now)
    conn.commit()
    return ok({"id": note_id}, _STATUS_MESSAGES[payload["status"]])


@bp.get("/api/notes/<int:note_id>")
@api_login_required
def get_note(note_id):
    conn = get_db()
    note, err = _owned_note(conn, note_id)
    if err:
        return err
    return ok(_note_json(note, _tags_for(conn, note_id)))


@bp.put("/api/notes/<int:note_id>")
@api_login_required
def update_note(note_id):
    conn = get_db()
    note, err = _owned_note(conn, note_id)          # 回收站中的笔记不可编辑
    if err:
        return err

    data = request.get_json(silent=True) or {}
    payload, err = _parse_note_payload(data)
    if err:
        return err

    now = now_iso()
    notes_repo.update(
        conn, note_id, payload["title"], payload["content"], payload["status"], now
    )
    tags_repo.replace_note_tags(conn, note_id, note["user_id"], payload["tags"], now)
    conn.commit()
    return ok(_note_json(notes_repo.get(conn, note_id), _tags_for(conn, note_id)),
              _STATUS_MESSAGES[payload["status"]])


@bp.delete("/api/notes/<int:note_id>")
@api_login_required
def delete_note(note_id):
    conn = get_db()
    note, err = _owned_note(conn, note_id)          # 已在回收站中的笔记重复删除返回 NOTE_NOT_FOUND
    if err:
        return err
    notes_repo.soft_delete(conn, note_id, now_iso())
    conn.commit()
    return ok(None, "已移入回收站")


@bp.post("/api/notes/<int:note_id>/restore")
@api_login_required
def restore_note(note_id):
    conn = get_db()
    note = notes_repo.get(conn, note_id, include_deleted=True)
    if note is None:
        return fail("NOTE_NOT_FOUND")
    if note["user_id"] != current_user()["id"]:
        return fail("FORBIDDEN")
    if note["deleted_at"] is None:
        return fail("INVALID_PARAMS", "该笔记不在回收站中")
    notes_repo.restore(conn, note_id)
    conn.commit()
    return ok(None, "已恢复")


@bp.delete("/api/notes/<int:note_id>/force")
@api_login_required
def force_delete_note(note_id):
    conn = get_db()
    note = notes_repo.get(conn, note_id, include_deleted=True)
    if note is None:
        return fail("NOTE_NOT_FOUND")
    if note["user_id"] != current_user()["id"]:
        return fail("FORBIDDEN")
    if note["deleted_at"] is None:
        return fail("INVALID_PARAMS", "只能彻底删除回收站中的笔记")
    notes_repo.hard_delete(conn, note_id)
    conn.commit()
    return ok(None, "已彻底删除")


# ---------- 接口：收藏 ----------

@bp.post("/api/notes/<int:note_id>/collect")
@api_login_required
def collect_note(note_id):
    conn = get_db()
    # 收藏鉴权与笔记归属校验不同：自己笔记直接可收藏，他人笔记需分享有效且已解锁
    note, error = resolve_collectable_note(conn, note_id, current_user()["id"])
    if error:
        return fail(error)

    collections_repo.add(conn, current_user()["id"], note["id"], now_iso())  # 重复收藏不报错
    conn.commit()
    return ok({"collected": True}, "已收藏")


@bp.delete("/api/notes/<int:note_id>/collect")
@api_login_required
def uncollect_note(note_id):
    conn = get_db()
    note, error = resolve_collectable_note(conn, note_id, current_user()["id"])
    if error:
        return fail(error)

    collections_repo.remove(conn, current_user()["id"], note["id"])
    conn.commit()
    return ok({"collected": False}, "已取消收藏")


# ---------- 页面 ----------

@bp.get("/notes/new")
@login_required
def note_new_page():
    return render_template("notes_new.html")


@bp.get("/notes/<int:note_id>")
@login_required
def note_detail_page(note_id):
    conn = get_db()
    note, err = _owned_note(conn, note_id)          # 非作者与回收站中的笔记都渲染 404 页面
    if err:
        return _not_found_page()
    return render_template(
        "note_detail.html",
        note=note,
        tags=_tags_for(conn, note_id),
        rendered=markdown_renderer.render(note["content"]),
        is_collected=collections_repo.exists(conn, current_user()["id"], note_id),
    )


@bp.get("/notes/<int:note_id>/edit")
@login_required
def note_edit_page(note_id):
    conn = get_db()
    note, err = _owned_note(conn, note_id)
    if err:
        return _not_found_page()
    return render_template("note_edit.html", note=note, tags=_tags_for(conn, note_id))
