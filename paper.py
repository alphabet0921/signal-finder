"""가상 매매에 쓰는 1·3·5분봉과 지금 가격. 주문은 어디에도 나가지 않고 잔고는 휴대폰에만 남는다."""
from __future__ import annotations
import datetime as dt

import wave

TFS = (1, 3, 5)
SHOW = 60


def resample(m1, tf):
    """1분봉(토스는 봉이 끝나는 시각) -> tf분봉(시작 시각)."""
    out = []
    for x in m1:
        s = dt.datetime.fromisoformat(x["t"]).replace(tzinfo=None) - dt.timedelta(minutes=1)
        k = s.replace(minute=s.minute // tf * tf, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")
        if out and out[-1]["t"] == k:
            b = out[-1]
            b["h"], b["l"], b["c"], b["v"] = max(b["h"], x["h"]), min(b["l"], x["l"]), x["c"], b["v"] + x["v"]
        else:
            out.append({"t": k, "o": x["o"], "h": x["h"], "l": x["l"], "c": x["c"], "v": x["v"]})
    return out


def split(five):
    """연습(MOCK) 데이터용: 5분봉 하나를 1분봉 5개로 나눈다."""
    out = []
    for b in five:
        t = dt.datetime.fromisoformat(b["t"])
        path = [b["o"] + (b["c"] - b["o"]) * i / 5 for i in range(6)]
        for i in range(5):
            o, c = path[i], path[i + 1]
            out.append({"t": (t + dt.timedelta(minutes=i + 1)).isoformat(), "o": o, "c": c,
                        "h": b["h"] if i == 2 else max(o, c), "l": b["l"] if i == 1 else min(o, c), "v": b["v"] / 5})
    return out


def view(c):
    part = range(max(0, len(c) - SHOW), len(c))
    return {"d": [[c[i]["t"][11:16], c[i]["o"], c[i]["h"], c[i]["l"], c[i]["c"], round(c[i]["v"])] for i in part],
            "ma": {n: [None if v is None else round(v, 1) for v in (wave.ma(c, n, i) for i in part)] for n in (5, 20, 60)}}
