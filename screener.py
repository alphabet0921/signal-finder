"""검색식: 조건을 그리고/또는/제외로 묶어 전 종목에서 찾는다.

조건 하나 = 이름, 언제 값이 바뀌는지, 고를 값, 화면에 보일 문장, 검사 함수.
화면은 이 목록을 그대로 받아 그리므로 조건을 늘리려면 여기만 고치면 된다.
가격·거래량·이평선·캔들·보조지표 조건은 일봉 대신 분봉으로도 본다. 같은 검사 함수에 분봉 묶음을 넣으면 된다.
검사 함수는 (종목 X, 값 p)를 받아 True/False 를 돌려준다. 자료가 모자라면 예외가 나고, 그 종목은 '제외' 조건에서도 빠진다.
"""
from __future__ import annotations
import json, re
from collections import OrderedDict
from math import sqrt

import daily, flows, market, minutes, rules, themes, wave
from daily import Bars

MAX = 20
LIVE, EVENING, NEXT, POOL = 0, 1, 2, 3      # 장중 / 그날 저녁 / 다음 날 새벽 / 장중 후보만


class Lack(Exception):
    """판단할 자료가 없다."""


class X:
    """한 종목을 e 번째 봉까지만 본 모습."""
    __slots__ = ("s", "b", "e", "env")

    def __init__(self, s, b: Bars, e, env):
        self.s, self.b, self.e, self.env = s, b, e, env

    def back(self, k):
        return X(self.s, self.b, self.e - k, self.env)

    def at(self, k, i=1):
        if self.e - i < 0:
            raise Lack
        return getattr(self.b, k)[self.e - i]

    def last(self, k, n, skip=0):
        """마지막 n개 (오늘부터 skip개 뺀 것)."""
        a = self.e - skip - n
        if a < 0 or n < 1:
            raise Lack
        return getattr(self.b, k)[a:self.e - skip]

    def ma(self, n):
        return sum(self.last("c", n)) / n

    @property
    def chg(self):
        return (self.at("c") / self.at("c", 2) - 1) * 100


def within(x, n, f):
    """최근 n일 중 하루라도 f 가 맞는가."""
    return any(f(x.back(k)) for k in range(n))


def between(v, p):
    return p["a"] <= v <= p["b"]


def m(p, k="m"):
    return int(p[k])


def ema(a, n):
    out, e = [], a[0]
    for v in a:
        e += (v - e) * 2 / (n + 1)
        out.append(e)
    return out


def macd(x, p):
    c = x.last("c", max(60, min(160, x.e)))        # 분봉은 160개가 안 될 수 있다
    d = [a - b for a, b in zip(ema(c, 12), ema(c, 26))]
    h = [a - b for a, b in zip(d, ema(d, 9))]
    g = 1 if p["w"] == "골든크로스" else -1
    return any(h[-k] * g > 0 and h[-k - 1] * g <= 0 for k in range(1, min(p["n"], 100) + 1))


def rsi(x, n):
    c = x.last("c", n + 1)
    d = [b - a for a, b in zip(c, c[1:])]
    u, w = sum(v for v in d if v > 0), -sum(v for v in d if v < 0)
    return u / (u + w) * 100 if u + w else 50


def bands(x, w):
    c = x.last("c", 20)
    mid = sum(c) / 20
    sd = sqrt(sum((v - mid) ** 2 for v in c) / 20)
    return x.at("c") > mid + 2 * sd if w == "상단 돌파" else x.at("c") < mid - 2 * sd if w == "하단 이탈" else 4 * sd / mid < .1


def stoch(x, n):
    h, l = max(x.last("h", n)), min(x.last("l", n))
    return (x.at("c") - l) / (h - l) * 100 if h > l else 50


def body(x, i=1):
    return max(abs(x.at("c", i) - x.at("o", i)), x.at("c", i) * .001)


def engulf(x, w):
    g = 1 if w == "상승" else -1
    o, c, po, pc = x.at("o"), x.at("c"), x.at("o", 2), x.at("c", 2)
    return (c - o) * g > 0 > (pc - po) * g and body(x) > body(x, 2) and (c - po) * g > 0


def tail(x, w):
    o, c = x.at("o"), x.at("c")
    return (x.at("h") - max(o, c) if w == "윗꼬리" else min(o, c) - x.at("l")) / body(x)


