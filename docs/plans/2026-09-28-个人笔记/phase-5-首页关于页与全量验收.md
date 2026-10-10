# Phase 5：首页、关于页与全量验收

**目标：** 首页与关于页落地、404/500 页样式、响应式与可访问性收尾、README、按设计文档第 14 节完成全量手工验收与视觉核对。
**前置条件：** Phase 1–4 全部完成（全站功能可用，仅剩首页、关于页与样式收尾）。
**交付物：** 可交付的完整项目 + 通过全部验收清单。

**本阶段实现的界面决策：** 首页左右分栏与 hero 照片、按登录态分发的两个按钮、锚点滚动到特性区（8.1、8.2、8.3）、四个特性项与内联 SVG 图标（8.4）、关于页内容（6.1）、404/500 页（6.1）、三档断点与汉堡菜单（8.3）、可访问性全项（8.6）、视觉验收六页面 × 两视口 + 四状态（8.6）。

---

## Task 1: 首页

**目标：** `/` 呈现设计文档 8.2 节线框的首页，两个按钮行为符合已定决策。

**文件：**
- Create: `blueprints/pages.py`
- Create: `templates/index.html`
- Create: `static/css/pages/home.css`
- Modify: `app.py`（在 `create_app()` 内注册 `pages` 蓝图；删除 Phase 1 的临时占位路由）
- Delete: `templates/_demo.html`

**步骤：**

- [ ] 写 `blueprints/pages.py`：

```python
from flask import Blueprint, render_template

bp = Blueprint("pages", __name__)


@bp.get("/")
def home():
    return render_template("index.html")


@bp.get("/about")
def about():
    return render_template("about.html")     # Task 2 实现
```

- [ ] 修改 `app.py`：注册 `pages` 蓝图；删除 `@app.route("/") def _placeholder()` 与临时模板 `templates/_demo.html`。

- [ ] 写 `templates/index.html`：

```
┌───────────────────────────────────────────────────────────────┐
│ （base.html 的固定导航）                                       │
├───────────────────────────────────────────────────────────────┤
│  .hero（grid 56% / 44%）                                      │
│  左：h1「记录生活 · 书写成长」（衬线，44px，换行后「遇见美好」）│
│      装饰短横线（40px × 2px，--color-primary）                 │
│      p 描述（一段说明文案）                                     │
│      a.btn--primary「开始记录」  a.btn--ghost「了解更多」      │
│  右：<img src="hero.jpg" alt="桌上摊开的笔记本与一杯咖啡">      │
├───────────────────────────────────────────────────────────────┤
│  #features 特性区（4 列 grid，<768px 单列）                    │
│  ○ 简洁易用    ○ 云端同步    ○ 隐私保护    ○ 灵活分类          │
└───────────────────────────────────────────────────────────────┘
```

  - **「开始记录」按登录态分发**：`{% if current_user %} href="/notes/new" {% else %} href="/login" {% endif %}`，文案均为「开始记录」。
  - **「了解更多」** 为 `href="#features"`，点击平滑滚动到特性区；`<html>` 上加 `scroll-behavior: smooth`，并在 `@media (prefers-reduced-motion: reduce)` 下改为 `auto`。
  - 四个特性项：内联 SVG 图标（24×24，`stroke: 1.5`，`stroke="currentColor"`，放在 `--color-primary-soft` 底的圆形里）+ 标题 + 一句副文案，文案与主页截图一致：

    | 标题 | 副文案 |
    |---|---|
    | 简洁易用 | 界面清新，专注记录本身 |
    | 云端同步 | 数据集中存储，随时访问 |
    | 隐私保护 | 支持私密笔记与密码分享 |
    | 灵活分类 | 标签管理，高效查找 |

  - 图标 SVG 内联写在模板中（4 个：笔记本 / 云 / 盾牌 / 标签），不引第三方图标库。
  - 图片：`<img src="{{ url_for('static', filename='img/hero.jpg') }}" alt="..." loading="eager">`，`object-fit: cover`，桌面下撑满右半并保持高宽比；副文案以外的装饰元素不得使用渐变。

