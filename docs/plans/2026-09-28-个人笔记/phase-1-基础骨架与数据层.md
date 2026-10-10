# Phase 1：基础骨架与数据层

**目标：** 应用可启动、数据库可建表、统一响应与校验工具就位、六个仓储模块可用；为后续所有阶段提供地基。
**前置条件：** 无（项目从零开始）。
**交付物：** 可运行的 Flask 应用骨架 + `notes.db` 六张表 + `utils/responses.py` + `utils/validators.py` + `repositories/*` 六个模块 + 设计令牌与基础样式 + `static/img/` 素材。

**本阶段实现的界面决策：** 13 个颜色令牌与字体族的落地（设计文档 8.4）、顶部导航骨架与 Toast 容器、`focus-visible` 与 `prefers-reduced-motion` 的全局基础规则（8.6）、素材 `hero.jpg` 与 `paper.jpg` 的落位（13）。

---

## Task 1: 项目骨架与配置

**目标：** 建立目录结构、锁定依赖、配置常量，并让 `python app.py` 能起一个占位页证明骨架可用。

**文件：**
- Create: `requirements.txt`、`.gitignore`、`config.py`、`app.py`
- Create: `blueprints/__init__.py`、`repositories/__init__.py`、`utils/__init__.py`、`templates/` 目录、`static/css/`、`static/js/`、`static/img/`

**步骤：**

- [ ] 写 `requirements.txt`：

```
# 安装（国内镜像）：
# pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
# 如需完全可复现，可另执行 pip freeze 生成完整间接依赖清单
Flask==3.0.3
Markdown==3.6
bleach==6.1.0
```

- [ ] 写 `.gitignore`：`notes.db`、`static/uploads/`、`__pycache__/`、`*.pyc`、`.venv/`。

- [ ] 写 `config.py`，导出全部常量（供所有阶段共用，后续不再改动）：

```python
import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# 会话密钥：优先环境变量；开发模式回退到随机值并打印告警
SECRET_KEY = os.environ.get("NOTES_SECRET_KEY") or secrets.token_hex(32)
if not os.environ.get("NOTES_SECRET_KEY"):
    print("[警告] 未设置 NOTES_SECRET_KEY，已使用随机密钥；重启后会话将失效。")

DATABASE = str(BASE_DIR / "notes.db")
SCHEMA_FILE = str(BASE_DIR / "schema.sql")
UPLOAD_FOLDER = str(BASE_DIR / "static" / "uploads" / "avatars")
UPLOAD_URL_PREFIX = "uploads/avatars/"

MAX_CONTENT_LENGTH = 3 * 1024 * 1024      # 兜住超大请求体
AVATAR_MAX_BYTES = 2 * 1024 * 1024        # 头像上限 2MB
ALLOWED_AVATAR_EXT = {"jpg", "jpeg", "png", "webp"}

PAGE_SIZE = 10

TITLE_MAX = 100
CONTENT_MAX = 50000
COMMENT_MAX = 500
TAG_MAX_COUNT = 5
TAG_NAME_MAX = 20
USERNAME_MIN, USERNAME_MAX = 2, 20
EMAIL_MAX = 254
PASSWORD_MIN, PASSWORD_MAX = 8, 64

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = os.environ.get("NOTES_HTTPS") == "1"
```

- [ ] 创建四个空包初始化文件：`blueprints/__init__.py`、`repositories/__init__.py`、`utils/__init__.py`（内容为空即可）。

- [ ] 写 `app.py`（本任务只做应用工厂 + 临时占位路由；`init-db` 与错误处理器在 Task 2、Task 3 补上）：

```python
from flask import Flask

import config


def create_app():
    app = Flask(__name__)
    app.config.from_object(config)
    return app


app = create_app()


@app.route("/")
def _placeholder():
    return "个人笔记 · 服务已启动"
```

- [ ] **`app.py` 结构约定（后续所有阶段共同遵守）：** 配置加载、`teardown_appcontext`、`context_processor`、蓝图注册、`before_request` 守卫、错误处理器**全部写在 `create_app()` 内部**；模块底部保留 `app = create_app()`，供 `python app.py` 启动与 `flask --app app <命令>` 使用。因此后续阶段的验证脚本调用 `create_app()` 得到的实例，与命令行启动的应用具备完全一致的路由与钩子。

- [ ] 安装依赖并启动。

**验证：**

```bash
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
python app.py
```
  - Expected: 控制台出现 Flask 启动信息与 `[警告]` 提示，监听 `http://127.0.0.1:5000`。

```bash
curl -s http://127.0.0.1:5000/
```
  - Expected: 输出 `个人笔记 · 服务已启动`。

**安全/边界说明：** `config.py` 不引入任何业务逻辑；`SECRET_KEY` 绝不硬编码；`.gitignore` 必须在首次提交前存在（本项目不提交，但保持规则有效以免误提交 `notes.db` 与用户头像）。

