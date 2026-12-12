import os
import sys
import tempfile

# Use a temporary database, so your real documents are not touched
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(tempfile.mkdtemp())

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)
alice = {"X-User": "alice"}
bob = {"X-User": "bob"}
carol = {"X-User": "carol"}


def new_doc(title="Secret"):
    doc = client.post("/api/documents", json={"title": title}, headers=alice).json()
    return doc, f"/api/documents/{doc['id']}"


def test_only_shared_users_can_open():
    _, url = new_doc()
    assert client.get(url, headers=bob).status_code == 404
    client.post(url + "/share", json={"username": "bob"}, headers=alice)
    assert client.get(url, headers=bob).status_code == 200
    assert client.get(url, headers=carol).status_code == 404


def test_view_only_user_cannot_edit_or_share():
    doc, url = new_doc()
    client.post(url + "/share", json={"username": "bob", "role": "view"}, headers=alice)
    change = {"title": "Changed", "content": "", "version": doc["version"]}
    assert client.put(url, json=change, headers=bob).status_code == 403
    assert client.post(url + "/share", json={"username": "carol"}, headers=bob).status_code == 403


def test_old_version_cannot_overwrite():
    doc, url = new_doc()
    change = {"title": "First", "content": "<p>one</p>", "version": doc["version"]}
    assert client.put(url, json=change, headers=alice).status_code == 200
    assert client.put(url, json=change, headers=alice).status_code == 409


def test_formatting_is_saved_and_scripts_are_removed():
    doc, url = new_doc()
    content = "<h1>Hi</h1><p><strong>b</strong><em>i</em><u>u</u></p><ul><li><p>x</p></li></ul>"
    change = {"title": "T", "content": content + "<script>alert(1)</script>", "version": doc["version"]}
    client.put(url, json=change, headers=alice)
    assert client.get(url, headers=alice).json()["content"] == content


def test_import_accepts_markdown_and_rejects_pdf():
    ok = client.post("/api/documents/import", files={"file": ("notes.md", b"# Title")}, headers=alice)
    assert ok.json()["content"] == "<h1>Title</h1>"
    bad = client.post("/api/documents/import", files={"file": ("a.pdf", b"x")}, headers=alice)
    assert bad.status_code == 400


def test_owner_can_remove_access():
    _, url = new_doc()
    client.post(url + "/share", json={"username": "bob"}, headers=alice)
    assert client.delete(url + "/share/bob", headers=bob).status_code == 403
    assert client.delete(url + "/share/bob", headers=alice).json()["shares"] == []
    assert client.get(url, headers=bob).status_code == 404


def test_comments_need_access():
    _, url = new_doc()
    note = {"text": "Looks good"}
    assert client.post(url + "/comments", json=note, headers=bob).status_code == 404
    client.post(url + "/share", json={"username": "bob", "role": "view"}, headers=alice)
    assert client.post(url + "/comments", json=note, headers=bob).status_code == 200
    assert client.get(url, headers=alice).json()["comments"][0]["author"] == "bob"