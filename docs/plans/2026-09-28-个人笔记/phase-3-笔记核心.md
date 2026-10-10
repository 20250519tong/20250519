# Phase 3：笔记核心

**目标：** Markdown 渲染与预览、笔记增删改查、草稿与发布、写笔记双栏编辑器、详情页与编辑页、我的笔记列表（搜索 + 标签筛选 + 分页）、回收站。
**前置条件：** Phase 2 完成（`current_user()` / `login_required` / `api_login_required` / `profile.html` 壳与 tab 导航就绪）。
**交付物：** 从「写笔记」到「回收站恢复」的完整闭环；本阶段结束后，笔记功能可独立演示。

**本阶段实现的界面决策：** `.paper-sheet` 羊皮纸签名元素在写笔记页与详情页的落地（8.4）、双栏编辑器与防抖 300ms 预览（8.2、8.5）、标签 chip 组件（8.5）、笔记卡片与状态徽标（8.5）、空状态四条文案的前三条（8.5）、二次确认弹窗（删除 / 彻底删除）（8.5）、分页组件（8.5）、搜索无结果「清空筛选」（8.5）、断点 1024/768 在编辑器上的行为（8.3）。

---

## Task 1: Markdown 渲染器与预览接口

**目标：** 提供唯一的 Markdown → 安全 HTML 实现，并暴露预览接口给编辑器。

**文件：**
- Create: `utils/markdown_renderer.py`
- Create: `blueprints/markdown_api.py`
- Modify: `app.py`（在 `create_app()` 内注册 `markdown_api` 蓝图）
- Modify: `requirements.txt`（已在 Phase 1 写入 `Markdown==3.6` 与 `bleach==6.1.0`，此处确认安装成功即可）

**步骤：**

- [ ] 写 `utils/markdown_renderer.py`：

```python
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
```

- [ ] 写 `blueprints/markdown_api.py`：

```python
from flask import Blueprint, request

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
    if len(content) > 50000:
        return fail("CONTENT_TOO_LONG", "正文最多 50000 字")
    return ok({"html": render(content)})
```

- [ ] 在 `app.py` 的 `create_app()` 内注册 `markdown_api` 蓝图。

**验证：**

```bash
python -c "
from utils.markdown_renderer import render
print(render('## 标题'))
print(render('[链接](https://example.com)'))
print(render('[坏链接](javascript:alert(1))'))
print(render('<script>alert(1)</script>'))
print(render('<img src=x onerror=alert(1)>'))
print(render('\`\`\`python\nprint(1)\n\`\`\`')[:60])
print(render('| a | b |\n|---|---|\n| 1 | 2 |')[:40])
"
```
  - Expected（关键点）：`## 标题` → `<h2>标题</h2>`；正常链接保留 `href` 且带 `rel="noopener noreferrer"`；`javascript:` 链接的 `href` 被剥离；后两项输出中不含 `<script`、不含 `<img`、不含 `onerror`；代码块含 `<pre><code`；表格含 `<table`。

```bash
# 未登录
curl -s -X POST -H 'Content-Type: application/json' -d '{"content":"# 标题"}' http://127.0.0.1:5000/api/markdown/preview
# 已登录（用 Phase 2 的 /tmp/a.txt）
curl -s -b /tmp/a.txt -X POST -H 'Content-Type: application/json' -d '{"content":"# 标题"}' http://127.0.0.1:5000/api/markdown/preview
```
  - Expected: 第一条 `{"code":"UNAUTHORIZED","message":"请先登录","data":null}`；第二条 `{"code":"OK","message":"操作成功","data":{"html":"<h1>标题</h1>"}}`

**安全/边界说明：** 本模块是全站唯一允许调用 `bleach` 的地方；白名单不含 `img`，因此 Markdown 里的图片语法会退化为文本（符合设计文档非目标「笔记正文内上传图片」）；`href` 协议白名单阻断 `javascript:` / `data:`；`strip=True` 让被剥离的标签留下纯文本而非整段消失。模板中只有本模块的输出可以使用 `|safe`。

**依赖：** Phase 1 Task 1、Task 3；Phase 2 Task 1。

---

## Task 2: 笔记增删改查接口

**目标：** 实现全部笔记写接口与错误码，权限校验逐一到位。