def streak(x, n, w):
    g = 1 if w == "양봉" else -1
    return all((c - o) * g > 0 for o, c in zip(x.last("o", n), x.last("c", n)))


def cross(x, p):
    g = 1 if p["w"] == "골든" else -1
    d = lambda z: (z.ma(m(p)) - z.ma(m(p, "q"))) * g
    return within(x, p["n"], lambda z: d(z) > 0 >= d(z.back(1)))


def newhigh(x, p):
    k = "h" if p["w"] == "고가" else "c"
    return x.at(k) >= max(x.last(k, p["n"], 1))


def flow(x, k):
    v = flows.data["stocks"].get(x.s, {}).get(k)
    if v is None:
        raise Lack
    return v


def net(x):
    f, i = flow(x, "f"), flow(x, "i")
    if not f or not i or f[0][0] != i[0][0]:
        raise Lack
    return (f[0][1] + i[0][1]) * x.at("c") / 1e8


def cap(x):
    n = themes.data["shares"].get(x.s)
    if not n:
        raise Lack
    return n * x.at("c") / 1e8


def m5(x):
    c = x.env["bars"].get(x.s)
    if not c or len(c) < 65:
        raise Lack
    return c


def ride5(x, p):
    c, n = m5(x), m(p)
    e = len(c)
    ms = [wave.ma(c, n, i) for i in range(e - 3, e)]
    return all(b["c"] >= v for b, v in zip(c[-3:], ms)) and ms[-1] > ms[0] and any(b["l"] <= v * 1.005 for b, v in zip(c[-3:], ms))


def burst5(x, p):
    v = [b["v"] for b in m5(x)[-21:]]
    return v[-1] >= sum(v[:-1]) / 20 * p["a"] > 0


def N(k, label, default, step, unit="", low=0, high=1e7):
    return {"k": k, "l": label, "def": default, "step": step, "unit": unit, "min": low, "max": high}


def O(k, label, opts, default=None):
    return {"k": k, "l": label, "opts": opts, "def": default or opts[0]}


MAS = ["5", "10", "20", "60", "112", "120", "224", "240", "448", "480"]
DAYS = N("n", "최근", 3, 1, "일", 1, 60)
span = lambda d, low=2: N("n", "기간", d, 10, "일", low, 250)
WAYS = {}                                   # 타법 이름 -> 규칙 id 들 (미리 보는 모양도 같은 이름으로 부른다)
for _k, (_n, _c) in rules.TAB_INFO.items():
    WAYS.setdefault(_n, set()).add(_k)

