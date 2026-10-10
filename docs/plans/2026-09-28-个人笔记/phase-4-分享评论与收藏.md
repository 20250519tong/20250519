# Phase 4：分享、评论与收藏

**目标：** 分享创建/关闭/密码解锁、分享页正文与评论、评论增删、收藏与「我的收藏」tab。
**前置条件：** Phase 3 完成（`markdown_renderer`、笔记接口、详情页壳、个人主页 tab 壳就绪）。
**交付物：** 完整的对外分享闭环 + 评论 + 收藏；本阶段结束后设计文档第 2 节的 8 项目标全部可演示。

**本阶段实现的界面决策：** 分享弹窗（密码可选、只读链接、复制链接、关闭分享）（8.5）、`.paper-sheet` 在分享页的第三处落地（8.4）、评论组件与 `n/500` 字数、评论空态（8.5）、「我的收藏」tab 与收藏空态（8.5）、收藏心形按钮的 `--color-accent` 选中态（8.4、8.5）、「我的收藏」空状态文案（8.5）。

---

## Task 1: 分享创建、关闭、密码解锁与分享页

**目标：** 作者可为已发布笔记生成/更新/关闭分享链接；登录用户凭有效链接（如需密码则先解锁）查看渲染后的正文。

**文件：**
- Create: `utils/share_access.py`
- Create: `blueprints/shares.py`
- Create: `templates/share.html`、`templates/share_unlock.html`
- Create: `static/css/pages/share.css`、`static/js/share.js`
- Modify: `app.py`（在 `create_app()` 内注册蓝图）
- Modify: `templates/note_detail.html`、`templates/note_edit.html`（加入「分享」按钮与分享弹窗挂载点，仅当 `status == 'published'` 时渲染）

**步骤：**

- [ ] 写 `utils/share_access.py`——**全站唯一的分享有效性判定点**。它返回错误码字符串而非响应对象，因此不违反「`utils` 不构造响应体」的边界；`blueprints/shares.py`、`blueprints/notes.py`、`blueprints/profile.py` 都复用它，避免跨蓝图互相导入：

```python
from repositories import notes as notes_repo
from repositories import shares as shares_repo
from utils.auth import is_share_unlocked


def resolve_share(conn, token):
    """返回 (share, note, error_code)；error_code 为 None 或错误码字符串。"""
    share = shares_repo.get_by_token(conn, token)
    if share is None:
        return None, None, "SHARE_NOT_FOUND"
    note = notes_repo.get(conn, share["note_id"], include_deleted=True)
    if note is None or note["deleted_at"] is not None or note["status"] != "published":
        return None, None, "SHARE_NOT_FOUND"
    if share["password_hash"] and not is_share_unlocked(token):
        return None, None, "SHARE_PASSWORD_REQUIRED"
    return share, note, None


def resolve_share_for_note(conn, note_id):
    """评论接口以 note_id 为参数，需要先找到对应分享再走同一套判定。"""
    share = shares_repo.get_by_note(conn, note_id)
    if share is None:
        return None, None, "SHARE_NOT_FOUND"
    return resolve_share(conn, share["token"])


def resolve_collectable_note(conn, note_id, user_id):
    """自己笔记直接可收藏；他人笔记需要有效分享且已解锁。"""
    note = notes_repo.get(conn, note_id, include_deleted=True)
    if note is None or note["deleted_at"] is not None:
        return None, "NOTE_NOT_FOUND"
    if note["user_id"] == user_id:
        return note, None
    share = shares_repo.get_by_note(conn, note_id)
    if share is None:
        return None, "NOTE_NOT_FOUND"      # 不泄露他人未分享笔记的存在性
    _share, note, error = resolve_share(conn, share["token"])
    return (None, error) if error else (note, None)
```

- [ ] 同一文件实现页面与接口：