**文件：**
- Create: `blueprints/notes.py`
- Modify: `app.py`（在 `create_app()` 内注册蓝图）

**步骤：**

- [ ] 写 `blueprints/notes.py` 的公共辅助与接口：

```python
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
```

  - `POST /api/notes` → `notes_repo.create` + `tags_repo.replace_note_tags` + `commit`，返回 `ok({"id": note_id}, "已保存草稿" if status=='draft' else "发布成功")`。
  - `GET /api/notes/<int:note_id>` → `_owned_note`，返回笔记字段与标签数组。
  - `PUT /api/notes/<int:note_id>` → `_owned_note`（不含回收站中的笔记，回收站笔记返回 `NOTE_NOT_FOUND`）→ `notes_repo.update` → 重建标签 → `commit`。
  - `DELETE /api/notes/<int:note_id>` → `_owned_note`（含回收站：回收站内重复删除返回 `NOTE_NOT_FOUND`，用 `include_deleted=False`）→ `notes_repo.soft_delete(conn, note_id, now_iso())` → `commit`，返回 `ok(None, "已移入回收站")`。
  - `POST /api/notes/<int:note_id>/restore` → `notes_repo.get(conn, note_id, include_deleted=True)`；若不存在或不属于当前用户返回对应错误；若 `deleted_at` 为空返回 `fail("INVALID_PARAMS", "该笔记不在回收站中")`；否则 `restore` + `commit`，返回 `ok(None, "已恢复")`。
  - `DELETE /api/notes/<int:note_id>/force` → 仅允许对回收站中的笔记执行；`hard_delete` + `commit`，返回 `ok(None, "已彻底删除")`。

- [ ] 页面路由（同一蓝图）：
  - `GET /notes/new`：`@login_required`，渲染 `notes_new.html`。
  - `GET /notes/<int:note_id>`：`@login_required`，`_owned_note` 失败时非作者渲染 404 页面、作者访问回收站笔记也渲染 404 页面；成功时把 `rendered = markdown_renderer.render(note["content"])`、`tags`、`is_collected` 传给 `note_detail.html`。
  - `GET /notes/<int:note_id>/edit`：`@login_required` + `_owned_note`，渲染 `note_edit.html`。

**验证：**（`/tmp/a.txt` 为 alice 的会话；先注册 bob 并保存其会话到 `/tmp/b.txt`）

```bash
# 新建草稿
curl -s -b /tmp/a.txt -X POST -H 'Content-Type: application/json' -d '{"title":"我的第一篇","content":"# 你好\n\n正文","tags":["读书","随笔"],"status":"draft"}' http://127.0.0.1:5000/api/notes
# 用返回的 id=1 继续
curl -s -b /tmp/a.txt http://127.0.0.1:5000/api/notes/1
curl -s -b /tmp/a.txt -X POST -H 'Content-Type: application/json' -d '{"title":"我的第一篇","content":"# 你好\n\n正文","tags":["读书"],"status":"published"}' http://127.0.0.1:5000/api/notes
```
  - Expected: 第一条 `{"code":"OK","message":"已保存草稿","data":{"id":1}}`；第二条返回 `title`/`content`/`status`/`tags` 与 `["读书","随笔"]`；第三条 `message` = `发布成功`。

```bash
# 权限与存在性
curl -s -b /tmp/b.txt http://127.0.0.1:5000/api/notes/1
curl -s -b /tmp/a.txt http://127.0.0.1:5000/api/notes/99999
curl -s -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:5000/api/notes
```
  - Expected: 依次 `FORBIDDEN`（「无权操作该笔记」）、`NOTE_NOT_FOUND`、`UNAUTHORIZED`。

```bash
# 长度与标签上限
python -c "import json;print(json.dumps({'title':'t','content':'x'*50001,'tags':[],'status':'draft'}))" > /tmp/long.json
curl -s -b /tmp/a.txt -X POST -H 'Content-Type: application/json' -d @/tmp/long.json http://127.0.0.1:5000/api/notes
curl -s -b /tmp/a.txt -X POST -H 'Content-Type: application/json' -d '{"title":"t","content":"c","tags":["a","b","c","d","e","f"],"status":"draft"}' http://127.0.0.1:5000/api/notes
```
  - Expected: `CONTENT_TOO_LONG`（「正文最多 50000 字」）、`TAG_LIMIT_EXCEEDED`（「标签最多添加 5 个」）。

