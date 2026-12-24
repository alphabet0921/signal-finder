import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import box


def bar(i, o, c, v, h=None, l=None):
    return {"t": f"2026-12-24T{9 + i // 12:02d}:{i % 12 * 5:02d}", "o": o, "c": c, "h": h or max(o, c) + 10, "l": l or min(o, c) - 10, "v": v}


def setup(last_close, last_vol, box_vol=20_000):
    c = [bar(i, 9000, 9000, 30_000) for i in range(14)]
    for i, p in enumerate((9060, 9120, 9200, 9280, 9360, 9420)):      # 상승
        c.append(bar(14 + i, c[-1]["c"], p, 100_000))
    for i, p in enumerate((9390, 9410, 9385, 9415, 9400, 9420)):      # 거래 마른 박스
        c.append(bar(20 + i, c[-1]["c"], p, box_vol))
    c.append(bar(26, 9420, last_close, last_vol))
    return c


def test_ready_then_break():
    ready, brk = box.find(setup(9415, 15_000)), box.find(setup(9480, 60_000))
    assert ready["stage"] == "ready" and brk["stage"] == "break"
    for b in (ready, brk):
        assert b["stop"] < b["entry"] < b["t1"] and b["stop"] >= b["entry"] * 0.979
        assert box.explain(b)


def test_no_signal():
    assert box.find(setup(9700, 90_000)) is None                 # 너무 지나감
    assert box.find(setup(9480, 60_000, box_vol=95_000)) is None  # 거래가 안 말랐음
    assert box.find(setup(9200, 60_000)) is None                 # 5선 이탈


def test_pullback_and_start_time():
    c = [bar(i, 9000, 9000, 30_000) for i in range(14)]
    for i, p in enumerate((9060, 9130, 9210, 9300, 9400, 9500)):
        c.append(bar(14 + i, c[-1]["c"], p, 100_000))
    for i, p in enumerate((9430, 9370, 9340)):
        c.append(bar(20 + i, c[-1]["c"], p, 25_000))
    wait = box.find(c + [bar(23, 9340, 9335, 10_000)])
    go = box.find(c + [bar(23, 9350, 9440, 60_000, l=9340)])
    assert wait is None or wait["stage"] == "ready"
    assert go["kind"] == "pull" and go["stage"] == "go" and go["stop"] < go["entry"] < go["t1"] and box.explain(go)
    early = [dict(x, t="2026-12-24T09:05") for x in setup(9480, 60_000)]
    assert box.find(early) is None