| 路由 | 鉴权 | 行为 |
|---|---|---|
| `GET /share/<token>` | `@login_required` | `resolve_share` 返回的 `error_code` 为 `SHARE_NOT_FOUND` → 渲染 `errors/404.html`（状态 404）；为 `SHARE_PASSWORD_REQUIRED` → 302 到 `/share/<token>/unlock`。成功时渲染 `share.html`，传 `note`、`rendered`、`tags`、`author`、`comments`、`is_collected`、`can_delete_any_comment`（当前用户 == 作者） |
| `GET /share/<token>/unlock` | `@login_required` | 分享不存在或已失效时渲染 404 页面；无需密码时直接 302 回 `/share/<token>`；否则渲染 `share_unlock.html` |
| `POST /api/notes/<int:note_id>/share` | `@api_login_required` + 作者校验 | 笔记非 `published` → `NOTE_NOT_PUBLISHED`；`password` 经 `validate_share_password`；已有分享则更新 `password_hash` 并保留 token，无分享则 `secrets.token_urlsafe(16)` 新建；返回 `{"token": ..., "url": "/share/<token>", "has_password": bool}`；`message` 为「分享已开启」或「分享设置已更新」 |
| `DELETE /api/notes/<int:note_id>/share` | `@api_login_required` + 作者校验 | `shares_repo.delete_by_note`；返回 `ok(None, "分享已关闭")` |
| `POST /api/shares/<token>/verify` | `@api_login_required` | 分享不存在或失效 → `SHARE_NOT_FOUND`；未设密码 → 直接 `ok({"redirect": "/share/<token>"})`；密码错误 → `SHARE_PASSWORD_INVALID`；正确 → `unlock_share(token)` + `ok({"redirect": "/share/<token>"}, "已解锁")` |

- [ ] 写 `templates/share.html`：

```
┌── .paper-sheet ──────────────────────────────────────────────┐
│ 标题（衬线、主色）                                            │
│ @作者 · 2026-09-28 12:04 · 标签：[读书][随笔]   [♡ 收藏][复制链接]│
│ ──────────────────────────────────────────────────────────── │
│ {{ rendered|safe }}                                          │
└──────────────────────────────────────────────────────────────┘
评论（N）                                    ← Phase 4 Task 2 渲染
```

  - 正文块与详情页一致：`{{ rendered|safe }}` + `.prose`（这是全站第二处允许 `|safe` 的位置，仅用于 `markdown_renderer` 输出）。
  - 作者本人访问时额外显示「关闭分享」按钮。
  - 「复制链接」使用 `navigator.clipboard.writeText(location.href)`，成功后 Toast 提示「链接已复制」；剪贴板不可用时提示「复制失败，请手动复制地址栏链接」。
  - 「收藏」按钮由 Task 3 接入。

- [ ] 写 `templates/share_unlock.html`：居中卡片，标题「该分享需要密码」，一个密码输入框（`type="password"`，配 `<label for>`）+ 「解锁」按钮；错误文本就地展示并绑定 `aria-describedby`；链接回主页。

- [ ] 写 `static/js/share.js`：
  - **分享弹窗**（详情页/编辑页调用）：`api.shareDialog(noteId, {hasPassword})`。弹窗内含说明文案「生成链接后，其他登录用户可凭链接查看这篇笔记。」、密码输入框（`placeholder="留空表示不需要密码"`，`type="password"`）、主按钮「生成链接」。生成成功后切换为结果态：只读文本展示完整链接（`location.origin + data.url`）+ 「复制链接」+ 「关闭分享」（二次确认，文案「关闭后该链接立即失效，且需要重新生成新的链接。</br>确定关闭分享吗？」）。关闭分享成功后回到初始态并 Toast 提示。
  - **解锁表单**：提交到 `/api/shares/<token>/verify`，成功后 `location.href = res.data.redirect`。
  - 「复制链接」与剪贴板降级逻辑写在此文件，分享弹窗与分享页共用。

- [ ] 写 `static/css/pages/share.css`：分享页正文容器与详情页共用 `.paper-sheet` / `.prose`；分享弹窗结果态的链接用 `--font-mono` + `--color-border` 描边 + `user-select: all`；`<768px` 下弹窗宽度 100% - 32px，按钮竖排。

**验证：**

```bash
python app.py
```

```bash
# 草稿不能分享
curl -s -b /tmp/a.txt -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:5000/api/notes/<草稿id>/share
```
  - Expected: `{"code":"NOTE_NOT_PUBLISHED","message":"草稿不能分享或评论","data":null}`

