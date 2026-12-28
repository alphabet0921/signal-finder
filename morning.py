"""저녁에 뽑는 '내일 아침 볼 종목'.

최근에 크게 움직인 종목이 거래를 줄이며 자리를 지키고, 바로 위 선만 넘으면 되고, 손절이 가깝고, 위가 열려 있는 자리를 찾는다.
타법 근거는 rules/pre_rules 의 유튜버 조건을 그대로 쓰고, 여기서 새로 정한 숫자는 모두 [추정]이다.
"""
from __future__ import annotations
import datetime as dt, json, os

import market, pre_rules, rules

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "morning.json")
PARAMS = {
    "spark": 0.10, "spark_days": 10,    # [추정] 최근 10일 안에 하루 +10% 이상 오른 날이 있다 (단타 손님이 있는 종목)
    "dry": 0.60,                        # [추정] 오늘 거래량이 최근 10일 최대의 60% 이하
    "calm": 0.05,                       # [추정] 오늘 등락 5% 미만
    "amount": 2_000_000_000, "peak_amount": 10_000_000_000,     # [추정] 오늘 20억, 최근 5일 중 하루는 100억 이상 거래
    "key_far": 0.05,                    # [추정] 넘을 선이 종가에서 5% 안
    "stop_far": 0.08,                   # [추정] 넘을 선에서 손절까지 8% 안
    "room": 0.05, "rr": 1.2,            # [추정] 넘을 선 위로 5% 이상 비어 있고, 먹을 폭이 잃을 폭의 1.2배 이상
    "top_near": 0.20,                   # [추정] 60일 고점에서 20% 안이면 힘이 남은 자리, 10% 안이면 더 좋은 자리
    "gap": 0.05,                        # [추정] 갭이 5%를 넘으면 쫓지 않는다
    "hold_big": 0.12, "hold_days": 5, "hold_keep": 0.05, "hold_dry": 0.5,   # [추정] 급등 뒤 자리 지킴
    "move": 0.03,                       # 결과를 셀 때 쓰는 폭 (시초가에서 ±3%)
}
LINES = (5, 20, 60, 112, 224, 448)      # 사용자의 토스 일봉 차트에 켜져 있는 이평선
TEST_DAYS, CHART = 240, 60
VER = 2         # 점수 기준이 바뀌면 올린다. 저녁을 기다리지 않고 목록을 다시 만든다
WATCH_ONLY = {"cjj_f", "jmk_e", "pre_cjj_a", "pre_jmk_d"}      # 관심 등록·확인 대기라 다음 날 아침 매수와는 안 맞는다
HOLD = ("급등 후 거래 줄며 자리 지킴", "주마카세", ["X36Hi0jr6vs"])

data = {"asof": "", "final": False, "picks": [], "stats": {}, "history": [], "funnel": {}}


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            data.update(json.load(f))
    except (OSError, ValueError):
        pass


def save():
    tmp = PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, PATH)


def closed(c, now):
    """아직 안 끝난 오늘 봉은 뺀다."""
    return c[:-1] if c and c[-1]["t"] == now.date().isoformat() and now.time() < dt.time(15, 35) else c


def lively(c, i):
    """단타가 될 만큼 거래가 있는 날인가."""
    P = PARAMS
    return c[i]["c"] * c[i]["v"] >= P["amount"] and max(x["c"] * x["v"] for x in c[i - 4:i + 1]) >= P["peak_amount"]


def quiet(c, i):
    """불씨가 있었고 지금은 조용한가. 값싼 검사라 과거를 셀 때 먼저 거른다."""
    P, t = PARAMS, c[i]
    if abs(t["c"] / c[i - 1]["c"] - 1) >= P["calm"] or t["v"] > P["dry"] * max(x["v"] for x in c[i - 9:i + 1]):
        return False
    return any(c[k]["c"] / c[k - 1]["c"] - 1 >= P["spark"] for k in range(i - P["spark_days"] + 1, i + 1))


def hold(c):
    """크게 오른 날 뒤로 종가를 지키고, 거래가 줄었으면 그 날의 봉."""
    P = PARAMS
    for k in range(2, P["hold_days"] + 2):
        x = c[-k]
        if x["c"] / c[-k - 1]["c"] - 1 >= P["hold_big"]:
            ok = min(z["c"] for z in c[-k + 1:]) >= x["c"] * (1 - P["hold_keep"]) and c[-1]["v"] <= P["hold_dry"] * max(z["v"] for z in c[-k:])
            return x if ok else None
    return None


