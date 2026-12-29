"""거래량 법칙(cjj_j)과 그 대기 자리(pre_cjj_j)의 경계 조건."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pre_rules, rules


def chart(rest=6, last_v=1.1e6, last=0.03, dip=None, dot=False):
    """평평한 바닥 → 기준 거래 양봉 → rest 일 휴식 → 마지막 봉. dip: 휴식 중 {날: 등락률}."""
    out, p = [], 10000.0

    def add(r, v, flat=False):
        nonlocal p
        q = p * (1 + r)
        o = q if flat else p
        out.append({"t": f"d{len(out)}", "o": o, "c": q, "h": max(o, q) * (1 if flat else 1.004), "l": min(o, q) * (1 if flat else 0.996), "v": v})
        p = q
    for _ in range(80):
        add(0.001, 1e6 / 10)
    add(0.12, 1.5e6)
    for k in range(rest):
        add(0.29 if dot and k == 0 else (dip or {}).get(k, 0.001), 2e5, flat=dot and k == 0)
    if last is not None:
        add(last, last_v)
    return out


def test_complete():
    s = rules.cjj_j(chart())
    assert s and s.stop < s.entry < s.target
    assert s.stop == round(rules.ma(chart(), 10))


def test_volume_below_center_line_is_not_complete():
    assert rules.cjj_j(chart(last_v=0.74e6)) is None
    assert rules.cjj_j(chart(last_v=0.76e6))


def test_bearish_or_too_early_is_not_complete():
    assert rules.cjj_j(chart(last=-0.01)) is None
    assert rules.cjj_j(chart(rest=1)) is None


def test_one_day_break_of_ma10_is_forgiven_but_two_is_not():
    assert rules.cjj_j(chart(rest=9, dip={5: -0.09, 6: 0.09}))
    assert rules.cjj_j(chart(rest=9, dip={5: -0.09, 7: 0.09})) is None


def test_limit_up_dot_is_excluded():
    assert rules.cjj_j(chart(dot=True)) is None


def test_waiting_spot():
    c = chart(rest=8, last=None)
    s = pre_rules.pre_cjj_j(c)
    assert s and s.trigger and s.stop <= s.entry
    assert rules.cjj_j(c) is None
    c[-1]["v"] = 6e5   # 거래가 덜 마름
    assert pre_rules.pre_cjj_j(c) is None
