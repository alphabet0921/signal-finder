"""앱 잠금. 처음 쓰는 기기는 비밀번호로 한 번 등록하고, 그다음부터는 핀 네 자리로 연다.

네 자리는 만 가지뿐이라 인터넷에 그대로 두면 금방 뚫린다. 그래서 등록된 기기에서만 핀을 받고,
다섯 번 틀리면 그 기기의 등록을 지워 다시 비밀번호를 묻는다.
"""
from __future__ import annotations
import hashlib, hmac, json, os, re, secrets, threading, time

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "auth.json")
IDLE = 10 * 60                  # 화면을 떠난 지 10분이 지나면 다시 잠근다 (열려 있는 화면은 30초마다 신호를 보낸다)
TRIES = 5
PW_TRIES, PW_WAIT = 5, 15 * 60  # 비밀번호는 한 곳에서 15분에 5번까지
PW_ALL = 60                     # 여러 곳에서 나눠 시도해도 15분에 60번까지
DEVICES = 10
data = {"pin": None, "devices": {}}
sessions: dict[str, dict] = {}  # 서버를 다시 켜면 비워져 핀을 다시 묻는다
wrong: list[tuple] = []
_mutex = threading.Lock()       # 동시에 여러 번 보내 횟수 제한을 피하지 못하게


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            data.update(json.load(f))
    except (OSError, ValueError):
        pass


def save():
    with open(os.open(PATH + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(PATH + ".tmp", PATH)


def key(token):
    return hashlib.sha256((token or "").encode()).hexdigest()


def digest(pin, salt):
    return hashlib.scrypt(pin.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1).hex()


def easy(pin):
    d = [int(b) - int(a) for a, b in zip(pin, pin[1:])]
    return len(set(d)) == 1 and d[0] in (-1, 0, 1)


def alive(token, now=None):
    """열려 있는 세션이면 시간을 늘려 주고 True."""
    now, s = now or time.time(), sessions.get(key(token))
    if not token or not s:
        return False
    if now - s["at"] > IDLE:
        sessions.pop(key(token), None)
        return False
    s["at"] = now
    return True


def known(device):
    return bool(device) and key(device) in data["devices"]


def begin(device, fresh=False):
    """새 세션. fresh 는 방금 비밀번호로 들어왔다는 뜻이고, 그때만 핀을 정할 수 있다."""
    now = time.time()
    for k in [k for k, s in sessions.items() if now - s["at"] > IDLE]:
        del sessions[k]
    token = secrets.token_urlsafe(32)
    sessions[key(token)] = {"at": now, "device": key(device), "fresh": fresh}
    return token


def need(session, device):
    s = sessions.get(key(session)) if alive(session) else None
    if s:
        return None if data["pin"] else "setpin" if s["fresh"] else "password"
    return "pin" if data["pin"] and known(device) else "password"


def by_password(given, right, ip):
    """맞으면 (세션, 기기), 틀리면 None, 너무 많이 틀렸으면 남은 초."""
    with _mutex:
        now = time.time()
        wrong[:] = [w for w in wrong if now - w[1] < PW_WAIT]
        mine = [w for w in wrong if w[0] == ip]
        if len(mine) >= PW_TRIES or len(wrong) >= PW_ALL:
            return int(PW_WAIT - (now - (mine or wrong)[0][1])) + 1
        if not hmac.compare_digest(str(given).encode(), right.encode()):
            wrong.append((ip, now))
            return None
        device = secrets.token_urlsafe(32)
        data["devices"][key(device)] = {"at": now, "fails": 0}
        for k in sorted(data["devices"], key=lambda k: data["devices"][k]["at"])[:-DEVICES]:
            del data["devices"][k]
        save()
        return begin(device, True), device


def by_pin(pin, device):
    """맞으면 세션, 틀리면 남은 횟수(0이면 비밀번호부터 다시)."""
    with _mutex:
        d = data["devices"].get(key(device)) if known(device) else None
        if not d or not data["pin"]:
            return 0
        d["fails"] += 1         # 먼저 적어 두고 맞으면 지운다. 확인 도중 서버가 꺼져도 횟수가 남는다
        save()
        if hmac.compare_digest(digest(str(pin), data["pin"]["salt"]), data["pin"]["hash"]):
            d.update(fails=0, at=time.time())
            save()
            return begin(device)
        if d["fails"] >= TRIES:
            del data["devices"][key(device)]
            save()
            return 0
        return TRIES - d["fails"]


def set_pin(pin, session):
    """정했으면 None, 안 되면 이유."""
    if not alive(session) or not sessions[key(session)]["fresh"]:
        return "비밀번호를 먼저 입력해 주세요."
    if not isinstance(pin, str) or not re.fullmatch(r"[0-9]{4}", pin):
        return "숫자 네 자리로 정해 주세요."
    if easy(pin):
        return "1234나 0000처럼 쉬운 번호는 쓸 수 없어요."
    with _mutex:
        salt = secrets.token_hex(16)
        data["pin"] = {"salt": salt, "hash": digest(pin, salt)}
        save()
        mine = key(session)
        sessions[mine]["fresh"] = False
        for k in [k for k in sessions if k != mine]:
            del sessions[k]     # 핀이 바뀌면 다른 화면은 다시 잠근다
    return None