```bash
# 已发布笔记开启无密码分享
curl -s -b /tmp/a.txt -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:5000/api/notes/<发布id>/share
```
  - Expected: `{"code":"OK","message":"分享已开启","data":{"token":"...","url":"/share/...","has_password":false}}`，记下 token 为 `T1`。

```bash
# 未登录访问 → 302 登录页且带 next
curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' http://127.0.0.1:5000/share/T1
# 登录用户（bob）可直接查看
curl -s -b /tmp/b.txt -o /tmp/share.html -w '%{http_code}\n' http://127.0.0.1:5000/share/T1
grep -c 'paper-sheet' /tmp/share.html
```
  - Expected: 第一条 `302 http://127.0.0.1:5000/login?next=/share/T1`；第二条 `200`；第三条 ≥1（正文容器存在）。

```bash
# 设置密码后，未解锁访问被拒
curl -s -b /tmp/a.txt -X POST -H 'Content-Type: application/json' -d '{"password":"share1234"}' http://127.0.0.1:5000/api/notes/<发布id>/share
curl -s -b /tmp/b.txt -o /dev/null -w '%{http_code} %{redirect_url}\n' http://127.0.0.1:5000/share/T1
curl -s -b /tmp/b.txt -X POST -H 'Content-Type: application/json' -d '{"password":"wrongpass1"}' http://127.0.0.1:5000/api/shares/T1/verify
curl -s -b /tmp/b.txt -X POST -H 'Content-Type: application/json' -d '{"password":"share1234"}' http://127.0.0.1:5000/api/shares/T1/verify
curl -s -b /tmp/b.txt -o /dev/null -w '%{http_code}\n' http://127.0.0.1:5000/share/T1
```
  - Expected: 设置成功（token 保持不变，`has_password` 变 `true`）→ 302 到 `/share/T1/unlock` → `{"code":"SHARE_PASSWORD_INVALID","message":"分享密码错误"}` → `{"code":"OK","message":"已解锁","data":{"redirect":"/share/T1"}}` → `200`。

```bash
# 关闭分享后链接立即失效，重新分享生成新 token
curl -s -b /tmp/a.txt -X DELETE http://127.0.0.1:5000/api/notes/<发布id>/share
curl -s -b /tmp/b.txt -o /dev/null -w '%{http_code}\n' http://127.0.0.1:5000/share/T1
curl -s -b /tmp/a.txt -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:5000/api/notes/<发布id>/share
```
  - Expected: `分享已关闭` → `404` → 新返回的 `data.token` ≠ `T1`。

```bash
# 笔记删除后分享失效
curl -s -b /tmp/a.txt -X DELETE http://127.0.0.1:5000/api/notes/<发布id>
curl -s -b /tmp/b.txt -o /dev/null -w '%{http_code}\n' http://127.0.0.1:5000/share/<新token>
```
  - Expected: `404`。

- 浏览器手工核对（1440×900 与 390×844）：
  - 详情页点「分享」→ 弹窗打开、焦点进入、Esc 关闭并把焦点还给「分享」按钮。
  - 设置密码后生成的链接，用另一个浏览器账号（或隐私窗口）打开 → 落在解锁页；输入错误密码显示「分享密码错误」；输入正确密码进入分享页。
  - 分享页正文在羊皮纸容器内，标题为衬线主色，作者名与时间显示正确。
  - 点「复制链接」→ 剪贴板内容为完整 URL，Toast 显示「链接已复制」。
  - 点「关闭分享」→ 弹窗文案提示链接将失效；确认后旧链接 404。
  - 打开已失效链接 → 展示 404 页面（非空白页），页面内有「返回主页」链接。
  - 键盘：解锁页输入密码后回车可提交；分享页所有操作按钮可 Tab 到达。

**安全/边界说明：** `utils/share_access.py` 中的 `resolve_share` 是唯一的分享有效性判定点，评论与收藏接口必须复用它（不得各自重新实现 `SHARE_NOT_FOUND` / `SHARE_PASSWORD_REQUIRED` 判断）；未解锁时分享页与相关接口都不得返回任何正文内容；分享密码与用户密码一样用 `generate_password_hash` 存储；`secrets.token_urlsafe(16)` 保证 token 不可枚举；关闭分享使用 `DELETE` 删行而非置标志，确保旧链接彻底失效。

