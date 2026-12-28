"""사용자가 보내준 5분봉 예시(2026-12-22)를 눈으로 옮긴 차트에서, 3파가 언덕을 넘는 순간 잡히는지 확인한다."""
import asyncio, datetime as dt, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import intraday, themes, wave

# (시가, 고가, 저가, 종가)를 사진 속 세로 픽셀로 읽은 값. 위로 갈수록 작다. 첫 봉이 08:05.
PIX = [(1297, 1290, 1350, 1332), (1330, 1318, 1335, 1318), (1318, 1316, 1335, 1325), (1320, 1313, 1321, 1315), (1316, 1311, 1317, 1312),
       (1312, 1290, 1313, 1297), (1292, 1280, 1295, 1285), (1288, 1262, 1290, 1268), (1268, 1266, 1278, 1276), (1276, 1246, 1277, 1252),
       (1253, 1251, 1254, 1252), (1252, 1250, 1253, 1251), (1234, 1143, 1245, 1242), (1240, 1218, 1265, 1258), (1258, 1225, 1314, 1313),
       (1312, 1293, 1314, 1307), (1306, 1300, 1320, 1312), (1312, 1310, 1340, 1316), (1316, 1306, 1338, 1311), (1322, 1308, 1330, 1311),
       (1311, 1310, 1325, 1322), (1322, 1311, 1335, 1320), (1320, 1312, 1337, 1318), (1318, 1297, 1320, 1312), (1325, 1248, 1330, 1257),
       (1257, 1255, 1275, 1263), (1270, 1229, 1272, 1248), (1248, 1180, 1250, 1206), (1200, 1185, 1227, 1193), (1193, 1172, 1200, 1178),
       (1178, 1158, 1190, 1165), (1167, 1116, 1170, 1118), (1118, 965, 1120, 968), (970, 915, 1003, 922)]
VOL = [2, 1, 1, 1, 1, 1, 1, 1, 1, 2, 1, 2, 12, 6, 6, 2, 1, 1, 1, 1, 2, 1, 1, 2, 4, 4, 7, 9, 5, 5, 6, 14, 60, 22]


def won(y):
    return 403000 - (y - 643) * 60.3


def photo():
    t0 = dt.datetime(2026, 12, 21, 18, 0)
    out = [{"t": (t0 + dt.timedelta(minutes=5 * i)).strftime("%Y-%m-%dT%H:%M"), "o": won(1318), "h": won(1314), "l": won(1322), "c": won(1318), "v": 1000}
           for i in range(24)]
    t0 = dt.datetime(2026, 12, 22, 8, 5)
    for i, ((o, h, l, c), v) in enumerate(zip(PIX, VOL)):
        out.append({"t": (t0 + dt.timedelta(minutes=5 * i)).strftime("%Y-%m-%dT%H:%M"), "o": won(o), "h": won(h), "l": won(l), "c": won(c), "v": v * 1000})
    return out


def test_photo_ready_then_break():
    c = photo()
    stages = {c[i]["t"][11:]: (wave.find(c[:i + 1]) or {}).get("stage") for i in range(30, len(c))}
    first_ready = min(t for t, s in stages.items() if s == "ready")
    hits = {k: (bar, w) for bar, w, k in wave.replay(c, "2026-12-22")}
    bar, w = hits["break"]
    assert first_ready < bar["t"][11:] == "10:20"      # 급등 봉(10:45)보다 25분 먼저
    assert 0.9 < w["retr"] <= 1.05 and w["L2"] < w["stop"] < w["entry"] < w["t1"] < w["t2"]
    assert wave.find(c) is None                        # 이미 날아간 뒤에는 안 뜬다


def test_photo_rides_5ma_before_burst():
    c = photo()
    bar, w = {k: (bar, w) for bar, w, k in wave.replay(c, "2026-12-22")}["ride"]
    print("ride at", bar["t"], round(bar["c"]), w["stop"], w["t1"])
    assert bar["t"][11:] <= "10:20" and w["stop"] < w["entry"] < w["t1"]
    burst = next(x for x in c if x["t"] > bar["t"] and x["c"] / x["o"] - 1 > wave.PARAMS["burst"])
    assert burst["t"][11:] >= "10:40"                  # 큰 봉이 나오기 20분 이상 전


def test_losing_20ma_is_not_ride():
    c = photo()
    for i, x in enumerate(c):
        if "09:35" <= x["t"][11:] <= "09:45" and x["t"].startswith("2026-12-22"):
            c[i] = {**x, "c": x["c"] * 0.988, "l": x["l"] * 0.988}
    assert "ride" not in [k for _, _, k in wave.replay(c, "2026-12-22")]


def test_deeper_than_start_is_not_wave():
    c = photo()
    i = next(i for i, x in enumerate(c) if x["t"].endswith("09:55"))
    c[i] = {**c[i], "l": c[i]["l"] * 0.98}
    assert not wave.replay(c, "2026-12-22")