# 문장의 {a:n}은 1,000 단위 쉼표, {a:e}는 억·조 표시
CAT = [
    ("가격", [
        ("chg", "등락률", LIVE, [N("a", "최소", 3, 1, "%", -30), N("b", "최대", 30, 1, "%", -30)], "등락률 <b>{a}~{b}%</b>", lambda x, p: between(x.chg, p)),
        ("prc", "현재가", LIVE, [N("a", "최소", 1000, 1000, "원"), N("b", "최대", 100000, 5000, "원")], "주가 <b>{a:n}~{b:n}원</b>", lambda x, p: between(x.at("c"), p)),
        ("cum", "기간 상승률", LIVE, [N("n", "기간", 5, 1, "일", 1, 250), N("a", "최소", 10, 1, "%", -90), N("b", "최대", 100, 5, "%", -90)],
         "최근 <b>{n}일</b> 동안 <b>{a}~{b}%</b>", lambda x, p: between((x.at("c") / x.at("c", p["n"] + 1) - 1) * 100, p)),
        ("gap", "시가 갭", LIVE, [N("a", "최소", 2, 1, "%", -30), N("b", "최대", 8, 1, "%", -30)], "전날보다 <b>{a}~{b}%</b> 뜬 시가",
         lambda x, p: between((x.at("o") / x.at("c", 2) - 1) * 100, p)),
        ("nh", "신고가", LIVE, [span(60), O("w", "기준", ["고가", "종가"])], "<b>{n}일</b> 신고가 ({w})", newhigh),
        ("drw", "고점 대비 하락", LIVE, [span(60), N("a", "최소", 10, 5, "%"), N("b", "최대", 40, 5, "%")], "<b>{n}일</b> 고점에서 <b>{a}~{b}%</b> 내려옴",
         lambda x, p: between((1 - x.at("c") / max(x.last("h", p["n"]))) * 100, p)),
        ("ris", "저점 대비 상승", LIVE, [span(60), N("a", "최소", 10, 5, "%"), N("b", "최대", 50, 5, "%")], "<b>{n}일</b> 저점에서 <b>{a}~{b}%</b> 올라옴",
         lambda x, p: between((x.at("c") / min(x.last("l", p["n"])) - 1) * 100, p)),
        ("box", "박스권", LIVE, [N("n", "기간", 20, 5, "일", 3, 250), N("a", "폭", 15, 1, "%", 1)], "<b>{n}일</b> 동안 <b>{a}%</b> 폭 안에서 횡보",
         lambda x, p: (max(x.last("h", p["n"], 1)) / min(x.last("l", p["n"], 1)) - 1) * 100 <= p["a"]),
    ]),
    ("거래량·거래대금", [
        ("amt", "거래대금", LIVE, [N("a", "최소", 1000, 100, "억")], "거래대금 <b>{a:e}</b> 이상", lambda x, p: x.at("c") * x.at("v") >= p["a"] * 1e8),
        ("vx", "평소 대비 거래량", LIVE, [N("a", "최소", 2, .5, "배")], "거래량이 20일 평균의 <b>{a}배</b> 이상", lambda x, p: x.at("v") >= sum(x.last("v", 20, 1)) / 20 * p["a"] > 0),
        ("vp", "전날 대비 거래량", LIVE, [N("a", "최소", 200, 50, "%")], "거래량이 전날의 <b>{a}%</b> 이상", lambda x, p: x.at("v") * 100 >= x.at("v", 2) * p["a"] > 0),
        ("dry", "거래 급감", LIVE, [N("n", "기간", 10, 1, "일", 2, 250), N("a", "최대", 50, 5, "%", 1)], "거래량이 <b>{n}일</b> 최대의 <b>{a}%</b> 이하",
         lambda x, p: x.at("v") * 100 <= max(x.last("v", p["n"])) * p["a"]),
        ("vh", "최대 거래량", LIVE, [span(60)], "<b>{n}일</b> 중 가장 많은 거래량", lambda x, p: x.at("v") >= max(x.last("v", p["n"]))),
        ("rk", "거래대금 순위", LIVE, [N("a", "상위", 10, 5, "위", 1)], "거래대금 상위 <b>{a}위</b> 안", lambda x, p: x.env["rank"].get(x.s, 1e9) <= p["a"]),
    ]),
    ("이동평균선", [
        ("ma", "주가와 이평선", LIVE, [O("m", "이평선", MAS, "20"), O("w", "위치", ["위", "아래"])], "주가가 <b>{m}일선 {w}</b>", lambda x, p: (x.at("c") >= x.ma(m(p))) == (p["w"] == "위")),
        ("mn", "이평선 근처", LIVE, [O("m", "이평선", MAS, "5"), N("a", "거리", 3, 1, "%", .5)], "<b>{m}일선</b>에서 <b>{a}%</b> 안", lambda x, p: abs(x.at("c") / x.ma(m(p)) - 1) * 100 <= p["a"]),
        ("sup", "이평선 지지", LIVE, [O("m", "이평선", MAS, "5")], "<b>{m}일선</b>을 찍고 그 위에서 마감", lambda x, p: x.at("l") <= x.ma(m(p)) * 1.01 and x.at("c") >= x.ma(m(p))),
        ("brk", "이평선 돌파", LIVE, [O("m", "이평선", MAS, "224"), DAYS], "최근 <b>{n}일</b> 안에 <b>{m}일선</b> 돌파",
         lambda x, p: within(x, p["n"], lambda z: z.at("c") >= z.ma(m(p)) and z.at("c", 2) < z.back(1).ma(m(p)))),
        ("gc", "골든·데드크로스", LIVE, [O("m", "짧은 선", MAS, "5"), O("q", "긴 선", MAS, "20"), O("w", "종류", ["골든", "데드"]), {**DAYS, "def": 5}],
         "최근 <b>{n}일</b> 안에 {m}·{q}일선 <b>{w}크로스</b>", cross),
        ("arr", "배열", LIVE, [O("w", "종류", ["정배열", "역배열"])], "5·20·60일선 <b>{w}</b>",
         lambda x, p: x.ma(5) > x.ma(20) > x.ma(60) if p["w"] == "정배열" else x.ma(5) < x.ma(20) < x.ma(60)),
        ("cv", "이평선 수렴", LIVE, [N("a", "폭", 5, 1, "%", .5)], "5·20·60일선이 <b>{a}%</b> 안에 모임",
         lambda x, p: (lambda v: (max(v) / min(v) - 1) * 100 <= p["a"])([x.ma(5), x.ma(20), x.ma(60)])),
        ("slp", "이평선 방향", LIVE, [O("m", "이평선", MAS, "20"), O("w", "방향", ["상승", "하락"])], "<b>{m}일선 {w}</b> 중", lambda x, p: (x.ma(m(p)) > x.back(3).ma(m(p))) == (p["w"] == "상승")),
    ]),
    ("캔들", [
        ("big", "장대양봉", LIVE, [{**DAYS, "def": 10}, N("a", "상승률", 15, 1, "%", 1)], "최근 <b>{n}일</b> 안에 <b>+{a}%</b> 양봉",
         lambda x, p: within(x, p["n"], lambda z: z.chg >= p["a"] and z.at("c") > z.at("o"))),
        ("lim", "상한가", LIVE, [{**DAYS, "def": 5}], "최근 <b>{n}일</b> 안에 상한가", lambda x, p: within(x, p["n"], lambda z: z.chg >= 29)),
        ("run", "연속 봉", LIVE, [N("n", "횟수", 3, 1, "개", 1, 30), O("w", "종류", ["양봉", "음봉"])], "<b>{w} {n}개</b> 이상 연속", lambda x, p: streak(x, p["n"], p["w"])),
        ("tail", "꼬리", LIVE, [O("w", "종류", ["아랫꼬리", "윗꼬리"]), N("a", "몸통의", 1, .5, "배")], "<b>{w}</b>가 몸통의 <b>{a}배</b> 이상", lambda x, p: tail(x, p["w"]) >= p["a"]),
        ("doj", "도지", LIVE, [N("a", "몸통", 1, .5, "%", .1)], "몸통이 <b>{a}%</b> 이하인 도지", lambda x, p: abs(x.at("c") / x.at("o") - 1) * 100 <= p["a"]),
        ("eng", "장악형", LIVE, [O("w", "종류", ["상승", "하락"])], "전날 봉을 감싸는 <b>{w} 장악형</b>", lambda x, p: engulf(x, p["w"])),
    ]),
    ("보조지표", [
        ("rsi", "RSI", LIVE, [N("n", "기간", 14, 1, "일", 2, 100), N("a", "최소", 30, 5, "", 0, 100), N("b", "최대", 70, 5, "", 0, 100)], "RSI({n}) <b>{a}~{b}</b>", lambda x, p: between(rsi(x, p["n"]), p)),
        ("mac", "MACD", LIVE, [O("w", "신호", ["골든크로스", "데드크로스"]), DAYS], "최근 <b>{n}일</b> 안에 MACD <b>{w}</b>", macd),
        ("bb", "볼린저밴드", LIVE, [O("w", "위치", ["상단 돌파", "하단 이탈", "밴드 수축"])], "볼린저밴드(20, 2) <b>{w}</b>", lambda x, p: bands(x, p["w"])),
        ("sto", "스토캐스틱", LIVE, [N("n", "기간", 14, 1, "일", 2, 100), N("a", "최소", 0, 5, "", 0, 100), N("b", "최대", 20, 5, "", 0, 100)], "스토캐스틱({n}) <b>{a}~{b}</b>",
         lambda x, p: between(stoch(x, p["n"]), p)),
        ("dis", "이격도", LIVE, [O("m", "이평선", MAS, "20"), N("a", "최소", 95, 1, "%"), N("b", "최대", 105, 1, "%")], "{m}일선 이격도 <b>{a}~{b}%</b>", lambda x, p: between(x.at("c") / x.ma(m(p)) * 100, p)),
    ]),
    ("수급", [
        ("frn", "외국인 연속 순매수", EVENING, [N("n", "연속", 2, 1, "일", 1, 10)], "외국인 <b>{n}일</b> 연속 순매수", lambda x, p: flows.streak(flow(x, "f")) >= p["n"]),
        ("ins", "기관 연속 순매수", EVENING, [N("n", "연속", 2, 1, "일", 1, 10)], "기관 <b>{n}일</b> 연속 순매수", lambda x, p: flows.streak(flow(x, "i")) >= p["n"]),
        ("two", "외국인+기관 순매수", EVENING, [N("a", "합계", 50, 10, "억")], "외국인+기관 순매수 약 <b>{a:e}</b> 이상", lambda x, p: net(x) >= p["a"]),
        ("prg", "프로그램 순매수", EVENING, [N("a", "최소", 10, 10, "억")], "프로그램 순매수 약 <b>{a:e}</b> 이상", lambda x, p: flow(x, "pg")[1] * x.at("c") / 1e8 >= p["a"]),
        ("sht", "공매도 비중", EVENING, [N("a", "최대", 5, 1, "%")], "공매도 비중 <b>{a}%</b> 이하", lambda x, p: flow(x, "sh") <= p["a"]),
        ("crd", "신용잔고율", NEXT, [N("a", "최대", 5, 1, "%")], "신용잔고율 <b>{a}%</b> 이하", lambda x, p: flow(x, "cr") <= p["a"]),
    ]),
    ("종목·테마", [
        ("cap", "시가총액", LIVE, [N("a", "최소", 1000, 500, "억"), N("b", "최대", 50000, 5000, "억")], "시가총액 <b>{a:e}~{b:e}</b>", lambda x, p: between(cap(x), p)),
        ("thm", "테마", LIVE, [O("w", "테마", ["반도체"])], "<b>{w}</b> 테마", lambda x, p: x.s in x.env["theme"](p["w"])),
        ("ldt", "주도 테마 안", LIVE, [N("a", "상위", 3, 1, "위", 1, 5)], "오늘 주도 테마 <b>{a}위</b> 안", lambda x, p: x.env["lead"].get(x.s, 99) <= p["a"]),
        ("ldr", "테마 대장주", LIVE, [], "오늘 주도 테마의 <b>대장주</b>", lambda x, p: x.s in x.env["chief"]),
        ("wrn", "위험 종목 빼기", EVENING, [], "투자경고·위험·단기과열·정리매매 <b>빼기</b>", lambda x, p: not flow(x, "risk")),
    ]),
    ("유튜버 타법", [
        ("tb", "타법 고르기", EVENING, [O("w", "타법", list(WAYS))], "<b>{w}</b>", lambda x, p: bool(x.env["hits"].get(x.s, set()) & WAYS[p["w"]])),
        ("ov", "타법 겹침", EVENING, [N("a", "최소", 2, 1, "개", 1, 10)], "타법이 <b>{a}개</b> 이상 겹침", lambda x, p: len(x.env["hits"].get(x.s, ())) >= p["a"]),
    ]),
    ("분봉", [
        ("w3", "5분봉 3파", POOL, [], "5분봉 <b>3파</b> 시작 자리", lambda x, p: x.s in x.env["wave"]),
        ("m5", "5분봉 이평선 타기", POOL, [O("m", "이평선", ["5", "20", "60"])], "5분봉이 <b>{m}선</b>을 타는 중", ride5),
        ("mv", "분봉 거래 폭발", POOL, [N("a", "최소", 5, 1, "배")], "5분 거래량이 평소의 <b>{a}배</b> 이상", burst5),
    ]),
]
AGO = {"가격", "거래량·거래대금", "이동평균선", "캔들", "보조지표"}      # '며칠 전 기준'을 쓸 수 있는 묶음
BY = {c[0]: (g, c) for g, L in CAT for c in L}
DAY_ONLY = {"rk", "prc", "gap", "lim"}                                  # 분봉으로 보면 뜻이 없거나 일봉과 같은 조건
# 분봉은 봉 하나의 움직임이 작아서 처음 값, 한 번에 바뀌는 폭, 최솟값을 따로 둔다
SMALL = {
    "chg": {"a": (1, .5, -30), "b": (30, .5, -30)}, "cum": {"a": (2, .5, -90), "b": (30, 1, -90)},
    "drw": {"a": (1, .5, 0), "b": (5, .5, 0)}, "ris": {"a": (1, .5, 0), "b": (5, .5, 0)}, "box": {"a": (2, .5, .1)},
    "amt": {"a": (10, 5, 0)}, "vx": {"a": (3, .5, 0)}, "mn": {"m": "20", "a": (.5, .1, .1)}, "brk": {"m": "20"}, "cv": {"a": (1, .5, .1)},
    "big": {"a": (2, .5, .1)}, "doj": {"a": (.1, .1, .1)}, "dis": {"a": (99, .5, 0), "b": (101, .5, 0)},
}


