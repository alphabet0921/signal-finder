"""오늘의 관심종목: 이름 찾기, 기준가, 거래 터짐, 돈 흐름, 시세 조회."""
import asyncio, datetime as dt, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
import favs

NOW = dt.datetime(2026, 12, 30, 10, 0, tzinfo=favs.KST)


@pytest.fixture(autouse=True)
def tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(favs, "PATH", str(tmp_path / "f.json"))


def m1(hhmm, c, v, day="2026-12-30"):
    """시작 시각이 hhmm인 1분봉을 토스처럼 끝나는 시각으로 적는다."""
    t = dt.datetime.fromisoformat(f"{day}T{hhmm}:00+09:00") + dt.timedelta(minutes=1)
    return {"t": t.isoformat(), "o": c, "h": c, "l": c, "c": c, "v": v}


def test_find():
    n = {"1": "씨메스로보틱스", "2": "노타", "3": "한화솔루션", "4": "한화솔루션우", "5": "HD현대에너지솔루션", "6": "한화"}
    assert favs.find(n, "씨메스") == "1" and favs.find(n, "한화") == "6" and favs.find(n, "한화 솔루션") == "3"
    assert favs.find(n, "없는이름", "hd현대에너지솔루션") == "5" and favs.find(n, "한") is None and favs.find(n, "한화솔") is None


def test_list_edit_survives_restart():
    names = {"1": "노타", "2": "스피어", "3": "삼성전자"}
    f = favs.Favs(names)
    assert set(f.symbols()) == {"1", "2"}
    assert f.add("삼성전자, 노타\n없는종목", "대형주") == ["없는종목"]
    f.remove("2")
    assert favs.Favs(names).symbols() == ["1", "3"]


def test_base_price_follows_the_day_of_the_price():
    f = favs.Favs({"1": "노타"})
    f.closes["1"] = [("2026-12-28", 100.0), ("2026-12-29", 120.0)]
    f.px["1"] = (120.0, "2026-12-29T19:59:00+09:00")
    r = f.view(NOW)["rows"][0]
    assert not r["live"] and r["change"] == pytest.approx(0.2)      # 아직 오늘 체결이 없으면 어제 등락률
    f.px["1"] = (126.0, "2026-12-30T08:00:03+09:00")
    r = f.view(NOW)["rows"][0]
    assert r["live"] and r["at"] == "08:00" and r["change"] == pytest.approx(0.05)
    f.closes["1"].append(("2026-12-30", 126.0))                     # 오늘 일봉이 생겨도 기준가는 어제 종가
    assert f.view(NOW)["rows"][0]["change"] == pytest.approx(0.05)


def test_surge_uses_calendar_minutes():
    b = [{"t": f"2026-12-30T09:{i:02d}", "o": 1e4, "h": 1e4, "l": 1e4, "c": 1e4, "v": 1000} for i in range(30, 40)]
    hit = {"t": "2026-12-30T09:40", "o": 1e4, "h": 1.02e4, "l": 1e4, "c": 1.02e4, "v": 40000}
    assert favs.surge(b + [hit]) == "2026-12-30T09:40"
    assert favs.surge(b + [{**hit, "c": 1.005e4}]) is None and favs.surge(b + [{**hit, "v": 7000}]) is None
    assert favs.surge([{**x, "t": x["t"].replace("T09", "T08")} for x in b] + [{**hit, "t": "2026-12-30T08:40"}]) is None


def test_flow():
    f = favs.Favs({"1": "노타"})
    bars = [m1("08:10", 100, 9e9)] + [m1(f"09:{i:02d}", 100, 10) for i in range(60)]
    bars[-5:] = [m1(f"09:{i}", 100, 30) for i in range(55, 60)]
    f.put_bars("1", bars)
    total, last, x = favs.flow(list(f.bars["1"].values()), NOW)
    assert total == 55 * 1000 + 5 * 3000 and last == 15000 and x == pytest.approx(3)     # 프리마켓 거래는 섞지 않는다
    pre = favs.flow(list(f.bars["1"].values())[:1], NOW.replace(hour=8, minute=12))
    assert pre[0] == pre[1] == 9e11 and pre[2] is None


def test_new_day_drops_old_bars_and_groups_minutes():
    f = favs.Favs({"1": "노타"})
    f.put_bars("1", [m1("15:00", 90, 1, "2026-12-29")])
    f.put_bars("1", [m1("09:00", 100, 1), m1("09:02", 110, 2), m1("09:03", 105, 3)])
    assert [(r[0], r[4], r[5]) for r in f.chart("1", 3)["d"]] == [("09:00", 110, 3), ("09:03", 105, 3)]


def test_fetch_with_toss_shapes():
    class T:
        async def prices(self, s): return [{"symbol": x, "lastPrice": "110", "timestamp": None, "currency": "KRW"} for x in s]
        async def daily_candles(self, s, n): return [{"t": "2026-12-28", "c": 100.0}, {"t": "2026-12-29", "c": 110.0}]
        async def minute_candles(self, s, n): return [m1("15:00", 110, 5, "2026-12-29")]
        async def nxt(self, s): return {"1": True}
    f = favs.Favs({"1": "노타"})
    asyncio.run(favs.prices(T(), f)); asyncio.run(favs.candles(T(), f, False))
    r = f.view(NOW)["rows"][0]
    assert r["change"] == pytest.approx(0.1) and r["nxt"] is True and r["won"] == 550