**依赖：** Phase 3 Task 1、Task 2、Task 4。

---

## Task 2: 评论接口与评论组件

**目标：** 分享页可发表/删除评论，单层扁平按时间正序，权限规则与设计文档 5.4 节一致。

**文件：**
- Modify: `blueprints/shares.py`（新增三个评论接口）
- Modify: `templates/share.html`（渲染评论列表与发表表单）
- Create: `static/js/comments.js`
- Modify: `static/css/pages/share.css`（评论样式）

**步骤：**

- [ ] 评论接口直接复用 `utils/share_access.py` 的 `resolve_share_for_note(conn, note_id)`（在 Task 1 已定义），不在本任务重复实现判定逻辑。三个接口的调用方式统一为：

```python
_share, note, error = resolve_share_for_note(conn, note_id)
if error:
    return fail(error)          # SHARE_NOT_FOUND 或 SHARE_PASSWORD_REQUIRED
```

- [ ] 三个接口：
  - `GET /api/notes/<int:note_id>/comments`：`@api_login_required` + `resolve_share_for_note`；返回 `{"comments": [{id, content, created_at, username, avatar_url, can_delete}]}`，按 `created_at ASC`；`can_delete` = 当前用户是评论作者或笔记作者。
  - `POST /api/notes/<int:note_id>/comments`：同上 + `validate_comment`；`comments_repo.create` + `commit`；返回 `ok({"id": cid}, "评论成功")`。
  - `DELETE /api/comments/<int:comment_id>`：`@api_login_required`；`comments_repo.get` → 不存在返回 `COMMENT_NOT_FOUND`；取评论所属笔记；若当前用户既不是评论作者也不是笔记作者 → `fail("FORBIDDEN", "无权删除该评论")`；否则 `delete` + `commit`，返回 `ok(None, "评论已删除")`。

- [ ] 修改 `templates/share.html` 增加评论区：

```
评论（N）
┌ 评论 ─────────────────────────────────────────┐
│ [头像] @某某 · 09-28 12:10          [删除]     │
│ 评论内容                                       │
└──────────────────────────────────────────────┘
[写下你的评论……………………………]      [发表]   0/500
```

  - 评论项用 `<article>`，作者与时间用 `<header>`；「删除」按钮仅在 `can_delete` 为真时渲染，`aria-label="删除评论"`。
  - 空状态：「还没有人评论，来说点什么」（P3 与 P4 共 4 条空态中的第 4 条）。
  - 发表区：`<label class="sr-only" for="comment-input">评论内容</label>` + `<textarea>` + 实时字数 `n/500` + 「发表」按钮。长度接近上限时字数变 `--color-danger`。

- [ ] 写 `static/js/comments.js`：
  - 初始化时调 `GET /api/notes/<id>/comments` 渲染列表（服务端已渲染首屏，此调用用于删除后局部刷新，避免整页重载）。
  - 「发表」：先做非空与 ≤500 字校验，再 `POST`；成功后清空输入框、重置字数为 `0/500`、刷新列表；失败时保留输入内容并展示 `message`。
  - 「删除」：二次确认（弹窗文案「删除后无法恢复。</br>确定删除这条评论吗？」），确认后 `DELETE /api/comments/<id>`，成功后刷新列表；列表变空时展示空态文案。
  - 评论内容一律用 `textContent` 写入 DOM，**禁止** `innerHTML`（评论不走 Markdown 渲染）。

- [ ] 在 `share.css` 追加评论样式：评论项之间用 `1px solid var(--color-border)` 分隔；头像 32px 圆形；时间用 `--fs-xs` + `--color-text-muted`；输入区用 `--color-surface` + `--radius-md`；`<768px` 下「发表」按钮换到输入框下方并占满宽度。

**验证：**

```bash
# 无有效分享时不可评论
curl -s -b /tmp/b.txt -X POST -H 'Content-Type: application/json' -d '{"content":"你好"}' http://127.0.0.1:5000/api/notes/<未分享笔记id>/comments
```
  - Expected: `{"code":"SHARE_NOT_FOUND","message":"分享链接不存在或已关闭","data":null}`

