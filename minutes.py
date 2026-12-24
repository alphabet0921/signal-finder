"""분봉 저장소. 1분봉만 들고 있다가 3분, 5분, 60분봉은 필요할 때 묶어서 만든다.

토스 분봉은 한 번에 200개뿐이라 전 종목은 못 받는다. 거래가 몰리는 후보(intraday.Watch)만 모은다.
"""
from __future__ import annotations
import datetime as dt
from zoneinfo import ZoneInfo

from daily import FIELDS, Bars

KST = ZoneInfo("Asia/Seoul")
KEEP = 3720             # 60분봉 이평선 60개까지 볼 수 있는 길이 (62시간, 종목당 약 100KB)
SIZES = (1, 3, 5, 10, 15, 30, 60)


def stamp(t):
    """토스 1분봉의 시각은 봉이 끝나는 시각이다. 시작하는 분을 하나의 숫자로 바꾼다."""
    x = dt.datetime.fromisoformat(t).astimezone(KST)
    return x.toordinal() * 1440 + x.hour * 60 + x.minute - 1


def pack(rows):
    b = Bars()
    for x in rows:
        b.d.append(stamp(x["t"]))
        for k in "ohlcv":
            getattr(b, k).append(x[k])
    return b


def join(old, new):
    """앞뒤로 이어 붙인다. 겹치는 구간은 new 가 이긴다. 읽는 쪽과 부딪히지 않게 늘 새로 만들어 돌려준다."""
    if not len(new):
        return old
    if old is None or not len(old):
        return new
    a = next((i for i, d in enumerate(old.d) if d >= new.d[0]), len(old))
    z = next((i for i in range(a, len(old)) if old.d[i] > new.d[-1]), len(old))
    out = Bars()
    for k, _ in FIELDS:
        v = getattr(old, k)
        setattr(out, k, (v[:a] + getattr(new, k) + v[z:])[-KEEP:])
    return out


def group(b, size):
    """1분봉을 size 분봉으로 묶는다. 09:00, 09:05 처럼 시계에 맞춰 끊는다."""
    if size == 1:
        return b
    out, last = Bars(), None
    for d, o, h, l, c, v in zip(b.d, b.o, b.h, b.l, b.c, b.v):
        k = d - d % size                # 하루 1440분이 모든 size 로 나누어떨어진다
        if k == last:
            out.h[-1], out.l[-1], out.c[-1] = max(out.h[-1], h), min(out.l[-1], l), c
            out.v[-1] += v
        else:
            last = k
            for name, x in zip("dohlcv", (k, o, h, l, c, v)):
                getattr(out, name).append(x)
    return out


def groups(store, size):
    """마지막 거래일에 거래가 있었던 종목만 묶어 준다."""
    items = [(s, b) for s, b in list(store.items()) if len(b)]
    day = max((b.d[-1] // 1440 for _, b in items), default=0)
    return {s: group(b, size) for s, b in items if b.d[-1] // 1440 == day}