def test_noise_rarely_fires():
    n = {"ride": 0, "break": 0}
    for seed in range(200):
        r, p, c = random.Random(seed), 10000.0, []
        for i in range(150):
            q = p * (1 + r.gauss(0, 0.003))
            c.append({"t": (dt.datetime(2026, 12, 22, 8) + dt.timedelta(minutes=5 * i)).strftime("%Y-%m-%dT%H:%M"),
                      "o": p, "c": q, "h": max(p, q) * 1.001, "l": min(p, q) * 0.999, "v": 1e5 * r.uniform(.5, 1.5)})
            p = q
        for _, _, k in wave.replay(c, "2026-12-22"):
            n[k] += 1
    print("noise hits per 200 days:", n)
    assert max(n.values()) < 60


def test_to5_and_join():
    m = [{"t": f"2026-12-22T09:{i:02d}:00+09:00", "o": i, "h": i + 1, "l": i - 1, "c": i, "v": 1} for i in range(1, 16)]
    b = intraday.to5(m)
    assert [x["t"][11:] for x in b] == ["09:00", "09:05", "09:10"] and b[0]["o"] == 1 and b[0]["c"] == 5 and b[0]["v"] == 5
    assert intraday.join(b[:2], intraday.to5(m[3:])) == b     # 반쪽 첫 봉은 버리고 나머지만 갈아 끼움


class FakeToss:
    def __init__(self, bars):
        self.c, self.calls = bars, 0

    async def rankings(self, typ, dur):
        return [{"symbol": "A", "price": {"basePrice": "360000"}}, {"symbol": "ETF", "price": {"basePrice": "1"}}]

    async def older_minutes(self, sym, before):
        return [x for x in await self.minute_candles(sym, 10 ** 9) if x["t"] <= before][-200:]

    async def minute_candles(self, sym, count):
        self.calls += 1
        out = []
        for x in self.c:
            t = dt.datetime.fromisoformat(x["t"] + "+09:00")
            for k in range(1, 6):
                out.append({**x, "t": (t + dt.timedelta(minutes=k)).isoformat(), "v": x["v"] / 5, "o": x["o"] if k == 1 else x["c"]})
        return out[-count:]


def test_cycle_logs_break_once_and_reports_result():
    w, t = intraday.Watch({"A": "가"}), FakeToss(photo())
    asyncio.run(intraday.cycle(t, w))
    assert set(w.bars) == {"A"} and w.count("break") == 1       # 보통주만, 아침부터 되감기
    asyncio.run(intraday.cycle(t, w))
    assert w.count("break") == 1
    h = w.history("break")[0]
    assert h["end"] == "target" and h["at"] == "10:20" and h["best"] > 0.035
    assert {m[2] for m in h["chart"]["marks"]} == {"0", "1", "2", "돌파"}


def test_live_break_alerts_once():
    c, w = photo(), intraday.Watch({"A": "가"})
    i = next(i for i, x in enumerate(c) if x["t"].endswith("10:20"))
    now = dt.datetime(2026, 12, 22, 10, 22, tzinfo=intraday.KST)
    w.update("A", c[:i], now)
    assert not w.update("A", c[:i], now) and not w.now["A"]["broke"]
    assert w.update("A", c[:i + 1], now) and w.now["A"]["broke"]
    assert not w.update("A", c[:i + 1], now)


def test_theme_labels_prefer_narrow():
    S = [dict(sectorId="1", name="IT", depth=0, parentSectorId=None), dict(sectorId="2", name="반도체", depth=1, parentSectorId="1"),
         dict(sectorId="3", name="HBM", depth=2, parentSectorId="2"), dict(sectorId="4", name="로봇", depth=1, parentSectorId=None)]
    assert themes.label(S, {"1": ["A", "B"], "2": ["A", "B"], "3": ["A"], "4": ["A"]}) == {"A": ["HBM", "로봇"], "B": ["반도체"]}


def test_minutes_are_kept_and_backfilled():
    """새로 본 종목은 옛 분봉을 한 쪽씩 이어 받고, 다 받으면 멈춘다. 후보에서 빠진 종목은 버린다."""
    import asyncio, minutes
    day = lambda d: [{"t": f"2026-12-{d}T{9 + i // 12:02d}:{i % 12 * 5:02d}", "o": 100, "h": 101, "l": 99, "c": 100, "v": 5} for i in range(72)]
    toss = FakeToss([x for d in (17, 18, 21, 22, 23) for x in day(d)])
    w = intraday.Watch({"A": "가"})
    w.m1["옛"] = w.bars["옛"] = None
    asyncio.run(intraday.cycle(toss, w))
    assert set(w.m1) == {"A"} and len(w.m1["A"]) == 800 + 199 and intraday.short(w)
    for _ in range(12):
        asyncio.run(intraday.cycle(toss, w))
    b = w.m1["A"]
    assert len(b) == 72 * 5 * 5 and not intraday.short(w) and list(b.d) == sorted(set(b.d))
    calls = toss.calls
    asyncio.run(intraday.cycle(toss, w))
    assert toss.calls == calls + 1
