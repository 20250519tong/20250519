# Phase 2：认证与个人资料

**目标：** 注册、登录、登出、页面级与接口级鉴权可用；个人主页壳与「个人信息」tab 可改用户名/密码、上传/移除头像。
**前置条件：** Phase 1 完成（`get_db()` / `ok()` / `fail()` / 仓储层 / `base.html` 就绪）。
**交付物：** 可注册登录的应用、`utils/auth.py`、`utils/uploads.py`、个人主页壳与「个人信息」tab。

**本阶段实现的界面决策：** 登录/注册页布局与表单校验文案（8.5）、Toast 承载后端 `message`（8.5）、头像组件（图片或用户名首字 6 色占位）（8.5）、个人主页「左信息卡 + 右侧 tab」结构（8.2）、表单错误就地展示与 `aria-describedby`（8.5）。

---

## Task 1: 会话与鉴权工具

**目标：** 提供 `current_user()`、页面版与 API 版 `login_required`、登录登出、分享解锁读写，并让模板可直接使用 `current_user`。

**文件：**
- Create: `utils/auth.py`
- Modify: `app.py`（注册 `context_processor`）

**步骤：**

- [ ] 写 `utils/auth.py`：

```python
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
```

- [ ] 在 `app.py` 的 `create_app()` 内注册上下文处理器（模板里可直接用 `current_user`）：

```python
from utils.auth import current_user


@app.context_processor
def inject_current_user():
    return {"current_user": current_user()}
```

- [ ] 在 `app.py` 注册 `auth`、`profile` 蓝图占位（本任务先只建 `blueprints/auth.py` 与 `blueprints/profile.py` 空壳并在 `create_app()` 中注册，路由在 Task 2、Task 3 补）：

```python
from blueprints import auth as auth_bp
from blueprints import profile as profile_bp

app.register_blueprint(auth_bp.bp)
app.register_blueprint(profile_bp.bp)
```

**验证：**

```bash
python -c "
from utils.auth import hash_password, verify_password
h = hash_password('abcd1234')
print(h.split(':')[0], verify_password('abcd1234', h), verify_password('wrong', h))
"
```
  - Expected: 输出以 `scrypt` 开头，随后 `True False`（werkzeug 3.x 默认 `scrypt`，若输出 `pbkdf2` 亦可接受，只要哈希非明文且校验正确）。

```bash
python app.py
curl -s -i http://127.0.0.1:5000/profile | head -1
```
  - Expected: 未登录时 `HTTP/1.1 302`，`Location` 指向 `/login?next=/profile`。

**安全/边界说明：** `login_user` 先 `session.clear()` 再写 `user_id`，防会话固定攻击；`current_user()` 用 `g` 缓存避免同请求多次查询；密码哈希与校验集中在此模块，其他模块不得导入 `werkzeug.security`。Cookie 的 `HttpOnly` / `SameSite` / `Secure` 由 Phase 1 的 `config.py` 统一提供。

**依赖：** Phase 1 全部任务。

---

## Task 2: 注册、登录与登出

**目标：** 三个接口 + 两个页面可用，错误码与设计文档 5.5 节一致。

**文件：**
- Create: `blueprints/auth.py`
- Create: `templates/login.html`、`templates/register.html`
- Create: `static/css/components.css`
- Create: `static/css/pages/auth.css`
- Create: `static/js/auth.js`

**步骤：**

- [ ] 写 `blueprints/auth.py`：

```python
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
```

- [ ] 写 `templates/register.html` 与 `templates/login.html`：继承 `base.html`，居中单列表单卡（最大宽 420px）。字段与约束：

| 页面 | 字段 | 前端校验 |
|---|---|---|
| 注册 | 邮箱、用户名、密码、确认密码 | 邮箱格式、用户名 2-20 位中文/字母/数字/下划线、密码 8-64 位且含字母与数字、两次一致 |
| 登录 | 邮箱、密码 | 非空 |

  - 每个输入框配 `<label for>`；错误文本容器 `id="err-<field>"` 并让输入框 `aria-describedby="err-<field>"`。
  - 提交按钮在请求中显示内联 spinner 并 `disabled`。
  - 登录页把 `next` 放进隐藏域，提交时一并发给 `/api/auth/login`。
  - 注册页底部提供「已有账号？去登录」，登录页提供「还没有账号？去注册」。

