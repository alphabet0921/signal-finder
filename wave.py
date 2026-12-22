"""5분봉 3파 찾기.

두 자리를 본다. 5선 타는 중(ride): 터지기 전에 미리. 언덕 돌파(break): 넘는 순간.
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
    # 5선 타는 중: 1파가 20선을 돌파 -> 2파가 20선을 물고 버팀 -> 5선을 타고 오르는데 아직 안 터짐
    "ride_retrace": 0.30,               # [추정] 20선에서 버티면 2파가 얕아도 된다
    "hold_near": 0.004, "hold_bars": 3, # [추정] 2파에서 20선 ±0.4% 안에 닿은 봉이 3개 이상
    "hold_break": 0.007,                # [추정] 2파 종가가 20선 아래로 0.7% 넘게 빠지면 못 버틴 것
    "ride_bars": 3,                     # [추정] 최근 3개 봉 종가가 모두 5선 위, 5선은 상승 중
    "ride_far": 0.02,                   # [추정] 20선에서 2% 넘게 떨어지면 이미 뜬 자리
    "ride_clear": 8.0,                  # [추정] 1파 크기가 평소 봉 하나 크기의 8배 이상 (잔파도 거르기)
    "burst": 0.018,                     # [추정] 몸통 1.8% 이상 양봉이 나왔으면 이미 터진 것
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


def riding(c, m5, m20, s, p, j):
    """2파 저점 j 뒤로 5선을 타고 오르는 중이고 아직 안 터졌으면 True."""
    P, n = PARAMS, len(c)
    k = P["ride_bars"]
    if n - 1 - j < 2 or m20[s] is None or c[s]["c"] > m20[s] * 1.003 or c[p]["h"] <= m20[p]:
        return False                                    # 1파가 20선 아래(또는 20선)에서 시작해 위로 뚫었어야 한다
    size = sorted(x["h"] - x["l"] for x in c[max(0, s - 10):])
    if c[p]["h"] - c[s]["l"] < size[len(size) // 2] * P["ride_clear"]:
        return False
    pull = range(p + 1, n)
    if sum(1 for i in pull if c[i]["l"] <= m20[i] * (1 + P["hold_near"]) and c[i]["h"] >= m20[i] * (1 - P["hold_near"])) < P["hold_bars"]:
        return False
    if any(c[i]["c"] < m20[i] * (1 - P["hold_break"]) for i in pull):
        return False
    if any(c[i]["c"] / c[i]["o"] - 1 >= P["burst"] for i in range(j, n)):
        return False
    return (all(c[i]["c"] >= m5[i] for i in range(n - k, n)) and m5[-1] > m5[-2] > m5[-3]
            and m20[-1] < c[-1]["c"] <= m20[-1] * (1 + P["ride_far"]))


def find(c):
    """c: 5분봉(오래된 것 -> 최신, 마지막 봉은 진행 중일 수 있음). 5선 타는 중/언덕 앞/돌파면 dict, 아니면 None."""
    P, n = PARAMS, len(c)
    if n < 30:
        return None
    last, day = c[-1], c[-1]["t"][:10]
    lo_i = max(1, n - LOOKBACK)
    while lo_i < n and c[lo_i]["t"][:10] != day:   # 밤사이 갭이 끼면 파동 크기가 틀어지므로 당일 봉만 본다
        lo_i += 1
    if sum(x["c"] * x["v"] for x in c[-20:]) < P["min_amount"]:
        return None
    best, m5, m20 = None, [ma(c, 5, i) for i in range(n)], [ma(c, 20, i) for i in range(n)]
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
        if retr < P["ride_retrace"] or L2 < L0 * (1 - P["w2_break"]) or hill <= L2 or last["c"] > hill * (1 + P["chase"]):
            continue
        ride, deep, broke, vol = riding(c, m5, m20, s, p, j), retr >= P["w2_retrace"], False, None
        if b is not None:
            prev = [x["v"] for x in c[max(0, b - 20):b]]
            vol = c[b]["v"] / (sum(prev) / len(prev) or 1)
            broke = (deep or ride) and n - b <= P["break_bars"] and vol >= P["break_vol"] and last["c"] >= hill * 0.997
        ready = deep and b is None and last["c"] >= L2 + (hill - L2) * P["ready"]
        if not (ride or broke or ready):
            continue
        if best is None or (ride, w1) > (best["ride"], best["w1"]):
            best = dict(stage="ride" if ride else "break" if broke else "ready", ride=ride, broke=broke, m20=m20[-1],
                        s=s, p=p, j=j, b=b, L0=L0, wick=wick, hill=hill, L2=L2, w1=w1, retr=retr, vol=vol)
    if not best:
        return None
    w = best
    w["ts"] = {k: c[w[k]]["t"] for k in ("s", "p", "j")}
    w.update(entry=tick(w["hill"]), stop=tick((w["hill"] + w["L2"]) / 2), last_stop=tick(w["L2"]),
             t1=tick(w["L2"] + 1.618 * w["w1"]), t2=tick(w["L2"] + 2.618 * w["w1"]))
    if w["ride"]:      # 미리 사는 자리라 진입은 지금 가격, 손절은 물고 있던 20선 아래
        w.update(entry=tick(last["c"]), stop=tick(w["m20"] * (1 - P["hold_break"])))
    return w


def why(w):
    """한 줄 이유와 자세한 근거."""
    up, back = w["w1"] / w["L0"] * 100, min(w["retr"], 1) * 100
    if w["ride"]:
        line = "20선에서 버틴 뒤 5선을 타고 오르는 중. 아직 안 터졌어요"
    elif w["stage"] == "break":
        line = f"1파 +{up:.1f}% 뒤 {back:.0f}% 되돌리고, 지금 언덕을 넘었어요"
    else:
        line = f"1파 +{up:.1f}% 뒤 {back:.0f}% 되돌리고, 언덕 바로 앞까지 올라왔어요"
    r = [f"1파: {w['L0']:,.0f}원에서 {w['wick']:,.0f}원까지 +{up:.1f}%",
         f"2파: {w['L2']:,.0f}원까지 내려 1파의 {back:.0f}%를 되돌림. 1파 시작점은 지킴",
         f"언덕: 1파 몸통 고점 {w['hill']:,.0f}원 (꼬리 고점 {w['wick']:,.0f}원은 다음 저항)"]
    if w["ride"]:
        r += [f"1파에서 20선을 돌파했고, 2파 내내 20선({w['m20']:,.0f}원) 근처에서 버팀", f"최근 {PARAMS['ride_bars']}개 봉이 모두 5선 위, 5선 상승 중"]
    if w["vol"]:
        r.append(f"언덕을 넘은 봉의 거래량이 직전 평균의 {w['vol']:.1f}배")
    return line, r


def kinds(w):
    """기록에 남길 자리 종류."""
    return [k for k, on in (("ride", w["ride"]), ("break", w["broke"])) if on]


def replay(c, day):
    """그날 봉을 하나씩 늘려가며 처음 나온 자리들을 찾는다. [(그때의 봉, 파동, 종류)]"""
    out, used = [], set()
    for i in range(30, len(c)):
        if c[i]["t"][:10] != day:
            continue
        w = find(c[max(0, i - LOOKBACK - 25):i + 1])
        for k in kinds(w) if w else ():
            if (w["ts"]["p"], k) not in used:
                used.add((w["ts"]["p"], k))
                out.append((c[i], w, k))
    return out
