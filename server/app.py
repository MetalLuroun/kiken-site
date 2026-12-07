"""Kiken.com 后端：图片 API（与 docs/picsrc-api.md 兼容）+ 静态站点托管 + 后台管理。

运行：
    pip install -r server/requirements.txt
    ADMIN_TOKEN=你的管理密钥 python server/app.py
然后打开 http://127.0.0.1:8080 ；后台管理页是 /admin（上传/删除图片需要管理密钥）。
"""
from __future__ import annotations

import hmac
import os
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, abort, g, jsonify, request, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge

ROOT = Path(__file__).resolve().parent.parent          # 前端静态文件所在目录
PUBLIC_DIRS = ("src", "images", "font")                 # 只托管这些子目录，避免暴露 .git、server/ 源码等

# 通过文件头（魔数）判断真实图片类型，不信任客户端给的文件名/类型
SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpg"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
)


def sniff_image(head: bytes):
    for magic, ext in SIGNATURES:
        if head.startswith(magic):
            return ext
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def create_app(data_dir: str | None = None, admin_token: str | None = None,
               max_upload_mb: int | None = None) -> Flask:
    app = Flask(__name__, static_folder=None)
    token = admin_token if admin_token is not None else os.environ.get("ADMIN_TOKEN", "")
    if len(token) < 8:
        raise RuntimeError("请设置至少 8 位的环境变量 ADMIN_TOKEN（后台管理密钥），例如：ADMIN_TOKEN=change-me-please python server/app.py")
    data = Path(data_dir or os.environ.get("DATA_DIR") or ROOT / "server" / "data")
    upload_dir = data / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    db_path = data / "pictures.db"
    max_mb = max_upload_mb or int(os.environ.get("MAX_UPLOAD_MB", "10"))
    app.config["MAX_CONTENT_LENGTH"] = max_mb * 1024 * 1024 + 4096   # 留出表单开销
    cors_origin = os.environ.get("CORS_ORIGIN", "")                  # 前端与后端分开部署时才需要

    # ---------- 数据库 ----------
    def db() -> sqlite3.Connection:
        if "db" not in g:
            g.db = sqlite3.connect(db_path)
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    with sqlite3.connect(db_path) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS pictures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            filename TEXT NOT NULL UNIQUE, tag TEXT NOT NULL DEFAULT '')""")

    # ---------- 工具 ----------
    def authorized() -> bool:
        supplied = request.form.get("token") or ""
        header = request.headers.get("Authorization", "")
        if header.startswith("Bearer "):
            supplied = header[7:]
        return hmac.compare_digest(supplied.encode(), token.encode())

    def as_json(row: sqlite3.Row) -> dict:
        return {"ID": row["id"], "CreatedAt": row["created_at"], "UpdatedAt": row["updated_at"],
                "DeletedAt": None, "Url": f"/Files/{row['filename']}", "Tag": row["tag"]}

    @app.after_request
    def headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        if cors_origin:
            resp.headers["Access-Control-Allow-Origin"] = cors_origin
            resp.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            resp.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
        return resp

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_):
        return jsonify(error=f"文件过大（上限 {max_mb}MB）"), 400

    # ---------- 图片 API ----------
    @app.route("/api/picture", methods=["OPTIONS"])
    @app.route("/api/picture/<path:_>", methods=["OPTIONS"])
    def preflight(_=None):
        return "", 204

    @app.post("/api/picture")
    def upload():
        if not authorized():
            return jsonify(error="token 不正确"), 403
        file = request.files.get("file")
        if file is None:
            return jsonify(error="缺少 file"), 400
        raw = file.read(max_mb * 1024 * 1024 + 1)
        if len(raw) > max_mb * 1024 * 1024:
            return jsonify(error=f"文件过大（上限 {max_mb}MB）"), 400
        ext = sniff_image(raw[:16])
        if ext is None:
            return jsonify(error="只支持 png / jpg / gif / webp 图片"), 400
        tag = (request.form.get("tag") or "").strip()[:32]
        name = f"{int(time.time())}-{uuid.uuid4().hex[:8]}.{ext}"   # 随机文件名，不使用客户端提供的名字
        try:
            (upload_dir / name).write_bytes(raw)
            ts = now()
            cur = db().execute("INSERT INTO pictures (created_at, updated_at, filename, tag) VALUES (?,?,?,?)",
                               (ts, ts, name, tag))
            db().commit()
        except OSError:
            return jsonify(error="服务器保存文件失败"), 500
        return jsonify(filename=name, id=cur.lastrowid)

    @app.get("/api/picture")
    def list_pictures():
        try:
            page = max(int(request.args.get("page", 0)), 0)
            size = min(max(int(request.args.get("page_size", 20)), 1), 200)
        except ValueError:
            return jsonify(error="page / page_size 必须是整数"), 400
        tag = request.args.get("tag", "")     # 空 = “工作使用”，playground = “娱乐使用”
        rows = db().execute("SELECT * FROM pictures WHERE tag = ? ORDER BY id LIMIT ? OFFSET ?",
                            (tag, size, page * size)).fetchall()
        return jsonify(images=[as_json(r) for r in rows])

    @app.delete("/api/picture/<image_id>")
    def delete(image_id):
        if not authorized():        # 原 Picsrc 的删除接口没有鉴权，这里补上
            return jsonify(error="token 不正确"), 403
        if not image_id.isdigit():
            return jsonify(error="非法的 id"), 400
        row = db().execute("SELECT * FROM pictures WHERE id = ?", (int(image_id),)).fetchone()
        if row is None:
            return jsonify(error="没有找到该图片"), 404
        db().execute("DELETE FROM pictures WHERE id = ?", (row["id"],))
        db().commit()
        (upload_dir / row["filename"]).unlink(missing_ok=True)
        return jsonify(status="deleted")

    # ---------- 上传文件 ----------
    @app.get("/Files/<path:name>")
    def files(name):
        resp = send_from_directory(upload_dir, name, max_age=3600)
        resp.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
        return resp

    # ---------- 静态站点（白名单） ----------
    @app.get("/")
    def home():
        return send_from_directory(ROOT, "index.html")

    @app.get("/admin")
    def admin():
        return send_from_directory(ROOT, "upload.html")

    @app.get("/<path:path>")
    def static_site(path):
        parts = Path(path).parts
        if ".." in parts or not parts:
            abort(404)
        if len(parts) == 1 and parts[0].lower().endswith(".html"):
            return send_from_directory(ROOT, parts[0])
        if parts[0] in PUBLIC_DIRS and len(parts) > 1:
            return send_from_directory(ROOT, path)
        abort(404)

    return app


def main():
    app = create_app()
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8080")))


if __name__ == "__main__":
    main()
