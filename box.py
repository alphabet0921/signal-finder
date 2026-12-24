"""5분봉 단타 후보 두 가지.
- 돌파: 오른 뒤 5선 위에서 좁게 쉬며 거래가 마르다가, 상단을 거래량과 함께 넘는 자리
- 눌림: 오른 뒤 거래가 줄며 눌렸다가, 거래가 붙으며 5선을 다시 넘는 자리

당일 봉만 본다. 숫자는 모두 [추정]이라 매매 기록을 보며 바꾼다.
"""
from __future__ import annotations

import wave

PARAMS = {
    "min_box": 4, "max_box": 12,   # [추정] 박스 길이 (5분봉 개수)
    "width": 0.03,                 # [추정] 박스 위아래 폭 3% 이내
    "rise": 0.03,                  # [추정] 박스 전 12개 봉 저점에서 상단까지 +3% 이상 올랐다
    "ma5_slack": 0.005,            # [추정] 종가가 5선 아래로 0.5% 넘게 빠지지 않는다
    "dry": 0.70,                   # [추정] 박스 평균 거래량이 직전 상승 6개 봉 평균의 70% 이하
    "vol": 1.5,                    # [추정] 돌파 봉 거래량이 박스 평균의 1.5배 이상
    "near": 0.01,                  # [추정] 상단 1% 아래까지 오면 '돌파 대기'
    "chase": 0.015,                # [추정] 상단을 1.5% 넘게 지나면 늦은 자리
    "max_loss": 0.02,              # 손절폭 최대 2%
    "take": 0.03,                  # 1차 익절 +3% (절반)
    "min_amount": 300_000_000,     # [추정] 최근 20개 봉 거래대금 3억 이상
    "start": "09:10",              # 장 시작 직후는 빼고 이 시각 봉부터 본다
    "show": 5,                     # 한 번에 보여줄 후보 수
    "pull_bars": (2, 6),           # [추정] 고점 뒤 눌린 5분봉 개수
    "retrace": (0.25, 0.60),       # [추정] 상승분의 25~60%를 되돌림
    "pull_dry": 0.70,              # [추정] 눌림 평균 거래량이 상승 때의 70% 이하
    "bounce_vol": 1.2,             # [추정] 반등 봉 거래량이 눌림 평균의 1.2배 이상
}


def find_break(c):
    """c: 5분봉(오래된 것 -> 최신, 마지막 봉은 진행 중일 수 있음). 대기(ready)/돌파(break)면 dict, 아니면 None."""
    P, n = PARAMS, len(c)
    if n < 20 or sum(x["c"] * x["v"] for x in c[-20:]) < P["min_amount"]:
        return None
    last, day = c[-1], c[-1]["t"][:10]
    first = next(i for i in range(n) if c[i]["t"][:10] == day)
    for size in range(P["max_box"], P["min_box"] - 1, -1):     # 긴 박스부터
        a = n - 1 - size                                       # 마지막 봉은 돌파를 볼 봉이라 박스에서 뺀다
        if a - 6 < first:
            continue
        box = c[a:n - 1]
        top = max(max(x["o"], x["c"]) for x in box)            # 상단은 꼬리가 아니라 몸통
        low = min(x["l"] for x in box)
        if (top - low) / top > P["width"]:
            continue
        if any(c[i]["c"] < wave.ma(c, 5, i) * (1 - P["ma5_slack"]) for i in range(a, n)):
            continue
        base = min(x["l"] for x in c[max(first, a - 12):a])
        if top / base - 1 < P["rise"]:
            continue
        run = sum(x["v"] for x in c[a - 6:a]) / 6
        vol = sum(x["v"] for x in box) / size
        if not run or not vol or vol > run * P["dry"]:
            continue
        price, mult = last["c"], last["v"] / vol
        if price > top * (1 + P["chase"]):
            continue
        if price > top and mult >= P["vol"]:
            stage = "break"
        elif price >= top * (1 - P["near"]):
            stage = "ready"
        else:
            continue
        entry = wave.tick(price if stage == "break" else top * 1.002)
        stop = wave.tick(max(low, entry * (1 - P["max_loss"])))
        return {"kind": "break", "stage": stage, "top": wave.tick(top), "low": wave.tick(low), "size": size, "dry": vol / run,
                "mult": mult, "rise": top / base - 1, "entry": entry, "stop": stop,
                "t1": wave.tick(entry * (1 + P["take"])), "at": last["t"]}
    return None


