# 个人笔记

## 项目简介

个人笔记是一款用于记录生活与想法的在线笔记应用，支持 Markdown 写作、标签整理、链接分享与评论。
它把「记录」这件事做得足够安静：注册登录后打开即可写下第一行字，之后再用标签、搜索与回收站把内容整理清楚。
界面采用暖色 + 羊皮纸风格，全站无外部依赖，可完全离线运行。

## 功能清单

1. **主页**：左右分栏介绍页，「开始记录」按登录态跳转，特性区支持锚点平滑滚动。
2. **注册**：邮箱 + 用户名 + 密码注册，前端即时校验、服务端复核唯一性。
3. **登录**：邮箱 + 密码登录，失败统一提示「邮箱或密码错误」。
4. **个人主页**：左信息卡 + 右侧四个 tab（我的笔记 / 我的收藏 / 回收站 / 个人信息）。
5. **笔记管理**：新建、编辑、存草稿、发布、移入回收站、恢复、彻底删除。
6. **分享**：为已发布笔记生成分享链接，可选设置访问密码，可随时关闭或重置。
7. **评论**：登录用户在分享页发表单层扁平评论，评论作者与笔记作者可删除。
8. **收藏**：收藏自己与他人分享的笔记，在「我的收藏」中按收藏时间倒序查看。
9. **关于**：项目简介、功能清单、技术栈与接口错误码规范说明。
10. **Markdown 渲染**：编辑页双栏实时预览（防抖 300ms），详情页与分享页渲染为排版后的 HTML。

## 技术栈

| 层次 | 选型 |
|---|---|
| 前端 | HTML + 原生 JavaScript + CSS（无构建工具、无 CDN、无图标库） |
| 后端 | Python + Flask（应用工厂 + 蓝图分层） |
| 数据库 | SQLite（标准库 `sqlite3`，参数化 SQL） |
| 依赖 | Flask 3.0.3 / Markdown 3.6 / bleach 6.1.0（版本锁定） |

## 运行

```bash
# 1. 安装依赖（国内镜像 + 锁定版本）
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 2. 初始化数据库（建 7 张表并创建头像上传目录）
flask --app app init-db

# 3. 启动开发服务器
python app.py
```

启动后访问默认地址 **http://127.0.0.1:5000** 。
首次运行入口脚本也会自动建表，`init-db` 可重复执行（幂等）。

可选：设置环境变量 `NOTES_SECRET_KEY` 以固定会话密钥（未设置时每次启动随机生成，重启后会话失效）。

## 目录结构

```
text2-个人笔记/
├─ app.py                    # 应用入口：create_app()、注册蓝图、错误处理器、init-db 命令
├─ config.py                 # 配置：SECRET_KEY、DB 路径、上传目录、长度上限、分页大小
├─ db.py                     # 连接管理（g 缓存）、行工厂、close_db、init_db
├─ schema.sql                # 7 张表 + 3 个索引的 DDL
├─ requirements.txt          # 锁定版本的依赖 + 镜像安装说明
├─ blueprints/               # 只做参数校验、权限判断、调用仓储、组装响应（不含 SQL）
│  ├─ pages.py               # 首页 / 关于页（公开）
│  ├─ auth.py                # 注册 / 登录 / 登出
│  ├─ profile.py             # 个人主页四个 tab、改资料与头像
│  ├─ notes.py               # 笔记增删改查、草稿/发布、回收站、收藏
│  ├─ shares.py              # 分享页、密码解锁、分享管理、评论
│  └─ markdown_api.py        # Markdown 预览接口
├─ repositories/             # 唯一允许出现 SQL 的层
├─ utils/                    # responses / validators / auth / markdown_renderer / uploads / share_access
├─ templates/                # base + 各页面 + errors/404.html、500.html
├─ static/
│  ├─ css/                   # tokens.css, base.css, components.css, pages/*.css
│  ├─ js/                    # api.js, nav.js, note-editor.js, ...
│  ├─ img/                   # hero.jpg, paper.jpg, favicon.ico, apple-touch-icon.png
│  └─ uploads/avatars/       # 用户头像（运行时生成，不进版本控制）
└─ docs/                     # 需求与设计文档、实施计划
```

## 接口错误码规范

所有接口统一返回 `{ "code", "message" }` 结构，页面展示 `message` 对应的中文提示；成功时 `code` 为 `OK`，失败时按错误码映射 HTTP 状态（400 / 401 / 403 / 404 / 409 / 413 / 500）。

## 数据文件位置与清理

| 内容 | 位置 | 清理方式 |
|---|---|---|
| 数据库 | 项目根目录 `notes.db` | 停止服务后删除该文件，再执行 `flask --app app init-db` 重建（无历史数据需保留） |
| 头像文件 | `static/uploads/avatars/` | 停止服务后删除目录内文件；用户 `avatar_path` 为空时页面自动回退为首字占位，不会报错 |

两者均已写入 `.gitignore`。由于本项目无生产数据、无部署环境，schema 变更直接删除 `notes.db` 重新初始化即可，不需要迁移工具。