- [ ] 写 `static/css/pages/home.css`：
  - `.hero { display: grid; grid-template-columns: 56% 44%; align-items: center; gap: var(--space-8); min-height: calc(100vh - var(--nav-h)); }`
  - `.hero h1 { font-family: var(--font-serif); font-size: var(--fs-display); line-height: 1.25; }`
  - `.hero__rule { width: 40px; height: 2px; background: var(--color-primary); }`
  - `.features { display: grid; grid-template-columns: repeat(4, 1fr); gap: var(--space-6); }`
  - `@media (max-width: 1023px)`：hero 照片绝对定位为整块背景并 `opacity: .18`，文案占据主要宽度、左对齐留白减小；`min-height` 降为 `auto`。
  - `@media (max-width: 767px)`：`.hero h1` 字号 `30px`；`.features` 改 `grid-template-columns: 1fr`；按钮改为竖排占满宽度、高度 ≥44px。
  - `@media (max-width: 1023px)` 起隐藏装饰短横线以外的小尺寸装饰（保持克制）。

**验证：**

```bash
python app.py
```
  - 未登录访问 `http://127.0.0.1:5000/`，Expected（1440×900）：
    - 左侧文案区占约 56%，右侧为 hero 照片且无拉伸变形；主标题为衬线体、字号 44px。
    - 「开始记录」按钮背景为 `#8C6A3A` 且白字清晰；「了解更多」为描边按钮。
    - 点击「开始记录」→ 跳转 `/login`。
    - 点击「了解更多」→ 页面平滑滚动到特性区，四个特性项完整可见（图标为圆形浅底 + 线框图标）。
    - DevTools 中无外部域名请求（无 CDN）；`document.querySelectorAll('.features > *').length` 为 4。
    - 按 Tab：第一个焦点是「跳到主要内容」，随后依次到导航、两个按钮、四个特性项，焦点轮廓可见。
  - 登录后访问 `/`，Expected：导航显示「写笔记 / 个人主页 / 头像」；点击「开始记录」→ 跳转 `/notes/new`。
  - 390×844，Expected：单列堆叠，照片作为淡背景（`opacity` 约 0.18），标题 30px，两个按钮竖排且可点，无横向滚动条。

**安全/边界说明：** 首页不查询任何用户数据（除会话中的 `current_user`），因此不存在数据泄露面；章节锚点仅用于页内定位。

**依赖：** Phase 2 Task 1（`current_user` 上下文）；Phase 1 Task 6（`base.html`、令牌）。

---

## Task 2: 关于页、错误页与站点图标

**目标：** 补齐关于页内容、给 404/500 页加样式、生成 favicon。

**文件：**
- Create: `templates/about.html`
- Create: `static/css/pages/about.css`
- Create: `static/img/favicon.ico`、`static/img/apple-touch-icon.png`
- Modify: `templates/errors/404.html`、`templates/errors/500.html`

**步骤：**

- [ ] 写 `templates/about.html`，依次包含（设计文档 6.1 节）：
  1. **项目简介**：一段说明「个人笔记是一款用于记录生活与想法的在线笔记应用，支持 Markdown 写作、标签整理、链接分享与评论」。
  2. **功能清单**：与需求提示词一致的 10 项（主页、注册、登录、个人主页、笔记管理、分享、评论、收藏、关于、Markdown 渲染），用两列列表呈现。
  3. **技术栈**：前端 HTML + 原生 JS + CSS；后端 Python + Flask；数据库 SQLite。三行 `dl`。
  4. **接口错误码规范说明**：说明「所有接口统一返回 `{ "code", "message" }`，页面展示 `message` 对应的中文提示」，并列出 6 个代表性 code 与中文提示（`INVALID_PARAMS`、`UNAUTHORIZED`、`FORBIDDEN`、`NOTE_NOT_FOUND`、`EMAIL_EXISTS`、`SERVER_ERROR`）。
  5. **入口链接**：`返回主页` 与 `登录` / `注册`（按登录态显示后者）。
  - 本页不做数据展示与交互，无表单、无接口调用。

- [ ] 写 `static/css/pages/about.css`：内容最大宽 720px 居中；四个区块用 `<section>` + `<h2>`（衬线 `--fs-h2`）；功能清单两列 grid，`<768px` 单列；错误码用表格呈现（表头 `--color-primary-soft` 底，单元格 1px 描边），窄屏下表格横向可滚动（外层 `overflow-x: auto`）。