```bash
# 空标题落库为「无标题笔记」
curl -s -b /tmp/a.txt -X POST -H 'Content-Type: application/json' -d '{"title":"   ","content":"c","tags":[],"status":"draft"}' http://127.0.0.1:5000/api/notes
curl -s -b /tmp/a.txt http://127.0.0.1:5000/api/notes/<上一步返回的 id>
```
  - Expected: `title` = `无标题笔记`，且接口返回 `code` 为 `OK`（不报错）。

```bash
# 删除 → 回收站中重复删除 → 恢复 → 彻底删除
curl -s -b /tmp/a.txt -X DELETE http://127.0.0.1:5000/api/notes/1
curl -s -b /tmp/a.txt -X DELETE http://127.0.0.1:5000/api/notes/1
curl -s -b /tmp/a.txt http://127.0.0.1:5000/api/notes/1
curl -s -b /tmp/a.txt -X POST http://127.0.0.1:5000/api/notes/1/restore
curl -s -b /tmp/a.txt -X DELETE http://127.0.0.1:5000/api/notes/1
curl -s -b /tmp/a.txt -X DELETE http://127.0.0.1:5000/api/notes/1/force
curl -s -b /tmp/a.txt -X POST http://127.0.0.1:5000/api/notes/1/restore
```
  - Expected: `已移入回收站` → `NOTE_NOT_FOUND` → `NOTE_NOT_FOUND` → `已恢复` → `已移入回收站` → `已彻底删除` → `NOTE_NOT_FOUND`。

**安全/边界说明：** `_owned_note` 是全站唯一的笔记归属校验点，所有笔记接口必须经过它；非作者返回 `FORBIDDEN` 而非 404（按设计文档 5.4 节）；`hard_delete` 清理标签关联、评论、收藏、分享；事务由蓝图 `commit` 收口，任一步失败不提交。

**依赖：** Phase 1 Task 5；Phase 2 Task 1。

---

## Task 3: 写笔记页（双栏编辑器 + 羊皮纸）

**目标：** `/notes/new` 可写标题、正文、标签，右侧实时预览，可存草稿或发布，离开页面前有未保存提醒。

**文件：**
- Create: `templates/notes_new.html`
- Create: `static/js/note-editor.js`
- Create: `static/css/pages/editor.css`
- Modify: `static/css/components.css`（追加 `.paper-sheet`、`.chip`、`.editor__*`）

**步骤：**

- [ ] 在 `components.css` 追加 `.paper-sheet`（签名元素，设计文档 8.4）：

```css
.paper-sheet {
  background-color: var(--color-parchment);
  background-image: url("../img/paper.jpg");
  background-size: cover;
  background-blend-mode: multiply;
  border: var(--border-sheet);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-sheet);
  padding: var(--space-6) var(--space-12);
}
@media (max-width: 767px) {
  .paper-sheet { padding: var(--space-4); }
}
```

  - 同时追加 `.chip`（默认描边态；`.chip--active` 为 `--color-primary-soft` 底 + `--color-primary` 文字）、`.chip__remove`。
  - `.paper-sheet` 只允许出现在写笔记、详情、分享三处正文容器，不得用于导航、卡片或页面背景（Phase 5 会核对此约束）。

- [ ] 写 `templates/notes_new.html`：

```
┌───────────────────────────────────────────────────────────────┐
│ [标题输入：大号衬线、无边框，placeholder「请输入标题」]          │
│ 标签：[读书 ×][+ 添加]        [存草稿] [发布]                   │
├──────────────────────────────┬────────────────────────────────┤
│ Markdown 原文 (.paper-sheet) │ 预览 (.paper-sheet)             │
│ textarea 等宽字体             │ 渲染后 HTML                     │
└──────────────────────────────┴────────────────────────────────┘
```

  - 语义：`<form>` + `<label class="sr-only" for="note-title">标题</label>`；正文 `<textarea id="note-content">` 同样配 label；预览区 `role="region" aria-live="polite" aria-label="Markdown 预览"`。
  - 标签输入：文本框 + 回车添加，渲染为 `.chip`，每项带删除按钮（`aria-label="移除标签 读书"`）；超过 5 个时阻止添加并提示「标签最多添加 5 个」。
  - 两个提交按钮：`data-action="draft"` 与 `data-action="publish"`。

