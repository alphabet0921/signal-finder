"""매매 탭: 저녁 7시에 고르는 종가베팅 5개와 단기스윙.

- 모든 종목은 초절정·주마카세 타법에 하나 이상 걸려 있어야 한다. 테마·수급은 보조 이유로만 쓰고 타법 개수에 넣지 않는다.
- 점수는 타법(하나에 2점), 자리(살아 있는 상승 흐름, 손절선까지의 거리, 종가 위치), 테마(주도 테마, 대장주)로만 매긴다.
  외국인·기관 수급과 거래대금은 보여주기만 하고 점수에 넣지 않는다.
- 대형주(코스피 시가총액 100위 안)는 빼지 않고 맨 뒤로 미룬다. 두 사람은 주로 중소형주를 사고판다.
- 최근에 거래가 터지며 크게 오른 날이 있는 종목의 눌림만 본다. 종가베팅은 20일선 위에서 흐름이 살아 있어야 한다.
- 종가베팅은 오늘 사서 내일 아침에 판다. 억지로 5개를 채우지 않는다.
- 단기스윙은 2~5일 들고 1차 목표에서 나눠 판다.
여기서 정한 숫자는 모두 [추정]이다.
"""
from __future__ import annotations
import datetime as dt, json, os

import flows, market, morning, pre_rules, rules
from lessons import LESSONS
from morning import won

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trade.json")
PARAMS = {
    "amount": 2_000_000_000, "peak": 10_000_000_000,       # 오늘 20억 이상, 최근 20일 중 하루는 100억 이상. 눌림은 거래가 마르는 날이라 오늘 것만 보면 놓친다
    "spark": 0.12, "spark_vol": 5.0, "spark_night": 20, "spark_swing": 60,      # 하루 +12%, 평소 5배 거래가 터진 날을 며칠 전까지 찾을지
    "stop_far": 0.08,               # 손절선까지 8% 안
    "need": 4.0,                    # 타법 하나(2점)라면 자리와 테마가 2점은 받쳐 줘야 '확실한' 자리
    "near": 0.05,                   # 손절선이 5% 안이면 0.5점. 더 주면 움직임 없는 종목이 앞에 온다
    "alive": 1.0,                   # 종가베팅에 필요한 흐름 점수(morning.drive)
    "best": 5,
    "hot": 1.3,                     # 평소의 1.3배 넘게 돈이 들어온 테마만 힘을 보태는 이유로 쓴다
    "swing_stop": 0.12, "swing_gain": 0.05, "swing_rr": 1.2, "swing_max": 10,
}
# 다음 날 아침까지의 힘을 보는 타법 / 며칠에 걸쳐 풀리는 타법
NIGHT = {"cjj_b", "cjj_c", "cjj_e", "jmk_b", "jmk_c", "jmk_g", "jmk_h", "jmk_i", "jmk_j", "jmk_k", "jmk_l", "jmk_o", "jmk_q"}
SWING = {"cjj_c", "cjj_g", "pre_cjj_g", "jmk_c", "pre_jmk_c", "jmk_d", "jmk_f", "pre_jmk_f", "jmk_k", "jmk_l", "jmk_m", "pre_jmk_m",
         "jmk_n", "jmk_q", "jmk_r", "pre_jmk_r", "pre_jmk_a"}
VER = 5         # 고르는 기준이 바뀌면 올린다. 그러면 저녁을 기다리지 않고 다시 고른다
data = {"at": None, "day": "", "night": [], "swing": [], "past": [], "ver": VER}


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            data.update({"ver": 1, **json.load(f)})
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
    return not data["at"] or data.get("ver") != VER or dt.datetime.fromisoformat(data["at"]) < end


