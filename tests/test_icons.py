"""로고 파일만 비밀번호 없이 열리고, 나머지는 막혀 있어야 한다."""
import base64
from fastapi.testclient import TestClient
import server


def test_only_icons_are_open(monkeypatch):
    monkeypatch.setattr(server, "APP_PASSWORD", "pw")
    c = TestClient(server.app)          # with 로 열지 않아 점검 작업은 돌지 않는다
    for path in ("/manifest.json", "/icon-192.png", "/icon-512.png", "/icon-180.png"):
        assert c.get(path).status_code == 200
    for i in c.get("/manifest.json").json()["icons"]:
        assert c.get(i["src"]).headers["content-type"] == "image/png"
    for path in ("/", "/study.js", "/api/market", "/api/trade", "/icon-192.png/../api/market", "/manifest.json/"):
        assert c.get(path, follow_redirects=False).status_code == 401
    assert c.get("/", headers={"Authorization": "Basic " + base64.b64encode(b"x:pw").decode()}).status_code == 200