def bong(t):
    """일봉 문장을 분봉 문장으로: '20일선' -> '20선', '{n}일' -> '{n}봉', '전날' -> '앞 봉'"""
    t = t.replace("일선", "선").replace("전날 봉", "앞 봉").replace("전날", "앞 봉")
    return re.sub(r"(\{n\}|\b20)일", r"\1봉", t)


def params(c, tf):
    """조건 창에 보일 값들. 분봉이면 단위와 처음 값이 다르다."""
    if not tf:
        return c[3]
    out = []
    for x in c[3]:
        v = SMALL.get(c[0], {}).get(x["k"])
        x = {**x, **({"unit": "봉"} if x.get("unit") == "일" else {})}
        if isinstance(v, tuple):
            x.update({"def": v[0], "step": v[1], "min": v[2]})
        elif v:
            x["def"] = v
        out.append(x)
    return out


PRESETS = [
    ("5일선 눌림", [["big", {}], ["dry", {}], ["mn", {"m": "5", "a": 3}]]),
    ("돈 몰린 종목", [["amt", {}], ["chg", {}], ["ldt", {"a": 2}]]),
    ("외국인·기관 같이", [["frn", {}], ["ins", {}], ["ma", {}]]),
    ("수렴 후 돌파", [["cv", {}], ["vx", {"a": 1.5}], ["nh", {"n": 20}], ["brk", {"m": "60", "n": 5}, "or"]]),
    ("5분봉 20선 눌림", [["arr", {}, "and", 5], ["sup", {"m": "20"}, "and", 5], ["amt", {"a": 100}]]),
    ("5분봉 3파", [["w3", {}]]),
]
hits: dict[str, set] = {}       # 마지막 점검에서 종목별로 걸린 타법
pool = {"bars": {}, "now": {}, "m1": {}}        # 분봉 자료 (intraday.Watch 가 채운다)
_mins: dict = {}                # {분: (자료 시각, 묶은 분봉)}
_cache: OrderedDict = OrderedDict()