- [ ] 写 `static/js/note-editor.js`：

```js
const DEBOUNCE_MS = 300;
let timer = null;
let dirty = false;

function schedulePreview() {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    const html = await api.preview(contentEl.value);   // 内部调 /api/markdown/preview
    if (html !== null) previewEl.innerHTML = html;
  }, DEBOUNCE_MS);
}
```

  - 预览请求失败时预览区显示「预览暂时不可用」，**保留 textarea 原文**。
  - 标题或正文变化即 `dirty = true`；两个提交按钮成功后 `dirty = false` 再跳转 `/notes/<id>`。
  - `window.addEventListener("beforeunload", e => { if (dirty) { e.preventDefault(); e.returnValue = ""; } })`。
  - 提交中把当前按钮置为 loading（`disabled` + 内联 spinner），防重复提交；失败时恢复可用并保留输入。
  - `/api/markdown/preview` 的 401 由 `api.request` 统一处理跳登录，此处不额外处理。

- [ ] 写 `static/css/pages/editor.css`：桌面 `display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-4);`；标题输入 `font-family: var(--font-serif); font-size: var(--fs-h1); border: none; background: transparent;`（聚焦时仅底部描边变化，保持 `focus-visible` 轮廓）；`textarea` 用 `var(--font-mono)`、`min-height: 60vh`、`resize: vertical`。`<768px` 下：双栏改为「编辑 / 预览」分段切换（两个 `role="tab"` 按钮 + `hidden` 属性切换），标题字号降到 30px。

**验证：**

```bash
python app.py
```
  - 浏览器打开 `http://127.0.0.1:5000/notes/new`（已登录），Expected：
    - 标题框、标签区、双栏正文区可见；左右两栏均有羊皮纸底纹与暖色描边。
    - 在左侧输入 `## 二级标题`，约 300ms 后右侧出现 `<h2>二级标题</h2>` 对应渲染效果（打开 DevTools Network，确认 `/api/markdown/preview` 请求被合并、不是每次按键都发）。
    - 输入 `<script>alert(1)</script>`，右侧显示为纯文本，**不弹窗**；DevTools Elements 中该处无 `<script>` 节点。
    - 输入 `<img src=x onerror=alert(1)>`，无弹窗、无 `<img>` 节点。
    - 点「存草稿」→ 跳转到详情页，Toast 显示「已保存草稿」；重复快速点击按钮，只发出一次请求且按钮处于禁用态。
    - 修改内容后点浏览器刷新，弹出离开确认。
    - 390×844 下出现「编辑 / 预览」两个切换按钮，切到预览时 textarea 隐藏，页面无横向滚动条。
    - 键盘 Tab 依次可达：标题 → 标签输入 → 存草稿 → 发布，焦点轮廓始终可见。
    - 检查 `.paper-sheet` 只出现在正文两栏，标题区与标签区无纸张底纹。

**安全/边界说明：** 预览区的 `innerHTML` 只能用服务端返回的已过滤 HTML，禁止在前端自行拼接 Markdown；`<script>` 无法注入是因为服务端白名单已剥离，前端不得为方便而放宽。

**依赖：** Phase 3 Task 1、Task 2。

---

## Task 4: 笔记详情页与编辑页

**目标：** 详情页展示渲染后的正文、元信息与操作入口；编辑页复用编辑器组件并支持保存状态变更。

**文件：**
- Create: `templates/note_detail.html`、`templates/note_edit.html`
- Create: `static/css/pages/note.css`
- Modify: `static/js/note-editor.js`（支持 `data-note-id` 存在时走 `PUT /api/notes/<id>`）

**步骤：**

- [ ] 写 `templates/note_detail.html`：

