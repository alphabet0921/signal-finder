"""일봉 저장소, 테마 순위, 매매 고르기, 검색식을 토스 없이 확인한다."""
import asyncio, datetime as dt, os, sys
import pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import daily, flows, market, minutes, morning, pre_rules, screener, server, themes, trade
from daily import KST

DAYS = [d.isoformat() for d in (dt.date(2026, 9, 1) + dt.timedelta(days=i) for i in range(113)) if d.weekday() < 5]   # 마지막 날 12/22


def bars(chg=0.0, mult=1.0, amt=1e10, days=DAYS, p=10000.0):
    """잔잔하다가 마지막 날 chg 만큼 오르고 거래가 평소의 mult 배."""
    c = [{"t": d, "o": p, "h": p * 1.005, "l": p * .995, "c": p, "v": amt / p} for d in days]
    q = p * (1 + chg)
    c[-1] = {"t": days[-1], "o": p, "h": max(p, q) * 1.001, "l": min(p, q) * .999, "c": q, "v": amt * mult / q}
    return c


def theme(i, name, stocks, depth=1):
    themes.data["sectors"].append({"sectorId": i, "name": name, "depth": depth, "parentSectorId": None})
    themes.data["members"][i] = list(stocks)
    for s, c in stocks.items():
        if c:
            daily.data[s] = daily.Bars(c)
        market.markets.setdefault(s, "KOSPI")


class Fake:
    def __init__(self, src):
        self.src, self.calls = src, []

    async def daily_candles(self, s, n=560):
        self.calls.append((s, n))
        return self.src[s][-n:]


def test_store_roundtrip_and_broken_file():
    daily.data["A"] = daily.Bars(bars(.03))
    daily.state["at"] = "2026-12-22T20:10:00+09:00"
    daily.save()
    daily.data.clear()
    daily.load()
    assert daily.candles("A")[-1]["t"] == "2026-12-22" and len(daily.data["A"]) == len(DAYS)
    with open(daily.PATH, "wb") as f:
        f.write(b"SFD1\x10")
    daily.data.clear()
    daily.load()                                    # 깨진 파일이면 비운 채로 시작한다
    assert daily.data == {}


def test_sync_joins_recent_bars_and_reloads_after_split():
    full = bars(.03)
    daily.data.update(A=daily.Bars(full[:-3]), B=daily.Bars(full[:-3]), 옛종목=daily.Bars(full))
    split = [{**x, **{k: x[k] / 2 for k in "ohlc"}} for x in full]
    t = Fake({"A": full, "B": split})
    asyncio.run(daily.sync(t, ["A", "B"]))
    assert daily.data["A"].d[-1] == dt.date(2026, 12, 22).toordinal() and len(daily.data["A"]) == len(full)
    assert daily.data["B"].c[0] == 5000             # 수정주가가 바뀌면 처음부터 다시 받는다
    assert "옛종목" not in daily.data
    assert [n for s, n in t.calls if s == "A"] and max(n for s, n in t.calls if s == "A") <= 200


def test_live_price_extends_today_only():
    daily.data["A"] = daily.Bars(bars())
    now = dt.datetime(2026, 12, 23, 10, 0, tzinfo=KST)
    n = len(daily.data["A"])
    daily.apply_prices([("A", "2026-12-22T15:30:00+09:00", 9000.0)], now)
    assert len(daily.data["A"]) == n                # 오늘 체결이 없으면 그대로
    for p in (10100.0, 10300.0, 10200.0):
        daily.apply_prices([("A", "2026-12-23T10:00:00+09:00", p)], now)
    daily.apply_volumes({"A": 5000.0}, now)
    b = daily.candles("A")[-1]
    assert (len(daily.data["A"]), b["o"], b["h"], b["l"], b["c"], b["v"]) == (n + 1, 10100, 10300, 10100, 10200, 5000)


def test_trading_days_ignore_early_birds():
    for i in range(10):
        daily.data[f"S{i}"] = daily.Bars(bars())
    daily.data["S0"].push({"t": "2026-12-23", "o": 1, "h": 1, "l": 1, "c": 1, "v": 1})     # 장전에 혼자 거래된 종목
    daily.data["S1"] = daily.Bars(bars(days=DAYS[:-9]))                                      # 거래정지
    assert daily.last_day() == dt.date(2026, 12, 22).toordinal() and market.days_known()[-1] == "2026-12-22"