- [ ] 写 `static/js/auth.js`：绑定两个表单的提交，先做上表的前端校验，再调 `api.request`；成功后 `location.href = res.data.redirect`。

- [ ] 写 `static/css/components.css`（`base.html` 已引用），本阶段先落地通用件：`.btn` / `.btn--primary`（背景 `--color-primary-strong`，hover `--color-primary-strong-hover`）/ `.btn--ghost` / `.btn--danger`；`.field`、`.field__label`、`.field__error`、`.input`、`.input:focus-visible`；`.card`；`.toast` 与 `.toast--error`；`.spinner`（loading 态内联动画）；`.empty-state`；`.avatar`、`.avatar--initial`；`.modal` 骨架。`.paper-sheet` 与列表卡片、chip、分页、评论样式由后续阶段追加到本文件。所有可交互元素必须写全 `:hover`、`:focus-visible`、`:active`、`:disabled` 四态，过渡用 `var(--dur-fast)`。

- [ ] 写 `static/css/pages/auth.css`：表单卡用 `--color-surface` + `--radius-md`，输入框描边 `--color-border`，聚焦时描边 `--color-primary`，主按钮用 `.btn--primary`。

**验证：**（`/tmp` 在 Git Bash 下可用；每步复用同一 cookie jar）

```bash
python app.py
# 1. 注册成功
curl -s -c /tmp/a.txt -H 'Content-Type: application/json' -d '{"email":"a@b.com","username":"alice","password":"abcd1234","password_confirm":"abcd1234"}' http://127.0.0.1:5000/api/auth/register
```
  - Expected: `{"code":"OK","message":"注册成功","data":{"redirect":"/profile"}}`

```bash
# 2. 邮箱重复
curl -s -H 'Content-Type: application/json' -d '{"email":"a@b.com","username":"alice2","password":"abcd1234","password_confirm":"abcd1234"}' http://127.0.0.1:5000/api/auth/register
```
  - Expected: `{"code":"EMAIL_EXISTS","message":"该邮箱已被注册","data":null}`

```bash
# 3. 用户名重复
curl -s -H 'Content-Type: application/json' -d '{"email":"c@b.com","username":"alice","password":"abcd1234","password_confirm":"abcd1234"}' http://127.0.0.1:5000/api/auth/register
```
  - Expected: `code` = `USERNAME_EXISTS`

```bash
# 4. 两次密码不一致
curl -s -H 'Content-Type: application/json' -d '{"email":"d@b.com","username":"dan","password":"abcd1234","password_confirm":"abcd9999"}' http://127.0.0.1:5000/api/auth/register
```
  - Expected: `code` = `PASSWORD_MISMATCH`

```bash
# 5. 弱密码
curl -s -H 'Content-Type: application/json' -d '{"email":"e@b.com","username":"eve","password":"abcdefgh","password_confirm":"abcdefgh"}' http://127.0.0.1:5000/api/auth/register
```
  - Expected: `code` = `INVALID_PARAMS`，`message` = `密码需同时包含字母和数字`

```bash
# 6. 登录失败（不区分账号是否存在）
curl -s -H 'Content-Type: application/json' -d '{"email":"a@b.com","password":"wrongpass1"}' http://127.0.0.1:5000/api/auth/login
curl -s -H 'Content-Type: application/json' -d '{"email":"nobody@b.com","password":"wrongpass1"}' http://127.0.0.1:5000/api/auth/login
```
  - Expected: 两者都返回 `{"code":"INVALID_CREDENTIALS","message":"邮箱或密码错误","data":null}`，文案完全一致。