def helpers(sym, c, day):
    """타법 말고 힘을 보태는 이유: [[이름, 설명, 점수]]"""
    out, t = [], c[-1]
    got = market.theme_of(sym, day, PARAMS["hot"])
    if got:
        th, lead = got
        out.append(["오늘 주도 테마 대장주" if lead else "오늘 주도 테마 안",
                    f"{th['n']}에 평소의 {th['x']:.1f}배가 들어왔고 {th['cnt']}개 중 {th['up']}개가 올랐어요.", 1.5 if lead else 1.0])
    fl = flows.data["stocks"].get(sym, {})
    f, i = flows.streak(fl.get("f")), flows.streak(fl.get("i"))
    # 밤에 모은 수급이 오늘 것일 때만 쓴다
    fresh = lambda k: fl.get(k) and fl[k][0][0] == t["t"]
    if f and i and fresh("f") and fresh("i"):
        out.append(["외국인과 기관이 같이 샀어요", f"외국인은 {f}일째, 기관은 {i}일째 사고 있어요.", 0])
    elif f and fresh("f") or i and fresh("i"):
        who, n = ("외국인", f) if f and fresh("f") else ("기관", i)
        out.append([f"{who} 순매수", f"{who}이 {n}일째 사고 있어요.", 0])
    if t["h"] > t["l"] and (t["c"] - t["l"]) / (t["h"] - t["l"]) >= .7 and t["c"] >= t["o"]:
        out.append(["종가가 그날 높은 쪽", "장 끝까지 사는 힘이 남아 있었어요.", .5])
    return out


def spark(c, days):
    """최근 days 일 안에 거래가 터지며 가장 크게 오른 날: (봉, 등락률, 평소의 몇 배) 또는 None."""
    best = None
    for i in range(1, min(days, len(c) - 22) + 1):
        up, usual = c[-i]["c"] / c[-i - 1]["c"] - 1, rules.vavg(c, i - 1)
        if up >= PARAMS["spark"] and usual and c[-i]["v"] >= PARAMS["spark_vol"] * usual and (not best or up > best[1]):
            best = c[-i], up, c[-i]["v"] / usual
    return best


def ways(sigs, allow):
    ids = {s.rule for s in sigs}
    return [s for s in sigs if s.rule in allow and pre_rules.PARENT.get(s.rule) not in ids]


def chart(c, n=60, lines=(5, 20, 60)):
    a = max(0, len(c) - n)
    ma = {k: [None if v is None else round(v, 1) for v in (rules.ma(c, k, len(c) - 1 - i) for i in range(a, len(c)))] for k in lines}
    return {"d": [[x["t"], x["o"], x["h"], x["l"], x["c"], round(x["v"])] for x in c[a:]], "ma": ma}


def core(rule):
    """학습 탭에 있는 한 줄 핵심. 돌파 전 모양은 '무엇을 기다리는지'가 이름에 있어 이름을 쓴다."""
    return LESSONS[rule]["core"] if rule in LESSONS else ""


def card(sym, name, c, sigs, extra, stop, target, score):
    t = c[-1]
    return {"symbol": sym, "stock": name, "asof": t["t"], "price": t["c"], "change": t["c"] / c[-2]["c"] - 1, "stop": stop, "target": target,
            "score": round(score, 1), "large": sym in market.large, "amount": t["c"] * t["v"], "chart": chart(c),
            "ways": [{"rule": s.rule, "core": core(s.rule), "name": s.name, "channel": s.channel, "story": s.story, "sources": s.sources, "stop_rule": s.stop_rule, "take_rule": s.take_rule} for s in sigs],
            "extra": [e[:2] for e in extra]}