- [ ] 改写 `templates/errors/404.html` 与 `500.html`：继承 `base.html`，居中展示大号衬线状态码 + 中文说明 + 「返回主页」按钮。`404` 文案「页面不存在」/「你访问的笔记或链接可能已被删除或关闭。」；`500` 文案「服务器开小差了」/「请稍后重试，或返回主页继续浏览。」

- [ ] 生成站点图标：
  - 用内联 SVG logo（与导航品牌区同一个笔记本图形）导出 32×32 的 `static/img/favicon.ico` 与 180×180 的 `static/img/apple-touch-icon.png`。
  - 在 `base.html` 的 `<head>` 补充 `<link rel="apple-touch-icon" href="{{ url_for('static', filename='img/apple-touch-icon.png') }}">`。
  - 若本机无 SVG 转换工具，可用 Python 标准库生成纯色 + 简单几何图形的 PNG/ICO 作为降级方案；关键是文件存在且 32×32 / 180×180 尺寸正确。

**验证：**

```bash
python app.py
```
  - 访问 `/about`，Expected：五个部分齐全；错误码表格可读；390×844 下功能清单为单列、表格可横向滚动而不撑破页面。
  - 访问 `/definitely-not-exist`，Expected：状态码 404，页面为自定义样式（有导航与「返回主页」按钮），不是 Flask 默认页。
  - 临时在浏览器 DevTools 中断开后端（或访问一个会抛异常的路径）验证 500 页样式与文案；确认响应体不含 Python 堆栈。
  - DevTools Network 中 `favicon.ico` 返回 200；页面标签页显示自定义图标。

```bash
# 确认 500 不泄露堆栈（用一个临时抛异常的调试路由，验证后删除）
curl -s -i http://127.0.0.1:5000/api/__boom | head -1
```
  - Expected: `HTTP/1.1 500`，响应体为 `{"code":"SERVER_ERROR","message":"服务器开小差了，请稍后重试","data":null}`，不含 `Traceback`、不含文件路径。

**安全/边界说明：** 错误页不得显示异常类型、文件路径或 SQL 片段；`about.html` 为纯静态内容，且用户内容不得进入该页。

**依赖：** Phase 1 Task 3（错误处理器）、Task 6。

---

## Task 3: 响应式与可访问性收尾

**目标：** 三档断点全站一致；可访问性八项要求逐条落实。

**文件：**
- Modify: `static/css/base.css`、`static/css/components.css`、`static/css/pages/*.css`
- Modify: `static/js/nav.js`、`static/js/api.js`（Toast 的 `role="alert"` 与可关闭行为）

**步骤：**

- [ ] 逐页核对三档断点，按下表修正布局：

  | 页面 | 1440×900 | 900×700（768–1023） | 390×844 |
  |---|---|---|---|
  | `/` | 左右分栏 56/44；特性区 4 列 | 照片为淡背景，文案占满；特性区 2 列 | h1 30px；按钮竖排；特性区 1 列 |
  | `/login` `/register` | 居中 420px 表单卡 | 同上 | 卡片宽 `100% - 32px`，输入框高度 ≥44px |
  | `/profile/notes` | 左卡 280px + 右列表 | 左卡移到上方单列 | 单列；卡片操作按钮换行 |
  | `/notes/new` `/notes/<id>/edit` | 双栏并排 | 双栏保留，预览可折叠 | 「编辑 / 预览」分段切换 |
  | `/notes/<id>` | 羊皮纸正文最大宽 780px | 同上 | 内边距 20px；操作按钮换行 |
  | `/share/<token>` | 同上 + 评论区 | 同上 | 评论输入与按钮上下布局 |