def theme_names():
    """종목이 4개 이상인 테마 이름. 좁은 테마까지 모두."""
    mem = themes.data["members"]
    return sorted({s["name"] for s in themes.data["sectors"] if len(mem.get(s["sectorId"], ())) >= 4}) or ["반도체"]


def options(cid, prm):
    return theme_names() if cid == "thm" else prm["opts"]


def can_min(cid):
    return BY[cid][0] in AGO and cid not in DAY_ONLY


def meta():
    """화면이 조건 고르는 창을 그릴 때 쓰는 목록."""
    return {"groups": [[g, [{"id": c[0], "n": c[1], "w": c[2], "ps": [{**p, **({"opts": options(c[0], p)} if "opts" in p else {})} for p in c[3]], "tx": c[4], "ago": g in AGO and c[0] != "rk",
                              "min": {"n": bong(c[1]), "tx": bong(c[4]), "ps": params(c, 1)} if can_min(c[0]) else None}
                            for c in L]] for g, L in CAT],
            "presets": [[n, [{"id": i[0], "p": i[1], "j": i[2] if len(i) > 2 else "and", "tf": i[3] if len(i) > 3 else 0} for i in L]] for n, L in PRESETS], "tfs": minutes.SIZES}


def clean(raw):
    """화면에서 온 조건을 아는 값만 남겨 다시 만든다. 모르는 조건이면 ValueError."""
    if not isinstance(raw, list) or len(raw) > MAX:
        raise ValueError("조건은 20개까지예요")
    out = []
    for r in raw:
        if not isinstance(r, dict) or r.get("id") not in BY or not isinstance(r.get("p", {}), dict):
            raise ValueError("모르는 조건이 있어요")
        g, c = BY[r["id"]]
        tf = r.get("tf") if r.get("tf") in minutes.SIZES and can_min(c[0]) else 0
        p, src = {}, r.get("p", {})
        for x in params(c, tf):
            v = src.get(x["k"], x["def"])
            if "opts" in x:
                opts = options(c[0], x)
                p[x["k"]] = v if v in opts else x["def"] if x["def"] in opts else opts[0]
            else:
                p[x["k"]] = number(v, x["def"], x["min"], x["max"], whole=x["k"] == "n")
        ago = number(src.get("ago", 0), 0, 0, 60, whole=True) if g in AGO and c[0] != "rk" else 0
        out.append({"id": c[0], "p": p, "tf": int(tf), "ago": ago, "not": r.get("not") is True, "or": r.get("j") == "or"})
    return out