def find_pull(c):
    """눌림. 반등 확인(go)/반등 대기(ready)면 dict, 아니면 None."""
    P, n = PARAMS, len(c)
    if n < 20 or sum(x["c"] * x["v"] for x in c[-20:]) < P["min_amount"]:
        return None
    last, day = c[-1], c[-1]["t"][:10]
    first = next(i for i in range(n) if c[i]["t"][:10] == day)
    lo, hi = P["pull_bars"]
    for size in range(lo, hi + 1):
        p = n - 2 - size                       # 고점 봉. 그 뒤 size개가 눌림, 마지막 봉이 반등을 볼 봉
        if p - 3 < first:
            break
        pull, run = c[p + 1:n - 1], c[max(first, p - 5):p + 1]
        top, low = c[p]["h"], min(x["l"] for x in pull)
        base = min(x["l"] for x in c[max(first, p - 12):p])
        if top < max(x["h"] for x in c[max(first, p - 12):n]) or top / base - 1 < P["rise"]:
            continue
        retr = (top - low) / (top - base)
        vol = sum(x["v"] for x in pull) / size
        run_vol = sum(x["v"] for x in run) / len(run)
        if not P["retrace"][0] <= retr <= P["retrace"][1] or not vol or vol > run_vol * P["pull_dry"]:
            continue
        price, mult, m5 = last["c"], last["v"] / vol, wave.ma(c, 5, n - 1)
        if price < low or price > top:
            continue
        stage = "go" if price > last["o"] and price > m5 and mult >= P["bounce_vol"] else "ready"
        entry = wave.tick(price if stage == "go" else m5)
        stop = wave.tick(low * 0.998)
        if not stop < entry <= stop / (1 - P["max_loss"]):    # 지지선이 2%보다 멀면 안 산다
            continue
        return {"kind": "pull", "stage": stage, "top": wave.tick(top), "low": wave.tick(low), "size": size, "dry": vol / run_vol,
                "mult": mult, "rise": top / base - 1, "retr": retr, "entry": entry, "stop": stop,
                "t1": wave.tick(entry * (1 + P["take"])), "at": last["t"]}
    return None


def find(c):
    """돌파와 눌림 중 지금 살 수 있는 쪽을 먼저. 09:10 전에는 아무것도 안 낸다."""
    if not c or c[-1]["t"][11:16] < PARAMS["start"]:
        return None
    found = [x for x in (find_break(c), find_pull(c)) if x]
    return min(found, key=lambda x: x["stage"] == "ready") if found else None


def explain(b):
    """화면에 보여줄 한 줄, 근거, 대응."""
    if b["kind"] == "pull":
        line = ("눌림 뒤 거래가 붙으며 5선을 다시 넘었어요" if b["stage"] == "go"
                else "거래가 줄며 눌리는 중이에요. 반등 확인 전에는 사지 마세요")
        why = [f"오늘 +{b['rise']*100:.1f}% 올라 {b['top']:,}원까지 갔어요",
               f"5분봉 {b['size']}개 동안 상승분의 {b['retr']*100:.0f}%를 되돌림, 눌림 저점 {b['low']:,}원",
               f"눌릴 때 거래량이 오를 때의 {b['dry']*100:.0f}%",
               f"지금 봉 거래량은 눌림 평균의 {b['mult']:.1f}배 (반등 기준 {PARAMS['bounce_vol']}배)"]
        plan = [["매수", f"양봉이 5선 위에서 거래량 {PARAMS['bounce_vol']}배 이상일 때 {b['entry']:,}원 근처"],
                ["손절", f"눌림 저점이 깨지는 {b['stop']:,}원에서 정리"],
                ["익절", f"{b['t1']:,}원에서 절반, 나머지는 5분봉 종가가 5선을 깨면 정리"],
                ["취소", f"사기 전에 {b['low']:,}원이 깨지면 안 사기"]]
        return line, why, plan
    line = (f"박스 상단 {b['top']:,}원을 거래량과 함께 넘었어요" if b["stage"] == "break"
            else f"박스 상단 {b['top']:,}원 바로 아래예요. 넘기 전에는 사지 마세요")
    why = [f"박스 전 저점에서 상단까지 +{b['rise']*100:.1f}% 올랐어요",
           f"5분봉 {b['size']}개 동안 5선 위에서 {b['low']:,}~{b['top']:,}원 박스",
           f"박스 거래량이 직전 상승 때의 {b['dry']*100:.0f}%로 줄었어요",
           f"지금 봉 거래량은 박스 평균의 {b['mult']:.1f}배 (돌파 기준 {PARAMS['vol']}배)"]
    plan = [["매수", f"{b['top']:,}원 위에서 거래량이 박스 평균 {PARAMS['vol']}배 이상일 때 {b['entry']:,}원 근처"],
            ["손절", f"{b['stop']:,}원 아래로 내려가면 정리"],
            ["익절", f"{b['t1']:,}원에서 절반, 나머지는 5분봉 종가가 5선을 깨면 정리"],
            ["취소", f"{wave.tick(b['top'] * (1 + PARAMS['chase'])):,}원을 넘겨 버렸으면 따라가지 않기"]]
    return line, why, plan
