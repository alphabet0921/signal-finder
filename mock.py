"""토스 키가 없을 때 쓰는 연습용 가짜 시장. 실제와 같은 길(일봉 저장소 -> 테마 -> 매매 -> 검색식)을 지나게 만든다."""
from __future__ import annotations
import datetime as dt, os, random

import daily, flows, groups, law, lessons, market, pre_rules, screener, themes, trade
from daily import KST

SECTORS = [("1", "연습 산업", 0, None), ("11", "반도체 장비", 1, "1"), ("12", "전력 설비", 1, "1"), ("13", "로봇", 1, "1"), ("14", "바이오", 1, "1"),
           ("15", "조선", 1, "1"), ("16", "방산", 1, "1"), ("17", "화장품", 1, "1")]
STOCKS = {"11": ["누리칩스", "해솔반도체", "다온테크", "미르소재", "예담정밀", "한결장비", "새벽반도체"], "12": ["가온그리드", "세움전력", "두레전선", "아라변압기", "새론에너지", "한울파워"],
          "13": ["바름로봇", "이든모션", "도담오토", "슬기센서", "라움기전", "나래액추"], "14": ["푸름제약", "늘찬바이오", "온새미헬스", "가람젠", "이룸약품"],
          "15": ["한누리조선", "포구중공업", "돛단기자재", "물결엔진"], "16": ["미리내방산", "지킴항공", "든든정밀", "온누리레이더"], "17": ["고운빛", "맑은결", "이슬담", "봄날코스"]}
SHAPES = ["cjj_e", "jmk_b", "jmk_h", "jmk_i", "jmk_j", "jmk_l", "jmk_m", "jmk_o", "cjj_c", "jmk_r", "cjj_b", "jmk_n", "jmk_q", "jmk_k"]


def weekdays(end, n):
    out = []
    while len(out) < n:
        if end.weekday() < 5:
            out.append(end)
        end -= dt.timedelta(days=1)
    return out[::-1]


def walk(rnd, days, heat, base, money):
    out, p = [], base
    for d in days:
        w = heat(d)
        r = rnd.gauss(.0004, .016) + (w - 1) * .012 * rnd.uniform(.3, 1.6)
        q, o = p * (1 + max(-.29, min(.29, r))), p * (1 + rnd.uniform(-.006, .006))
        out.append({"t": d.isoformat(), "o": round(o), "c": round(q), "h": round(max(o, q) * (1 + rnd.random() * .012)), "l": round(min(o, q) * (1 - rnd.random() * .012)),
                    "v": float(round(money / p * rnd.uniform(.6, 1.4) * w))})
        p = q
    return out