def number(v, default, low, high, whole=False):
    try:
        v = float(v)
        if v != v:
            raise ValueError
    except (TypeError, ValueError):
        v = default
    v = max(low, min(high, v))
    return int(round(v)) if whole else v


def mins(size):
    got = _mins.get(size)
    if not got or got[0] != pool.get("at"):
        got = _mins[size] = pool.get("at"), minutes.groups(pool["m1"], size)
    return got[1]


def make_env():
    last = daily.last_day()
    live = {s: b for s, b in list(daily.data.items()) if len(b) > 1 and b.d[-1] >= last}
    rank = sorted(live, key=lambda s: -live[s].c[-1] * live[s].v[-1])
    th = (market.data["days"].get(max(market.data["days"], default=""), {}) or {}).get("th", [])
    lead = {}
    for i, t in enumerate(th):
        for s in themes.data["members"].get(t["id"], ()):
            lead.setdefault(s, i + 1)
    found: dict[str, frozenset] = {}

    def theme(name):
        if name not in found:
            found[name] = frozenset(s for t in themes.data["sectors"] if t["name"] == name for s in themes.data["members"].get(t["sectorId"], ()))
        return found[name]

    return {"live": live, "rank": {s: i + 1 for i, s in enumerate(rank)}, "lead": lead, "chief": {t["st"][0][0] for t in th if t["st"]}, "theme": theme,
            "hits": hits, "bars": pool["bars"], "wave": pool["now"]}


