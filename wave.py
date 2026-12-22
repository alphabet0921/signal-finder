"""5분봉 3파 찾기.

바닥 -> 1파(언덕) -> 2파(1파를 거의 다 되돌림) -> 3파. 3파가 1파 언덕을 넘는 순간을 매수 자리로 본다.
엘리어트 규칙에서 온 것은 '2파는 1파 시작점을 깨지 않는다'와 목표 비율(1.618, 2.618)이고, 나머지 숫자는 모두 [추정]이다.
"""
from __future__ import annotations

PARAMS = {
    "w1_min": 0.02, "w1_max": 0.15,     # [추정] 1파 크기 (바닥 -> 꼬리 고점)
    "w1_bars": 30, "w2_bars": 40,       # [추정] 1파, 2파 최대 길이 (5분봉 개수)
    "w2_retrace": 0.60,                 # [추정] 1파 상승분의 60% 이상 되돌림
    "w2_break": 0.003,                  # [추정] 1파 시작점을 0.3%까지 살짝 깨는 꼬리는 봐준다
    "ready": 0.50,                      # [추정] 2파 저점에서 언덕까지 절반 이상 올라오면 '언덕 앞'
    "chase": 0.02,                      # [추정] 언덕을 2% 넘게 지나면 이미 늦은 자리
    "break_bars": 3,                    # [추정] 언덕을 넘고 3개 봉(15분)까지만 매수 자리로 본다
    "break_vol": 1.2,                   # [추정] 넘는 봉 거래량이 직전 20개 평균의 1.2배 이상
    "min_amount": 300_000_000,          # [추정] 직전 20개 봉 거래대금 합계 3억 원 이상
}
LOOKBACK = 90


def tick(p):
    """호가 단위로 반올림."""
    for lim, t in ((2000, 1), (5000, 5), (20000, 10), (50000, 50), (200000, 100), (500000, 500)):
        if p < lim:
            return round(p / t) * t
    return round(p / 1000) * 1000


def ma(c, n, i):
    return sum(x["c"] for x in c[i - n + 1:i + 1]) / n if i >= n - 1 else None


def find(c):
    """c: 5분봉(오래된 것 -> 최신, 마지막 봉은 진행 중일 수 있음). 언덕 앞/돌파면 dict, 아니면 None."""
    P, n = PARAMS, len(c)
    if n < 30:
        return None
    last, day = c[-1], c[-1]["t"][:10]
    lo_i = max(1, n - LOOKBACK)
    while lo_i < n and c[lo_i]["t"][:10] != day:   # 밤사이 갭이 끼면 파동 크기가 틀어지므로 당일 봉만 본다
        lo_i += 1
    if sum(x["c"] * x["v"] for x in c[-20:]) < P["min_amount"]:
        return None
    best = None
    for p in range(n - 5, lo_i + 1, -1):
        wick = c[p]["h"]
        a = max(lo_i, p - P["w1_bars"])
        if wick < max(x["h"] for x in c[max(a, p - 6):p + 4]):
            continue
        s = min(range(a, p - 1), key=lambda i: (c[i]["l"], -i))
        L0 = c[s]["l"]
        w1 = wick - L0
        if not P["w1_min"] <= w1 / L0 <= P["w1_max"] or max(x["h"] for x in c[s:p]) > wick:
            continue
        if max(x["h"] for x in c[max(0, s - 20):s + 1]) > wick:   # 앞 고점이 더 높으면 새 언덕이 아니다
            continue
        hill = max(max(x["o"], x["c"]) for x in c[p - 1:p + 2])   # 언덕은 꼬리가 아니라 몸통 고점
        b = next((i for i in range(p + 2, n) if c[i]["c"] > hill), None)
        j = min(range(p + 1, b if b is not None else n), key=lambda i: (c[i]["l"], -i))
        L2 = c[j]["l"]
        if not 2 <= j - p <= P["w2_bars"] or j >= n - 1:
            continue
        retr = (wick - L2) / w1
        if retr < P["w2_retrace"] or L2 < L0 * (1 - P["w2_break"]) or hill <= L2:
            continue
        if b is None:
            if last["c"] < L2 + (hill - L2) * P["ready"]:
                continue
            stage, vol = "ready", None
        else:
            prev = [x["v"] for x in c[max(0, b - 20):b]]
            vol = c[b]["v"] / (sum(prev) / len(prev) or 1)
            if n - b > P["break_bars"] or vol < P["break_vol"] or not hill * 0.997 <= last["c"] <= hill * (1 + P["chase"]):
                continue
            stage = "break"
        if best is None or w1 > best["w1"]:
            best = dict(stage=stage, s=s, p=p, j=j, b=b, L0=L0, wick=wick, hill=hill, L2=L2, w1=w1, retr=retr, vol=vol)
    if not best:
        return None
    w = best
    w["ts"] = {k: c[w[k]]["t"] for k in ("s", "p", "j")}
    w.update(entry=tick(w["hill"]), stop=tick((w["hill"] + w["L2"]) / 2), last_stop=tick(w["L2"]),
             t1=tick(w["L2"] + 1.618 * w["w1"]), t2=tick(w["L2"] + 2.618 * w["w1"]))
    return w


def why(w):
    """한 줄 이유와 자세한 근거."""
    up, back = w["w1"] / w["L0"] * 100, min(w["retr"], 1) * 100
    if w["stage"] == "break":
        line = f"1파 +{up:.1f}% 뒤 {back:.0f}% 되돌리고, 지금 언덕을 넘었어요"
    else:
        line = f"1파 +{up:.1f}% 뒤 {back:.0f}% 되돌리고, 언덕 바로 앞까지 올라왔어요"
    r = [f"1파: {w['L0']:,.0f}원에서 {w['wick']:,.0f}원까지 +{up:.1f}%",
         f"2파: {w['L2']:,.0f}원까지 내려 1파의 {back:.0f}%를 되돌림. 1파 시작점은 지킴",
         f"언덕: 1파 몸통 고점 {w['hill']:,.0f}원 (꼬리 고점 {w['wick']:,.0f}원은 다음 저항)"]
    if w["vol"]:
        r.append(f"언덕을 넘은 봉의 거래량이 직전 평균의 {w['vol']:.1f}배")
    return line, r


def replay(c, day):
    """그날 봉을 하나씩 늘려가며 언덕을 처음 넘은 자리들을 찾는다. [(그때의 봉, 파동)]"""
    out, used = [], set()
    for i in range(30, len(c)):
        if c[i]["t"][:10] != day:
            continue
        lo = max(0, i - LOOKBACK - 25)
        w = find(c[lo:i + 1])
        if w and w["stage"] == "break" and w["ts"]["p"] not in used:
            used.add(w["ts"]["p"])
            out.append((c[i], w))
    return out
