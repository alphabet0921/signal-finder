"""단타 자리 연습: 지나간 5분봉을 종목 이름 없이 보여주고 '살 자리인지' 맞힌다.

정답은 box.py 규칙의 판단이다. 그 뒤 실제 흐름은 따로 보여준다.
"""
from __future__ import annotations
import random

import box, wave

AHEAD = 12       # 문제 뒤로 확인할 5분봉 수 (1시간)
SHOW = 40        # 문제에서 보여줄 봉 수
UNTIL = "12:00"


def chart(c, start, end, lines=()):
    part = range(start, end)
    return {"unit": "봉", "d": [[c[i]["t"][11:], c[i]["o"], c[i]["h"], c[i]["l"], c[i]["c"], round(c[i]["v"])] for i in part],
            "ma": {n: [None if v is None else round(v, 1) for v in (wave.ma(c, n, i) for i in part)] for n in (5, 20, 60)},
            "lines": [[v, "#191f28"] for v in lines]}


def result(after, b, price):
    """산 자리면 손절과 1차 익절 중 먼저 닿은 쪽, 아니면 그 뒤 최고·최저."""
    hi, lo = max(x["h"] for x in after) / price - 1, min(x["l"] for x in after) / price - 1
    end = None
    if b:
        end = "open"
        for x in after:
            if x["l"] <= b["stop"]:      # 같은 봉에서 둘 다면 나쁜 쪽으로 센다
                end = "stop"
                break
            if x["h"] >= b["t1"]:
                end = "target"
                break
    return {"high": hi, "low": lo, "end": end}


def spots(c):
    """(봉 위치, 자리 또는 None). None 은 '올라 보이지만 규칙상 안 사는' 봉."""
    buys, skips = [], []
    for i in range(20, len(c) - AHEAD):
        t = c[i]["t"]
        if not box.PARAMS["start"] <= t[11:16] <= UNTIL or c[i + AHEAD]["t"][:10] != t[:10]:
            continue
        b = box.find(c[max(0, i - 40):i + 1])
        if b and b["stage"] != "ready":
            buys.append((i, b))
        elif c[i]["c"] > c[i]["o"] and c[i]["c"] / c[i - 6]["c"] - 1 >= 0.02 \
                and sum(x["c"] * x["v"] for x in c[i - 19:i + 1]) >= box.PARAMS["min_amount"]:
            skips.append((i, None))
    return buys, skips


def make(bars, names, total=5, rnd=random):
    """bars: {종목: 5분봉}. 살 자리와 안 살 자리를 섞어 최대 total 문제."""
    buys, skips = [], []
    for sym in rnd.sample(list(bars), len(bars)):
        c = bars[sym]
        for out, found in zip((buys, skips), spots(c)):
            if found:
                out.append((sym, *rnd.choice(found)))
        if len(buys) >= total and len(skips) >= total:
            break
    k = min(len(buys), (total + 1) // 2)
    picked = buys[:k] + skips[:total - k]
    rnd.shuffle(picked)
    out = []
    for sym, i, b in picked:
        c, start = bars[sym], max(0, i + 1 - SHOW)
        price = c[i]["c"]
        lines = [b["top"]] if b else []
        out.append({"answer": b["kind"] if b else "skip", "stock": names.get(sym, sym), "day": c[i]["t"][:10],
                    "question": chart(c, start, i + 1), "after": chart(c, start, i + 1 + AHEAD, lines),
                    "why": box.explain(b)[1] if b else ["돌파 조건(5선 위 박스 + 거래 마름 + 거래량 돌파)에 안 맞아요",
                                                       "눌림 조건(거래 줄며 눌림 + 5선 회복)에도 안 맞아요"],
                    "plan": {k: b[k] for k in ("entry", "stop", "t1")} if b else None,
                    **result(c[i + 1:i + 1 + AHEAD], b, price)})
    return out
