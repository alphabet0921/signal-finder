"""매매 탭: 저녁 7시에 고르는 종가베팅 5개와 단기스윙.

- 모든 종목은 초절정·주마카세 타법에 하나 이상 걸려 있어야 한다. 테마·수급은 보조 이유로만 쓰고 타법 개수에 넣지 않는다.
- 종가베팅은 오늘 사서 내일 아침에 판다. 억지로 5개를 채우지 않는다.
- 단기스윙은 2~5일 들고 1차 목표에서 나눠 판다.
여기서 정한 숫자는 모두 [추정]이다.
"""
from __future__ import annotations
import datetime as dt, json, os

import flows, market, pre_rules, rules
from lessons import LESSONS
from morning import won

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trade.json")
PARAMS = {
    "amount": 5_000_000_000,        # 오늘 거래대금 50억 이상 (내일 아침에 바로 팔 수 있어야 한다)
    "stop_far": 0.08,               # 손절선까지 8% 안
    "need": 3.0,                    # 이 점수를 넘어야 '확실한' 자리
    "best": 5,
    "hot": 1.3,                     # 평소의 1.3배 넘게 돈이 들어온 테마만 힘을 보태는 이유로 쓴다
    "swing_stop": 0.12, "swing_gain": 0.05, "swing_rr": 1.2, "swing_max": 10,
}
# 다음 날 아침까지의 힘을 보는 타법 / 며칠에 걸쳐 풀리는 타법
NIGHT = {"cjj_b", "cjj_c", "cjj_e", "jmk_b", "jmk_c", "jmk_g", "jmk_h", "jmk_i", "jmk_j", "jmk_k", "jmk_l", "jmk_o", "jmk_q"}
SWING = {"cjj_c", "cjj_g", "pre_cjj_g", "jmk_c", "pre_jmk_c", "jmk_d", "jmk_f", "pre_jmk_f", "jmk_k", "jmk_l", "jmk_m", "pre_jmk_m",
         "jmk_n", "jmk_q", "jmk_r", "pre_jmk_r", "pre_jmk_a"}
data = {"at": None, "day": "", "night": [], "swing": [], "past": []}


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


def due(now):
    """가장 최근 평일 저녁 7시 뒤로 아직 고른 적이 없는가. 한 번 고르면 다음 날 저녁까지 바꾸지 않는다."""
    end = now.replace(hour=19, minute=0, second=0, microsecond=0)
    while end > now or end.weekday() >= 5:
        end -= dt.timedelta(days=1)
    return not data["at"] or dt.datetime.fromisoformat(data["at"]) < end


def helpers(sym, c, day):
    """타법 말고 힘을 보태는 이유: [[이름, 설명, 점수]]"""
    out, t = [], c[-1]
    for th in (market.data["days"].get(day) or {}).get("th", []):
        if th["x"] < PARAMS["hot"] or sym in market.BIG:
            continue
        row = next((s for s in th["st"] if s[0] == sym), None)
        if row or sym in market.themes.data["members"].get(th["id"], ()):
            lead = th["st"] and th["st"][0][0] == sym
            out.append(["오늘 주도 테마 대장주" if lead else "오늘 주도 테마 안",
                        f"{th['n']}에 평소의 {th['x']:.1f}배가 들어왔고 {th['cnt']}개 중 {th['up']}개가 올랐어요.", 1.5 if lead else 1.0])
            break
    fl = flows.data["stocks"].get(sym, {})
    f, i = flows.streak(fl.get("f")), flows.streak(fl.get("i"))
    # 밤에 모은 수급이 오늘 것일 때만 쓴다
    fresh = lambda k: fl.get(k) and fl[k][0][0] == t["t"]
    if f and i and fresh("f") and fresh("i"):
        out.append(["외국인과 기관이 같이 샀어요", f"외국인은 {f}일째, 기관은 {i}일째 사고 있어요.", 1.0])
    elif f and fresh("f") or i and fresh("i"):
        who, n = ("외국인", f) if f and fresh("f") else ("기관", i)
        out.append([f"{who} 순매수", f"{who}이 {n}일째 사고 있어요.", .5])
    if t["h"] > t["l"] and (t["c"] - t["l"]) / (t["h"] - t["l"]) >= .7 and t["c"] >= t["o"]:
        out.append(["종가가 그날 높은 쪽", "장 끝까지 사는 힘이 남아 있었어요.", .5])
    return out