```
┌── .paper-sheet ──────────────────────────────────────────────┐
│ 标题（衬线、主色、var(--fs-h1)）                              │
│ [草稿] 标签：读书 / 随笔   创建 2026-09-28 12:04 · 更新 12:31  │
│ ──────────────────────────────────────────────────────────── │
│ {{ rendered|safe }}                                          │
└──────────────────────────────────────────────────────────────┘
[编辑] [分享] [删除]        （收藏按钮由 Phase 4 Task 3 加入）
```

  - 正文渲染块**必须**写成 `{{ rendered|safe }}`，其中 `rendered` 只来自 `markdown_renderer.render()`；这是全站唯一允许 `|safe` 的位置（Phase 5 会核对）。
  - 正文容器加 `.prose` 类：`font-family: var(--font-serif); font-size: var(--fs-prose); line-height: 1.9;`，并为 `h1-h6 / ul / ol / blockquote / pre / code / table / a` 定义样式（`pre` 浅底 + 横向滚动；`blockquote` 左侧 4px 主色描边）。
  - 状态徽标：`draft` → 文字「草稿」，`published` → 「已发布」；用 `.badge` 与 `.badge--draft` / `.badge--published`。
  - 未预期情况：草稿在详情页不显示「分享」按钮（分享由 P4 在 `status == 'published'` 时渲染）。

- [ ] 写 `templates/note_edit.html`：与 `notes_new.html` 结构相同，差异为
  - 表单根元素带 `data-note-id="{{ note.id }}"`；
  - 标题与正文预填 `note.title` / `note.content`（用 `{{ note.content }}` 文本插值，**不得**用 `|safe`，textarea 内需要转义）；
  - 标签 chip 预渲染已有标签；
  - 按钮文案：「保存草稿」「保存并发布」（若当前已是 `published`，第二个按钮文案为「保存」）；额外提供「查看详情」链接。

- [ ] 修改 `static/js/note-editor.js`：读取根元素的 `data-note-id`；存在时提交到 `PUT /api/notes/<id>`，否则 `POST /api/notes`；把根元素的 `data-status` 作为当前状态，用于决定按钮文案与提交时的 `status` 值。

- [ ] 写 `static/css/pages/note.css`：标题与元信息排版、`.prose` 全部标签样式、`.badge` 两态、详情页操作按钮行（`<768px` 换行且按钮不换行截断）、`h1-h6` 使用 `var(--font-serif)` 与递减字号。

**验证：**

```bash
python app.py
```
  - 浏览器（已登录）：
    - 打开 `/notes/<id>`（`published` 笔记），Expected：标题为衬线主色；状态显示「已发布」；标签以 `.chip` 展示；正文在羊皮纸容器内且排版正确（标题层级、列表、引用左侧竖线、代码块可横向滚动、表格有边框）。
    - 正文中含 `<script>alert(1)</script>` 的笔记，页面不弹窗，Elements 中无 `<script>` 节点。
    - 打开 `/notes/<id>/edit`，标题与正文已预填；把正文改为 `**加粗**` 后点「保存并发布」→ 跳详情，页面显示加粗效果与更新后的时间。
    - 直接访问他人笔记 `/notes/<他人id>`：返回 404 页面（非空白页）。
    - 访问自己回收站中的笔记 `/notes/<回收站id>`：同样返回 404 页面。
    - 390×844 下详情页无横向溢出，操作按钮换行显示完整。
    - 键盘：从「编辑」到「分享」到「删除」可依次 Tab 到达。

**验证（接口层面确认编辑走 PUT）：**

```bash
curl -s -b /tmp/a.txt -X PUT -H 'Content-Type: application/json' -d '{"title":"改过的标题","content":"正文","tags":[],"status":"published"}' http://127.0.0.1:5000/api/notes/<id>
```
  - Expected: `{"code":"OK","message":"发布成功",...}`，随后 `GET /api/notes/<id>` 的 `title` 为「改过的标题」。

**安全/边界说明：** textarea 内使用普通插值（Jinja2 autoescape）；`|safe` 仅用于已过滤的 `rendered`；详情页与编辑页都必须经 `_owned_note` 校验；不要把原始 Markdown 直接插入 HTML 后再渲染。

**依赖：** Phase 3 Task 3。

---

## Task 5: 我的笔记列表与回收站

**目标：** 个人主页补齐「我的笔记」与「回收站」两个 tab：搜索、标签筛选、分页、空状态、二次确认删除与恢复。

**文件：**
- Create: `templates/profile_notes.html`、`templates/profile_trash.html`
- Create: `static/js/notes-list.js`
- Modify: `blueprints/profile.py`（新增 `GET /profile/notes` 与 `GET /profile/trash`）
- Modify: `static/css/components.css`（追加 `.note-card`、`.pagination`、`.modal` 完整样式）
- Modify: `static/css/pages/profile.css`（追加列表页样式）