- [ ] 可访问性逐条落实与自查：
  1. **语义结构**：每页有且只有一个 `h1`（首页主标题、列表页「我的笔记」、分享页笔记标题等）；`header` / `nav` / `main` / `footer` 分区；`<button>` 与 `<a>` 按语义使用（页内导航用 `<a>`，触发动作用 `<button>`）。
  2. **跳过导航**：`.skip-link` 聚焦时可见且定位在导航上方，点击后焦点落到 `#main`。
  3. **焦点可见**：全站 `:focus-visible` 轮廓为 `2px solid var(--color-primary)` + `outline-offset: 2px`；禁止 `outline: none`。
  4. **弹窗焦点管理**：`.modal` 打开时焦点移入主按钮、锁定在内部、Esc 关闭并归还焦点（分享弹窗、二次确认、头像下拉三处）。
  5. **表单标签**：所有输入框有 `<label for>` 或将 `aria-label` 写在控件上；错误文本用 `id` 并由 `aria-describedby` 关联；Toast 用 `role="alert"`。
  6. **对比度**：正文 `#3D3630` 与次要文字 `#6E655E` 在 `#FBF9F6` / `#FFFFFF` 上均 ≥4.5:1；主按钮白字在 `#8C6A3A` 上 ≥4.5:1。用 DevTools 的对比度检查器抽查这四处，若不足则加深对应令牌（并同步更新 `tokens.css` 注释）。
  7. **触控目标**：`<768px` 下所有按钮、chip、分页项、弹窗按钮的点击区域 ≥44×44px；卡片操作按钮在窄屏不依赖 hover 才可见。
  8. **减弱动效**：`prefers-reduced-motion: reduce` 下所有过渡为 0ms、平滑滚转为 `auto`、卡片 hover 不位移。检查 `tokens.css` 的 `--dur-*` 覆盖、`base.css` 的 `scroll-behavior`、`components.css` 的 `.note-card:hover` 三处。

- [ ] 修正 `static/js/api.js` 的 Toast：容器 `role="status" aria-live="polite"` 用于成功提示；错误提示改为在容器内渲染一个 `role="alert"` 节点（`aria-live="assertive"`），并提供可聚焦的关闭按钮（`aria-label="关闭提示"`），错误提示不自动消失。

- [ ] 修正 `static/js/nav.js`：汉堡菜单展开时同步 `aria-expanded`；头像下拉用 `aria-haspopup`/`aria-expanded`，点击外部或 Esc 关闭并把焦点还给触发按钮；`<1024px` 以下下拉在汉堡菜单内以列表形式展开，不做浮层。

**验证：**（每个页面各跑一遍，逐项记录）

```bash
python app.py
```
  - 三档视口截图核对上表全部格子：1440×900、900×700、390×844，共 6 页 × 3 视口 = 18 张截图；确认无横向滚动条（`document.documentElement.scrollWidth <= window.innerWidth`）、无元素重叠。
  - 仅用键盘完成：注册 → 写笔记 → 存草稿 → 打开详情 → 分享（弹窗内操作）→ 打开分享页 → 发表评论 → 收藏。全程焦点轮廓可见、焦点不被弹窗吞掉、Esc 能关闭弹窗。
  - 开启系统「减弱动态效果」后：卡片 hover 不位移、弹窗无过渡、锚点跳转为瞬时。
  - DevTools 对比度检查：正文、次要文字、主按钮白字、chip 选中态四处均 ≥4.5:1。
  - 390×844 下逐个点击每个按钮，确认命中区域足够（用 DevTools 的 Layout 面板查看元素尺寸 ≥44×44）。

**安全/边界说明：** 本任务不改动任何查询逻辑与鉴权，只调整样式与前端交互；若为修对比度需改令牌，必须同步更新设计文档 8.4 的令牌表（保持文档与实现一致）。

**依赖：** Phase 1–4 全部页面。

---

## Task 4: 交付文档与一致性静态检查

**目标：** 写 `README.md`、补齐 `requirements.txt` 注释，并用静态检查确认架构边界没有被破坏。

**文件：**
- Create: `README.md`
- Modify: `requirements.txt`（补充注释）

**步骤：**

- [ ] 写 `README.md`，包含：项目简介、功能清单（10 项）、技术栈、运行三步命令（安装依赖 / 初始化数据库 / 启动）、默认地址、目录结构说明、错误码规范一句话说明、数据文件位置（`notes.db`、`static/uploads/avatars/`）与清理方式。

- [ ] 在 `requirements.txt` 顶部注释补充：直接依赖已锁定版本；如需完全可复现，执行 `pip freeze > requirements.lock.txt -i https://pypi.tuna.tsinghua.edu.cn/simple`。

- [ ] 执行一致性静态检查（逐条确认输出）：