def version():
    """자료가 바뀌면 값이 달라진다. 같은 자료에서는 조건별 결과를 다시 쓴다."""
    return (daily.state["ver"], market.state["at"], flows.data["evening"], flows.data["morning"], hits.get("_at"), pool.get("at"))


def match(c, env):
    """조건 하나에 (맞는 종목, 자료가 있어 판단한 종목)."""
    f, yes, known = BY[c["id"]][1][5], set(), set()
    for s, b in (mins(c["tf"]) if c["tf"] else env["live"]).items():
        try:
            r = f(X(s, b, len(b) - c["ago"], env), c["p"])
        except (Lack, IndexError, ZeroDivisionError, KeyError, TypeError, ValueError):
            continue
        known.add(s)
        if r:
            yes.add(s)
    return yes, known


def search(raw, mk=0, limit=100):
    conds, ver = clean(raw), version()
    env, sets, lack = None, [], []
    for c in conds:
        key = (ver, json.dumps([c["id"], c["p"], c["ago"], c["tf"]], ensure_ascii=False, sort_keys=True))
        if key not in _cache:
            env = env or make_env()
            _cache[key] = match(c, env)
            while len(_cache) > 200:
                _cache.popitem(last=False)
        yes, known = _cache[key]
        sets.append(known - yes if c["not"] else yes)
        lack.append(bool(c["tf"]) and not known)
    want = {1: "KOSPI", 2: "KOSDAQ"}.get(mk)
    last = daily.last_day()
    base = {s for s, b in list(daily.data.items()) if len(b) > 1 and b.d[-1] >= last and (not want or market.markets.get(s) == want)}
    groups = []
    for c, s in zip(conds, sets):
        if c["or"] and groups:
            groups[-1] = groups[-1] | s
        else:
            groups.append(s)
    found = base.intersection(*groups) if groups else set()
    rows = sorted((row(s) for s in found), key=lambda r: -r["amt"])
    return {"total": len(base), "n": len(found), "each": [len(s & base) for s in sets], "rows": rows[:limit],
            # 분봉 조건이 있으면 몇 종목 안에서 찾았는지, 봉이 모자라 계산을 못 한 조건은 무엇인지 알려 준다
            "pool": len(mins(1)) if any(c["tf"] or BY[c["id"]][1][2] == POOL for c in conds) else None, "lack": lack}


def row(s):
    b = daily.data[s]
    c, e = b.c[-1], len(b)
    use, sh = daily.usual(b, e - 1), themes.data["shares"].get(s)
    return {"s": s, "n": market.names.get(s, s), "p": c, "chg": c / b.c[-2] - 1, "amt": c * b.v[-1], "x": c * b.v[-1] / use if use else None, "cap": sh * c if sh else None}
