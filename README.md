# Alex 的博客

个人博客：Jinja2 服务端渲染 + FastAPI 后台 + SQLite。为 2 核 1G 的小机器设计，不跑 Node、不跑 Redis。

## 功能

**前台**：文章列表分页、标签、搜索、Markdown 详情（代码高亮、目录、数学公式、删除线）、上下篇、RSS、sitemap、robots、深浅色自适应、移动端适配。

**后台**（`/admin`）：密码登录 + 设备白名单、仪表盘、文章增删改（实时预览、粘贴/拖拽上传图片、Ctrl+S 保存）、评论审核（通过/拒绝/删除）。

**设备白名单**：后台只接受已绑定的浏览器（可信设备 Cookie）。新设备只能在服务器用命令生成一次性设备码，在自己的浏览器打开 `/admin/device` 绑定后才能登录；清缓存/换浏览器需要重新绑定，服务器删除设备后已登录会话立即失效。

**评论**：匿名可评，自建图片验证码 + 蜜罐字段 + IP 限流（30 秒 1 条、每小时 40 次尝试），提交后直接显示，后台可删除。

**图片**：上传后 Pillow 校验、按 EXIF 摆正、限宽 1920、转 WebP 并生成 480 宽缩略图，存 `media/YYYY/MM/`，由应用直接托管。

**标准文件**：`/robots.txt`、`/sitemap.xml`（含标签页）、`/rss.xml`、`/static/site.webmanifest`、`/.well-known/security.txt`；页面带 OG / Twitter 卡片与 JSON-LD（WebSite、BlogPosting），响应头含 `X-Content-Type-Options`、`Referrer-Policy`、`X-Frame-Options`、`Permissions-Policy`。

## 目录

```
app/
├── main.py             应用组装（挂载、路由顺序、异常页）
├── config.py           全部配置来自环境变量 / .env
├── database.py         SQLite + WAL，get_db 依赖
├── models.py           Post / Tag / Comment / AdminUser
├── schemas.py          Pydantic 入出参
├── security.py         argon2 密码 + itsdangerous 会话/设备 cookie + CSRF
├── devices.py          后台设备白名单（设备码登记、可信设备校验）
├── captcha.py          自建验证码（Pillow）
├── ratelimit.py        内存滑动窗口限流
├── media.py            图片处理与存储
├── markdown_render.py  Markdown 渲染（内容存 HTML，读取不再渲染）
├── templating.py       Jinja2 环境、过滤器、分页
├── page_registry.py    页面/导航/缓存白名单/sitemap 的唯一登记表
├── pagecache.py        公开页面缓存、统计缓存、过载保护中间件
├── palette.py          主体色 → 整套浅/深配色推导与对比度校验
├── tokens.py           圆角/字号/版面等设计变量 → tokens.css
├── views.py            阅读量内存计数与批量写回
├── fonts.py            正文按文章子集化字体
├── services/           文章、评论、统计（stats.py）业务逻辑
├── routers/            public_* 公开接口 / admin_* 后台接口 / pages 页面 / feeds
├── migrations/         轻量迁移（schema_version + mNNNN_*.py）
├── templates/          Jinja2 模板（含 admin/）
└── static/             CSS / JS / favicon
scripts/
├── manage.py           migrate、create-admin、reset-password、build-palette、device-*、export-css
├── backup.py           数据库 + 媒体备份
└── smoke_test.py       30 项冒烟测试
deploy/                 nginx、systemd、备份 timer、部署文档
```

## 本地运行

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt
cp .env.example .env            # 按需修改，SECRET_KEY 生产必须换
venv/bin/python -m scripts.manage migrate
venv/bin/python -m scripts.manage create-admin admin --password '你的密码'
venv/bin/uvicorn app.main:app --port 8010 --reload
```

打开 <http://127.0.0.1:8010>，后台在 `/admin`。

测试（都在临时库上跑，不碰 `blog.db`）：

```bash
venv/bin/pip install -r requirements-dev.txt
venv/bin/python -m pytest            # 65 项关键链路、原子化与抗突发测试
venv/bin/python -m scripts.smoke_test # 30 项浏览器/接口冒烟
```

## 常用操作

```bash
# 改密码
venv/bin/python -m scripts.manage reset-password admin

# 后台设备白名单（服务器上执行；输出一次性设备码，在目标浏览器 /admin/device 输入）
venv/bin/python -m scripts.manage device-add "我的电脑"      # --ttl 3600 指定设备码有效期（秒）
venv/bin/python -m scripts.manage device-list
venv/bin/python -m scripts.manage device-remove "我的电脑"   # 也可填设备 id；移除后该设备已登录的会话立即失效