**步骤：**

- [ ] 在 `blueprints/profile.py` 增加：
  - `GET /profile/notes`：`@login_required`；读 `q`、`tag`（tag 为标签 id，空表示全部）、`page`（默认 1，非法或 <1 归 1）；调用 `notes_repo.list_by_user` 与 `tags_repo.list_by_user(conn, uid, only_used=True)`；把 `notes`、`tag_list`、`current_tag`、`q`、`page`、`total`、`total_pages = max(1, ceil(total / PAGE_SIZE))` 传给模板；每篇笔记附 `tags`（用 `tags_repo.list_for_notes` 一次取全）与两行摘要（`note["content"][:120]`，渲染前为纯文本，模板中直接插值）。
  - `GET /profile/trash`：`@login_required`；调用 `notes_repo.list_deleted`，同样附标签，传给 `profile_trash.html`。
  - 两个路由都用 `tab_template` 传对应的局部模板名，复用 `profile.html` 壳。

- [ ] 写 `templates/profile_notes.html`：

```
[搜索框………………]  标签：[全部][读书][随笔]        （当前项 .chip--active）
┌ 笔记卡片 ────────────────────────────────────┐
│ 标题                        [草稿]  09-28 12:04 │
│ 正文摘要两行…                                  │
│ [读书][随笔]                     [编辑] [删除] │
└──────────────────────────────────────────────┘
分页  上一页 1 2 3 下一页 · 共 N 条
```

  - 搜索与标签筛选用 `GET` 表单提交（服务端渲染），新搜索自动把 `page` 重置为 1；标签链接为 `<a href="/profile/notes?tag=<id>&q=<当前q>">`。
  - 状态徽标复用 `.badge` 两态。
  - 空状态分两种：**无任何笔记** → 「还没有笔记，写下第一条吧」+ 主按钮「写笔记」（链接 `/notes/new`）；**有筛选条件但无结果** → 「没有找到匹配的笔记」+ 「清空筛选」链接（指向 `/profile/notes`）。两种文案不可混用。
  - 分页：仅在 `total_pages > 1` 时渲染；第一页时「上一页」为 `aria-disabled="true"` 且不可点击。

- [ ] 写 `templates/profile_trash.html`：卡片展示标题、删除时间、标签；操作按钮为「恢复」与「彻底删除」；空状态「回收站是空的」。恢复与彻底删除均为接口调用，不走整页表单。

- [ ] 写 `static/js/notes-list.js`：
  - 「删除」：弹出二次确认（`.modal`），标题「删除笔记」，正文「笔记将移入回收站，可以随时恢复。」，主按钮为危险色；确认后 `DELETE /api/notes/<id>`，成功后移除该卡片（列表变空时展示对应空状态）并 Toast 提示。
  - 「恢复」：`POST /api/notes/<id>/restore`，成功后从回收站列表移除该卡片。
  - 「彻底删除」：二次确认正文必须包含「**不可恢复**」字样，主按钮为危险色；确认后 `DELETE /api/notes/<id>/force`。
  - 弹窗行为：打开时焦点移入主按钮，焦点锁定在弹窗内，Esc 关闭并把焦点归还触发按钮；`role="dialog"` + `aria-modal="true"` + `aria-labelledby`。

- [ ] 在 `components.css` 追加：
  - `.note-card`：`--color-surface` 底、`--radius-md`、`1px solid var(--color-border)`；`:hover` 时 `transform: translateY(-2px)` 并用 `var(--dur-fast)` 过渡；`prefers-reduced-motion` 下不位移。
  - `.pagination`：当前页高亮为 `--color-primary-soft`；禁用项 `aria-disabled="true"` 且不可聚焦。
  - `.modal` 完整样式：遮罩 `rgba(61,54,48,.4)`、对话框 `--color-surface` + `--radius-md`、按钮区右对齐。

**验证：**