```bash
# 7. 登录成功 + 已登录访问登录页会重定向
curl -s -c /tmp/a.txt -H 'Content-Type: application/json' -d '{"email":"a@b.com","password":"abcd1234"}' http://127.0.0.1:5000/api/auth/login
curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' -b /tmp/a.txt http://127.0.0.1:5000/login
```
  - Expected: 第 7 行中第二条输出 `302 http://127.0.0.1:5000/profile`

```bash
# 8. 登出后接口返回 401
curl -s -b /tmp/a.txt -X POST -H 'Content-Type: application/json' -d '{}' -c /tmp/a.txt http://127.0.0.1:5000/api/auth/logout
```

- 浏览器手工核对：注册页输入非法邮箱 → 错误文本出现在输入框下方且输入框描边变红；提交中按钮不可再次点击；错误提示用 `role="alert"`（首次出现在 Toast 区）。

**安全/边界说明：** 登录失败文案必须完全一致以防账号枚举；`next` 参数必须校验为站内相对路径（已实现）；密码不进日志、不回显；`login_user` 清空旧会话。

**依赖：** Task 1。

---

## Task 3: 个人主页壳、个人信息与头像

**目标：** 个人主页呈现左侧信息卡与四个 tab 导航（本阶段只有「个人信息」有内容，「我的笔记/收藏/回收站」在 P3、P4 补齐）；可改用户名与密码、上传与移除头像。

**文件：**
- Create: `utils/uploads.py`
- Create: `blueprints/profile.py`
- Create: `templates/profile.html`、`templates/profile_info.html`
- Create: `static/css/pages/profile.css`、`static/js/profile.js`

**步骤：**

- [ ] 写 `utils/uploads.py`：

```python
import os
import uuid

from flask import current_app

import config

MAGIC = {
    "jpg":  [b"\xff\xd8\xff"],
    "jpeg": [b"\xff\xd8\xff"],
    "png":  [b"\x89PNG\r\n\x1a\n"],
    "webp": [b"RIFF"],
}


def validate_avatar(file_storage):
    """返回 (扩展名, error)；error 为 None 或 (code, message)。"""
    if file_storage is None or not file_storage.filename:
        return None, ("INVALID_PARAMS", "请选择要上传的头像文件")

    ext = file_storage.filename.rsplit(".", 1)[-1].lower() if "." in file_storage.filename else ""
    if ext not in config.ALLOWED_AVATAR_EXT:
        return None, ("FILE_TYPE_UNSUPPORTED", None)

    head = file_storage.stream.read(16)
    file_storage.stream.seek(0)

    if ext == "webp":
        if not (head.startswith(b"RIFF") and head[8:12] == b"WEBP"):
            return None, ("FILE_TYPE_UNSUPPORTED", None)
    elif not any(head.startswith(sig) for sig in MAGIC[ext]):
        return None, ("FILE_TYPE_UNSUPPORTED", None)

    file_storage.stream.seek(0, os.SEEK_END)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size > config.AVATAR_MAX_BYTES:
        return None, ("FILE_TOO_LARGE", None)

    return ("jpg" if ext == "jpeg" else ext), None


def save_avatar(file_storage, user_id, ext):
    """文件名完全由服务端生成，杜绝路径穿越。"""
    filename = f"{user_id}_{uuid.uuid4().hex}.{ext}"
    folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(folder, exist_ok=True)
    file_storage.save(os.path.join(folder, filename))
    return filename


def delete_avatar(filename):
    if not filename:
        return
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], os.path.basename(filename))
    if os.path.isfile(path):
        os.remove(path)
```