```bash
# 正常发表 → 列表 → 越权删除 → 合法删除
curl -s -b /tmp/b.txt -X POST -H 'Content-Type: application/json' -d '{"content":"第一条评论"}' http://127.0.0.1:5000/api/notes/<发布id>/comments
curl -s -b /tmp/b.txt http://127.0.0.1:5000/api/notes/<发布id>/comments
curl -s -b /tmp/c.txt -X DELETE http://127.0.0.1:5000/api/comments/<评论id>
curl -s -b /tmp/b.txt -X DELETE http://127.0.0.1:5000/api/comments/<评论id>
```
  - Expected: `{"code":"OK","message":"评论成功","data":{"id":N}}` → 列表含该评论且 `can_delete` 为 `true`（bob 是评论作者）→ 第三个请求（第三个用户 carol）返回 `{"code":"FORBIDDEN","message":"无权删除该评论"}` → `{"code":"OK","message":"评论已删除"}`。

```bash
# 空评论 / 超长 / 不存在的评论
curl -s -b /tmp/b.txt -X POST -H 'Content-Type: application/json' -d '{"content":"   "}' http://127.0.0.1:5000/api/notes/<发布id>/comments
python -c "import json;print(json.dumps({'content':'x'*501}))" > /tmp/c.json
curl -s -b /tmp/b.txt -X POST -H 'Content-Type: application/json' -d @/tmp/c.json http://127.0.0.1:5000/api/notes/<发布id>/comments
curl -s -b /tmp/b.txt -X DELETE http://127.0.0.1:5000/api/comments/99999
```
  - Expected: `INVALID_PARAMS`（「评论内容不能为空」）、`CONTENT_TOO_LONG`（「评论最多 500 字」）、`COMMENT_NOT_FOUND`（「评论不存在」）。

```bash
# 笔记作者可删他人评论
curl -s -b /tmp/b.txt -X POST -H 'Content-Type: application/json' -d '{"content":"bob 的评论"}' http://127.0.0.1:5000/api/notes/<发布id>/comments
curl -s -b /tmp/a.txt -X DELETE http://127.0.0.1:5000/api/comments/<bob的评论id>
```
  - Expected: 第二条返回 `{"code":"OK","message":"评论已删除"}`（alice 是笔记作者）。

- 浏览器手工核对：
  - 分享页评论按时间正序；自己发的评论才显示「删除」（笔记作者对所有评论都显示）。
  - 输入 500 字以上时字数计数变红且提交被拦。
  - 评论内容输入 `<b>粗体</b>` 后发表，列表中原样显示文本 `<b>粗体</b>`（作为纯文本，不加粗、不解析）。
  - 发表评论后不整页刷新，仅评论列表更新；输入框已清空。
  - 无评论时显示「还没有人评论，来说点什么」。
  - 390×844 下评论输入与「发表」按钮为上下布局，无横向溢出。

**安全/边界说明：** 评论不是 Markdown，前端一律用 `textContent` 写入，后端原样存储并按 Jinja2 autoescape 输出，双重防 XSS；删除权限必须同时覆盖「评论作者」与「笔记作者」，其余用户返回 `FORBIDDEN`；评论依附于有效分享，分享关闭后接口统一返回 `SHARE_NOT_FOUND`。

**依赖：** Phase 4 Task 1。

---

## Task 3: 收藏与「我的收藏」tab

**目标：** 详情页与分享页都可收藏/取消收藏；个人主页「我的收藏」列出自己与他人分享的笔记。

**文件：**
- Modify: `blueprints/notes.py`（新增收藏接口）
- Modify: `blueprints/shares.py`（确认分享页传入 `is_collected`）
- Modify: `blueprints/profile.py`（新增 `GET /profile/collections`）
- Create: `templates/profile_collections.html`
- Modify: `templates/note_detail.html`（加入收藏按钮）
- Modify: `static/js/share.js` 或新建 `static/js/collect.js`
- Modify: `static/css/components.css`（`.btn--collect` 与其选中态）

**步骤：**

- [ ] 收藏接口复用 `utils/share_access.py` 的 `resolve_collectable_note(conn, note_id, current_user()["id"])`（在 Task 1 已定义），不在本任务重复实现：

```python
note, error = resolve_collectable_note(conn, note_id, current_user()["id"])
if error:
    return fail(error)          # NOTE_NOT_FOUND 或 SHARE_PASSWORD_REQUIRED
```