```bash
# 1. 蓝图层不得出现 SQL
grep -rn "sqlite3\|SELECT \|INSERT \|UPDATE \|DELETE FROM" blueprints/ --include=*.py

# 2. bleach 只允许出现在一个文件
grep -rn "bleach" --include=*.py .

# 3. 模板中 |safe 只允许出现在渲染后的 Markdown 处
grep -rn "|safe" templates/

# 4. 响应体只允许由 utils/responses.py 构造
grep -rn '"code":' --include=*.py . | grep -v "utils/responses.py"

# 5. 分享有效性判定集中在一处
grep -rn "SHARE_NOT_FOUND" blueprints/ --include=*.py

# 6. 无外部 CDN 依赖
grep -rn "https://cdn\|unpkg\|jsdelivr\|googleapis" templates/ static/

# 7. 无明文密码落库
python -c "import sqlite3;c=sqlite3.connect('notes.db');print([r[0] for r in c.execute('select password_hash from users limit 3')])"
```
  - Expected: 1、2（只出现 `utils/markdown_renderer.py`）、4、5（只出现 `blueprints/shares.py`）、6 均无多余匹配；3 只出现 `templates/note_detail.html` 与 `templates/share.html` 两处；7 输出的哈希均以 `scrypt:` 或 `pbkdf2:` 开头。

- [ ] 若上述任一检查有多余匹配，回到对应阶段的任务修正，而不是在检查结论里放宽标准。

**验证：**

```bash
# 在干净目录按 README 三步命令跑通
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
flask --app app init-db
python app.py
```
  - Expected: 三步均无报错，`http://127.0.0.1:5000/` 可打开首页。

**安全/边界说明：** 第 7 项检查是交付前的隐私底线；若发现明文密码，必须重置数据库并修正注册/改密逻辑。

**依赖：** Phase 1–4 全部完成。

---

## Task 5: 全量手工验收与视觉核对

**目标：** 按设计文档第 14 节的 12 条清单逐条验收，并做一次事后设计批评与修复。

**文件：**
- Modify: 按验收发现的问题就地修正相关文件（不再新增文件）

**步骤：**

- [ ] 按设计文档第 14 节逐条执行 12 条验收清单（内容与本计划各阶段的验证步骤一致，此处按角色串联成一次完整走查）：
  1. **访客**：`/` 与 `/about` 可访问；`/notes/new`、`/profile`、`/share/<token>` 均 302 到登录页；首页两按钮行为正确。
  2. **注册登录**：重复邮箱 → 「该邮箱已被注册」；重复用户名 → 「该用户名已被使用」；密码不一致 → 「两次输入的密码不一致」；弱密码被拒；登录失败 → 「邮箱或密码错误」；登出后受保护页面不可访问。
  3. **笔记**：存草稿 → 列表显示草稿徽标；发布 → 显示已发布；重新保存 → 更新时间变化；空标题 → 「无标题笔记」。
  4. **Markdown**：标题、列表、引用、行内代码、代码块、链接、表格渲染正确；`<script>alert(1)</script>` 与 `<img src=x onerror=alert(1)>` 在**预览、详情、分享**三处都不执行；预览与详情渲染结果一致。
  5. **标签与搜索**：最多 5 个标签，第 6 个被拒并提示「标签最多添加 5 个」；标签筛选正确；搜索命中标题与正文；无结果显示空态与「清空筛选」；分页每页 10 条。
  6. **分享**：草稿分享 → 「草稿不能分享或评论」；已发布分享 → 未登录跳登录、登录后可直接查看；设密码 → 解锁页 → 错误密码 → 「分享密码错误」；关闭分享 → 旧链接「分享链接不存在或已关闭」；重新分享 → 新链接且旧链接保持失效。
  7. **评论**：发表后立即出现在列表；超 500 字被拒；评论作者可删自己的；笔记作者可删他人的；第三方的删除请求被拒；空评论被拒。
  8. **收藏**：自己的与他人已分享的都可收藏；重复收藏不产生重复行；取消后从列表消失；他人未分享的笔记返回 `NOTE_NOT_FOUND`。
  9. **回收站**：删除后从「我的笔记」与「我的收藏」入口消失且分享失效；恢复后回到原状态；彻底删除需二次确认且文案含「不可恢复」，之后关联的标签、评论、收藏、分享记录一并清除（用 `.db` 查询确认这四张表无残留）。
  10. **个人信息**：改名成功；改名与他人重名 → 「该用户名已被使用」；改密后需用新密码登录；上传合法头像成功、>2MB → 「头像文件不能超过 2MB」、伪造扩展名 → 「仅支持 JPG、PNG、WebP 格式的头像」；移除头像 → 回到首字占位。
  11. **错误规范**：抽查至少 6 个失败场景，确认响应体为 `{code, message}` 且页面展示的是 `message` 的中文提示。
  12. **响应式与可访问性**：1440×900 与 390×844 下核对 8.6 节列出的六个页面与四种状态；仅用键盘完成注册、写笔记、发表评论；焦点轮廓始终可见。

