"""자화전자 2026-12-21 저녁 차트(캡처를 눈으로 옮긴 값)가 '내일 아침' 목록에 잡히는지 확인한다."""
import datetime as dt, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import intraday, morning

# 12월 초부터 (시가, 고가, 저가, 종가, 거래량 만 주)
TAIL = [(12900, 14700, 12800, 14600, 20), (14600, 17000, 14500, 16900, 45), (17000, 21300, 16300, 16600, 40), (16600, 17500, 16200, 16400, 15),
        (16400, 18100, 16300, 17700, 25), (17800, 18200, 16100, 16300, 22), (16300, 17000, 16200, 16800, 12), (16600, 17600, 16300, 17500, 14),
        (17400, 18200, 17200, 17900, 15), (18000, 18600, 17300, 17400, 14), (17000, 17200, 16400, 16950, 9), (16900, 17200, 16700, 16900, 8),
        (16900, 17000, 16200, 16800, 7), (16700, 17100, 16300, 16560, 8),
        (16770, 21500, 16700, 21500, 316), (22700, 24900, 22500, 23700, 580), (23600, 25300, 22700, 23550, 242)]
TODAY = (24040, 27000, 24000, 24550, 505)


def jahwa():
    """448일선 약 23,900원, 224일선 약 30,400원, 112일선 약 22,900원이 되도록 앞부분을 채운다."""
    n = len(TAIL)
    closes = [17400] * 224 + [38000] * 112
    rest = 112 - n
    need = 22900 * 112 - sum(x[3] for x in TAIL)
    top = 2 * need / rest - 13000
    closes += [top + (13000 - top) * i / (rest - 1) for i in range(rest)]
    rows = [(p, p * 1.01, p * 0.99, p, 20) for p in closes] + TAIL
    days, d = [], dt.date(2026, 12, 21)
    while len(days) < len(rows):
        if d.weekday() < 5:
            days.append(d.isoformat())
        d -= dt.timedelta(days=1)
    return [{"t": t, "o": o, "h": h, "l": l, "c": c, "v": v * 1e4} for t, (o, h, l, c, v) in zip(reversed(days), rows)]


def today():
    o, h, l, c, v = TODAY
    return {"t": "2026-12-22", "o": o, "h": h, "l": l, "c": c, "v": v * 1e4}


def fresh(tmp_path):
    morning.PATH = str(tmp_path / "m.json")
    morning.data.update(asof="", final=False, picks=[], stats={}, history=[])


def test_jahwa_evening_pick():
    c = jahwa()
    p = morning.pick(c)
    k = morning.card("033240", "자화전자", c, p)
    print({x: k[x] for x in ("key", "key_name", "stop", "target", "chase")}, k["why"], [t["name"] for t in k["theory"]])
    assert k["key_name"] == "448일선" and 23600 <= k["key"] <= 24040     # 다음 날 시초가가 이 선 위였다
    assert 22600 <= k["stop"] <= 23000 and k["target"] > 25000
    assert morning.pick(c[:-2]) is None and morning.pick(c[:-1]) is None    # 상한가 날, 거래 터진 날은 아님
    assert morning.pick(c + [today()]) is None                              # 이미 움직인 오늘 저녁도 아님


def test_build_then_review(tmp_path):
    fresh(tmp_path)
    c, K = jahwa(), intraday.KST
    # 장중(12/22 14시)에 처음 켜도 어제 종가 기준 목록이 나온다
    b = morning.Build(dt.datetime(2026, 12, 22, 14, 0, tzinfo=K))
    assert b.feed("033240", "자화전자", c + [today()]) and b.finish()
    assert morning.data["asof"] == "2026-12-21" and [p["stock"] for p in morning.data["picks"]] == ["자화전자"]
    # 같은 날 14:50 점검은 목록을 건드리지 않는다
    b = morning.Build(dt.datetime(2026, 12, 22, 14, 50, tzinfo=K))
    assert not b.feed("033240", "자화전자", c + [today()]) and not b.finish()
    # 저녁에는 새 목록으로 바뀌고, 어제 목록은 복기로 간다
    for h in (15, 20):
        b = morning.Build(dt.datetime(2026, 12, 22, h, 40, tzinfo=K))
        assert b.feed("033240", "자화전자", c + [today()]) and b.finish()
    assert morning.data["asof"] == "2026-12-22" and morning.data["picks"] == [] and morning.data["final"]
    assert len(morning.data["history"]) == 1
    r = morning.data["history"][0]["rows"][0]
    assert r["start"] == "above" and round(r["high"], 3) == round(27000 / 24040 - 1, 3)
    morning.data["asof"] = ""
    morning.load()
    assert morning.data["asof"] == "2026-12-22"


def test_live_scenarios():
    c = jahwa()
    p = morning.card("033240", "자화전자", c, morning.pick(c))
    bar = lambda t, o, cl: {"t": "2026-12-22T" + t, "o": o, "h": max(o, cl), "l": min(o, cl), "c": cl, "v": 1}
    f = lambda *b: morning.live(p, list(b), "2026-12-22")
    assert f() is None and f(bar("08:30", 24100, 24200))["kind"] == "above" and f(bar("08:30", 24100, 24200))["open"] is None
    assert f(bar("08:30", 1, 1), bar("09:00", 24050, 24500))["open"] == 24050
    assert f(bar("09:00", 23300, 23300))["kind"] == "below" and f(bar("09:00", 25500, 25600))["kind"] == "chase"
    assert f(bar("09:00", 24050, 24000), bar("09:05", 24000, 22000))["kind"] == "out"


def test_stats_count_next_day():
    s = morning.test(jahwa() + [today()])
    assert s["pick"][0] == 1 and s["pick"][1] == 1 and s["pick"][2] == 0 and s["all"][0] >= s["pick"][0]


class FakeToss:
    async def all_stocks(self, m):
        return [{"symbol": "033240", "name": "자화전자"}] if m == "KOSPI" else []

    async def rankings(self, typ, dur):
        return [{"symbol": "033240"}]

    async def daily_candles(self, sym, count=560):
        return jahwa()


def test_real_scan_builds_morning_list(tmp_path, monkeypatch):
    import asyncio, server
    fresh(tmp_path)
    monkeypatch.setattr(server.law, "PATH", str(tmp_path / "l.json"))
    monkeypatch.setattr(server.law, "data", dict(server.law.data))
    old = dict(server.names)
    server.names.clear()
    try:
        asyncio.run(server.scan_real(FakeToss()))
        assert [p["stock"] for p in morning.data["picks"]] == ["자화전자"] and os.path.exists(morning.PATH)
    finally:
        server.names.clear()
        server.names.update(old)


def test_empty_day_still_moves_date(tmp_path):
    fresh(tmp_path)
    morning.data["asof"] = "2026-12-21"            # 어제도 0개, 오늘도 0개
    b = morning.Build(dt.datetime(2026, 12, 22, 15, 36, tzinfo=intraday.KST))
    assert b.feed("033240", "자화전자", jahwa() + [today()]) and b.finish()
    assert morning.data["asof"] == "2026-12-22" and morning.data["picks"] == []