- [ ] 写 `blueprints/profile.py`：`GET /profile`、`GET /profile/info`、`PUT /api/profile`、`POST /api/profile/avatar`、`DELETE /api/profile/avatar`。

  - `GET /profile` 渲染 `profile.html`，注入 `stats = users_repo.count_stats(conn, user["id"])` 与 `avatar_url`（有头像时 `url_for('static', filename='uploads/avatars/' + avatar_path)`，无头像时为 `None`）。`GET /profile/info` 渲染同一页面壳的「个人信息」tab。
  - 四个 tab 的路由与顺序（后续阶段补实现）：

    | tab | 路由 | 本阶段状态 |
    |---|---|---|
    | 我的笔记 | `GET /profile/notes` | Phase 3 Task 5 实现 |
    | 我的收藏 | `GET /profile/collections` | Phase 4 Task 3 实现 |
    | 回收站 | `GET /profile/trash` | Phase 3 Task 5 实现 |
    | 个人信息 | `GET /profile/info` | 本任务实现 |

  - `PUT /api/profile`：接受可选 `username`、可选 `password` + `password_confirm`；用户名与当前不同时检查唯一性（`USERNAME_EXISTS`）；密码按 `validate_password` + `validate_password_pair` 校验；两者都为空时返回 `INVALID_PARAMS`「没有需要修改的内容」；成功后 commit。
  - `POST /api/profile/avatar`：`file = request.files.get("avatar")` → `validate_avatar` → `save_avatar` → 若用户原有头像则 `delete_avatar(old)` → `update_avatar` → commit → 返回新头像 URL。
  - `DELETE /api/profile/avatar`：删除文件 + 置 `avatar_path = NULL`，已有头像不存在时不报错。

- [ ] 写 `templates/profile.html`：

```
┌────────────────────────┬──────────────────────────────────────┐
│ 头像（图片或首字占位）  │ tab 导航：我的笔记 我的收藏 回收站 个人信息（当前高亮）
│ @用户名                ├──────────────────────────────────────┤
│ 邮箱                   │ {% include tab_template %}            │
│ 注册于 YYYY-MM-DD      │                                      │
│ ─────────────────      │                                      │
│ 笔记 N  收藏 N  标签 N │                                      │
└────────────────────────┴──────────────────────────────────────┘
```

  - 布局：`display: grid; grid-template-columns: 280px 1fr; gap: var(--space-6);`，`<1024px` 时改为单列且信息卡排在上方（`grid-template-columns: 1fr`）。
  - tab 导航用 `<nav aria-label="个人主页分栏">` + `<a>` 列表，当前项加 `aria-current="page"` 与 `.is-active`。
  - `tab_template` 由各路由传入：本任务传 `profile_info.html`。

- [ ] 写 `templates/profile_info.html`：两个表单。
  - 「修改用户名」：单个输入框 + 保存按钮（`api.request("/api/profile", {method:"PUT", body:{username}})`）。
  - 「修改密码」：新密码 + 确认新密码 + 保存按钮（`body:{password, password_confirm}`）。
  - 「头像」：当前头像预览 + `<input type="file" accept="image/jpeg,image/png,image/webp">` + 「上传头像」按钮（走 `api.request` 的 `form` 分支）+ 有头像时显示「移除头像」。
  - 错误文本就地展示并绑定 `aria-describedby`。

- [ ] 写 `static/js/profile.js`：三个操作的事件绑定，成功后刷新页面（头像）或就地更新提示（用户名/密码）；密码表单成功后清空输入框。

- [ ] 写 `static/css/pages/profile.css`：信息卡、tab 导航（选中态 `--color-primary-soft` 底 + `--color-primary` 文字）、`.avatar`（圆形、`object-fit: cover`）、首字占位的 6 色取色规则（`hue = sum(username code points) % 6`，映射到 `--color-primary` / `--color-accent` / `--color-success` / `--color-danger` / `--color-info` / `#8E7CC3` 六个底色，配白字）。

**验证：**

```bash
# 用 Task 2 的会话（/tmp/a.txt 已登录）
curl -s -i --request PUT -b /tmp/a.txt -H 'Content-Type: application/json' -d '{"username":"alice"}' http://127.0.0.1:5000/api/profile | head -1
```
  - Expected: 用户名未变化时返回 `INVALID_PARAMS`「没有需要修改的内容」（先改成别的名字再改回，验证两次都成功）。

```bash
# 改名为已存在的用户名
curl -s -b /tmp/a.txt -X PUT -H 'Content-Type: application/json' -d '{"username":"dan"}' http://127.0.0.1:5000/api/profile
```
  - Expected: `{"code":"USERNAME_EXISTS","message":"该用户名已被使用","data":null}`（需先注册用户 `dan`）

