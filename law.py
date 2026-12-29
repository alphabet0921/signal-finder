"""거래량 법칙 칸: 장이 끝난 일봉에서 '내일 살 만한 자리'를 최대 5개 고른다.

모양은 rules.cjj_j(완성)와 pre_rules.pre_cjj_j(대기)를 그대로 쓰고, 여기서는 손절이 가깝고 거래가 충분한 것만 남겨 줄을 세운다.
다섯 개를 채우려고 기준을 낮추지 않는다. 여기서 새로 정한 숫자는 모두 [추정]이다.
"""
from __future__ import annotations
import datetime as dt, json, os

import pre_rules, rules
from morning import closed, day, won

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "law.json")
PARAMS = {
    "top": 5,
    "amount": 2_000_000_000,            # [추정] 최근 5일 평균 거래대금 20억 이상
    "calm": 0.05,                       # [추정] 오늘 5% 넘게 움직인 종목은 뺀다
    "risk": 0.07,                       # [추정] 10일선까지 7% 안. 내일 살 수 있는 가격의 위쪽 끝도 이걸로 정한다
    "chase": 0.03,                      # [추정] 오늘 종가보다 3% 넘게 오르면 쫓지 않는다
    "near": 0.03,                       # [추정] 10일선에 바짝 붙어 있으면 가산점
    "open_sky": 0.10,                   # [추정] 120일 고점에서 10% 안이면 위에 물린 물량이 적다고 본다
}
TEST_DAYS, HOLD_DAYS, KEEP, CHART = 240, 10, 10, 60

data = {"asof": "", "final": False, "picks": [], "stats": {}, "history": []}


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            data.update(json.load(f))
    except (OSError, ValueError):
        pass