# 生成代码高亮 CSS（改了主题才需要）
venv/bin/python -m scripts.manage export-css app/static/css/pygments.css

# 手动备份（默认保留 14 天）
venv/bin/python -m scripts.backup --keep 14
```

## 部署

见 [deploy/DEPLOY.md](deploy/DEPLOY.md)：Debian 12 + nginx + systemd + certbot，单 uvicorn worker，SQLite 开 WAL。

关键环境变量：

| 变量 | 说明 |
| --- | --- |
| `SECRET_KEY` | 会话签名密钥，生产必填，泄露等于后台失守（同时签署设备白名单 Cookie） |
| `ADMIN_DEVICE_WHITELIST` | 默认 1：开启后台设备白名单；本地调试可设 0 关闭 |
| `DEVICE_ENROLL_TTL` | 一次性设备码有效期（秒，默认 1800） |
| `COOKIE_SECURE` | HTTPS 部署置 1 |
| `DEBUG` | 生产置 0，关闭 `/api/docs` |
| `SITE_URL` | 用于 RSS / sitemap / 分享卡片绝对地址 |
| `SITE_SIGNATURE` | 侧栏一句话签名 |
| `SITE_AVATAR` | 侧栏头像地址，默认 `/static/img/avatar.png` |
| `SITE_EMAIL` / `SITE_X` / `SITE_TELEGRAM` / `SITE_GITHUB` | 侧栏联系方式（空则不显示对应链接） |
| `SITE_LANGUAGE` | 站点语言（HTML lang / JSON-LD / RSS / security.txt，默认 `zh-CN`） |
| `ARTICLE_LICENSE_NAME` / `ARTICLE_LICENSE_URL` | 文章许可展示文案与链接（默认 CC BY-NC-ND 4.0） |
| `CODE_LICENSE_NAME` / `CODE_LICENSE_URL` | 代码许可展示文案与链接（默认 GPL-3.0） |
| `ABOUT_SIGNOFF` | 关于页落款（如 `She / Her`），留空不显示 |
| `PRIDE_WINDOW_START` / `PRIDE_WINDOW_END` | 跨性别纪念彩蛋时间窗（`MM-DD`，含首尾；留空关闭） |
| `COMMENT_REQUIRE_APPROVAL` | 1=先进待审；0=直接显示（本项目本地用 0） |
| `ACCESS_LOG` | 1=访问日志写到 journald（`ACCESS_LOG=0` 可关） |

### 抗突发与缓存

- 公开页面（`/`、`/page/N`、`/tag/*`、`/tags`、`/links` 以及 `app/page_registry.py` 中登记的数据库页面如 `/about`、`/links/rules`）在进程内缓存 `PAGE_CACHE_SECONDS` 秒（默认 20），命中时直接返回 HTML 不查数据库；文章详情页（阅读数在内存累计、`VIEWS_FLUSH_SECONDS` 秒批量写库，默认 5 秒）与后台/评论/API 不缓存。同 key 并发请求单飞，只渲染一次。新增页面或调整导航/缓存/sitemap 路径只需修改 `page_registry.py`。
- 缓存失效统一通过 `pagecache.invalidate_public_cache()`；统计口径统一在 `services/stats.py`；样式变量由 `tokens.py` 从后台设置字段元数据派生，配色由 `palette.regenerate_palette()` 统一重生成。
- 连接池默认 `DB_POOL_SIZE=30`、`DB_MAX_OVERFLOW=30`、`DB_POOL_TIMEOUT=5` 秒；线程池 `THREADPOOL_TOKENS=24`。连接池等待超时会快速返回 503 + `Retry-After`，不会挂 30 秒。
- 同时在途请求超过 `MAX_INFLIGHT_REQUESTS=128` 时，过载中间件立即 503（`Retry-After: 2`），页面缓存命中不占在途配额（缓存中间件在外层）。
- 以上均可通过环境变量调整；页面缓存头为 `Cache-Control: public, max-age=0, s-maxage=20`，Cloudflare 上可另行对 `/` 配置边缘缓存规则（绕过 `/admin`、`/api`、`/media`）。

## 许可

- **项目代码**（`app/`、`scripts/`、`deploy/` 等）：[GNU General Public License v3.0](LICENSE)。
- **博客文章与页面内容**（文章正文、独立页面、站内原创文字与插图）：[Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International](https://creativecommons.org/licenses/by-nc-nd/4.0/)，完整条款见 [`LICENSE-CC-BY-NC-ND-4.0`](LICENSE-CC-BY-NC-ND-4.0)。署名、非商业性使用、禁止演绎；转载须注明作者与来源。
- 站点页脚同时标注：文章 `CC BY-NC-ND 4.0`、代码 `GPL-3.0`。