```bash
# 改密码：两次不一致 / 弱密码 / 成功
curl -s -b /tmp/a.txt -X PUT -H 'Content-Type: application/json' -d '{"password":"abcd5678","password_confirm":"abcd9999"}' http://127.0.0.1:5000/api/profile
curl -s -b /tmp/a.txt -X PUT -H 'Content-Type: application/json' -d '{"password":"abcd5678","password_confirm":"abcd5678"}' http://127.0.0.1:5000/api/profile
```
  - Expected: 第一条 `PASSWORD_MISMATCH`；第二条 `OK`。随后用新密码重新登录成功、旧密码登录失败。

```bash
# 头像：超大文件 / 伪造扩展名 / 合法文件 / 缺少自定义头
python -c "open('/tmp/big.jpg','wb').write(b'\xff\xd8\xff' + b'0'*(3*1024*1024))"
python -c "open('/tmp/fake.png','wb').write(b'not an image at all')"
cp static/img/hero.jpg /tmp/ok.jpg

curl -s -b /tmp/a.txt -X POST -H 'X-Requested-With: XMLHttpRequest' -F 'avatar=@/tmp/big.jpg' http://127.0.0.1:5000/api/profile/avatar
curl -s -b /tmp/a.txt -X POST -H 'X-Requested-With: XMLHttpRequest' -F 'avatar=@/tmp/fake.png' http://127.0.0.1:5000/api/profile/avatar
curl -s -b /tmp/a.txt -X POST -F 'avatar=@/tmp/ok.jpg' http://127.0.0.1:5000/api/profile/avatar
curl -s -b /tmp/a.txt -X POST -H 'X-Requested-With: XMLHttpRequest' -F 'avatar=@/tmp/ok.jpg' http://127.0.0.1:5000/api/profile/avatar
```
  - Expected: 依次为 `FILE_TOO_LARGE`（「头像文件不能超过 2MB」）、`FILE_TYPE_UNSUPPORTED`、`INVALID_PARAMS`（「请求格式不正确」，缺自定义头）、`OK` 且 `data.avatar_url` 形如 `/static/uploads/avatars/1_<hex>.jpg`。

```bash
curl -s -b /tmp/a.txt -X DELETE http://127.0.0.1:5000/api/profile/avatar
ls static/uploads/avatars
```
  - Expected: `OK`；目录中该用户旧头像文件已被删除。

- 浏览器手工核对（1440×900 与 390×844）：
  - `/profile` 左信息卡显示头像或首字占位、`@用户名`、邮箱、注册日期、三项统计；四个 tab 可见，「个人信息」高亮。
  - 390px 宽下信息卡移到内容区上方，不出现横向滚动条。
  - 上传 >2MB 文件时页面展示中文提示且不刷新。
  - `<768px` 下「移除头像」按钮可点（不依赖 hover）。

**安全/边界说明：** 文件名完全由服务端生成（`{user_id}_{uuid4().hex}.{ext}`），忽略用户提供的文件名；同时校验扩展名与 magic bytes，防伪造扩展名；替换头像时删除旧文件避免垃圾堆积；`delete_avatar` 用 `os.path.basename` 兜住路径穿越；`api_login_required` 保护全部三个接口。

**依赖：** Phase 1 Task 5、Task 6；Phase 2 Task 1、Task 2。

---

## 阶段完成清单

- [x] 三个任务全部完成
- [x] 注册、登录、登出、改用户名、改密码、上传头像、移除头像的 curl 验证全部符合预期
- [x] 设计文档第 5.5 节的 `EMAIL_EXISTS`、`USERNAME_EXISTS`、`PASSWORD_MISMATCH`、`INVALID_CREDENTIALS`、`UNAUTHORIZED`、`FORBIDDEN`（留待 P3 验证）、`FILE_TOO_LARGE`、`FILE_TYPE_UNSUPPORTED` 已实现
- [x] 未登录访问 `/profile` 与 `/profile/info` 均 302 到 `/login?next=...`
- [x] 密码以 scrypt 哈希存储，数据库中无明文
- [x] 390×844 下个人主页无横向溢出，tab 可点（**静态检查替代**：核对 `profile.css` 的 `<1024px` 单列规则与 `<768px` 纵向堆叠规则）
- [x] 仅用键盘可完成注册、登录与改用户名（**静态检查替代**：全部交互为原生 `a`/`button`/`input` + `:focus-visible` 轮廓，无 hover-only 操作）
- [x] 为下一阶段做好准备（`current_user()`、`login_required`、`api_login_required`、`profile.html` 壳与 tab 导航就绪）