class Build:
    """저녁 스캔 한 번 동안 후보를 모은다."""

    def __init__(self):
        self.night, self.swing, self.day = [], [], ""

    def feed(self, sym, name, c, sigs):
        """후보면 담는다. 돌려주는 값은 (종가베팅, 단기스윙)에서 빠진 이유이고, 담겼으면 빈 글자다."""
        if len(c) < 60:
            return ("상장한 지 60일이 안 됨",) * 2
        self.day = max(self.day, c[-1]["t"])
        t, P = c[-1], PARAMS
        change = t["c"] / c[-2]["c"] - 1
        out = ("걸린 타법 없음" if not sigs else "오늘 거래대금 부족" if t["c"] * t["v"] < P["amount"] else
               "최근 거래대금 부족" if max(x["c"] * x["v"] for x in c[-20:]) < P["peak"] else
               "투자유의" if flows.data["stocks"].get(sym, {}).get("risk") else
               "이미 크게 오름" if pre_rules.stage([s.rule for s in sigs], change) != "early" else "")
        if out:
            return out, out
        extra = helpers(sym, c, t["t"])
        plus = sum(e[2] for e in extra)
        told = lambda s: [["최근에 크게 터진 종목", f"{int(s[0]['t'][5:7])}월 {int(s[0]['t'][8:])}일에 평소의 {s[2]:.0f}배 거래로 {s[1] * 100:.0f}% 올랐어요.", 0]] if s else []
        cut = lambda got: max((s.stop for s in got if s.stop < t["c"]), default=None)

        power, up = morning.drive(c)

        def place(risk):
            """자리: 오르던 흐름이 살아 있는가, 그리고 틀렸을 때 적게 잃는가."""
            seat = [["오르는 힘이 남아 있어요", ", ".join(up) + ".", power]] if up else []
            if risk <= P["near"]:
                seat.append(["손절선이 가까워요", f"틀려도 {risk * 100:.1f}%에서 정리할 수 있는 자리예요.", .5])
            return sum(x[2] for x in seat), seat

        got, hot = ways(sigs, NIGHT), spark(c, P["spark_night"])
        stop = cut(got)
        pts, seat = place(1 - stop / t["c"]) if stop else (0, [])
        score = 2 * len(got) + plus + pts
        night = ("종가베팅용 타법 아님" if not got else "최근 크게 터진 날 없음" if not hot else
                 "흐름이 약함" if power < P["alive"] or t["c"] < rules.ma(c, 20) else
                 "손절선이 멂" if not stop or 1 - stop / t["c"] > P["stop_far"] else f"점수 부족 {score:.1f}" if score < P["need"] else "")
        if not night:
            self.night.append({**card(sym, name, c, got, told(hot) + seat + extra, won(stop), None, score), "risk": 1 - stop / t["c"], "drive": power})

        got, hot = ways(sigs, SWING), spark(c, P["spark_swing"])
        stop, high = cut(got), max(x["h"] for x in c[-61:-1])
        target = high if high > t["c"] * 1.04 else t["c"] * 1.1
        risk, gain = 1 - stop / t["c"] if stop else 1, target / t["c"] - 1
        swing = ("스윙용 타법 아님" if not got else "최근 크게 터진 날 없음" if not hot else "손절선이 멂" if risk > P["swing_stop"] else
                 "먹을 폭이 작음" if gain < P["swing_gain"] or gain < risk * P["swing_rr"] else "")
        if not swing:
            pts, seat = place(risk)
            self.swing.append({**card(sym, name, c, got, told(hot) + seat + extra, won(stop), won(target), 2 * len(got) + plus + pts), "risk": risk, "drive": power})
        return night, swing

    def finish(self, now):
        if not self.day:
            return
        key = lambda x: (x["large"], -x["score"], -x["drive"], x["risk"])       # 대형주는 뒤로, 점수가 같으면 흐름이 더 살아 있는 쪽 먼저
        night = sorted((x for x in self.night if x["asof"] == self.day), key=key)[:PARAMS["best"]]
        used = {x["symbol"] for x in night}
        swing = sorted((x for x in self.swing if x["asof"] == self.day and x["symbol"] not in used), key=key)[:PARAMS["swing_max"]]
        if data["day"] and data["day"] < self.day:      # 나중에 기준을 맞춰 보려고 지난 선택을 짧게 남긴다
            data["past"] = ([{"day": data["day"], "night": [[x["symbol"], x["price"], x["stop"]] for x in data["night"]],
                              "swing": [[x["symbol"], x["price"], x["stop"], x["target"]] for x in data["swing"]]}] + data["past"])[:60]
        data.update(at=now.isoformat(timespec="seconds"), day=self.day, night=night, swing=swing, ver=VER)
        print("trade:", self.day, "종가베팅", len(night), "단기스윙", len(swing), flush=True)


def picks():
    """종목 화면에서 '왜 골랐나요'를 붙일 때 쓴다."""
    return {**{x["symbol"]: ("swing", x) for x in data["swing"]}, **{x["symbol"]: ("night", x) for x in data["night"]}}