def test_theme_rank_ignores_size_and_giants():
    theme("1", "큰 테마", {f"B{i}": bars(.01, 1.0, 5e11) for i in range(5)} | {"005930": bars(.05, 9, 9e12)})
    theme("2", "뜨거운 테마", {f"H{i}": bars(.04, 4.0, 3e10) for i in range(5)})
    theme("3", "복사 테마", {f"H{i}": None for i in range(4)})                      # 같은 종목이면 하나만
    theme("4", "떨어진 테마", {f"D{i}": bars(-.03, 8.0, 3e10) for i in range(5)})
    theme("5", "너무 작은 테마", {f"S{i}": bars(.05, 9.0, 1e8) for i in range(5)})
    theme("0", "대분류", {f"H{i}": None for i in range(5)}, depth=0)
    t = market.table(market.rows_at("2026-12-22"))
    assert [x["n"] for x in t] in (["뜨거운 테마", "큰 테마", "떨어진 테마"], ["복사 테마", "큰 테마", "떨어진 테마"])
    assert t[0]["x"] == pytest.approx(4.0, abs=.05) and t[0]["chg"] == pytest.approx(.04, abs=.001)
    assert all(s[0] != "005930" for s in t[1]["st"])


def test_past_days_kept_and_half_day_redone():
    theme("2", "뜨거운 테마", {f"H{i}": bars(.04, 4.0, 3e10) for i in range(5)})
    market.data["idx"] = {m: {d: 100.0 for d in DAYS} for m in ("KOSPI", "KOSDAQ")}
    now = dt.datetime(2026, 12, 23, 0, 30, tzinfo=KST)
    assert not market.rebuild(now)                  # 전 종목을 다 받기 전에는 계산하지 않는다
    daily.state["at"] = now.isoformat()
    assert market.rebuild(now)
    keep, half = DAYS[-3], DAYS[-2]
    market.data["days"][keep]["mood"] = "저장됨"
    market.data["days"][half].update(mood="장중", part=True)
    market.rebuild(now)
    assert market.data["days"][keep]["mood"] == "저장됨" and market.data["days"][half]["mood"] != "장중"


def test_pace_and_flow():
    now = dt.datetime(2026, 12, 23, 11, 0, tzinfo=KST)
    assert market.pace(now, "2026-12-22") == 1 and .3 < market.pace(now, "2026-12-23") < .7
    assert market.pace(now.replace(hour=16), "2026-12-23") == 1
    for rec in (("2026-12-23", "2026-12-23T09:05:00+09:00", [1, 2, -3]), ("2026-12-23", "2026-12-23T09:06:00+09:00", [1, 2, -3]), ("2026-12-23", "2026-12-23T09:07:00+09:00", [2, 2, -4])):
        market.add_flow("KOSPI", rec)
    assert [x[0] for x in market.data["flow"]["KOSPI"]] == ["09:05", "09:07"]
    market.add_flow("KOSPI", ("2026-12-24", "2026-12-24T09:01:00+09:00", [0, 0, 1]))
    assert len(market.data["flow"]["KOSPI"]) == 1       # 새 날이면 비우고 시작


def test_flow_history_order():
    """토스는 최신순으로 준다. 화면에는 오래된 날부터 그린다."""
    import asyncio, toss
    side = lambda b, s: {"buyAmount": str(b), "sellAmount": str(s)}
    rec = lambda d, n: {"date": d, "updatedAt": d + "T15:40:00+09:00", "individual": side(n, 0), "foreigner": side(0, n), "institution": side(5, 5)}

    class Fake:
        async def get(self, *a, **k):
            return {"records": [rec("2026-12-23", 7), rec("2026-12-22", 3)]}
        async def index_prices(self):
            return {}
        index_flow = toss.Toss.index_flow

    async def once():
        async def ready():
            market.state["at"] = None
        market.data["nets"]["KOSPI"] = []
        t = asyncio.create_task(market.loop(Fake(), ready))
        while not market.data["nets"]["KOSPI"] and not t.done():
            await asyncio.sleep(.01)
        t.cancel()
    Fake.index_days = lambda self, *a: asyncio.sleep(0, {})
    asyncio.run(asyncio.wait_for(once(), 5))
    assert market.data["nets"]["KOSPI"] == [["2026-12-22", 3, -3, 0], ["2026-12-23", 7, -7, 0]]
    assert market.data["flow"]["KOSPI"][-1] == ["15:40", 7, -7, 0]


