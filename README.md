# Kiken.com

设计师个人作品集网站（静态前端）。2020 年作为 HUST CA 项目 20-01 开发，原有 `Kiken.com_Blog`（2020-11 旧版）
已并入本仓库：本版本是它的超集，在其基础上增加了图片墙与图片管理页。

## 页面

| 页面 | 说明 |
|---|---|
| `index.html` | 首页，全屏背景视频 |
| `Intro.html` | 介绍 |
| `Wall.html` | 图片墙（从图片后端读取） |
| `Ex.a.html` | EX.α 作品展示（从图片后端读取） |
| `About.html` | 关于 |
| `upload.html`（`/admin`） | 后台管理：上传、删除图片（需要管理密钥） |

## 运行

后端（`server/`，Flask + SQLite）同时托管页面和图片接口，一条命令即可跑起整个站点：

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r server/requirements.txt
ADMIN_TOKEN=换成你自己的管理密钥 python server/app.py
```

打开 <http://127.0.0.1:8080> 。`ADMIN_TOKEN` 必须设置且不少于 8 位，否则服务拒绝启动。

| 地址 | 说明 |
|---|---|
| `/` `Wall.html` `Ex.a.html` … | 前台页面 |
| `/admin` | **后台管理**：上传、删除图片（首次操作时弹窗询问管理密钥） |
| `/api/picture` | 图片接口，见 [`docs/picsrc-api.md`](docs/picsrc-api.md) |

图片分两类：**工作图片**显示在 Wall 页，**娱乐图片**（tag 为 `playground`）显示在 Ex.α 页。
上传的图片和 SQLite 数据库保存在 `server/data/`（已在 `.gitignore`），需要备份时复制这个目录即可。

可选环境变量：`HOST`（默认 `127.0.0.1`）、`PORT`（`8080`）、`DATA_DIR`、`MAX_UPLOAD_MB`（`10`）、
`CORS_ORIGIN`（前端与后端分开部署时才需要）。前后端分开部署时，在页面里先定义 `window.KIKEN_API_BASE`。

**安全说明**：后端只托管 `src/`、`images/`、`font/` 和根目录的 `.html`，不会暴露 `.git` 或后端源码；
上传的文件按真实文件头校验（png/jpg/gif/webp）、使用随机文件名；上传和删除都需要管理密钥。
正式对外部署时请放在 HTTPS 反向代理（nginx / Caddy）之后，并换用 gunicorn 等生产服务器运行。

## 测试

```bash
pytest tests
```

## 未随仓库提供的素材

以下内容出于授权、体积或隐私原因没有放在仓库里，缺失时页面仍能打开，但对应位置会空缺：

- **字体**：商业字体，见 [`font/README.md`](font/README.md)。缺失时回退到浏览器默认字体。
- **`images/bg.mp4`**：首页背景视频（约 20MB）。缺失时首页背景为空。
- **`images/QR.jpg`**：页脚微信图标悬停时显示的联系二维码，请换成你自己的。