```bash
python app.py
```
  - 浏览器（已登录，先造 12 篇以上笔记），Expected：
    - `/profile/notes` 显示 10 张卡片与分页；第 1 页「上一页」不可点；点击第 2 页显示剩余笔记。
    - 搜索正文里出现的词 → 只显示匹配的笔记；搜索不存在的词 → 显示「没有找到匹配的笔记」与「清空筛选」链接，点击后回到完整列表。
    - 点击标签 chip → 只显示带该标签的笔记，且 chip 呈选中态；同时在搜索框输入词 → 两个条件同时生效。
    - 新账号进入 `/profile/notes` → 显示「还没有笔记，写下第一条吧」与「写笔记」按钮。
    - 点「删除」→ 弹窗文案为「笔记将移入回收站，可以随时恢复。」；点取消不发送请求；点确认后卡片消失并 Toast 提示。
    - `/profile/trash` 显示被删笔记；点「彻底删除」→ 弹窗文案含「不可恢复」；确认后该笔记消失且再搜索不到。
    - 点「恢复」→ 笔记回到 `/profile/notes`，且状态与删除前一致。
    - 键盘：打开弹窗后连续按 Tab 焦点不逃出弹窗；按 Esc 关闭且焦点回到原按钮。
    - 390×844 下卡片操作按钮换行显示，不出现横向滚动条；搜索框与标签区可用。
    - 系统开启「减弱动态效果」后，卡片 hover 不再位移。

```bash
# 接口层确认软删不影响其他用户可见性（bob 无权限）
curl -s -b /tmp/b.txt -X DELETE http://127.0.0.1:5000/api/notes/1
```
  - Expected: `{"code":"FORBIDDEN","message":"无权操作该笔记","data":null}`

**安全/边界说明：** 列表页只查当前用户数据（`user_id` 来自会话，绝不接受 URL 参数指定的用户 id）；`tag` 与 `page` 参数必须做类型与范围校验，非法时回退到全量与第 1 页而不是报错；搜索结果中的摘要为纯文本插值，不得渲染为 HTML。

**依赖：** Phase 3 Task 2、Task 4；Phase 2 Task 3。

---

## 阶段完成清单

- [x] 五个任务全部完成
- [x] 从 `/notes/new` 写笔记 → 存草稿 → 详情 → 编辑 → 发布 → 删除 → 回收站 → 恢复 → 彻底删除，全链路可用
- [x] Markdown 白名单验证脚本输出与预期一致（`script` / `img` / `style` / `javascript:` / `data:` 均被剥离）
- [x] 预览接口在未登录时返回 401，已登录时返回过滤后 HTML
- [x] `NOTE_NOT_FOUND`、`FORBIDDEN`、`CONTENT_TOO_LONG`、`TAG_LIMIT_EXCEEDED`、`INVALID_PARAMS` 五类错误均已按设计文档 5.5 节文案返回
- [x] `.paper-sheet` 仅出现在写笔记、详情两处正文容器（分享页在 P4 补）
- [x] 列表页搜索、标签筛选、分页、两种空状态、二次确认删除与恢复全部通过（二次确认弹窗为**静态检查替代**）
- [x] 1440×900 与 390×844 下 `/profile/notes`、`/notes/new`、`/notes/<id>` 无溢出、无重叠（**静态检查替代**：核对 `editor.css` 的 `<768px` 分段切换规则与 `profile.css` 的单列规则，未做真机截图）
- [x] 模板中 `|safe` 仅出现在 `note_detail.html` 的 `rendered` 处（`grep -rn "|safe" templates/` 恰好 1 处）
- [x] 为下一阶段做好准备（渲染器、详情页壳、笔记接口、列表页壳就绪）

## 验证记录（主智能体独立复核，2026-09-28）

复核方式：在 5055 端口起无 reloader 服务 + `app.test_client()` 双通道独立重跑；HTML 断言改用 Python 精确计数（不用 `grep -c`，后者计行数会误判）。