def test_trade_needs_method_and_caps_at_five():
    b = trade.Build()
    now = dt.datetime(2026, 12, 23, 19, 5, tzinfo=KST)
    n = 0
    for seed in range(400):
        for shape in ("jmk_h", "jmk_b", "cjj_e", "jmk_l", "jmk_o"):
            c = server.fake_candles(seed, shape)
            c = [{**x, "v": x["v"] * 100} for x in c]
            b.feed(f"{shape}{seed}", "x", c, pre_rules.run_all(c))
            n += 1
        if len(b.night) > 8:
            break
    b.feed("근거없음", "x", bars(), [])
    b.finish(now)
    assert 0 < len(trade.data["night"]) <= 5
    for x in trade.data["night"] + trade.data["swing"]:
        assert x["ways"] and x["stop"] < x["price"] and x["symbol"] != "근거없음"
    assert not {x["symbol"] for x in trade.data["night"]} & {x["symbol"] for x in trade.data["swing"]}


def test_trade_wants_stock_that_burst():
    """거래가 터진 적 없는 조용한 큰 종목은 타법 모양이 맞고 외국인이 사도 종가베팅에 안 나온다."""
    flat = [{**x, "v": 1e6} for x in server.fake_candles(3, "jmk_h")]
    assert trade.spark(flat, 20) is None
    c = server.fake_candles(3, "jmk_h")
    hot = trade.spark(c, 20)
    assert hot and hot[1] >= .12 and hot[2] >= 5
    sigs = pre_rules.run_all(c)
    for name, k in (("조용", [{**x, "v": 1e8} for x in c]), ("끼", [{**x, "v": x["v"] * 100} for x in c])):
        flows.data["stocks"][name] = {"f": [[k[-1]["t"], 5]], "i": [[k[-1]["t"], 5]]}
        b = trade.Build()
        b.feed(name, name, k, sigs)
        assert all(x["extra"][0][0] == "최근에 크게 터진 종목" for x in b.night) and (name == "끼" or not b.night)
        assert not any(e[2] for e in trade.helpers(name, k, "") if "샀" in e[0] or "순매수" in e[0])
    trade.data.update(at="2099-01-01T19:00:00+09:00", ver=1)
    assert trade.due(dt.datetime(2026, 12, 23, 12, tzinfo=KST))          # 기준이 바뀌면 다시 고른다


def test_large_caps_go_last():
    """코스피 시총 100위 안은 빼지 않고 뒤로 미룬다. 코스닥은 커도 그대로 둔다."""
    syms = [f"{i:06d}" for i in range(150)]
    market.markets.update({s: "KOSPI" for s in syms}, 코스닥="KOSDAQ")
    themes.data["shares"].update({s: 1000 - i for i, s in enumerate(syms)}, 코스닥=10 ** 9)
    market.size_up({s: 100 for s in [*syms, "코스닥"]})
    assert set(syms[:100]) <= market.large and not {syms[100], "코스닥"} & market.large
    b, day = trade.Build(), "2026-12-23"
    x = {"asof": day, "amount": 1}
    b.day, b.night = day, [{**x, "symbol": "큰", "large": True, "score": 9, "risk": .01, "drive": 3}, {**x, "symbol": "얌전", "large": False, "score": 4, "risk": .02, "drive": 1},
                           {**x, "symbol": "힘센", "large": False, "score": 4, "risk": .06, "drive": 2, "amount": 0}]
    b.finish(dt.datetime(2026, 12, 23, 19, tzinfo=KST))
    assert [p["symbol"] for p in trade.data["night"]] == ["힘센", "얌전", "큰"]


def test_drive_prefers_living_trend():
    """오르다 쉬는 종목은 점수가 높고, 옆으로 기거나 무너진 종목은 0점이다."""
    def walk(steps):
        p, out = 1000.0, []
        for i, r in enumerate(steps):
            q = p * (1 + r)
            out.append({"t": (dt.date(2026, 9, 1) + dt.timedelta(days=i)).isoformat(), "o": p, "c": q, "h": max(p, q) * 1.005, "l": min(p, q) * .995, "v": 1e6})
            p = q
        return out
    rest = walk([.002] * 80 + [.01] * 10 + [.15, -.01, -.01])
    assert morning.drive(rest)[0] == 3 and len(morning.drive(rest)[1]) == 3
    assert morning.drive(walk([.15] + [-.004] * 90))[0] == 0
    broke = walk([.002] * 80 + [.15, -.1, -.1, -.05])
    assert morning.drive(broke)[0] < 1