def ways(sigs, allow):
    ids = {s.rule for s in sigs}
    return [s for s in sigs if s.rule in allow and pre_rules.PARENT.get(s.rule) not in ids]


def chart(c, n=60):
    a = max(0, len(c) - n)
    ma = {k: [None if v is None else round(v, 1) for v in (rules.ma(c, k, len(c) - 1 - i) for i in range(a, len(c)))] for k in (5, 20, 60)}
    return {"d": [[x["t"], x["o"], x["h"], x["l"], x["c"], round(x["v"])] for x in c[a:]], "ma": ma}


def core(rule):
    """학습 탭에 있는 한 줄 핵심. 돌파 전 모양은 '무엇을 기다리는지'가 이름에 있어 이름을 쓴다."""
    return LESSONS[rule]["core"] if rule in LESSONS else ""


def card(sym, name, c, sigs, extra, stop, target, score):
    t = c[-1]
    return {"symbol": sym, "stock": name, "asof": t["t"], "price": t["c"], "change": t["c"] / c[-2]["c"] - 1, "stop": stop, "target": target,
            "score": round(score, 1), "amount": t["c"] * t["v"], "chart": chart(c),
            "ways": [{"rule": s.rule, "core": core(s.rule), "name": s.name, "channel": s.channel, "story": s.story, "sources": s.sources, "stop_rule": s.stop_rule, "take_rule": s.take_rule} for s in sigs],
            "extra": [e[:2] for e in extra]}


class Build:
    """저녁 스캔 한 번 동안 후보를 모은다."""

    def __init__(self):
        self.night, self.swing, self.day = [], [], ""

    def feed(self, sym, name, c, sigs):
        if len(c) < 60:
            return
        self.day = max(self.day, c[-1]["t"])
        t, P = c[-1], PARAMS
        if not sigs or t["c"] * t["v"] < P["amount"] or flows.data["stocks"].get(sym, {}).get("risk"):
            return
        change = t["c"] / c[-2]["c"] - 1
        if pre_rules.stage([s.rule for s in sigs], change) != "early":      # 이미 크게 오른 종목은 늦었다
            return
        extra = helpers(sym, c, t["t"])
        plus = sum(e[2] for e in extra)
        got = ways(sigs, NIGHT)
        if got:
            stop = max((s.stop for s in got if s.stop < t["c"]), default=None)
            if stop and 1 - stop / t["c"] <= P["stop_far"]:
                score = 2 * len(got) + plus
                if score >= P["need"]:
                    self.night.append(card(sym, name, c, got, extra, won(stop), None, score))
        got = ways(sigs, SWING)
        if got:
            stop = max((s.stop for s in got if s.stop < t["c"]), default=None)
            high = max(x["h"] for x in c[-61:-1])
            target = high if high > t["c"] * 1.04 else t["c"] * 1.1
            risk = 1 - stop / t["c"] if stop else 1
            gain = target / t["c"] - 1
            if risk <= P["swing_stop"] and gain >= P["swing_gain"] and gain >= risk * P["swing_rr"]:
                self.swing.append(card(sym, name, c, got, extra, won(stop), won(target), 2 * len(got) + plus))

    def finish(self, now):
        if not self.day:
            return
        key = lambda x: (-x["score"], -x["amount"])
        night = sorted((x for x in self.night if x["asof"] == self.day), key=key)[:PARAMS["best"]]
        used = {x["symbol"] for x in night}
        swing = sorted((x for x in self.swing if x["asof"] == self.day and x["symbol"] not in used), key=key)[:PARAMS["swing_max"]]
        if data["day"] and data["day"] < self.day:      # 나중에 기준을 맞춰 보려고 지난 선택을 짧게 남긴다
            data["past"] = ([{"day": data["day"], "night": [[x["symbol"], x["price"], x["stop"]] for x in data["night"]],
                              "swing": [[x["symbol"], x["price"], x["stop"], x["target"]] for x in data["swing"]]}] + data["past"])[:60]
        data.update(at=now.isoformat(timespec="seconds"), day=self.day, night=night, swing=swing)
        print("trade:", self.day, "종가베팅", len(night), "단기스윙", len(swing), flush=True)


def picks():
    """종목 화면에서 '왜 골랐나요'를 붙일 때 쓴다."""
    return {**{x["symbol"]: ("swing", x) for x in data["swing"]}, **{x["symbol"]: ("night", x) for x in data["night"]}}
