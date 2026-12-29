"""돌파 연습 차트를 며칠 앞에서 잘랐을 때, 돌파 전 조건이 먼저 잡는지 확인한다."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cases, lessons, pre_rules, rules


def fired(name, c):
    c = [{**x, "v": x["v"] * 10} for x in c]   # 연습 차트는 거래대금이 작아서 키운다
    return name in [s.rule for s in pre_rules.run_pre(c)]


def test_pre_rules_fire_before_breakout():
    for pre in ("pre_cjj_g", "pre_cjj_j", "pre_jmk_a", "pre_jmk_c", "pre_jmk_d", "pre_jmk_f", "pre_jmk_r"):
        parent, hit, n = pre_rules.PARENT[pre], 0, 0
        for seed in range(1, 31):
            c = lessons._candles(parent, seed)
            if parent in [s.rule for s in rules.run_daily(c)]:
                n += 1
                hit += any(fired(pre, c[:-d]) for d in range(1, 8))
        assert n and hit / n >= 0.6, (pre, hit, n)


def test_big_move_today_is_not_early():
    assert pre_rules.stage(["jmk_b"], 0.02) == "early"
    assert pre_rules.stage(["jmk_b"], 0.08) == "go"
    assert pre_rules.stage(["jmk_p"], 0.02) == "go"       # 슈팅 타법만 걸림
    assert pre_rules.stage(["jmk_c"], 0.03) == "early"    # 지지 양봉은 타점


def test_illiquid_is_skipped():
    c = lessons._candles("jmk_f", 1)[:-1]
    assert fired("pre_jmk_f", c)
    assert not pre_rules.run_pre([{**x, "v": x["v"] / 1000} for x in c])


def test_guide_covers_every_early_rule():
    skip = {"cjj_f", "jmk_e", "pre_cjj_a", "pre_jmk_d"}   # 관심 등록·확인 대기 신호라 매수 문제로 내지 않는다
    assert set(cases.GUIDE) == set(rules.TAB_INFO) - pre_rules.SHOOTING - skip


def test_quiz_asks_spot_then_timing():
    assert set(cases.WRONG) == set(lessons.LESSONS)
    for rule in set(lessons.LESSONS) | set(cases.GUIDE):
        assert len(set(cases.timing(rule))) == 3, rule      # 정답 하나와 틀린 때 둘
    assert not set(cases.BUY_ONLY) & set(cases.GUIDE)
    c = next(x for x in (cases.make(lessons._candles("jmk_h", s) + lessons._candles("jmk_h", s)[-10:], 10, "연습", lessons._chart) for s in range(1, 40)) if x)
    assert cases.base(c["rule"]) in c["match"] and c["when"][0] == c["buy"]


def test_outcome():
    bar = lambda h, c: {"h": h, "c": c}
    assert cases.outcome([bar(101, 100), bar(99, 94)], 100, 95, 110)[:2] == ("cut", 2)
    assert cases.outcome([bar(111, 108)], 100, 95, 110)[:2] == ("take", 1)
    assert cases.outcome([bar(104, 100)] * 10, 100, 95, 110)[0] == "hold"
    assert cases.outcome([bar(119, 118)], 100, 95, 200)[0] == "take"   # 먼 목표는 +18%로 제한