def drive(c):
    """자리에 살아 있는 힘(모멘텀): (점수 0~3, [이유]). 급등해서 이미 떠난 종목이 아니라, 오르던 흐름 안에서 쉬는 종목을 고른다."""
    P, t = PARAMS, c[-1]
    m5, m20, m60, was = rules.ma(c, 5), rules.ma(c, 20), rules.ma(c, 60), rules.ma(c, 20, 5)
    pts, why = 0, []
    if m60 and m5 > m20 > m60 and m20 > was and t["c"] > m20:
        pts, why = pts + 1, why + ["5일선, 20일선, 60일선이 차례로 놓인 상승 흐름"]
    far = 1 - t["c"] / max(x["h"] for x in c[-60:])
    if far <= P["top_near"]:
        pts, why = pts + (1 if far <= P["top_near"] / 2 else .5), why + [f"60일 고점까지 {far * 100:.0f}%"]
    k = next((k for k in range(1, min(P["spark_days"], len(c) - 1) + 1) if c[-k]["c"] / c[-k - 1]["c"] - 1 >= P["hold_big"]), None)
    if k and t["c"] >= (c[-k]["c"] + c[-k - 1]["c"]) / 2:
        pts, why = pts + 1, why + [f"{day(c[-k]['t'])}에 크게 오른 폭을 절반 넘게 지킴"]
    return pts, why


def levels(c):
    """넘을 선(key), 손절, 목표를 정한다. 자리가 안 나오면 None."""
    P, t = PARAMS, c[-1]
    lv = [(rules.ma(c, n), f"{n}일선") for n in LINES[1:]]
    lv += [(t["h"], "오늘 고점"), (max(x["h"] for x in c[-20:]), "20일 고점"), (max(x["h"] for x in c[-120:]), "120일 고점")]
    lv = sorted((v, n) for v, n in lv if v)
    ups = [x for x in lv if x[0] > t["c"] * 1.002]
    if not ups or ups[0][0] > t["c"] * (1 + P["key_far"]):
        return None
    key = ups[0]
    lows = [(t["l"], "오늘 저점")] + [x for x in lv if x[0] < t["c"] * 0.998 and x[1].endswith("일선")]
    lows = [x for x in lows if 0.01 <= 1 - x[0] / key[0] <= P["stop_far"]]
    if not lows:
        return None
    stop = max(lows)
    target = next((x for x in ups if x[0] >= key[0] * (1 + P["room"])), None) or (key[0] * 1.10, "")
    near = next((x for x in ups[1:] if key[0] * 1.01 < x[0] < target[0]), None)     # 목표 전에 한 번 걸릴 자리
    if (target[0] / key[0] - 1) / (1 - stop[0] / key[0]) < P["rr"]:
        return None
    return key, stop, target, near


def pick(c):
    """마지막 봉까지 보고 내일 아침 볼 자리면 dict."""
    if len(c) < 60 or not lively(c, len(c) - 1) or not quiet(c, len(c) - 1):
        return None
    lv = levels(c)
    if not lv:
        return None
    big = hold(c)
    sigs = [s for s in pre_rules.run_all(c) if s.rule not in WATCH_ONLY and s.rule not in pre_rules.SHOOTING]
    ids = {s.rule for s in sigs}
    sigs = [s for s in sigs if pre_rules.PARENT.get(s.rule) not in ids]
    if not big and not sigs:
        return None
    key, stop, target, near = lv
    risk, gain = 1 - stop[0] / key[0], target[0] / key[0] - 1
    score = 2 * bool(big) + min(len(sigs), 2) + (key[0] / c[-1]["c"] - 1 <= 0.02) + (gain / risk >= 2) + drive(c)[0]
    return {"big": big, "sigs": sigs, "key": key, "stop": stop, "target": target, "near": near, "risk": risk, "gain": gain, "score": score}


def test(c):
    """과거를 하루씩 되감아 다음 날 결과를 센다. {"pick"|"all": [횟수, +3% 닿은 날, -3% 닿은 날, 시초가->종가 합]}"""
    out = {"pick": [0, 0, 0, 0.0], "all": [0, 0, 0, 0.0]}
    for i in range(max(60, len(c) - 1 - TEST_DAYS), len(c) - 1):
        if not lively(c, i):
            continue
        n = c[i + 1]
        r = (1, n["h"] >= n["o"] * (1 + PARAMS["move"]), n["l"] <= n["o"] * (1 - PARAMS["move"]), n["c"] / n["o"] - 1)
        for k in ("all", "pick") if quiet(c, i) and pick(c[:i + 1]) else ("all",):
            out[k] = [a + b for a, b in zip(out[k], r)]
    return out