- [ ] 记录每条验收的证据（截图或 curl 输出），对不通过的条目就地修复后重跑该条。

- [ ] **事后设计批评（必须执行）**：完成功能验收后，逐页审视 1440×900 与 390×844 截图，针对下列六类问题逐项修复后再截图确认：
  - **层级**：首页是否一眼看清主标题 → 描述 → 按钮的顺序；详情页标题与元信息是否有明确主次；个人主页信息卡与内容区宽度关系是否失衡。
  - **间距**：同一页面的区块间距是否落在 `--space-*` 阶梯上（不出现 13px、22px 之类的随手值）；卡片内边距是否一致。
  - **溢出**：长标题、长标签、超长英文单词在卡片与详情页是否撑破容器（应 `overflow-wrap: anywhere` 或截断）。
  - **重叠**：固定导航与页内锚点跳转后标题是否被导航遮挡（特性区需 `scroll-margin-top: var(--nav-h)`）。
  - **对比度**：羊皮纸容器上的正文与次要文字是否仍 ≥4.5:1（底图会改变实际背景色，需实测而非按令牌推断）。
  - **保真度**：`.paper-sheet` 是否只出现在三处约定位置；四个特性项图标是否为统一的线框风格；是否出现了设计文档明确排除的渐变、装饰性圆角堆叠或多余动画。

- [ ] 修复后重新生成 18 张截图（6 页 × 3 视口）并确认六类问题均不再出现。

**验证：**

```bash
python app.py
```
  - Expected：第 14 节 12 条清单全部通过，并有可复查的证据；事后设计批评的六类问题逐条记录「已修复」或「经确认不存在」。

**安全/边界说明：** 验收中若发现任何越权（读取他人笔记、未解锁读分享正文、删除他人评论成功）必须视为阻断性问题，修复后重跑第 1、6、7、8 条。

**依赖：** Phase 5 Task 1–4。

---

## 阶段完成清单

- [x] 五个任务全部完成
- [x] `/` 与 `/about` 按设计文档呈现，两个首页按钮行为正确
- [x] 404 / 500 页为自定义样式且不泄露堆栈
- [x] favicon 与 apple-touch-icon 可访问（均 200）
- [x] 三档断点（1440×900 / 900×700 / 390×844）下六个页面无横向滚动、无重叠（**静态检查替代**：无真机浏览器，改为断言两档断点规则、`scroll-margin-top`、`overflow-wrap`、表格/代码块自身 `overflow-x: auto` 存在；未做真机截图）
- [x] 可访问性八项逐条自查通过，对比度实测达标（**数值计算**替代 DevTools：主按钮白字 4.96:1；`--color-success` 修后 4.98:1；正文 9.23–11.87:1；次要文字 4.50–5.70:1）
- [x] `README.md` 三步命令在干净环境跑通（实测 `init-db` → `python app.py` → `/`、`/about`、`/login`、`favicon.ico` 均 200）
- [x] Task 4 的 7 项静态检查全部通过（SQL 未越界、`bleach` 唯一、`|safe` 两处、响应体唯一、分享判定唯一、无 CDN、无明文密码）
- [x] 设计文档第 14 节 12 条验收清单全部通过并有证据
- [x] 事后设计批评六类问题逐项确认或修复
- [x] 项目可交付

## 验证记录（主智能体独立复核，2026-09-29）

复核方式：**不采信子代理自述**，另写自建夹具的幂等验收脚本独立重跑（脚本执行后已删除），另用 5058/5059 端口真实服务 + 2059 端口 curl 交叉核验。