## 验证记录（主智能体独立复核，2026-09-28）

复核方式：先删除 `notes.db` 与头像目录重建干净环境，在 5053 端口起无 reloader 服务，用 `curl` 独立重跑全部 34 个用例（未采信子代理自述）。

| 用例组 | 覆盖 | 结果 |
|---|---|---|
| 注册校验 | 成功 / 邮箱重复 / 用户名重复 / 两次密码不一致 / 弱密码 / 非法邮箱 | 6/6 与 Expected 一致 |
| 登录 | 成功；账号存在与不存在两种失败**文案完全一致** | 一致（防账号枚举生效） |
| 会话与重定向 | 已登录访问 `/login` → 302 `/profile`；未登录 `/profile`、`/profile/info` → 302 带 `next` | 一致 |
| 开放重定向防护 | `//evil.com/x`、`https://evil.com/x` 均回退 `/profile`；`/profile/trash` 放行 | 一致 |
| 接口鉴权 | `PUT /api/profile`、`DELETE /api/profile/avatar` 未登录 → 401 | 一致 |
| 资料修改 | 无字段 / 重名 / 改名成功 / 密码不一致 / 弱密码 / 改密成功 / 旧密码失效新密码生效 | 7/7 一致 |
| 头像安全 | 3MB → 413 `FILE_TOO_LARGE`；2.6MB → 413 `FILE_TOO_LARGE`；伪造 `.png` → `FILE_TYPE_UNSUPPORTED`；**`.jpg` 内含 PNG 头 → 被 magic bytes 拦下**；伪造 `.webp` → 拦下；合法 png/jpg/webp → 成功且文件名为 `{id}_{hex}.{ext}`；替换后旧文件删除（目录恒为 1 个）；移除后目录清空且 DB 置 NULL；未选择文件 → 「请选择要上传的头像文件」 | 10/10 一致 |
| 密码存储 | 全部 `scrypt:` 前缀，无明文行 | 通过 |
| 边界 | `blueprints/` 无 SQL；无手写响应体；蓝图只 import 必要的 flask 名称 | 通过 |

### 本阶段对 Phase 1 交付行为的两处改动（经复核，判定为正确且与设计文档一致）

1. **`app.py` 的 `X-Requested-With` 校验限定为 `POST`**：设计文档 12 节只要求「头像**上传**」带该头；原实现对 `DELETE /api/profile/avatar` 也强制要求，会误拦浏览器「移除头像」。已复核：`POST` 缺头 → 400「请求格式不正确」；`DELETE` 放行并有 `SameSite=Lax` 兜底。
2. **新增 `@app.errorhandler(413)`**：`MAX_CONTENT_LENGTH=3MB` 会先于业务校验把超大请求拦成 HTML 413，导致拿不到 `FILE_TOO_LARGE`。新增后 API 路径返回 `{"code":"FILE_TOO_LARGE",...}`，与设计文档 5.5 节错误码表一致。已复核 3MB 与 2.6MB 两个文件均返回 413 + 中文提示。

另有 1 行改动：`static/js/api.js` 的错误 Toast 补 `role="alert"`（设计文档 8.5 要求）。Phase 5 Task 3 若统一改 `base.html` 的 Toast 容器，需一并回收该补丁。

**本阶段未使用 Git**（用户明确选择不初始化仓库），因此不存在提交 SHA。

**本阶段遗留：** 未做真机浏览器验证，所有视觉/键盘/响应式结论均为静态检查替代；建议在 Phase 5 的全量视觉验收中补做截图核对。
