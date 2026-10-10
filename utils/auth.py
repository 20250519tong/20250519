"""会话与鉴权工具：密码哈希、会话读写、页面版/接口版登录守卫、分享解锁。

本模块是唯一导入 werkzeug.security 的地方；其他模块不得直接做密码哈希。
"""

from functools import wraps

from flask import g, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db
from repositories import users as users_repo
from utils.responses import fail


def hash_password(raw):
    return generate_password_hash(raw)


def verify_password(raw, hashed):
    return check_password_hash(hashed, raw)


def login_user(user_id):
    # 先清空旧会话再写 user_id，防会话固定攻击
    session.clear()
    session["user_id"] = user_id


def logout_user():
    session.clear()


def current_user():
    """返回当前登录用户 Row 或 None；同一请求内只查一次库。"""
    if "current_user" not in g:
        user_id = session.get("user_id")
        g.current_user = users_repo.get_by_id(get_db(), user_id) if user_id else None
        if user_id and g.current_user is None:
            session.clear()          # 用户已被删除，清理脏会话
    return g.current_user


def is_share_unlocked(token):
    return bool(session.get(f"unlocked_share_{token}"))


def unlock_share(token):
    session[f"unlocked_share_{token}"] = True


def _next_target():
    target = request.full_path if request.query_string else request.path
    return target


def login_required(view):
    """页面版：未登录 302 到登录页并带 next 参数。"""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("auth.login_page", next=_next_target()))
        return view(*args, **kwargs)
    return wrapper


def api_login_required(view):
    """接口版：未登录返回 401 + UNAUTHORIZED。"""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            return fail("UNAUTHORIZED")
        return view(*args, **kwargs)
    return wrapper