**依赖：** 无。

---

## Task 2: 数据库连接与建表

**目标：** 建 `schema.sql`、`db.py` 与 `flask --app app init-db` 命令；应用启动时自动建表与创建上传目录。

**文件：**
- Create: `schema.sql`、`db.py`
- Modify: `app.py`（注册 `close_db`、`init-db` CLI、启动时自动建表）

**步骤：**

- [ ] 写 `schema.sql`，与设计文档 5.3 节逐字一致；全部使用 `IF NOT EXISTS` 以保证可重复执行：

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  email         TEXT NOT NULL UNIQUE,
  username      TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  avatar_path   TEXT,
  created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notes (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title      TEXT NOT NULL DEFAULT '',
  content    TEXT NOT NULL DEFAULT '',
  status     TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published')),
  deleted_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notes_user ON notes(user_id, deleted_at, updated_at DESC);

CREATE TABLE IF NOT EXISTS tags (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name       TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(user_id, name)
);

CREATE TABLE IF NOT EXISTS note_tags (
  note_id INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
  tag_id  INTEGER NOT NULL REFERENCES tags(id)  ON DELETE CASCADE,
  PRIMARY KEY (note_id, tag_id)
);

CREATE TABLE IF NOT EXISTS shares (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  note_id       INTEGER NOT NULL UNIQUE REFERENCES notes(id) ON DELETE CASCADE,
  token         TEXT NOT NULL UNIQUE,
  password_hash TEXT,
  created_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_shares_token ON shares(token);

CREATE TABLE IF NOT EXISTS collections (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    INTEGER NOT NULL REFERENCES users(id)  ON DELETE CASCADE,
  note_id    INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL,
  UNIQUE(user_id, note_id)
);

CREATE TABLE IF NOT EXISTS comments (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  note_id    INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  content    TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_comments_note ON comments(note_id, created_at);
```

- [ ] 写 `db.py`：

```python
import sqlite3
from datetime import datetime, timezone

from flask import current_app, g

import config


def now_iso():
    """全站唯一的时间戳来源：ISO 8601 UTC 秒级字符串。"""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    import os
    conn = sqlite3.connect(current_app.config["DATABASE"])
    with open(current_app.config["SCHEMA_FILE"], encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()
    os.makedirs(current_app.config["UPLOAD_FOLDER"], exist_ok=True)
```

- [ ] 修改 `app.py`：在 `create_app()` 中注册 `app.teardown_appcontext(close_db)`、创建上传目录、调用 `init_db()`；新增 CLI 命令：

```python
import click
from db import close_db, init_db


@app.cli.command("init-db")
def init_db_command():
    """建表并创建头像上传目录。"""
    init_db()
    click.echo("数据库初始化完成")
```

**验证：**

```bash
flask --app app init-db
```
  - Expected: 输出 `数据库初始化完成`。

```bash
python -c "import sqlite3; c=sqlite3.connect('notes.db'); print(sorted(r[0] for r in c.execute(\"select name from sqlite_master where type='table' and name not like 'sqlite_%'\")))"
```
  - Expected: `['collections', 'comments', 'note_tags', 'notes', 'shares', 'tags', 'users']`

```bash
ls static/uploads/avatars
```
  - Expected: 目录存在。

- [ ] 再执行一次 `flask --app app init-db`，确认不报错（幂等）。

**安全/边界说明：** 连接统一走 `get_db()`，禁止在别处 `sqlite3.connect`；`row_factory` 设为 `sqlite3.Row` 以便按列名取值；`PRAGMA foreign_keys = ON` 必须每连接设置（SQLite 默认关闭），否则 `ON DELETE CASCADE` 不生效。

**依赖：** Task 1。

---

## Task 3: 统一响应与错误码表

**目标：** 让所有接口只能通过 `ok()` / `fail()` 构造响应，集中管理 19 个错误码的中文提示。

**文件：**
- Create: `utils/responses.py`
- Modify: `app.py`（注册 404 / 500 处理器与 `before_request` 内容类型守卫）

**步骤：**

- [ ] 写 `utils/responses.py`：

```python
from flask import jsonify

SUCCESS_CODE = "OK"

ERROR_MESSAGES = {
    "OK": "操作成功",
    "INVALID_PARAMS": "请求参数不正确",
    "PASSWORD_MISMATCH": "两次输入的密码不一致",
    "CONTENT_TOO_LONG": "内容超出长度限制",
    "TAG_LIMIT_EXCEEDED": "标签最多添加 5 个",
    "FILE_TYPE_UNSUPPORTED": "仅支持 JPG、PNG、WebP 格式的头像",
    "INVALID_CREDENTIALS": "邮箱或密码错误",
    "UNAUTHORIZED": "请先登录",
    "FORBIDDEN": "无权操作该笔记",
    "SHARE_PASSWORD_REQUIRED": "该分享需要密码",
    "SHARE_PASSWORD_INVALID": "分享密码错误",
    "NOTE_NOT_PUBLISHED": "草稿不能分享或评论",
    "NOTE_NOT_FOUND": "笔记不存在或已被删除",
    "COMMENT_NOT_FOUND": "评论不存在",
    "SHARE_NOT_FOUND": "分享链接不存在或已关闭",
    "EMAIL_EXISTS": "该邮箱已被注册",
    "USERNAME_EXISTS": "该用户名已被使用",
    "FILE_TOO_LARGE": "头像文件不能超过 2MB",
    "SERVER_ERROR": "服务器开小差了，请稍后重试",
}

STATUS_BY_CODE = {
    "INVALID_PARAMS": 400,
    "PASSWORD_MISMATCH": 400,
    "CONTENT_TOO_LONG": 400,
    "TAG_LIMIT_EXCEEDED": 400,
    "FILE_TYPE_UNSUPPORTED": 400,
    "INVALID_CREDENTIALS": 401,
    "UNAUTHORIZED": 401,
    "FORBIDDEN": 403,
    "SHARE_PASSWORD_REQUIRED": 403,
    "SHARE_PASSWORD_INVALID": 403,
    "NOTE_NOT_PUBLISHED": 403,
    "NOTE_NOT_FOUND": 404,
    "COMMENT_NOT_FOUND": 404,
    "SHARE_NOT_FOUND": 404,
    "EMAIL_EXISTS": 409,
    "USERNAME_EXISTS": 409,
    "FILE_TOO_LARGE": 413,
    "SERVER_ERROR": 500,
}


def message_for(code, override=None):
    return override or ERROR_MESSAGES.get(code, ERROR_MESSAGES["SERVER_ERROR"])


def ok(data=None, message="操作成功"):
    return jsonify({"code": SUCCESS_CODE, "message": message, "data": data})


def fail(code, message=None, status=None):
    body = {"code": code, "message": message_for(code, message), "data": None}
    return jsonify(body), status or STATUS_BY_CODE.get(code, 400)


def fail_json(code, message=None, status=None):
    """给 404 / 500 错误处理器用：返回响应对象而非 (响应, 状态) 元组。"""
    response, status_code = fail(code, message, status)
    response.status_code = status_code
    return response
```

- [ ] 在 `app.py` 注册内容类型守卫与错误处理器：

```python
from flask import request
from utils.responses import fail, fail_json


@app.before_request
def guard_api_content_type():
    if not request.path.startswith("/api/") or request.method not in ("POST", "PUT", "DELETE"):
        return None
    if request.path == "/api/profile/avatar":
        if request.headers.get("X-Requested-With") != "XMLHttpRequest":
            return fail("INVALID_PARAMS", "请求格式不正确")
    elif request.content_type != "application/json":
        return fail("INVALID_PARAMS", "请求格式不正确")
    return None


@app.errorhandler(404)
def handle_404(error):
    if request.path.startswith("/api/"):
        return fail_json("NOTE_NOT_FOUND", "接口不存在")
    return render_template("errors/404.html"), 404


@app.errorhandler(Exception)
def handle_500(error):
    app.logger.exception("未捕获异常: %s", error)
    if request.path.startswith("/api/"):
        return fail_json("SERVER_ERROR")
    return render_template("errors/500.html"), 500
```

**注意：** `handle_500` 会吞掉 `HTTPException`（如 403/404 之外的框架异常）。必须显式放行：在 `handle_500` 开头加

```python
from werkzeug.exceptions import HTTPException
if isinstance(error, HTTPException):
    return error
```

- [ ] 在 `templates/errors/404.html` 与 `templates/errors/500.html` 写最小占位页（Phase 5 Task 4 再补样式）：

```html
<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>页面不存在</title></head>
<body><h1>页面不存在</h1><p><a href="/">返回主页</a></p></body></html>
```

**验证：**（需先临时注册一个抛异常的调试路由来验证 500 分支；404 与 400 分支不需要额外路由）

- [ ] 临时在 `app.py` 的 `create_app()` 内加入调试路由，验证 500 处理后删除：

```python
@app.get("/api/__boom")
def _boom():
    raise RuntimeError("boom")
```

```bash
curl -s -i http://127.0.0.1:5000/api/notes/999 | head -1
```
  - Expected: `HTTP/1.1 404`，响应体 `{"code":"NOTE_NOT_FOUND","message":"接口不存在","data":null}`（未定义的 API 路由；Phase 3 起该路径会命中真实路由并改由业务返回「笔记不存在或已被删除」）

```bash
curl -s -i -X POST http://127.0.0.1:5000/api/auth/login -d 'x=1' | head -1
```
  - Expected: `HTTP/1.1 400`，`{"code":"INVALID_PARAMS","message":"请求格式不正确","data":null}`

```bash
curl -s -i -X POST -H 'Content-Type: application/json' http://127.0.0.1:5000/api/notes | head -1
```
  - Expected: `HTTP/1.1 404`（路由尚未实现，属于正常），关键确认守卫未误拦合法 JSON 请求

```bash
curl -s http://127.0.0.1:5000/api/__boom
```
  - Expected: `{"code":"SERVER_ERROR","message":"服务器开小差了，请稍后重试","data":null}`，响应体中不含 `Traceback` 与文件路径

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:5000/definitely-not-exist
```
  - Expected: `404`（HTML 错误页，非 Flask 默认页）。

**安全/边界说明：** 这是全站错误规范的唯一出口，后续蓝图一律不得手写响应字典。`handle_500` 必须放行 `HTTPException`，且响应体不返回堆栈。

**依赖：** Task 1。

---

## Task 4: 输入校验工具

**目标：** 集中实现全部字段校验与清洗，供所有蓝图复用。

**文件：**
- Create: `utils/validators.py`

**步骤：**

- [ ] 写 `utils/validators.py`。**约定：每个函数返回 `(清洗后的值, error)`，其中 `error` 为 `None` 表示通过，否则为 `(code, message)` 二元组；不抛异常。**

```python
import re

import config

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
USERNAME_RE = re.compile(r"^[\w\u4e00-\u9fa5]{2,20}$", re.UNICODE)


def validate_email(raw):
    value = (raw or "").strip().lower()
    if not value or len(value) > config.EMAIL_MAX or not EMAIL_RE.match(value):
        return None, ("INVALID_PARAMS", "请输入正确的邮箱地址")
    return value, None


def validate_username(raw):
    value = (raw or "").strip()
    if not USERNAME_RE.match(value):
        return None, ("INVALID_PARAMS", "用户名需为 2-20 个中文、字母、数字或下划线")
    return value, None


def validate_password(raw):
    value = raw or ""
    if not (config.PASSWORD_MIN <= len(value) <= config.PASSWORD_MAX):
        return None, ("INVALID_PARAMS", "密码长度需为 8-64 位")
    if not (re.search(r"[A-Za-z]", value) and re.search(r"\d", value)):
        return None, ("INVALID_PARAMS", "密码需同时包含字母和数字")
    return value, None


def validate_password_pair(password, confirm):
    if password != confirm:
        return ("PASSWORD_MISMATCH", "两次输入的密码不一致")
    return None


def validate_title(raw):
    value = (raw or "").strip()
    if len(value) > config.TITLE_MAX:
        return None, ("INVALID_PARAMS", f"标题不能超过 {config.TITLE_MAX} 个字符")
    return (value or "无标题笔记"), None


def validate_content(raw):
    value = raw or ""
    if len(value) > config.CONTENT_MAX:
        return None, ("CONTENT_TOO_LONG", f"正文最多 {config.CONTENT_MAX} 字")
    return value, None


def validate_comment(raw):
    value = (raw or "").strip()
    if not value:
        return None, ("INVALID_PARAMS", "评论内容不能为空")
    if len(value) > config.COMMENT_MAX:
        return None, ("CONTENT_TOO_LONG", f"评论最多 {config.COMMENT_MAX} 字")
    return value, None


def validate_tags(raw):
    """接受 list[str] 或逗号分隔字符串，去重、去空、限长限量。"""
    if raw is None:
        items = []
    elif isinstance(raw, str):
        items = re.split(r"[,，]", raw)
    elif isinstance(raw, list):
        items = raw
    else:
        return None, ("INVALID_PARAMS", "标签格式不正确")
    seen, cleaned = set(), []
    for item in items:
        name = str(item).strip()
        if not name:
            continue
        if len(name) > config.TAG_NAME_MAX:
            return None, ("INVALID_PARAMS", f"单个标签不能超过 {config.TAG_NAME_MAX} 个字符")
        if name not in seen:
            seen.add(name)
            cleaned.append(name)
    if len(cleaned) > config.TAG_MAX_COUNT:
        return None, ("TAG_LIMIT_EXCEEDED", f"标签最多添加 {config.TAG_MAX_COUNT} 个")
    return cleaned, None


def validate_share_password(raw):
    """空串或 None 视为不使用密码；否则按密码规则校验。"""
    value = (raw or "").strip()
    if not value:
        return None, None
    if not (config.PASSWORD_MIN <= len(value) <= config.PASSWORD_MAX):
        return None, ("INVALID_PARAMS", "分享密码长度需为 8-64 位")
    return value, None
```

**验证：**

```bash
python -c "
from utils import validators as v
print(v.validate_email('A@B.com'), v.validate_email('bad'))
print(v.validate_title('   '), v.validate_content('x'*50001)[1][0])
print(v.validate_tags(['读书','读书','随笔','', 'x'*21])[1])
print(v.validate_tags(['a','b','c','d','e','f'])[1][0])
print(v.validate_password('abc'), v.validate_password('abcd1234'))
print(v.validate_share_password(''), v.validate_share_password('abcd1234'))
"
```
  - Expected: 依次输出
    `('a@b.com', None) (None, ('INVALID_PARAMS', '请输入正确的邮箱地址'))`
    `('无标题笔记', None) CONTENT_TOO_LONG`
    `('INVALID_PARAMS', '单个标签不能超过 20 个字符')`
    `TAG_LIMIT_EXCEEDED`
    `(None, ('INVALID_PARAMS', '密码长度需为 8-64 位')) ('abcd1234', None)`
    `(None, None) ('abcd1234', None)`

**安全/边界说明：** 校验只做格式与长度，唯一性检查（邮箱/用户名是否已存在）属于仓储层职责，在蓝图中组合。邮箱统一转小写存储，避免大小写造成重复账号。

**依赖：** Task 1。

---

## Task 5: 仓储层六个模块

**目标：** 把所有 SQL 收敛到 `repositories/`，蓝图只调用函数。

**文件：**
- Create: `repositories/users.py`、`repositories/notes.py`、`repositories/tags.py`、`repositories/shares.py`、`repositories/collections.py`、`repositories/comments.py`

**导入别名约定（后续所有阶段共同遵守）：** 蓝图与工具模块一律以 `from repositories import notes as notes_repo`、`tags as tags_repo`、`users as users_repo`、`shares as shares_repo`、`collections as collections_repo`、`comments as comments_repo` 的形式导入，避免与 Flask 的 `session` / 蓝图名 / 标准库 `collections` 产生歧义。

**步骤：**

- [ ] `repositories/users.py`：`create_user(conn, email, username, password_hash, created_at) -> int`、`get_by_id(conn, user_id)`、`get_by_email(conn, email)`、`get_by_username(conn, username)`、`update_username(conn, user_id, username)`、`update_password(conn, user_id, password_hash)`、`update_avatar(conn, user_id, avatar_path)`、`count_stats(conn, user_id) -> {"notes": n, "collections": n, "tags": n}`（`notes` 统计 `deleted_at IS NULL`，`tags` 统计该用户拥有的标签行数）。

- [ ] `repositories/notes.py`：
  - `create(conn, user_id, title, content, status, now) -> int`
  - `get(conn, note_id, include_deleted=False)`：默认排除回收站
  - `list_by_user(conn, user_id, keyword, tag_id, page, page_size) -> (rows, total)`：`deleted_at IS NULL`，`keyword` 用 `title LIKE ? OR content LIKE ?`（`f"%{keyword}%"`），`tag_id` 非空时 `JOIN note_tags`，排序 `updated_at DESC`，`LIMIT ? OFFSET ?`
  - `list_deleted(conn, user_id) -> rows`：`deleted_at IS NOT NULL`，排序 `deleted_at DESC`
  - `update(conn, note_id, title, content, status, now)`
  - `soft_delete(conn, note_id, now)`、`restore(conn, note_id)`
  - `hard_delete(conn, note_id)`：先 `DELETE FROM note_tags/comments/collections/shares WHERE note_id=?`，再 `DELETE FROM notes`（`ON DELETE CASCADE` 已配置，但显式删除便于阅读与验证）
  - `get_published(conn, note_id)`：`status='published' AND deleted_at IS NULL`
  - `count_published(conn, user_id)`

- [ ] `repositories/tags.py`：
  - `get_or_create(conn, user_id, name, now) -> int`
  - `replace_note_tags(conn, note_id, user_id, names, now)`：先 `DELETE FROM note_tags WHERE note_id=?`，再逐个 `get_or_create` 后插入
  - `list_for_note(conn, note_id) -> rows`（按 `name` 升序）
  - `list_by_user(conn, user_id, only_used=True) -> rows`（`only_used` 时只返回有关联笔记的标签，带 `note_count`）
  - `list_for_notes(conn, note_ids) -> dict[int, list[str]]`：一次查询避免 N+1

- [ ] `repositories/shares.py`：`upsert(conn, note_id, token, password_hash, created_at)`、`get_by_note(conn, note_id)`、`get_by_token(conn, token)`、`delete_by_note(conn, note_id) -> bool`

- [ ] `repositories/collections.py`：`add(conn, user_id, note_id, now) -> bool`（已存在返回 False，用 `INSERT OR IGNORE` 后看 `rowcount`）、`remove(conn, user_id, note_id) -> bool`、`exists(conn, user_id, note_id) -> bool`、`list_by_user(conn, user_id, page, page_size) -> (rows, total)`（`JOIN notes` 取标题/摘要/状态/时间，`JOIN users` 取作者名，排除 `deleted_at IS NOT NULL`，按 `collections.created_at DESC`）、`status_map(conn, user_id, note_ids) -> set[int]`

- [ ] `repositories/comments.py`：`create(conn, note_id, user_id, content, now) -> int`、`list_by_note(conn, note_id) -> rows`（`JOIN users` 取 `username, avatar_path`，按 `created_at ASC`）、`get(conn, comment_id)`、`delete(conn, comment_id) -> bool`

**验证：**（先 `flask --app app init-db`；脚本用随机邮箱保证可重复执行）

```bash
python - <<'PY'
import uuid
from app import create_app
from db import get_db, now_iso
from repositories import users, notes, tags, shares, collections, comments

app = create_app()
with app.app_context():
    conn = get_db()
    t = now_iso()
    uid = users.create_user(conn, f"{uuid.uuid4().hex[:8]}@t.com", f"u{uuid.uuid4().hex[:6]}", "h", t)
    nid = notes.create(conn, uid, "标题", "正文内容", "draft", t)
    tags.replace_note_tags(conn, nid, uid, ["读书", "随笔", "读书"], t)
    shares.upsert(conn, nid, uuid.uuid4().hex, None, t)
    collections.add(conn, uid, nid, t)
    cid = comments.create(conn, nid, uid, "第一条评论", t)
    conn.commit()

    rows, total = notes.list_by_user(conn, uid, "", None, 1, 10)
    print("列表:", rows[0]["title"], "total=", total)
    print("标签:", [r["name"] for r in tags.list_for_note(conn, nid)])
    print("按标签筛选:", notes.list_by_user(conn, uid, "", tags.list_for_note(conn, nid)[0]["id"], 1, 10)[1])
    print("关键词命中:", notes.list_by_user(conn, uid, "正文", None, 1, 10)[1])
    print("关键词未命中:", notes.list_by_user(conn, uid, "不存在的词", None, 1, 10)[1])
    print("发布态校验:", notes.get_published(conn, nid))
    notes.soft_delete(conn, nid, t)
    conn.commit()
    print("软删后:", notes.get(conn, nid), "回收站:", len(notes.list_deleted(conn, uid)))
    notes.restore(conn, nid)
    notes.hard_delete(conn, nid)
    conn.commit()
    print("彻底删除后:", notes.get(conn, nid, include_deleted=True))
    print("评论级联:", comments.get(conn, cid))
    print("统计:", users.count_stats(conn, uid))
PY
```
  - Expected（关键行）：
    - `列表: 标题 total= 1`
    - `标签: ['读书', '随笔']`（去重生效）
    - `按标签筛选: 1`、`关键词命中: 1`、`关键词未命中: 0`
    - `发布态校验: None`（草稿不算已发布）
    - `软删后: None 回收站: 1`
    - `彻底删除后: None`、`评论级联: None`

**安全/边界说明：** 全部 SQL 使用 `?` 占位符；`list_for_notes` 的 `IN (...)` 用动态占位符 `",".join("?" * len(ids))`，绝不用 f-string 拼接值。仓储函数不 `commit`，由蓝图决定事务边界。

**依赖：** Task 2。

---

## Task 6: 设计令牌、基础样式与素材落地

**目标：** 落地设计文档 8.4 的令牌与字体、8.6 的全局可访问性基础规则、公共导航骨架与 Toast，并复制两张素材图。

**文件：**
- Create: `static/css/tokens.css`、`static/css/base.css`、`static/js/nav.js`、`templates/base.html`
- Create: `static/img/hero.jpg`、`static/img/paper.jpg`（由素材复制）
- Modify: `app.py`（临时占位路由改为渲染 `pages` 蓝图 — 本任务先只把 `/` 指到 `base.html` 的演示页，Phase 5 Task 1 再替换为真实首页）

**步骤：**

- [ ] 复制素材：

```bash
cp "个人笔记主页.jpg" static/img/hero.jpg
cp "个人笔记-笔记背景.jpg" static/img/paper.jpg
```
  - Expected: `ls static/img` 显示 `hero.jpg` 与 `paper.jpg`。

- [ ] 写 `static/css/tokens.css`，值必须与设计文档 8.4 表格逐一对应：

```css
:root {
  --color-primary: #B08D5B;
  --color-primary-strong: #8C6A3A;
  --color-primary-strong-hover: #76572D;
  --color-primary-soft: #F1E7D8;
  --color-bg: #FBF9F6;
  --color-surface: #FFFFFF;
  --color-text: #3D3630;
  --color-text-muted: #6E655E;
  --color-border: #E8E2DA;
  --color-accent: #E8B54D;
  --color-parchment: #F3E3C3;
  --color-success: #5C8A5C;
  --color-danger: #C0504D;
  --color-info: #5B7C99;

  --font-serif: "Noto Serif SC", "Source Han Serif SC", "Songti SC", serif;
  --font-sans: "Noto Sans SC", "PingFang SC", "Microsoft YaHei", system-ui, sans-serif;
  --font-mono: ui-monospace, "JetBrains Mono", Consolas, monospace;

  --fs-display: 44px;  --fs-h1: 32px;  --fs-h2: 24px;
  --fs-body: 18px;     --fs-prose: 17px; --fs-sm: 14px; --fs-xs: 12px;

  --space-1: 4px;  --space-2: 8px;  --space-3: 12px; --space-4: 16px;
  --space-6: 24px; --space-8: 32px; --space-12: 48px; --space-16: 64px;

  --radius-sm: 4px; --radius-md: 8px; --radius-pill: 999px;
  --shadow-sheet: 0 1px 2px rgba(61, 54, 48, .06), 0 8px 24px rgba(61, 54, 48, .08);
  --border-sheet: 1px solid #E3D3B0;
  --dur-fast: 150ms; --dur-slow: 250ms;
  --ease: ease-out;
  --container: 1200px;
  --pad-x: clamp(16px, 5vw, 64px);
  --nav-h: 72px;
}

@media (prefers-reduced-motion: reduce) {
  :root { --dur-fast: 0ms; --dur-slow: 0ms; }
}
```

- [ ] 写 `static/css/base.css`：现代 reset、`body` 使用 `--color-bg` 与 `--font-sans`、`.container` 用 `max-width: var(--container)` + `padding-inline: var(--pad-x)`、固定顶部导航（高 `var(--nav-h)`）、`.skip-link`（默认视觉隐藏，聚焦时可见）、全局 `:focus-visible { outline: 2px solid var(--color-primary); outline-offset: 2px; }`、`.toast` 容器、页脚；断点 `@media (max-width: 1023px)` 与 `@media (max-width: 767px)` 的导航汉堡菜单基础样式。

- [ ] 写 `templates/base.html`：

> 注意：本任务的 `base.html` 已引用 `components.css` 与 `favicon.ico`，但前者在 Phase 2 Task 2 创建、后者在 Phase 5 Task 2 生成。在此之前这两个请求会返回 404，属于预期的临时状态，不要为了消除 404 而提前创建空文件或删掉引用。

```html
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{% block title %}个人笔记{% endblock %}</title>
  <link rel="icon" href="{{ url_for('static', filename='img/favicon.ico') }}">
  <link rel="stylesheet" href="{{ url_for('static', filename='css/tokens.css') }}">
  <link rel="stylesheet" href="{{ url_for('static', filename='css/base.css') }}">
  <link rel="stylesheet" href="{{ url_for('static', filename='css/components.css') }}">
  {% block styles %}{% endblock %}
</head>
<body>
  <a class="skip-link" href="#main">跳到主要内容</a>
  <header class="site-nav">
    <div class="container site-nav__inner">
      <a class="brand" href="/">{# 内联 SVG 笔记本图标 + 文字「个人笔记」 #}</a>
      <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="nav-menu" aria-label="打开菜单">{# 内联 SVG 汉堡图标 #}</button>
      <nav class="nav-menu" id="nav-menu" aria-label="主导航">
        {% if current_user %}
          <a href="/notes/new">写笔记</a>
          <a href="/profile">个人主页</a>
          <div class="nav-avatar" data-dropdown>
            <button type="button" aria-haspopup="true" aria-expanded="false" aria-label="账号菜单">{# 头像或首字占位 #}</button>
            <ul role="menu">
              <li><a role="menuitem" href="/profile">个人信息</a></li>
              <li><a role="menuitem" href="/profile/trash">回收站</a></li>
              <li><button role="menuitem" type="button" data-logout>退出登录</button></li>
            </ul>
          </div>
        {% else %}
          <a href="/login">登录</a>
          <a href="/register">注册</a>
          <a href="/about">关于</a>
        {% endif %}
      </nav>
    </div>
  </header>

  <main id="main">{% block content %}{% endblock %}</main>

  <div class="toast-region" role="status" aria-live="polite" aria-atomic="true"></div>

  <script src="{{ url_for('static', filename='js/api.js') }}"></script>
  <script src="{{ url_for('static', filename='js/nav.js') }}"></script>
  {% block scripts %}{% endblock %}
</body>
</html>
```

- [ ] 写 `static/js/api.js`：导出 `window.api = { request, toast, confirmDialog, escapeHtml }`。`request(url, {method, body, form})` 行为：`body` 存在时设 `Content-Type: application/json` 并 `JSON.stringify`；`form` 存在时传 `FormData` 并附加 `X-Requested-With: XMLHttpRequest`；响应 401 且 `code === "UNAUTHORIZED"` 时跳转 `/login?next=` + 当前路径；其余非 `OK` 的 `code` 调 `toast(data.message, "error")` 并返回 `null`；网络异常提示「网络异常，请稍后重试」。`toast(message, type)` 在 `.toast-region` 内渲染单条提示，成功 3s 自动消失，错误需手动关闭。

- [ ] 写 `static/js/nav.js`：汉堡菜单开合（同步 `aria-expanded`）、头像下拉（点击外部关闭、Esc 关闭并归还焦点）、`[data-logout]` 调 `api.request("/api/auth/logout", {method: "POST", body: {}})` 后跳转 `/login`（接口在 Phase 2 实现，本任务先留调用点）。

- [ ] 修改 `app.py`：注册 `pages` 蓝图之前，先把 `/` 指向一个使用 `base.html` 的临时模板 `templates/_demo.html`，用于本任务验证导航与令牌；该模板在 Phase 5 Task 1 删除。

**验证：**

```bash
python app.py
```
  - 浏览器打开 `http://127.0.0.1:5000/`，缩到 390px 宽，Expected：
    - 页面底色为暖白 `#FBF9F6`，未登录时导航右侧显示「登录 / 注册 / 关于」。
    - 点击汉堡按钮，菜单展开且按钮 `aria-expanded` 变为 `true`。
    - 按 Tab 键，焦点轮廓为 2px 驼色且始终可见；首个可聚焦元素是「跳到主要内容」。
    - 浏览器 DevTools 控制台执行 `getComputedStyle(document.body).backgroundColor` → `rgb(251, 249, 246)`。
    - 系统开启「减弱动态效果」后刷新，`getComputedStyle(document.documentElement).getPropertyValue('--dur-fast')` → `0ms`。

```bash
ls -l static/img/hero.jpg static/img/paper.jpg
```
  - Expected: 两个文件存在且大小非 0。

**安全/边界说明：** `base.html` 通过 `current_user` 判断登录态，该变量由 Phase 2 的 `context_processor` 注入；本任务先用 `{% if current_user %}` 占位（未定义时 Jinja2 视为未定义即假，不会报错）。所有用户内容必须经 Jinja2 autoescape 输出，禁止在模板中使用 `|safe`（唯一例外是 Phase 3 渲染后的 Markdown）。

**依赖：** Task 1。

---

## 阶段完成清单

- [x] 六个任务全部完成
- [x] `python app.py` 可启动，`flask --app app init-db` 可重复执行
- [x] `notes.db` 含 7 张业务表（`users/notes/tags/note_tags/shares/collections/comments`）+ `sqlite_sequence`，以及 3 个索引
- [x] `utils/responses.py` 与 `utils/validators.py` 的验证片段输出与预期一致
- [x] `repositories/*` 的验证脚本输出与预期一致
- [x] `static/img/hero.jpg`、`static/img/paper.jpg` 存在
- [x] 浏览器 390px 宽下导航与焦点轮廓符合预期（**静态检查替代**：未开真机浏览器，改为核对 `tokens.css` 令牌值、`:focus-visible` 规则、`.nav-menu.is-open` 规则与 `nav.js` 的 `aria-expanded` 切换逻辑）
- [x] `grep -rn "sqlite3\|SELECT \|INSERT \|UPDATE \|DELETE FROM" blueprints/` 无输出（SQL 未越界）
- [x] 为下一阶段做好准备（`get_db()`、`ok()`、`fail()`、`current_user` 均由 Phase 2 接入）

## 验证记录（主智能体独立复核，2026-09-28）

| 验证项 | 命令 | 结果 |
|---|---|---|
| 路由与守卫（5 个分支） | `curl` 打 5051 端口 | 首页 200；未定义 API 路由 404 +「接口不存在」；非 JSON 写请求 400 +「请求格式不正确」；合法 JSON 放行（路由未实现→404）；HTML 404 页 404 |
| 500 不泄露堆栈 | `app.test_client()` 注入抛异常路由 | API 500 返回 `SERVER_ERROR` 中文提示，响应体不含 `Traceback` 与盘符；HTML 500 页同样不含 |
| 校验工具 | `python -c` 6 行断言 | 与计划 Expected **逐字一致** |
| 仓储层 | heredoc 脚本（23 项断言） | 与计划 Expected 全部一致（含标签去重、软删/恢复/彻底删除、评论级联、统计） |
| `init-db` 幂等 | 连续执行两次 | 两次均输出「数据库初始化完成」，无报错 |
| 静态资源 | `curl` 6 个文件 | 全部 200 |
| 架构边界 | `grep` 四项检查 | 蓝图无 SQL；`bleach` 尚未被任何文件引用（Phase 3 引入）；无手写响应体；无非参数化 SQL |
| 设计令牌 | `grep tokens.css` | 13 个颜色令牌、字体族、字号阶梯、`--dur-*`、`prefers-reduced-motion` 覆盖均与设计文档 8.4 一致 |

**本阶段未使用 Git**（用户明确选择不初始化仓库），因此不存在提交 SHA；阶段状态仅记录在工作区文件中。
