"""认证蓝图：注册、登录、登出接口与登录/注册页面。"""

from flask import Blueprint, redirect, render_template, request, url_for

from db import get_db, now_iso
from repositories import users as users_repo
from utils import validators as v
from utils.auth import current_user, hash_password, login_user, logout_user, verify_password
from utils.responses import fail, ok

bp = Blueprint("auth", __name__)


@bp.get("/register")
def register_page():
    if current_user():
        return redirect("/profile")
    return render_template("register.html")


@bp.get("/login")
def login_page():
    if current_user():
        return redirect("/profile")
    return render_template("login.html", next=request.args.get("next", ""))


@bp.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    email, err = v.validate_email(data.get("email"))
    if err: return fail(*err)
    username, err = v.validate_username(data.get("username"))
    if err: return fail(*err)
    password, err = v.validate_password(data.get("password"))
    if err: return fail(*err)
    err = v.validate_password_pair(data.get("password"), data.get("password_confirm"))
    if err: return fail(*err)

    conn = get_db()
    if users_repo.get_by_email(conn, email):
        return fail("EMAIL_EXISTS")
    if users_repo.get_by_username(conn, username):
        return fail("USERNAME_EXISTS")

    user_id = users_repo.create_user(conn, email, username, hash_password(password), now_iso())
    conn.commit()
    login_user(user_id)
    return ok({"redirect": "/profile"}, "注册成功")


@bp.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    conn = get_db()
    user = users_repo.get_by_email(conn, (data.get("email") or "").strip().lower())
    if user is None or not verify_password(data.get("password") or "", user["password_hash"]):
        return fail("INVALID_CREDENTIALS")       # 不区分账号不存在与密码错误

    login_user(user["id"])
    target = data.get("next") or "/profile"
    if not target.startswith("/") or target.startswith("//"):   # 防开放重定向
        target = "/profile"
    return ok({"redirect": target}, "登录成功")


@bp.post("/api/auth/logout")
def logout():
    logout_user()
    return ok(None, "已退出登录")