def test_morning_order_uses_method_place_theme():
    market.data["days"]["d"] = {"th": [{"id": "1", "n": "로봇", "x": 2.0, "st": [["대장", "대장", .1, 1, 2]]}, {"id": "2", "n": "식품", "x": 1.0, "st": [["식품", "식품", 0, 1, 1]]}]}
    themes.data["members"]["1"] = ["대장", "안"]
    market.large.add("큰")
    card = lambda s, score, stop=95: {"symbol": s, "score": score, "key": 100, "stop": stop, "why": [], "amount": 9e99 if s == "큰" else 1}
    cards = [card("큰", 5), card("식품", 2), card("안", 2), card("대장", 2), card("가까운", 2, 98)]
    for _ in range(2):          # 다시 줄 세워도 이유가 겹쳐 쌓이지 않는다
        cards = morning.rank(cards, "d")
        assert [c["symbol"] for c in cards] == ["대장", "안", "가까운", "식품", "큰"]
        assert len(cards[0]["why"]) == 1 and not cards[3]["why"]


def test_why_explains_each_stock(capsys):
    """이름으로 찾고, 저장 파일만 읽어 목록에서 빠진 이유를 말한다. 갓 상장한 종목에서도 멈추지 않는다."""
    import why
    c = [{**x, "v": x["v"] * 100} for x in server.fake_candles(3, "jmk_h")]
    daily.data.update({"000001": daily.Bars(c), "000002": daily.Bars(c[-12:]), "000003": daily.Bars(c[-2:])})
    daily.state["at"] = "2026-12-23T18:00:00+09:00"
    daily.save()
    why.main(["비에이치아이", "새내기", "이틀", "하나에어로"], {"000001": "비에이치아이", "000002": "새내기바이오", "000003": "이틀", "000004": "한화에어로스페이스"})
    out = capsys.readouterr().out
    assert "# 비에이치아이" in out and "종베:" in out and "상장한 지 60일이 안 됨" in out and "# 이틀: 저장된 일봉이 없음" in out
    assert "? 하나에어로" in out and "한화에어로스페이스" in out
    why.main(["비에이치아이", "새내기", "이틀"], {"000001": "비에이치아이", "000002": "새내기바이오", "000003": "이틀"}, at=c[-2]["t"])
    out = capsys.readouterr().out
    assert "종" in out and "힘" in out and max(sum(2 if ord(x) > 0x1100 else 1 for x in l) for l in out.splitlines()) < 110
    market.markets["000001"] = "KOSDAQ"
    market.save_names({"000001": "비에이치아이"})
    market.markets.clear()
    assert why.wait_names(1) == {"000001": "비에이치아이"} and market.markets == {"000001": "KOSDAQ"}
    before = {k: list(b.c) for k, b in daily.data.items()}
    daily.data.clear()
    daily.load()
    assert {k: list(b.c) for k, b in daily.data.items()} == before


def test_trade_due_once_an_evening():
    at = lambda d, h, m=0: dt.datetime(2026, 12, d, h, m, tzinfo=KST)
    assert trade.due(at(23, 1))
    trade.data["at"] = at(23, 19, 4).isoformat()
    assert not trade.due(at(23, 20, 10)) and not trade.due(at(24, 14, 50)) and trade.due(at(24, 19, 1))
    trade.data["at"] = at(25, 19, 4).isoformat()        # 금요일 것은 주말 내내 그대로
    assert not trade.due(at(27, 12))


def test_flows_due_and_streak():
    at = lambda d, h: dt.datetime(2026, 12, d, h, 10, tzinfo=KST)
    daily.data["A"] = daily.Bars(bars())
    flows.data["morning"] = at(23, 1).isoformat()
    flows.data["evening"] = at(23, 1).isoformat()       # 새벽에 모았어도 그날 저녁엔 다시 모은다
    assert flows.due(at(23, 6)) is None and flows.due(at(23, 18)) == "evening"
    assert flows.streak([["d", 3], ["d", 1], ["d", -1], ["d", 5]]) == 2