def fill(fake_candles):
    for m in (daily, market, flows, trade, groups):
        m.PATH = os.devnull + ".mock"
        m.save = lambda: None
    now = dt.datetime.now(KST)
    end = now.date() if now.hour >= 9 else now.date() - dt.timedelta(days=1)
    days = weekdays(end, daily.KEEP)
    memo = {}

    def heat(sec):
        def f(d):      # 테마마다 며칠씩 돈이 몰리는 때가 있다
            k = (sec, d.toordinal() // 4)
            if k not in memo:
                memo[k] = random.Random(f"{k}").choice([.7, .8, .9, 1, 1, 1.2, 1.6, 2.6])
            return memo[k]
        return f

    i = 0
    themes.data.update(sectors=[dict(zip(("sectorId", "name", "depth", "parentSectorId"), s)) for s in SECTORS], members={"1": []})
    for sec, L in STOCKS.items():
        name = next(s[1] for s in SECTORS if s[0] == sec)
        for j, stock in enumerate(L):
            sym, rnd = f"0{sec}{j:03d}", random.Random(i + 5)
            if j % 3 == 1:                                  # 셋 중 하나는 타법 모양
                c = fake_candles(i + 1, SHAPES[(i // 3) % len(SHAPES)])
                dd = days[-len(c):]
                k = 9e9 / (sum(x["c"] * x["v"] for x in c[-20:]) / 20)
                c = [{**x, "t": d.isoformat(), "v": x["v"] * k} for x, d in zip(c, dd)]
            else:
                c = walk(rnd, days, heat(sec), rnd.choice([4800, 12300, 28000, 67000, 154000]), rnd.uniform(8e9, 6e10))
            put(sym, stock, c, "KOSPI" if j % 2 else "KOSDAQ", sec, rnd, name)
            i += 1
    groups.data["groups"] = [{"id": f"m{k}", "n": n, "s": [f"0{sec}{j:03d}" for j in range(4)]} for k, (sec, n) in enumerate((("11", "반도체"), ("13", "로봇")))]
    for sym, stock in market.BIG.items():
        put(sym, stock, walk(random.Random(sym), days, lambda d: 1, 90000 if sym == "005930" else 400000, 4e12), "KOSPI", "11", random.Random(1), "반도체 장비")
    for k, m in enumerate(("KOSPI", "KOSDAQ")):
        rnd, p = random.Random(k + 3), (2800, 860)[k]
        for d in days[-150:]:
            p *= 1 + rnd.gauss(.0004, .009)
            market.data["idx"][m][d.isoformat()] = round(p, 2)
        f, net = market.data["flow"], [0, 0, 0]
        f["date"] = days[-1].isoformat()
        for t in range(0, 391, 5):
            a, b = rnd.gauss(4e9, 3e10) / (1 + 4 * k), rnd.gauss(2e9, 2e10) / (1 + 4 * k)
            net = [round(net[0] - a - b), round(net[1] + a), round(net[2] + b)]
            f[m].append([f"{9 + t // 60:02d}:{t % 60:02d}", *net])
        for d in days[-20:]:
            a, b = rnd.gauss(0, 4e11) / (1 + 4 * k), rnd.gauss(0, 3e11) / (1 + 4 * k)
            market.data["nets"][m].append([d.isoformat(), round(-a - b), round(a), round(b)])
    daily.state.update(at=now.isoformat(timespec="seconds"), ver=1)
    market.rebuild(now)
    flows.data.update(evening=now.isoformat(), morning=now.isoformat())
    pick, found = trade.Build(), {}
    for sym in sorted(daily.data):
        c = daily.candles(sym)
        sigs = pre_rules.run_all(c)
        ids = {s.rule for s in sigs}
        found[sym] = {r for r in ids if pre_rules.PARENT.get(r) not in ids}
        pick.feed(sym, market.names[sym], c, sigs)
    pick.finish(now)
    screener.hits.update(found, _at="mock")


def law_fill():
    """거래량 법칙 대기·완성 연습 종목 다섯 개. 거래대금 기준을 넘도록 거래량만 키운다."""
    law.PATH, law.save = os.devnull + ".mock", lambda: None
    days, cards = [dt.date.fromordinal(d) for d in daily.days()], []
    for k, cut in enumerate((0, 1, 0, 1, 1)):
        for seed in range(k * 40 + 1, k * 40 + 41):
            c = lessons._candles("cjj_j", seed)
            c = c[:len(c) - cut]
            c = [{**x, "v": x["v"] * 10, "t": d.isoformat()} for x, d in zip(c, weekdays(days[-1], len(c)))]
            got = law.pick(c)
            if got:
                sym, name = f"5{k:05d}", f"거래량연습{k + 1}"
                daily.data[sym], market.names[sym], market.markets[sym] = daily.Bars(c), name, "KOSDAQ"
                cards.append(law.card(sym, name, c, got))
                break
    cards.sort(key=lambda p: (-p["score"], p["risk"]))
    row = {"asof": "", "days": 2}
    law.data.update(asof=days[-1].isoformat(), final=True, picks=cards, stats={"pick": [80, 41, 0.9], "all": [9000, 4300, 40.0]}, history=[
        {"asof": days[-3].isoformat(), "rows": [
            {**row, "symbol": "1", "stock": "복기연습1", "price": 10000, "done": True, "now": .03, "best": .07, "worst": -.01, "cut": False},
            {**row, "symbol": "2", "stock": "복기연습2", "price": 5000, "done": False, "now": -.05, "best": .01, "worst": -.06, "cut": True}]}])


def put(sym, stock, c, m, sec, rnd, theme):
    daily.data[sym] = daily.Bars(c)
    market.names[sym], market.markets[sym] = stock, m
    themes.data["members"].setdefault(sec, []).append(sym)
    themes.data["members"]["1"].append(sym)
    themes.data["themes"][sym] = [theme]
    themes.data["shares"][sym] = rnd.uniform(1.5e11, 4e12) / c[-1]["c"]
    recs = [[x["t"], round(x["v"] * rnd.uniform(-.1, .12))] for x in c[-10:][::-1]]
    flows.data["stocks"][sym] = {"f": recs, "i": [[d, round(v * rnd.uniform(-.5, 1))] for d, v in recs], "pg": [recs[0][0], round(recs[0][1] * .6)],
                                 "sh": rnd.uniform(0, 9), "cr": rnd.uniform(0, 8), "risk": rnd.random() > .93}


def waves(w):
    """5분봉 연습 자료를 일봉이 있는 연습 종목에 옮겨 붙인다."""
    to = dict(zip(list(w.bars), [s for s in daily.data if s not in market.BIG][::4]))
    w.bars = {to.get(k, k): v for k, v in w.bars.items()}
    w.m1 = {to.get(k, k): v for k, v in w.m1.items()}
    w.base = {to.get(k, k): v for k, v in w.base.items()}
    w.now = {to.get(k, k): v for k, v in w.now.items()}
    w.past = {(to.get(k[0], k[0]), *k[1:]): v for k, v in w.past.items()}