def add(total, part):
    for k, v in part.items():
        total[k] = [a + b for a, b in zip(total.get(k, [0, 0, 0, 0.0]), v)]


def won(x):
    """호가 단위로 맞춘 가격."""
    t = next((t for lim, t in ((2000, 1), (5000, 5), (20000, 10), (50000, 50), (200000, 100), (500000, 500)) if x < lim), 1000)
    return round(x / t) * t


def day(s):
    return f"{int(s[5:7])}/{int(s[8:10])}"


def card(sym, name, c, p):
    P, t = PARAMS, c[-1]
    key, stop, target = won(p["key"][0]), won(p["stop"][0]), won(p["target"][0])
    kn, sn, tn = p["key"][1], p["stop"][1], p["target"][1]
    peak = max(c[-10:], key=lambda x: x["v"])
    up = drive(c)[1]
    why = [f"오르는 힘이 남아 있어요: {', '.join(up)}."] if up else []
    if p["big"]:
        b = p["big"]
        why.append(f"{day(b['t'])}에 크게 오른 뒤 그날 종가({won(b['c']):,}원) 자리를 지키고 있어요. 먼저 산 사람들이 급하게 안 팔았다는 뜻이에요.")
    why += [f"오늘 거래량이 {day(peak['t'])}의 {t['v'] / peak['v'] * 100:.0f}%로 줄었어요. 팔 사람이 줄었다는 신호예요.",
            f"바로 위 {kn}({key:,}원)만 넘으면 되고, 종가에서 {(key / t['c'] - 1) * 100:.1f}% 남았어요.",
            f"{key:,}원에 사면 잃을 폭 {p['risk'] * 100:.0f}% ({sn} {stop:,}원), 먹을 폭 {p['gain'] * 100:.0f}% " +
            (f"({tn} {target:,}원까지)" if tn else "(위에 걸릴 선이 없어 +10%로 잡은 참고값)")]
    chase = won(t["c"] * (1 + P["gap"]))
    near = f" 중간에 {p['near'][1]} {won(p['near'][0]):,}원에서 한 번 멈출 수 있어요." if p["near"] else ""
    plan = [["above", f"{key:,}원 위에서 시작", f"시초가 근처가 볼 자리예요. 시초가와 {key:,}원을 같이 깨면 바로 정리해요."],
            ["below", f"{key:,}원 아래에서 시작", f"사지 말고 기다려요. 거래가 붙으면서 {key:,}원을 넘을 때 봐요."],
            ["chase", f"{chase:,}원 넘게 떠서 시작", "쫓아가지 않아요. 눌렸다가 시초가를 되찾는지 먼저 봐요."],
            ["out", f"{stop:,}원 아래로 내려감", f"{sn}을 놓친 거예요. 오늘은 이 종목을 빼요."],
            ["sell", "오르면", f"{target:,}원 근처에서 일부 챙겨요.{near}"]]
    theory = [{"name": HOLD[0], "channel": HOLD[1] + " 응용", "sources": HOLD[2],
               "story": "상한가나 장대양봉이 나온 뒤 거래가 급감하면서 주가를 지키면, 털리는 게 아니라 조정으로 본다는 상한가 법칙을 응용했어요. "
                        "다시 거래가 붙으면 2차 상승이 나올 수 있는 자리라고 했어요."}] if p["big"] else []
    theory += [{"name": s.name, "channel": s.channel, "sources": s.sources, "story": s.story} for s in p["sigs"]]
    start = max(0, len(c) - CHART)
    ma = {n: [None if v is None else round(v, 1) for v in (rules.ma(c, n, len(c) - 1 - i) for i in range(start, len(c)))] for n in LINES}
    return {"symbol": sym, "stock": name, "asof": t["t"], "price": t["c"], "change": t["c"] / c[-2]["c"] - 1, "score": p["score"], "drive": drive(c)[0], "v": VER,
            "key": key, "key_name": kn, "stop": stop, "target": target, "chase": chase, "why": why, "plan": plan, "theory": theory,
            "amount": t["c"] * t["v"],
            "chart": {"pal": "toss", "d": [[x["t"], x["o"], x["h"], x["l"], x["c"], round(x["v"])] for x in c[start:]],
                      "ma": {k: v for k, v in ma.items() if any(v)}, "lines": [[key, "#191f28"], [stop, "#3182f6"]]}}