- [ ] 接口：
  - `POST /api/notes/<int:note_id>/collect`：`@api_login_required` + `resolve_collectable_note`；`collections_repo.add`；返回 `ok({"collected": True}, "已收藏")`。重复收藏不报错（`INSERT OR IGNORE`），`message` 仍为「已收藏」。
  - `DELETE /api/notes/<int:note_id>/collect`：同鉴权；`collections_repo.remove`；返回 `ok({"collected": False}, "已取消收藏")`。

- [ ] 在 `blueprints/profile.py` 增加 `GET /profile/collections`：`@login_required`；`collections_repo.list_by_user(conn, uid, page, PAGE_SIZE)`；为每篇笔记附 `tags`（`tags_repo.list_for_notes`）、作者名、`status`；传 `notes`、`page`、`total`、`total_pages`；`tab_template` 传 `profile_collections.html`。

- [ ] 写 `templates/profile_collections.html`：

```
┌ 收藏卡片 ────────────────────────────────────┐
│ 标题                        [草稿]  @作者     │
│ 正文摘要两行…              收藏于 09-28 12:40 │
│ [读书][随笔]              [查看] [取消收藏]   │
└──────────────────────────────────────────────┘
分页  上一页 1 2 下一页 · 共 N 条
```

  - 「查看」链接：自己的笔记指向 `/notes/<id>`，他人的指向 `/share/<token>`（模板中按 `note["user_id"] == current_user["id"]` 分支）。
  - 空状态：「还没有收藏任何笔记」（不加主按钮，因为收藏入口不在本页）。
  - 他人笔记若分享已被关闭，仍保留在收藏列表（收藏是用户自己的数据），但「查看」链接会落到 404 页面——这一点在文案上用 `title` 属性提示「该分享可能已关闭」。

- [ ] 修改 `templates/note_detail.html`：在操作行加入收藏按钮（`data-collect` + `data-note-id` + `data-collected="{{ 'true' if is_collected else 'false' }}"`），`aria-pressed` 与 `aria-label` 同步；渲染在 `.paper-sheet` **之外**的操作行内。

- [ ] 写收藏按钮的前端逻辑（放入 `static/js/collect.js`，在 `note_detail.html`、`share.html`、`profile_collections.html` 三处引用）：
  - 点击后按当前 `aria-pressed` 决定调 `POST` 或 `DELETE`；
  - 成功后切换图标填充（`--color-accent`）与文字（「收藏」↔「已收藏」），并同步 `aria-pressed`；
  - 在 `/profile/collections` 页点「取消收藏」后移除该卡片，列表变空时展示空态；
  - 失败时保持原状态并展示 `message`。

- [ ] 在 `components.css` 追加 `.btn--collect`：默认描边态、文字「收藏」；`.btn--collect[aria-pressed="true"]` 时图标填充 `--color-accent`、文字变「已收藏」、底色 `--color-primary-soft`。

**验证：**

```bash
# 收藏自己的笔记
curl -s -b /tmp/a.txt -X POST http://127.0.0.1:5000/api/notes/<自己的发布id>/collect
# 收藏他人已分享的笔记
curl -s -b /tmp/b.txt -X POST http://127.0.0.1:5000/api/notes/<a的发布id>/collect
# 收藏他人未分享的笔记（应失败）
curl -s -b /tmp/b.txt -X POST http://127.0.0.1:5000/api/notes/<a的未分享笔记id>/collect
# 重复收藏
curl -s -b /tmp/b.txt -X POST http://127.0.0.1:5000/api/notes/<a的发布id>/collect
# 取消收藏
curl -s -b /tmp/b.txt -X DELETE http://127.0.0.1:5000/api/notes/<a的发布id>/collect
```
  - Expected: 依次 `{"code":"OK","message":"已收藏","data":{"collected":true}}`；同样 `已收藏`；`{"code":"NOTE_NOT_FOUND","message":"笔记不存在或已被删除","data":null}`；第二次收藏仍返回 `OK`（不产生重复行）；`{"code":"OK","message":"已取消收藏","data":{"collected":false}}`。

```bash
python -c "import sqlite3;c=sqlite3.connect('notes.db');print(c.execute('select user_id,note_id,count(*) from collections group by user_id,note_id having count(*)>1').fetchall())"
```
  - Expected: `[]`（无重复收藏记录）。