def test_search_logic():
    for s, c, m in (("U", bars(.05, 3), "KOSPI"), ("V", bars(.05, 1), "KOSDAQ"), ("D", bars(-.05, 3), "KOSPI")):
        daily.data[s], market.markets[s] = daily.Bars(c), m
    up, vol = {"id": "chg", "p": {"a": 3, "b": 30}}, {"id": "vx", "p": {"a": 2}}
    got = lambda c, mk=0: {r["s"] for r in screener.search(c, mk)["rows"]}
    assert got([up]) == {"U", "V"} and got([up, vol]) == {"U"} and got([up, {**vol, "j": "or"}]) == {"U", "V", "D"}
    assert got([up, {**vol, "not": True}]) == {"V"} and got([up], 2) == {"V"} and got([]) == set()
    assert got([{"id": "chg", "p": {"a": -1, "b": 1, "ago": 1}}]) == {"U", "V", "D"}
    # 자료가 없으면 '제외'로도 통과시키지 않는다
    assert got([{"id": "frn"}]) == set() and got([{"id": "frn", "not": True}]) == set()


def test_search_rejects_bad_input():
    for bad in (None, [{"id": "없음"}], [{"id": "chg"}] * 21, ["chg"], [{"id": "chg", "p": []}]):
        with pytest.raises(ValueError):
            screener.search(bad)
    c = screener.clean([{"id": "brk", "p": {"m": "<b>", "n": 1e9, "ago": -5}}, {"id": "rsi", "p": {"n": "x", "a": float("nan")}}])
    assert c[0]["p"] == {"m": "224", "n": 60} and c[0]["ago"] == 0 and c[1]["p"]["n"] == 14 and c[1]["p"]["a"] == 30


def test_every_condition_runs():
    daily.data.update({s: daily.Bars(server.fake_candles(i, p)) for i, (s, p) in enumerate((("A", "jmk_h"), ("B", "cjj_b"), ("C", "none")))})
    env = screener.make_env()
    for cid, (g, c) in screener.BY.items():
        cond = screener.clean([{"id": cid}])[0]
        yes, known = screener.match(cond, env)
        assert yes <= known
        if g in screener.AGO:
            assert known == {"A", "B", "C"}, cid        # 일봉 조건은 자료가 충분하면 모두 판단한다


def ones(closes, day="2026-12-24", start=540):
    """09:00 부터 1분마다 한 봉. 토스처럼 시각은 봉이 끝나는 때다."""
    out, p = [], closes[0]
    for i, c in enumerate(closes):
        k = start + i + 1
        out.append({"t": f"{day}T{k // 60:02d}:{k % 60:02d}:00+09:00", "o": p, "h": max(p, c) + 1, "l": min(p, c) - 1, "c": c, "v": 10.0 + i})
        p = c
    return out


def test_minutes_group_and_join():
    rows = ones([100 + i for i in range(12)])
    b = minutes.pack(rows)
    g = minutes.group(b, 5)
    assert [d % 1440 for d in g.d] == [540, 545, 550] and list(g.c) == [104, 109, 111] and list(g.h) == [105, 110, 112]
    assert g.o[1] == 104 and g.v[0] == sum(range(10, 15)) and minutes.group(b, 1) is b and list(minutes.group(b, 60).d) == [b.d[0]]
    # 새 구간이 겹치는 봉을 덮고, 옛 구간은 앞에 붙는다
    late = minutes.pack([{**rows[-1], "c": 500}] + ones([7], start=552))
    j = minutes.join(minutes.join(minutes.pack(rows[4:]), late), minutes.pack(rows[:4]))
    assert list(j.d) == list(range(b.d[0], b.d[0] + 13)) and list(j.c)[-2:] == [500, 7] and j.c[0] == 100
    assert minutes.join(None, b) is b and minutes.join(b, minutes.pack([])) is b