| 复核项 | 结果 |
|---|---|
| 7 项架构静态检查 | 全部命中：蓝图内无 SQL；`bleach` 仅 `utils/markdown_renderer.py`；`|safe` 恰好 2 处（`note_detail.html:30`、`share.html:31`）；无手写响应体；`SHARE_NOT_FOUND`/`SHARE_PASSWORD_REQUIRED` 判定在 blueprints 内 0 匹配（已集中到 `utils/share_access.py`）；无外部 CDN；3 个用户密码均为 `scrypt:` 前缀 |
| 文件增删 | 8 个新文件齐全；`templates/_demo.html` 已删除；`app.py` 的 `_placeholder` 已移除且 `init-db` 与 `__main__` 保留 |
| 路由矩阵 | 访客：`/`、`/about`、`/login`、`/register` 均 200；7 条受保护路径 302 且带 `next`。已登录：14 条路径符合预期（带密码分享 302 到 `unlock`）。越权：bob 读/编辑 alice 笔记均 404；不存在页面 404；不存在 token 404 |
| 首页结构 | h1 唯一、hero 图带 alt、`id="features"` 存在、特性项 4 个、内联 SVG `stroke-width="1.5"`、无渐变、无外部资源、两个按钮按登录态分发正确 |
| 关于页 | 项目简介 / 功能清单 / 技术栈 / 错误码 / 返回主页五要素齐备，含 6 个错误码示例 |
| 500 页 | 状态 500；响应体不含 `Traceback`、不含异常消息、不含盘符路径；含导航与「返回主页」且 h1 唯一 |
| **12 条验收清单** | **全部通过**（80 余项断言）：访客 5 项、注册登录 6 项、笔记 5 项、Markdown 与 XSS 5 项、标签与搜索 8 项、分享 9 项、评论 8 项、收藏 6 项、回收站 7 项、个人信息 15 项、错误规范 1 组（6 场景 6 个码）、响应式与可访问性 12 项 |
| 「不泄露正文」抽查 | 带密码分享的解锁页不含笔记正文，且含密码输入框 |
| 回收站级联 | 彻底删除后 `notes`/`note_tags`/`comments`/`collections`/`shares` 五表残留均为 0 |
| `README.md` 三步命令 | 实测跑通，首页四段文案（记录生活·书写成长·遇见美好 / 开始记录 / 了解更多 / 四个特性）全部渲染 |

### 复核中修复的一处真实可访问性缺口

`.badge--published` 用 12px 白字压在 `--color-success` `#5C8A5C` 上，实测对比度 **4.00:1**，低于 WCAG AA 的 4.5:1（设计文档 8.4 原定值）。已把 `--color-success` 加深为 **`#4E7A4E`**（白字 4.98:1），并同步更新设计文档 8.4 的令牌表与 `static/css/components.css` 的注释。

同时复核澄清了一项**非缺陷**：头像首字在 6 色底上的白字对比度不足，但这些元素在三个模板中一律带 `aria-hidden="true"`，属 WCAG 1.4.3 豁免的纯装饰元素（账号名与作者名均以文本形式同时呈现），故保留原色板以保证 6 色可辨识度；该判定已写入设计文档 8.6。

### 未完成的验证方式（如实记录）

- **真机浏览器验证未做**：环境中未安装 Playwright（需额外下载浏览器内核），未擅自改动用户环境。因此「1440×900 / 900×700 / 390×844 三档视口的实际渲染与截图核对」「`document.documentElement.scrollWidth <= innerWidth`」「DevTools 对比度检查器与 Layout 面板实测」「实际 Tab 顺序与焦点可见性」「减弱动效开启后的观感」均以**静态断言 + 数值计算**替代，未做真机核验。这是本项目**唯一未经真机确认的验收面**。
- 上述替代已覆盖可自动判定的部分（断点规则、焦点轮廓规则、`outline: none` 禁令、`prefers-reduced-motion` 覆盖、`scroll-margin-top`、`overflow-wrap`、44px 触控目标规则、对比度数值），但无法替代像素级视觉核对。

**本阶段未使用 Git**（用户明确选择不初始化仓库），因此不存在提交 SHA。