- 浏览器手工核对：
  - 详情页收藏按钮：点击后文字变「已收藏」、图标填充变 `--color-accent`、`aria-pressed` 变 `true`；刷新页面后状态保持。
  - 分享页同样可收藏；他人笔记在分享关闭后再点收藏 → 提示「分享链接不存在或已关闭」。
  - `/profile/collections` 同时列出自己与他人的笔记；自己的「查看」进详情页，他人的进分享页。
  - 在收藏页点「取消收藏」→ 卡片消失；全部取消后显示「还没有收藏任何笔记」。
  - 390×844 下收藏卡片操作按钮换行显示，无横向溢出。

**安全/边界说明：** 收藏他人笔记必须同时满足「分享存在」+「笔记已发布未删除」+「密码已解锁」；对他人**未分享**笔记返回 `NOTE_NOT_FOUND` 而非 `FORBIDDEN`，避免泄露该笔记的存在性；`collections` 表的 `UNIQUE(user_id, note_id)` 保证不会重复；`/profile/collections` 只查当前用户数据。

**依赖：** Phase 4 Task 1、Task 2；Phase 3 Task 4；Phase 2 Task 3。

---

## 阶段完成清单

- [x] 三个任务全部完成
- [x] 分享全链路通过：开启 → 未登录 302 → 登录可读 → 设密码 → 解锁 → 密码错误提示 → 关闭失效 → 重新分享新 token → 笔记删除后失效
- [x] 评论全链路通过：无分享不可评论 → 发表 → 列表正序 → 越权删除被拒 → 评论作者删除 → 笔记作者删除他人评论
- [x] 收藏全链路通过：自己笔记可收藏 → 他人已分享可收藏 → 他人未分享返回 `NOTE_NOT_FOUND` → 重复收藏不产生重复行 → 取消收藏
- [x] 设计文档 5.5 节的 `SHARE_NOT_FOUND`、`SHARE_PASSWORD_REQUIRED`、`SHARE_PASSWORD_INVALID`、`NOTE_NOT_PUBLISHED`、`COMMENT_NOT_FOUND` 全部实现
- [x] `resolve_share` 是唯一分享有效性判定点（`grep` 只匹配 `utils/share_access.py` 与 `utils/responses.py`）
- [x] `.paper-sheet` 恰好出现在三处：写笔记、详情、分享
- [x] 评论内容以纯文本渲染（输入 `<b>x</b>` 页面输出 `&lt;b&gt;x&lt;/b&gt;`）
- [x] 四条空状态文案全部实现且文案与设计文档 8.5 节一致（**静态检查替代**：读模板文案）
- [x] 1440×900 与 390×844 下分享页、分享弹窗、收藏页无溢出、无重叠（**静态检查替代**：读 `share.css` / `profile.css` 的 media query，未做真机截图）
- [x] 仅用键盘可完成分享弹窗操作、解锁、发表评论、收藏（**静态检查替代**：核对原生控件 + `:focus-visible` + 弹窗焦点管理代码）
- [x] 为下一阶段做好准备（全站功能就绪，仅剩首页、关于页与样式收尾）

## 验证记录（主智能体独立复核，2026-09-28）

复核方式：`app.test_client()` 全 HTTP 栈 + 5057 端口真实 curl 冒烟双通道独立重跑，另加 Node 桩化对 `api.js` 做行为级断言。

### 功能用例（全部与 Expected 一致）

