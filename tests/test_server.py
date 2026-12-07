import io
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
from app import create_app  # noqa: E402

TOKEN = "test-token-123"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


@pytest.fixture
def client(tmp_path):
    app = create_app(data_dir=str(tmp_path), admin_token=TOKEN, max_upload_mb=1)
    return app.test_client()


def upload(client, data=PNG, token=TOKEN, tag=None, name="a.png"):
    form = {"file": (io.BytesIO(data), name)}
    if token is not None:
        form["token"] = token
    if tag is not None:
        form["tag"] = tag
    return client.post("/api/picture", data=form, content_type="multipart/form-data")


def test_requires_strong_admin_token(tmp_path):
    with pytest.raises(RuntimeError):
        create_app(data_dir=str(tmp_path), admin_token="short")


def test_upload_needs_token(client):
    assert upload(client, token=None).status_code == 403
    assert upload(client, token="wrong").status_code == 403
    assert client.get("/api/picture").get_json()["images"] == []


def test_upload_and_list_by_tag(client):
    r = upload(client)
    assert r.status_code == 200 and r.get_json()["id"] == 1
    upload(client, data=JPG, tag="playground", name="b.jpg")
    work = client.get("/api/picture?page=0&page_size=10").get_json()["images"]
    play = client.get("/api/picture?page=0&page_size=10&tag=playground").get_json()["images"]
    assert [i["ID"] for i in work] == [1] and [i["ID"] for i in play] == [2]
    assert work[0]["Url"].startswith("/Files/") and work[0]["Url"].endswith(".png")
    assert set(work[0]) == {"ID", "CreatedAt", "UpdatedAt", "DeletedAt", "Url", "Tag"}


def test_pagination(client):
    for _ in range(3):
        upload(client)
    page1 = client.get("/api/picture?page=1&page_size=2").get_json()["images"]
    assert [i["ID"] for i in page1] == [3]
    assert client.get("/api/picture?page=x").status_code == 400


def test_rejects_non_images_even_with_image_name(client):
    r = upload(client, data=b"<script>alert(1)</script>", name="evil.png")
    assert r.status_code == 400


def test_rejects_oversize(client):
    assert upload(client, data=PNG + b"\x00" * (2 * 1024 * 1024)).status_code == 400


def test_uploaded_name_is_random_not_client_supplied(client):
    r = upload(client, name="../../etc/passwd.png")
    assert r.status_code == 200 and "passwd" not in r.get_json()["filename"]


def test_serve_uploaded_file_safely(client):
    name = upload(client).get_json()["filename"]
    r = client.get("/Files/" + name)
    assert r.status_code == 200 and r.headers["X-Content-Type-Options"] == "nosniff"
    assert client.get("/Files/../pictures.db").status_code == 404


def test_delete_requires_token_and_validates(client):
    upload(client)
    assert client.delete("/api/picture/1").status_code == 403
    assert client.delete("/api/picture/abc", headers={"Authorization": "Bearer " + TOKEN}).status_code == 400
    assert client.delete("/api/picture/99", headers={"Authorization": "Bearer " + TOKEN}).status_code == 404
    assert client.delete("/api/picture/1", headers={"Authorization": "Bearer " + TOKEN}).status_code == 200
    assert client.get("/api/picture").get_json()["images"] == []


def test_site_pages_served(client):
    assert client.get("/").status_code == 200
    assert client.get("/admin").status_code == 200
    for page in ("Wall.html", "Ex.a.html", "Intro.html", "About.html", "upload.html"):
        assert client.get("/" + page).status_code == 200, page
    assert client.get("/src/config.js").status_code == 200


@pytest.mark.parametrize("path", [
    "/.git/config", "/server/app.py", "/tests/test_server.py", "/docs/picsrc-api.md",
    "/README.md", "/src/../server/app.py", "/%2e%2e/server/app.py", "/server/data/pictures.db",
])
def test_nothing_else_is_exposed(client, path):
    assert client.get(path).status_code == 404