def save():
    with open(PATH + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(PATH + ".tmp", PATH)


def tracked():
    """목록에서 빠진 뒤에도 결과를 세려고 계속 받아볼 종목."""
    return {p["symbol"] for p in data["picks"]} | {r["symbol"] for h in data["history"] for r in h["rows"]}


def liquid(c):
    return sum(x["c"] * x["v"] for x in c[-5:]) / 5 >= PARAMS["amount"]


def pick(c):
    """마지막 봉까지 보고 내일 살 만한 자리면 dict."""
    P = PARAMS
    if len(c) < 60 or not liquid(c) or abs(c[-1]["c"] / c[-2]["c"] - 1) >= P["calm"]:
        return None
    done = rules.cjj_j(c)
    sig = done or pre_rules.pre_cjj_j(c)
    if not sig:
        return None
    t, m10 = c[-1], rules.ma(c, 10)
    risk = 1 - m10 / t["c"]
    if risk > P["risk"]:
        return None
    base = rules._law_base(c, 1)[0]
    more = sum(1 for e in range(2, 41) if rules._law_done(c, e))
    sky = t["c"] >= max(x["h"] for x in c[-120:]) * (1 - P["open_sky"])
    score = 2 * bool(done) + (risk <= P["near"]) + bool(more) + sky + (t["c"] >= t["o"])
    top = min(t["c"] * (1 + P["chase"]), m10 / (1 - P["risk"]))
    return {"done": bool(done), "sig": sig, "base": base, "m10": m10, "risk": risk, "more": more, "sky": sky, "score": score, "top": max(top, t["c"])}


def trade(c, i, m10, top):
    """i 번째 날 저녁에 뽑혔을 때: 다음 날 종가가 살 수 있는 가격이면 사고, 10일선을 이틀 연속 놓치면 팔고, 아니면 10일 뒤 판다."""
    if i + 1 + HOLD_DAYS >= len(c) or not m10 <= c[i + 1]["c"] <= top:
        return None
    buy, under = c[i + 1]["c"], 0
    for k in range(i + 2, i + 2 + HOLD_DAYS):
        if k >= len(c):
            return None
        under = under + 1 if c[k]["c"] < rules.ma(c, 10, len(c) - 1 - k) else 0
        if under == 2:
            break
    return c[k]["c"] / buy - 1


def test(c):
    """과거를 되감아 센다. {"pick"|"all": [횟수, 이긴 횟수, 수익률 합]}. all 은 같은 거래대금 조건의 아무 날에 똑같이 사고판 결과."""
    out = {"pick": [0, 0, 0.0], "all": [0, 0, 0.0]}
    for i in range(max(60, len(c) - TEST_DAYS), len(c) - HOLD_DAYS - 2):
        past = c[:i + 1]
        if not liquid(past):
            continue
        p = pick(past)
        for k, r in (("all", trade(c, i, 0, float("inf"))), ("pick", trade(c, i, p["m10"], p["top"]) if p else None)):
            if r is not None:
                out[k] = [out[k][0] + 1, out[k][1] + (r > 0), out[k][2] + r]
    return out


def card(sym, name, c, p):
    t, b, s = c[-1], c[-p["base"]], p["sig"]
    line = b["v"] * rules.PARAMS["v_line"]
    lo, hi, target = won(p["m10"]), won(p["top"]), won(s.target)
    why = [f"{day(b['t'])}에 거래량 {b['v']:,.0f}주가 터졌어요. 이 막대가 기준이고, 절반인 {line:,.0f}주가 중심선이에요."]
    why.append(f"거래를 줄이며 쉬다가 오늘 거래량이 기준의 {t['v'] / b['v'] * 100:.0f}%로 다시 중심선을 넘었어요." if p["done"] else
               f"오늘 거래량은 기준의 {t['v'] / b['v'] * 100:.0f}%예요. 거래가 마른 채 작은 봉으로 쉬고 있어요.")
    why.append(f"10일선({lo:,}원)을 지키고 있고, 종가에서 {p['risk'] * 100:.1f}% 아래라 손절이 가까워요.")
    if p["more"]:
        why.append(f"최근 40일 안에 같은 법칙이 {p['more']}번 더 나온 복합 패턴이에요.")
    if p["sky"]:
        why.append("최근 120일 고점 근처라 위에 물려 있는 물량이 적은 편이에요.")
    plan = [["buy", f"{lo:,}원 ~ {hi:,}원이면", "오후 3시 이후에도 이 안에 있으면 볼 자리예요. 아침에 급하게 사지 않아요."],
            ["chase", f"{hi:,}원보다 비싸면", "쫓아가지 않아요. 손절까지 너무 멀어져요."],
            ["out", f"{lo:,}원보다 싸면", "10일선을 놓친 거예요. 사지 않고 다시 올라서는지 봐요."],
            ["vol", f"거래량이 {line:,.0f}주를 넘는 양봉이면", "거래가 계속 붙고 있다는 뜻이에요." if p["done"] else "법칙이 완성돼요. 가격이 위 범위 안인지 같이 봐요."],
            ["cut", "산 뒤에는", "종가가 10일선 아래로 내려가고 다음 날 회복하지 못하면 전부 정리해요. 큰 양봉이 나오면 일부 챙겨요."]]
    start = max(0, len(c) - CHART)
    ma = {n: [None if v is None else round(v, 1) for v in (rules.ma(c, n, len(c) - 1 - i) for i in range(start, len(c)))] for n in (5, 10, 20)}
    return {"symbol": sym, "stock": name, "asof": t["t"], "price": t["c"], "change": t["c"] / c[-2]["c"] - 1, "done": p["done"], "score": p["score"],
            "low": lo, "high": hi, "target": target, "risk": p["risk"], "why": why, "plan": plan, "story": s.story, "sources": s.sources,
            "amount": t["c"] * t["v"],
            "chart": {"d": [[x["t"], x["o"], x["h"], x["l"], x["c"], round(x["v"])] for x in c[start:]], "ma": ma}}


def review(row, c):
    """목록에 올랐던 종목이 그 뒤 어떻게 됐는지. 그날 종가 기준이다."""
    after = [i for i, x in enumerate(c) if x["t"] > row["asof"]][:HOLD_DAYS]
    if not after:
        return row
    low = [c[i]["c"] < (rules.ma(c, 10, len(c) - 1 - i) or 0) for i in after]
    return {**row, "days": len(after), "now": c[after[-1]]["c"] / row["price"] - 1, "best": max(c[i]["h"] for i in after) / row["price"] - 1,
            "worst": min(c[i]["l"] for i in after) / row["price"] - 1, "cut": any(a and b for a, b in zip(low, low[1:]))}


class Build:
    """한 번의 저녁 스캔 동안 모으는 값. 날짜 규칙은 '내일 아침' 목록과 같다."""

    def __init__(self, now):
        self.now, self.cards, self.stats, self.last = now, [], {"pick": [0, 0, 0.0], "all": [0, 0, 0.0]}, ""
        self.evening = now.time() >= dt.time(15, 35) or now.weekday() >= 5
        self.rows = {}

    def feed(self, sym, name, c):
        c = closed(c, self.now)
        if len(c) < 60 or c[-1]["t"] < data["asof"] or (c[-1]["t"] == data["asof"] and not self.evening):
            return False
        self.last = max(self.last, c[-1]["t"])
        for k, v in test(c).items():
            self.stats[k] = [a + b for a, b in zip(self.stats[k], v)]
        if sym in tracked():
            self.rows[sym] = c
        p = pick(c)
        if p:
            self.cards.append(card(sym, name, c, p))
        return True

    def finish(self):
        if not self.last:
            return False
        asof, hist = self.last, data["history"]
        if data["picks"] and asof > data["asof"]:
            hist = [{"asof": data["asof"], "rows": [{k: p[k] for k in ("symbol", "stock", "asof", "price", "done")} for p in data["picks"]]}] + hist
        hist = [{**h, "rows": [review(r, self.rows[r["symbol"]]) if r["symbol"] in self.rows else r for r in h["rows"]]} for h in hist[:KEEP]]
        cards = sorted((c for c in self.cards if c["asof"] == asof), key=lambda c: (-c["score"], c["risk"], -c["amount"]))[:PARAMS["top"]]
        data.update(asof=asof, final=self.now.time() >= dt.time(20, 0) or asof < self.now.date().isoformat(), picks=cards, stats=self.stats, history=hist)
        print("law:", asof, len(cards), "/", len(self.cards), self.stats, flush=True)
        save()
        return True


def live(p, bars, today):
    """지금 가격이 살 수 있는 범위 안인지. bars: 오늘까지의 5분봉."""
    b = [x for x in bars or [] if x["t"][:10] == today and x["t"][:10] > p["asof"]]
    if not b:
        return None
    now = b[-1]["c"]
    return {"price": now, "kind": "out" if now < p["low"] else "chase" if now > p["high"] else "buy"}
