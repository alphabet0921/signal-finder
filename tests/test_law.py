"""거래량 법칙 칸: 최대 5개, 손절이 먼 종목 제외, 과거 계산, 날짜 넘김과 복기."""
import datetime as dt, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import intraday, law
from test_volume_law import chart

K = intraday.KST


def dated(c, last="2026-12-21"):
    days, d = [], dt.date.fromisoformat(last)
    while len(days) < len(c):
        if d.weekday() < 5:
            days.append(d.isoformat())
        d -= dt.timedelta(days=1)
    return [{**x, "t": t} for x, t in zip(c, reversed(days))]


def fresh(tmp_path):
    law.PATH = str(tmp_path / "l.json")
    law.data.update(asof="", final=False, picks=[], stats={}, history=[])


def bar(t, c, v=2e5):
    return {"t": t, "o": c, "h": c * 1.004, "l": c * 0.996, "c": c, "v": v}


def test_pick_and_price_range():
    done, wait = law.pick(dated(chart())), law.pick(dated(chart(rest=8, last=None)))
    assert done["done"] and not wait["done"]
    for c, p in ((chart(), done), (chart(rest=8, last=None), wait)):
        k = law.card("A", "가", dated(c), p)
        assert k["low"] < k["price"] <= k["high"] < k["target"] and 1 - k["low"] / k["high"] < 0.075


def test_far_stop_big_move_and_thin_stock_are_out():
    assert law.pick(dated(chart(rest=2))) is None                                # 급등 직후라 10일선이 멀다
    assert law.pick(dated(chart(last=0.06))) is None                             # 오늘 이미 많이 움직임
    assert law.pick([{**x, "v": x["v"] / 100} for x in dated(chart())]) is None  # 거래대금 부족


def test_trade_exits():
    c = dated([bar("", 100)] * 60)
    up = c + [bar("", 101 + i) for i in range(14)]
    assert round(law.trade(up, 59, 0, 1e9), 4) == round(111 / 101 - 1, 4)        # 다음 날 종가 101에 사서 10일 뒤
    assert law.trade(up, 59, 0, 100.5) is None                                   # 살 수 있는 가격보다 비싸면 안 산다
    down = c + [bar("", 100), bar("", 95), bar("", 90)] + [bar("", 50)] * 11
    assert round(law.trade(down, 59, 0, 1e9), 4) == -0.10                        # 이틀 연속 이탈한 날 판다
    assert law.trade(up[:65], 59, 0, 1e9) is None                                # 아직 결과가 안 나온 날은 안 센다


def test_top_five_then_review(tmp_path):
    fresh(tmp_path)
    c = dated(chart())
    b = law.Build(dt.datetime(2026, 12, 21, 15, 40, tzinfo=K))
    for i in range(7):
        assert b.feed(f"S{i}", f"종목{i}", c)
    assert b.finish() and len(law.data["picks"]) == 5 and not law.data["final"]
    b = law.Build(dt.datetime(2026, 12, 22, 14, 50, tzinfo=K))                   # 장중에는 안 바뀐다
    assert not b.feed("S0", "종목0", c + [bar("2026-12-22", c[-1]["c"])]) and not b.finish()
    b = law.Build(dt.datetime(2026, 12, 22, 20, 10, tzinfo=K))
    assert b.feed("S0", "종목0", c + [bar("2026-12-22", c[-1]["c"] * 1.1)]) and b.finish()
    assert law.data["asof"] == "2026-12-22" and law.data["picks"] == [] and law.data["final"]
    rows = {r["symbol"]: r for r in law.data["history"][0]["rows"]}
    assert len(rows) == 5 and round(rows["S0"]["now"], 3) == 0.1 and "now" not in rows["S1"]
    assert "S1" in law.tracked()
    law.data["asof"] = ""
    law.load()
    assert law.data["asof"] == "2026-12-22"


def test_live():
    p = {"asof": "2026-12-21", "low": 100, "high": 105}
    f = lambda x: law.live(p, [{"t": "2026-12-22T14:55", "c": x}], "2026-12-22")
    assert [f(x)["kind"] for x in (99, 102, 106)] == ["out", "buy", "chase"]
    assert law.live(p, [], "2026-12-22") is None and law.live(p, [{"t": "2026-12-21T14:55", "c": 1}], "2026-12-21") is None