def test_search_on_minute_bars():
    up, flat = [100.0] * 100 + [100 + i for i in range(1, 21)], [100.0] * 120
    for s, c in (("U", up), ("F", flat)):
        daily.data[s] = daily.Bars(bars())
        screener.pool["m1"][s] = minutes.pack(ones(c))
    daily.data["N"] = daily.Bars(bars())                                  # 분봉 후보가 아닌 종목
    screener.pool["m1"]["옛날"] = minutes.pack(ones(up, day="2026-12-23"))
    screener.pool["at"] = "1"
    rise = {"id": "cum", "tf": 5, "p": {"n": 4, "a": 10, "b": 50}}
    got = lambda *c: {r["s"] for r in screener.search(list(c))["rows"]}
    assert got(rise) == {"U"} and got({**rise, "not": True}) == {"F"} and got({**rise, "tf": 0}) == set()
    assert got({"id": "slp", "tf": 5, "p": {"m": "10", "w": "상승"}}, {"id": "prc", "p": {"a": 0, "b": 1e7}}) == {"U"}      # 분봉과 일봉을 섞는다
    r = screener.search([rise, {"id": "ma", "tf": 60, "p": {"m": "20"}}])
    assert r["pool"] == 2 and r["lack"] == [False, True] and screener.search([{"id": "prc"}])["pool"] is None


def test_minute_conditions_clean_and_wording():
    c = screener.clean([{"id": "amt", "tf": 5}, {"id": "amt"}, {"id": "lim", "tf": 5}, {"id": "frn", "tf": 5}, {"id": "chg", "tf": 7}, {"id": "chg", "tf": [5]}, {"id": "chg", "tf": True}])
    assert [x["tf"] for x in c][:5] == [5, 0, 0, 0, 0] and c[0]["p"]["a"] == 10 and c[1]["p"]["a"] == 1000
    for g, L in screener.meta()["groups"]:
        for x in L:
            if x["min"]:
                assert "일선" not in x["min"]["tx"] and "}일" not in x["min"]["tx"] and "전날" not in x["min"]["tx"] + x["min"]["n"], x["id"]
                assert all(p.get("unit") != "일" and ("opts" in p or p["min"] <= p["def"] <= p["max"]) for p in x["min"]["ps"])


def test_every_condition_runs_on_minutes():
    import random
    rnd = random.Random(1)
    screener.pool["m1"]["A"] = minutes.pack([x for d in ("21", "22", "23", "24") for x in ones([100 + rnd.random() for _ in range(600)], day=f"2026-12-{d}")])
    env = screener.make_env()
    for cid in filter(screener.can_min, screener.BY):
        cond = screener.clean([{"id": cid, "tf": 3, **({"p": {"m": "20"}} if cid not in ("gc",) else {})}])[0]
        assert screener.match(cond, env)[1] == {"A"}, cid


def test_minute_view_and_spot():
    g = lambda c: minutes.view(minutes.pack(ones(c)), 1)
    ch, q = g([100.0] * 80 + [110])
    assert len(ch["d"]) == 72 and ch["ma"][20][-1] == 100.5 and ch["ma"][60][0] is None and q["kind"] == "over" and q["top"] == 101
    assert ch["d"][-1][0].endswith("10:20")
    assert g([100.0] * 30 + [90])[1]["kind"] == "wait" and g([100.0] * 30)[1]["kind"] == "hold"
    assert g([100.0 + i for i in range(40)] + [138])[1]["kind"] == "rest" and g([100.0] * 20)[1] is None


def test_bars_api_joins_fresh_minutes(monkeypatch):
    class Toss:
        calls = []

        async def minute_candles(self, sym, count):
            self.calls.append((sym, count))
            return ones([200.0] * 30, start=560)

    toss = Toss()
    monkeypatch.setattr(server, "toss_client", toss)
    monkeypatch.setattr(server, "seen_bars", {})
    monkeypatch.setattr(server.watch, "m1", {"A": minutes.pack(ones([100.0] * 25)), "G": minutes.pack(ones([100.0] * 5))})
    get = lambda s, want=700: asyncio.run(server.minute_bars(s, want, True))
    b = get("A")
    assert len(b) == 50 and b.c[0] == 100 and b.c[-1] == 200 and get("A") is b and toss.calls == [("A", 200)]
    assert len(get("G")) == 30 and toss.calls[1:] == [("G", 200), ("G", 700)]       # 사이가 비면 새로 받은 것만
    assert len(get("N")) == 30 and len(get("N", 400)) == 30 and toss.calls[3:] == [("N", 700)]
    get("N", 1200)                                                                  # 더 긴 분봉을 고르면 더 받는다
    assert toss.calls[4:] == [("N", 1200)]
    assert asyncio.run(server.api_bars("A", 7)).status_code == 404 and asyncio.run(server.api_bars("없음", 5)).status_code == 404