| 验证项 | 结果 |
|---|---|
| Markdown 渲染器 9 个用例 | `## 标题`→`<h2>`；外链带 `rel="noopener noreferrer"`；`javascript:` 与 `data:` 的 href 被剥离；`<script>`/`<img>`/`<style>` 标签被 strip，危险标记 0 命中 |
| 预览接口 | 未登录 401「请先登录」；已登录返回 `<h1>标题</h1>` |
| 详情页渲染 | `<h1>/<h2>/<ul>/<ol>/<li>/<blockquote>/<pre><code>/<strong>/<em>/<table>/<th>/<hr>` 与带 `rel` 外链各 1 处，`badge--published` 1 处 |
| **XSS 精确断言（详情页 + 预览接口）** | `<script>alert`、`<img`、`onerror`、`javascript:`、`<style` **全部 0 命中**；页面内联可执行脚本（无 `src` 的 `<script>`）数量为 **0**（页面出现的 3 处 `<script ` 全是 `api.js`/`nav.js`/`notes-list.js` 的合法 `src` 标签） |
| 编辑页预填 | 正文以 `&lt;script&gt;` 转义预填，未转义 `<script>alert` 0 处，`|safe` 不存在 |
| 笔记 CRUD 错误码 | `FORBIDDEN`(403) / `NOTE_NOT_FOUND`(404) / `UNAUTHORIZED`(401) / `CONTENT_TOO_LONG`(400「正文最多 50000 字」) / `TAG_LIMIT_EXCEEDED`(400「标签最多添加 5 个」) 全部与 Expected 一致 |
| 空标题 | 落库为「无标题笔记」（直查 DB 确认） |
| 回收站全流程 | 删除→列表移除→trash 页出现→详情/编辑页 404→重复删除 `NOTE_NOT_FOUND`→保存已删笔记 `NOTE_NOT_FOUND`→恢复「已恢复」→详情页 200→对未删除笔记调 restore `INVALID_PARAMS`→对未删除笔记调 force `INVALID_PARAMS`→彻底删除「已彻底删除」 |
| 级联清理 | `note_tags` 孤儿行 **0**；`comments`/`collections`/`shares` 无残留 |
| 分页 | 第 1 页 10 张卡片、第 2 页 7 张，合计 17 条；`page=abc` 与 `page=0` 均回退第 1 页 |
| 搜索与标签 | 无结果时「没有找到匹配的笔记」+「清空筛选」；`tag=1` 筛选生效 |
| 空状态 | bob 的列表页显示「还没有笔记，写下第一条吧」 |
| `.paper-sheet` | `/notes/new` 2 处、详情页 1 处；未出现在导航/卡片/页面背景 |
| 边界 | 蓝图无 SQL、无 `jsonify`；`bleach` 仅 `utils/markdown_renderer.py`；`|safe` 仅 1 处 |

### 复核中发现并澄清的一个疑点（非缺陷）

用 `test_client.delete(url)` 不带 `content_type="application/json"` 调 `DELETE /api/notes/<id>` 会被 `app.py` 的 CSRF 守卫拦成 400「请求格式不正确」，一度看起来像「删除功能不可用」。核查后确认**不是缺陷**：

- 守卫按设计只放行 `Content-Type: application/json` 的写请求（设计文档 12 节）。
- 前端 `api.js` 只在 `options.body !== undefined` 时设置该头；而 `notes-list.js`、`profile.js`、`nav.js` 的**全部**写请求都显式传了 `body: {}`，因此浏览器请求一定带该头。
- 带该头重跑后回收站全流程 100% 通过。

结论：仅当调用方遗漏 `body: {}` 时才会触发；已记录为后续阶段的编码注意事项（Phase 4 的取消收藏、关闭分享等 DELETE 调用必须同样传 `body: {}`）。

### 本阶段的两处实现与设计文档的偏差（经复核，可接受）

1. **时间本地化位置**：设计文档 5.3 节写「展示时在前端转本地时间」，实现改为服务端 Jinja 过滤器 `localtime`（注册在 `blueprints/notes.py`，未改 `app.py`）。单机部署下语义等价；多时区部署需改回前端转换。
2. **分页高页号回退**：除计划要求的「非法或 <1 归 1」外，额外把超范围页号回退到末页（如 `page=99` → 末页），避免空白页。已复核 `page=abc`、`page=0` 均回退第 1 页。

另有 3 处阶段文件未列出的文件改动（均合理）：`api.js` 新增 `api.preview()`、`notes_new.html`/`note_edit.html` 引入 `note.css`、`note_detail.html` 追加删除按钮接线。

**本阶段未使用 Git**（用户明确选择不初始化仓库），因此不存在提交 SHA。

**本阶段遗留：** 未做真机浏览器验证；弹窗焦点锁定/Esc 归还、300ms 防抖合并、`beforeunload` 提醒、卡片 hover 位移与 `prefers-reduced-motion`、390×844 分段切换等交互项均为静态检查替代，建议在 Phase 5 补真机核对。