| 组 | 覆盖 | 结果 |
|---|---|---|
| 分享 | 草稿分享 → `NOTE_NOT_PUBLISHED`；开启分享 → token/url/`has_password:false`；未登录 → 302 带 `next`；登录可读 200 且含正文与 `<h1>`；`.paper-sheet` 1 处 | 通过 |
| 密码 | 设密码后 **token 不变**、`has_password:true`；未解锁 → 302 到 `/unlock`；解锁页**不含正文**；错误密码 → `SHARE_PASSWORD_INVALID`；正确 → `已解锁` + `redirect`；解锁后可读；密码 <8 位 → 「分享密码长度需为 8-64 位」 | 通过 |
| 失效 | 关闭分享 → 旧链接 404；重新分享 → 新 token ≠ 旧；**旧 token 保持 404**；笔记删除后分享 404；`/api/shares/<不存在的 token>/verify` → `SHARE_NOT_FOUND` | 通过 |
| 评论 | 未分享笔记 → `SHARE_NOT_FOUND`；发表成功；列表字段 `[avatar_url, can_delete, content, created_at, id, username]` 且按时间正序；第三方删除 → `FORBIDDEN`「无权删除该评论」；评论作者删除 → `评论已删除`；笔记作者删他人评论 → `评论已删除`；空评论 → `INVALID_PARAMS`；501 字 → `CONTENT_TOO_LONG`「评论最多 500 字」；不存在评论 → `COMMENT_NOT_FOUND` | 通过 |
| 评论纯文本 | 存储字面量 `<b>粗体</b> 纯文本测试`；分享页输出 `&lt;b&gt;粗体&lt;/b&gt;`，未转义 `<b>` **0 命中** | 通过 |
| 收藏 | 自己笔记 `已收藏`；他人已分享 `已收藏`；他人未分享 → `NOTE_NOT_FOUND`（不泄露存在性）；重复收藏后 DB 仅 1 行；取消收藏 `已取消收藏`；alice 收藏页链接指向 `/notes/<id>`、bob 收藏页指向 `/share/<token>` | 通过 |
| 密码存储 | `shares.password_hash` 前缀 `scrypt:`、长度 162、与明文不相等；token 长度 22 | 通过 |
| 真实 HTTP 冒烟 | 未登录 302 → bob 200 且含中文正文 → 发表中文评论 → 评论列表含 `('bob','真实 HTTP 中文评论',True)` → 收藏 → 收藏页含 `href="/share/<token>"` → 关闭分享 → 旧链接 404 → 收藏页仍保留该笔记；**无 JSON 头的写请求被守卫拦为 400「请求格式不正确」**；分享页内联可执行脚本 0 | 通过 |

### 复核中发现的真实缺陷并已修复（Phase 3 遗留）

`static/js/api.js` 的 `request()` 只返回 `payload.data`，而删除/恢复/彻底删除接口成功时 `data` 为 `null`，被 `notes-list.js` 的 `if (!res)` 误判为失败 —— 表现为浏览器里删除笔记后卡片不消失、无成功提示（服务端其实已删除）。这是**真实功能缺陷**，已在本次复核中修复：

1. `api.js` 收敛为**单一传输层** `requestFull()`，`request()` 改为在其之上做「返回 data + 失败弹提示」的薄封装，消除了 Phase 4 引入的 40 行重复代码。
2. `request()` 通过模块内 `redirectingToLogin` 标记区分 401 跳转与网络异常，**401 不再误弹「网络异常」**。
3. `notes-list.js` 改用 `requestFull()` 并按 `res.code === "OK"` 判定成功，不再依赖 `data` 是否为真值。

修复后新增 **15 项 Node 桩化行为断言**（`static/js/api.js` 的 401 跳转、不误报、非 OK 文案透出、网络异常提示、`body:{}` 必带 `Content-Type: application/json`、`form` 带 `X-Requested-With` 且不带 JSON 头、`preview()` 返回值等）**全部通过**。

### 已知可接受事项

- **分享弹窗初始态**：详情页/编辑页未向模板传「是否已存在分享」，因此弹窗初始恒为「填写密码 → 生成链接」，仅在生成后显示只读链接与「关闭分享」。符合设计文档 8.5 的描述，如需页面加载即显示已有分享，属 Phase 5 可选的增强。
- 阶段文件 Task 3 浏览器清单里「分享关闭后再点收藏 → 提示分享链接不存在」与同任务安全说明要求的 `NOTE_NOT_FOUND` 不一致；实现按安全说明执行（避免泄露存在性），提示为「笔记不存在或已被删除」。

**本阶段未使用 Git**（用户明确选择不初始化仓库），因此不存在提交 SHA。

**本阶段遗留：** 弹窗焦点锁定/Esc 归还、剪贴板降级文案、字数转红、收藏后卡片移除与空态、390×844 断点、纯键盘操作均为静态检查替代，未做真机浏览器验证；需在 Phase 5 逐项真机核对。
