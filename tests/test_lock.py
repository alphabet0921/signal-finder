"""잠금: 로고만 열려 있고, 등록된 기기에서 핀이 맞아야 자료가 나온다."""
import os, time
import pytest
from fastapi.testclient import TestClient
import lock, server


@pytest.fixture
def web(tmp_path, monkeypatch):
    monkeypatch.setattr(lock, "PATH", str(tmp_path / "auth.json"))
    monkeypatch.setattr(lock, "data", {"pin": None, "devices": {}})
    monkeypatch.setattr(lock, "sessions", {})
    monkeypatch.setattr(lock, "wrong", [])
    monkeypatch.setattr(server, "APP_PASSWORD", "pw")
    return lambda: TestClient(server.app)       # with 로 열지 않아 점검 작업은 돌지 않는다


def post(c, k, **b):
    return c.post(f"/api/auth/{k}", json=b)


def ready(c, pin="2580"):
    assert post(c, "password", password="pw").status_code == 200 and post(c, "setpin", pin=pin).status_code == 200
    return c


def test_only_icons_are_open(web):
    c = web()
    for path in ("/manifest.json", "/icon-192.png", "/icon-512.png", "/icon-180.png"):
        assert c.get(path).status_code == 200
    for path in ("/study.js", "/api/market", "/api/trade", "/docs", "/openapi.json", "/manifest.json/", "/api/auth/state/"):
        assert c.get(path, follow_redirects=False).status_code == 401, path
    assert 'id="pad"' in c.get("/").text and post(c, "setpin", pin="2580").status_code == 400
    assert c.get("/", headers={"Authorization": "Basic eDpwdw=="}).text == c.get("/").text      # 예전 로그인으로 핀을 건너뛰지 못한다


def test_password_then_pin(web):
    c = web()
    assert post(c, "password", password="no").status_code == 401
    assert post(c, "password", password="pw").status_code == 200
    assert c.get("/api/trade").status_code == 401                 # 핀을 정하기 전에는 아직 잠겨 있다
    assert [post(c, "setpin", pin=p).status_code for p in ("1234", "0000", "12a4", "٣٤٥٦", 2580)] == [400] * 5
    assert post(c, "setpin", pin="2580").status_code == 200 and c.get("/api/trade").status_code == 200
    assert post(c, "setpin", pin="1470").status_code == 400       # 핀을 바꾸려면 비밀번호가 다시 필요하다
    assert os.stat(lock.PATH).st_mode & 0o077 == 0 and "2580" not in open(lock.PATH).read()
    lock.sessions.clear()                                         # 서버를 다시 켠 것과 같다
    assert c.get("/api/auth/state").json()["need"] == "pin" and c.get("/api/trade").status_code == 401
    assert post(c, "pin", pin="2580").status_code == 200 and c.get("/api/trade").status_code == 200


def test_idle_locks(web):
    c = ready(web())
    for s in lock.sessions.values():
        s["at"] = time.time() - lock.IDLE - 1
    assert c.get("/api/trade").status_code == 401


def test_wrong_pin_drops_device(web):
    c, stranger = ready(web()), web()
    lock.sessions.clear()
    assert post(stranger, "pin", pin="2580").json()["left"] == 0  # 등록 안 된 기기는 맞는 핀도 안 된다
    assert [post(c, "pin", pin="1111").json()["left"] for _ in range(5)] == [4, 3, 2, 1, 0]
    assert post(c, "pin", pin="2580").status_code == 401 and c.get("/api/auth/state").json()["need"] == "password"


def test_right_pin_resets_count(web):
    c = ready(web())
    for _ in range(3):
        assert post(c, "pin", pin="1111").json()["left"] == 4 and post(c, "pin", pin="2580").status_code == 200


def test_password_guessing_is_slowed(web):
    c = web()
    assert [post(c, "password", password=str(i)).status_code for i in range(6)] == [401] * 5 + [429]
    assert post(c, "password", password="pw").status_code == 429
    lock.wrong[:] = [(ip, t - lock.PW_WAIT) for ip, t in lock.wrong]
    assert post(c, "password", password="pw").status_code == 200