def rank(cards, asof):
    """타법과 자리 점수에 그날 주도 테마를 더해 줄 세운다. 대형주는 뒤로 미루고, 같으면 흐름이 더 살아 있는 쪽이 먼저다."""
    for c in cards:
        got = market.theme_of(c["symbol"], asof)
        c["large"] = c["symbol"] in market.large
        c["theme"] = 0 if not got else 1.5 if got[1] else 1
        c["why"] = [w for w in c["why"] if not w.startswith("오늘 주도 테마")]
        if got:
            c["why"].append(f"오늘 주도 테마 {got[0]['n']}의 {'대장주예요' if got[1] else '종목이에요'}. 이 테마에 평소의 {got[0]['x']:.1f}배가 들어왔어요.")
    return sorted(cards, key=lambda c: (c["large"], -c["score"] - c["theme"], -c.get("drive", 0), 1 - c["stop"] / c["key"]))


def result(p, x):
    """목록에 있던 종목의 다음 날 봉으로 복기 한 줄."""
    o = x["o"]
    kind = "chase" if o > p["chase"] else "above" if o >= p["key"] else "below"
    return {"symbol": p["symbol"], "stock": p["stock"], "date": x["t"], "start": kind, "crossed": x["h"] >= p["key"],
            "open": o, "high": x["h"] / o - 1, "low": x["l"] / o - 1, "close": x["c"] / o - 1}


class Build:
    """한 번의 저녁 스캔 동안 모으는 값."""

    def __init__(self, now):
        self.now, self.cards, self.stats, self.results, self.last = now, [], {}, [], ""
        self.funnel = {"검사": 0, "거래 충분": 0, "급등 뒤 조용함": 0, "선·손절 자리": 0, "타법까지 맞음": 0}
        self.evening = now.time() >= dt.time(15, 35) or now.weekday() >= 5
        self.prev = {p["symbol"]: p for p in data["picks"]}

    def feed(self, sym, name, c):
        """새로 만들 필요가 없으면(이미 만든 날) False."""
        c = closed(c, self.now)
        if len(c) < 60 or c[-1]["t"] < data["asof"] or (c[-1]["t"] == data["asof"] and not self.evening and data.get("v") == VER):
            return False
        self.last = max(self.last, c[-1]["t"])
        old = self.prev.get(sym)
        if old and c[-1]["t"] > old["asof"]:
            self.results.append(result(old, next(x for x in c if x["t"] > old["asof"])))
        add(self.stats, test(c))
        p, i = pick(c), len(c) - 1
        ok = [True, lively(c, i), lively(c, i) and quiet(c, i), lively(c, i) and quiet(c, i) and bool(levels(c)), bool(p)]
        for k, on in zip(self.funnel, ok):     # 어디서 많이 걸러지는지 보고 기준을 맞춘다
            self.funnel[k] += on
        if p:
            self.cards.append(card(sym, name, c, p))
        return True

    def finish(self):
        if not self.last:
            return False
        asof = self.last        # 뽑힌 종목이 없는 날도 날짜는 오늘로 넘어가야 한다
        cards = rank([c for c in self.cards if c["asof"] == asof], asof)
        if self.results and asof > data["asof"]:
            data["history"] = ([{"asof": data["asof"], "rows": self.results}] + data["history"])[:10]
        data.update(asof=asof, v=VER, final=self.now.time() >= dt.time(20, 0) or asof < self.now.date().isoformat(), picks=cards, stats=self.stats, funnel=self.funnel)
        print("morning:", asof, len(cards), self.funnel, flush=True)
        save()
        return True


def live(p, bars, today):
    """아침에 지금 어느 시나리오인지. bars: 오늘까지의 5분봉."""
    b = [x for x in bars or [] if x["t"][:10] == today and x["t"][:10] > p["asof"]]
    if not b:
        return None
    now, reg = b[-1]["c"], [x for x in b if x["t"][11:] >= "09:00"]
    if not reg:
        kind = "chase" if now > p["chase"] else "above" if now >= p["key"] else "below"
        return {"price": now, "open": None, "kind": kind, "from_open": None}
    o = reg[0]["o"]
    kind = "out" if min(x["c"] for x in reg) < p["stop"] else "chase" if o > p["chase"] else "above" if o >= p["key"] else "below"
    return {"price": now, "open": o, "kind": kind, "from_open": now / o - 1, "crossed": max(x["h"] for x in reg) >= p["key"]}
