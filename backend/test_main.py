import os
import sys
import tempfile

# Use a temporary database, so your real documents are not touched
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(tempfile.mkdtemp())

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_only_shared_users_can_open():
    alice = {"X-User": "alice"}
    bob = {"X-User": "bob"}
    carol = {"X-User": "carol"}

    doc = client.post("/api/documents", json={"title": "Secret"}, headers=alice).json()
    url = f"/api/documents/{doc['id']}"

    assert client.get(url, headers=bob).status_code == 404
    client.post(url + "/share", json={"username": "bob"}, headers=alice)
    assert client.get(url, headers=bob).status_code == 200
    assert client.get(url, headers=carol).status_code == 404