"""돌파 전에 미리 보는 자리.

rules.py 의 타법 중 돌파·반전 양봉이 나와야 잡히는 것들을, 그 한 단계 앞 모양에서 잡는다.
순서와 근거는 영상 규칙 그대로이고, '아직 안 터졌다'를 가르는 숫자는 모두 [추정]이다.
"""
from __future__ import annotations

import rules
from rules import PARAMS, _law_base, _law_hold, _low_hammer, _mk, _rising, _w, ma, vavg

PARAMS.update({
    "xa_near": 0.07, "xa_vol": 5.0, "xa_days": 120,        # [추정] 장기선 7% 안, 최근 120일 안에 5배 거래 흔적
    "xg_near": 0.08,                                        # [추정] 오른쪽 바닥에서 8% 안
    "xv_dry": 0.3, "xv_doji": 0.015, "xv_near": 0.04,       # [추정] 거래는 기준의 30% 이하, 몸통 1.5% 이하, 10일선 위 4% 안
    "xja_near": 0.06,                                       # [추정] 20일선에서 6% 안
    "xjc_touch": 0.02, "xjc_from": 0.05,                    # [추정] 20일선 ±2%, 그 전에 20일선보다 5% 위까지 갔던 종목
    "xjf_dry": 0.5,                                         # [추정] 역망치 날 거래의 절반 이하
    "xjm_near": 0.02, "xjm_box_min": 0.08,                  # [추정] 모인 이평선에서 2% 안, 움직임이 너무 없는 종목 제외
    "xjr_near": 0.03,                                       # [추정] 20일선 바로 아래 3% 안
    "x_min_amount": 1_000_000_000,                          # [추정] 20일 평균 거래대금 10억 원 이상
    "x_gone": 0.05,                                         # [추정] 오늘 5% 이상 오른 종목은 '이미 출발'
})

PARENT = {"pre_cjj_a": "cjj_a", "pre_cjj_g": "cjj_g", "pre_cjj_j": "cjj_j", "pre_jmk_a": "jmk_a", "pre_jmk_c": "jmk_c", "pre_jmk_d": "jmk_d",
           "pre_jmk_f": "jmk_f", "pre_jmk_m": "jmk_m", "pre_jmk_r": "jmk_r"}
_NAMES = {"pre_cjj_a": "240·480일선 돌파 대기", "pre_cjj_g": "쌍바닥 오른쪽 바닥", "pre_cjj_j": "거래량 법칙 대기 (10일선)", "pre_jmk_a": "20일선 지지, 거래 대기",
          "pre_jmk_c": "20일선 밑꼬리 지지", "pre_jmk_d": "샛별형 둘째 날", "pre_jmk_f": "역망치 저점 지키는 중",
          "pre_jmk_m": "이평선 수렴, 상승턴 대기", "pre_jmk_r": "20일선 세 번째 도전 대기"}
rules.TAB_INFO.update({k: (_NAMES[k], rules.TAB_INFO[p][1]) for k, p in PARENT.items()})
rules.SOURCES.update({k: rules.SOURCES[p] for k, p in PARENT.items()})

# 그 자체가 슈팅·돌파인 타법. 이것만 걸린 종목은 이미 타점이 지난 것으로 보고 추천에서 뺀다.
# (지지 양봉이나 이평선에 올라타는 양봉은 타점으로 본다)
SHOOTING = {"cjj_a", "cjj_d", "cjj_h", "cjj_i", "jmk_a", "jmk_p"}


def _sig(rule, entry, stop, target, reasons, story, stop_rule, trigger, take_rule):
    s = _mk(rule, entry, stop, target, reasons, story, stop_rule, take_rule)
    s.trigger = trigger
    return s


def pre_cjj_a(c):
    P = PARAMS
    if len(c) < 482:
        return None
    t, m240, m480, av = c[-1], ma(c, 240), ma(c, 480), vavg(c)
    top = max(m240, m480)
    if not av or abs(m240 - m480) / m480 > P["a_ma_gap"] or not (top * (1 - P["xa_near"]) <= t["c"] < top):
        return None
    if t["v"] >= av * P["xa_vol"] or ma(c, 20) < ma(c, 20, 5) * 0.99:
        return None
    if sum(1 for i in range(1, 61) if c[-i]["c"] < ma(c, 240, i - 1)) / 60 < P["a_below_ratio"]:
        return None
    big = [i for i in range(2, P["xa_days"]) if c[-i]["v"] >= (vavg(c, i - 1) or 1e18) * P["xa_vol"]]
    if not big:
        return None
    low, stop = min(x["l"] for x in c[-250:]), min(x["l"] for x in c[-20:])
    return _sig("pre_cjj_a", t["c"], stop, low * 2,
                [f"240·480일선({_w(top)})까지 {(top/t['c']-1)*100:.1f}% 남음", f"두 선 간격 {abs(m240-m480)/m480*100:.1f}% (모여 있음)",
                 f"최근 대량 거래 흔적 {len(big)}번", "최근 60일 대부분 240일선 아래에서 횡보"],
                f"240일선 아래에서 오래 옆으로 기면서 대량 거래 흔적을 {len(big)}번 남긴 종목이에요. 240·480일선이 모여 있고 이제 바로 밑까지 올라왔습니다. "
                f"아직 뚫은 건 아니에요. 여기서 막히면 다시 내려올 수 있으니 관심종목에 두고, 거래가 실리는지 보면서 노려볼 자리입니다.",
                f"최근 20일 저점({_w(stop)}) 이탈 시 정리", f"평소 20배 이상 거래로 {_w(top)} 위 종가 마감", "매집 바닥(250일 최저가)의 2배")


def pre_cjj_g(c):
    P = PARAMS
    if len(c) < 270:
        return None
    t, win = c[-1], c[-250:]
    li = min(range(len(win) - 25), key=lambda j: win[j]["l"])
    if li > len(win) - P["g_min_gap"]:
        return None
    l1 = win[li]["l"]
    av = vavg(c, len(win) - li - 1) or 1
    mjb = next((z for z in win[li + 1:-1] if z["v"] >= av * P["g_mjb_vol"]), None)
    j2 = min(range(1, 25), key=lambda i: c[-i]["l"])
    l2, m20 = c[-j2]["l"], ma(c, 20)
    if not mjb or not (l1 * 1.03 <= l2 <= l1 * 1.25) or l2 > mjb["h"] or j2 < 3:
        return None
    if max(z["h"] for z in win[li + 1:-j2]) < l2 * 1.10:   # 두 바닥 사이에 봉우리가 있어야 쌍바닥
        return None
    if t["c"] > m20 * 1.01 or t["c"] / l2 - 1 > P["xg_near"] or t["c"] < ma(c, 5) * 0.99:
        return None
    return _sig("pre_cjj_g", t["c"], l2, l1 * 2,
                [f"왼쪽 바닥 {_w(l1)} ({win[li]['t']})", f"매집봉 {mjb['t']} (거래 {mjb['v']/av:.0f}배)",
                 f"오른쪽 바닥 {_w(l2)}이 {(l2/l1-1)*100:.0f}% 높음, {j2-1}일째 안 깨짐", "아직 20일선 아래"],
                f"신저가 뒤에 매집봉이 나왔고, 다시 눌렸는데 왼쪽 바닥보다 높은 {_w(l2)}에서 {j2-1}일째 버티고 있어요. 오른쪽이 높은 쌍바닥이 만들어지는 중입니다. "
                f"20일선을 아직 못 넘었으니 완성은 아니에요. 대신 손절 기준인 오른쪽 바닥이 가까워서 미리 노려볼 수 있는 자리입니다.",
                f"오른쪽 바닥({_w(l2)}) 깨면 쌍바닥 무효, 정리", f"20일선({_w(m20)}) 위로 올라서는 양봉", f"바닥 2배({_w(l1*2)}). 급등 시 50% 매도")


def pre_cjj_j(c):
    """거래량 법칙 대기: 기준 거래 뒤 거래가 마른 채 10일선 바로 위에서 작은 봉으로 쉬는 자리."""
    P = PARAMS
    if len(c) < 60:
        return None
    got = _law_base(c, 1)
    if not got:
        return None
    base, mult = got
    t, b, m10 = c[-1], c[-base], ma(c, 10)
    small = lambda x: abs(x["c"] - x["o"]) / x["o"] <= P["xv_doji"]
    if t["v"] > b["v"] * P["xv_dry"] or c[-2]["v"] >= b["v"] * P["v_line"] or not small(t):
        return None
    if not (m10 <= t["c"] <= m10 * (1 + P["xv_near"])) or not _law_hold(c, base, 1):
        return None
    dojis = next((i for i in range(1, base) if not small(c[-i])), base) - 1
    hi = max(x["h"] for x in c[-base:])
    return _sig("pre_cjj_j", t["c"], m10, hi if hi > t["c"] * 1.05 else t["c"] * 1.18,
                [f"{b['t']} 기준 거래량 (평소의 {mult:.0f}배)", f"오늘 거래량은 기준의 {t['v']/b['v']*100:.0f}% (중심선 미달, 쉬는 중)",
                 f"10일선({_w(m10)}) 위 {(t['c']/m10-1)*100:.1f}%에서 종가 관리", ("양봉 도지" if t["c"] >= t["o"] else "작은 봉") + (f", {dojis}일 연속" if dojis > 1 else "")],
                f"{b['t']}에 큰 거래가 들어온 뒤 거래를 줄이면서 10일선 위에서 쉬고 있어요. 주포가 조정을 줄 때 지켜주는 자리가 10일선이라고 했습니다. "
                f"아직 거래량이 중심선을 못 넘어서 법칙은 미완성이에요. 며칠 더 쉴지는 알 수 없고, 10일선이 바로 밑이라 틀렸을 때 빨리 알 수 있는 자리입니다.",
                f"종가가 10일선({_w(m10)}) 아래로 내려가고 바로 회복하지 못하면 전량 정리", f"거래량이 {b['v']*P['v_line']:,.0f}주(기준의 {P['v_line']*100:.0f}%)를 넘는 양봉",
                "10일선을 지키는 동안 보유, 큰 양봉이 나오면 물량 줄이기 (앞 고점이 가까우면 목표 표시는 +18% 참고값)")


def pre_jmk_a(c):
    P = PARAMS
    if len(c) < 60:
        return None
    t, m20, av = c[-1], ma(c, 20), vavg(c)
    k = None
    for i in range(5, 31):
        a5, a20, b5, b20, avi = ma(c, 5, i - 1), ma(c, 20, i - 1), ma(c, 5, i), ma(c, 20, i), vavg(c, i - 1)
        if avi and b20 and a5 > a20 and b5 <= b20 and c[-i]["v"] >= P["j_cross_vol"] * avi:
            k = i
            break
    if not k or not av or t["v"] >= av * P["j_today_vol"] or not (m20 * 0.98 <= t["c"] <= m20 * (1 + P["xja_near"])):
        return None
    near = [c[-i] for i in range(1, k) if abs(c[-i]["l"] / ma(c, 20, i - 1) - 1) <= P["j_touch"]]
    if not (any(x["c"] < x["o"] for x in near) and any(x["c"] > x["o"] for x in near)):
        return None
    if any(c[-i]["c"] < ma(c, 20, i - 1) * 0.95 for i in range(1, k)):
        return None
    hi = max(x["h"] for x in c[-k:])
    if hi < t["c"] * 1.07:
        return None
    return _sig("pre_jmk_a", t["c"], m20 * 0.97, hi,
                [f"{c[-k]['t']} 거래 터지며 5일선이 20일선 골든크로스", "이후 20일선에서 음봉 지지, 양봉 지지", f"오늘 거래는 평소의 {t['v']/av:.1f}배 (아직 조용함)"],
                f"거래가 터지면서 이평선을 뚫었던 종목이 20일선까지 눌렸고, 음봉 지지와 양봉 지지까지 나왔어요. 기본 패턴에서 마지막 한 단계, 대량 거래만 남은 자리입니다. "
                f"아직 거래가 안 붙었으니 바로 갈 거라고 단정하지 말고, 20일선({_w(m20)})을 지키는지 보면서 노려보세요.",
                f"종가가 20일선({_w(m20)}) 아래로 이탈하면 정리", "거래량 3배 이상 붙으며 5일선 위로 올라타는 양봉", f"전고점({_w(hi)})")


def pre_jmk_c(c):
    P = PARAMS
    if len(c) < 40:
        return None
    t, m5, m20 = c[-1], ma(c, 5), ma(c, 20)
    tail = min(t["o"], t["c"]) - t["l"]
    if not (_rising(c, 20, 10) and abs(t["l"] / m20 - 1) <= P["xjc_touch"] and t["c"] >= m20 and t["c"] <= m5 * 1.01):
        return None
    hi = max(x["h"] for x in c[-20:-1])
    if tail < (t["h"] - t["l"]) * 0.25 or hi < m20 * (1 + P["xjc_from"]):
        return None
    return _sig("pre_jmk_c", t["c"], m20 * 0.98, max(x["h"] for x in c[-41:-1]),
                [f"20일선({_w(m20)}) 우상향", "오늘 20일선에 밑꼬리 달고 종가는 20일선 위", f"아직 5일선({_w(m5)}) 부근 또는 아래"],
                f"오르던 종목이 20일선까지 눌렸고, 오늘 20일선에 밑꼬리를 달면서 지지를 시도해 줬어요. 지지에 성공하고 5일선에 올라타는 게 요즘 가장 많이 나오는 흐름인데, "
                f"지금은 올라타기 바로 전 단계입니다. 20일선이 바로 밑이라 틀렸을 때 빨리 알 수 있는 자리예요.",
                f"종가가 20일선({_w(m20)}) 아래로 이탈하면 정리", f"5일선({_w(m5)}) 위로 올라타는 양봉", "전고점 돌파 여부 확인")


def pre_jmk_d(c):
    P = PARAMS
    if len(c) < 45:
        return None
    a, t = c[-2], c[-1]
    drop = 1 - a["c"] / max(x["h"] for x in c[-42:-2])
    body = (a["o"] - a["c"]) / a["o"]
    if not (drop >= P["jd_drop"] and body >= P["jd_big"] and abs(t["c"] - t["o"]) / t["o"] <= P["jd_small"]
            and t["l"] >= a["l"] * 0.98 and t["c"] < (a["o"] + a["c"]) / 2 and t["v"] <= a["v"] * 1.5):
        return None
    mid = (a["o"] + a["c"]) / 2
    return _sig("pre_jmk_d", t["c"], t["l"], ma(c, 20),
                [f"40일 고점 대비 -{drop*100:.0f}% 빠진 바닥권", f"어제 큰 음봉 (몸통 {body*100:.1f}%)", "오늘 작은 봉으로 하락 방어"],
                f"충분히 빠진 바닥에서 어제 큰 음봉이 나왔는데, 오늘 작은 봉으로 누군가 하락을 막아줬어요. 샛별형의 둘째 날입니다. 내일 양봉이 나와야 완성이라 지금 들어가는 건 "
                f"한발 빠른 방법이고, 경험이 필요한 자리라고 했어요. 초보라면 내일 회복하는 걸 확인하고 보세요.",
                f"오늘 저점({_w(t['l'])}) 이탈 시 바로 정리", f"내일 양봉이 {_w(mid)} 위로 회복 (음봉 몸통 절반)", "20일선 부근 저항 확인")


def pre_jmk_f(c):
    P, t = PARAMS, c[-1]
    for i in range(2, P["jf_days"] + 2):
        h = _low_hammer(c, i)
        if not h:
            continue
        x, vm, _ = h
        after = c[-i + 1:]
        if min(z["l"] for z in after) < x["l"] or max(z["h"] for z in after) >= x["h"] or t["v"] > x["v"] * P["xjf_dry"]:
            return None
        if t["c"] < ma(c, 20) * 0.98 or t["c"] > x["h"] * 0.97:
            return None
        return _sig("pre_jmk_f", t["c"], x["l"], x["h"] * 1.1,
                    [f"{x['t']} 저점 역망치 (거래 {vm:.0f}배)", f"{len(after)}일째 역망치 저점({_w(x['l'])}) 지킴", f"오늘 거래는 역망치 날의 {t['v']/x['v']*100:.0f}%로 감소"],
                    f"바닥에서 대량 거래와 함께 역망치가 나온 뒤, 거래를 줄이면서 {len(after)}일째 저점을 지켜주고 있어요. 역망치 뒤에 나오는 좋은 흐름의 중간 단계입니다. "
                    f"역망치 고점 {_w(x['h'])}을 다시 넘으면 처음 들어온 매수세가 진짜였다는 게 확인돼요. 그 전에 저점을 기준으로 미리 노려볼 수 있는 자리입니다.",
                    f"역망치 저점({_w(x['l'])}) 이탈 시 정리", f"역망치 고점({_w(x['h'])}) 돌파", "고점 돌파 후 급등하면 수익 챙기기 (목표 표시는 +10% 참고값)")
    return None


def pre_jmk_m(c):
    P = PARAMS
    if len(c) < 90:
        return None
    t = c[-1]
    l1, l2, l3 = min(z["l"] for z in c[-10:]), min(z["l"] for z in c[-20:-10]), min(z["l"] for z in c[-30:-20])
    ms = [ma(c, 5), ma(c, 20), ma(c, 60)]
    box = max(z["h"] for z in c[-30:]) / l3 - 1
    av = vavg(c) or 1
    if not (l1 > l2 > l3 and max(ms) / min(ms) - 1 <= P["jm_squeeze"] and P["xjm_box_min"] <= box <= P["jm_box"]):
        return None
    if t["v"] >= av * P["jm_vol_lo"] or not (min(ms) * (1 - P["xjm_near"]) <= t["c"] <= max(ms) * (1 + P["xjm_near"])):
        return None
    return _sig("pre_jmk_m", t["c"], min(ms) * 0.97, max(z["h"] for z in c[-121:-1]),
                ["최근 30일 저점 3단 상승", f"5·20·60일선이 {(max(ms)/min(ms)-1)*100:.1f}% 안으로 수렴", f"거래량 평소의 {t['v']/av:.1f}배 (아직 조용함)"],
                "박스권에서 저점을 하나씩 높이다 보니 이평선이 한곳으로 모였어요. 아직 거래가 안 붙어서 방향은 안 나온 상태입니다. "
                "이런 자리는 거래가 붙는 쪽으로 움직이니, 이평선이 모인 가격을 지키는지 보면서 먼저 관심에 넣어둘 만해요.",
                f"이평선이 모인 자리({_w(min(ms))}) 아래로 3% 이탈 시 정리", f"거래 늘며 {_w(max(ms))} 위로 올라서는 양봉", "앞 고점 매물대에서 수익 챙기기")


def pre_jmk_r(c):
    P = PARAMS
    if len(c) < 40:
        return None
    t, m5, m20 = c[-1], ma(c, 5), ma(c, 20)
    fails = [i for i in range(1, 12) if c[-i]["h"] >= ma(c, 20, i - 1) and c[-i]["c"] < ma(c, 20, i - 1)]
    if len(fails) < 2 or min(z["l"] for z in c[-11:]) < min(z["l"] for z in c[-21:-11]):
        return None
    if not (m20 * (1 - P["xjr_near"]) <= t["c"] < m20 and t["c"] >= m5 * 0.99 and abs(m5 / m20 - 1) <= P["jr_squeeze"]):
        return None
    low = min(z["l"] for z in c[-11:])
    return _sig("pre_jmk_r", t["c"], low, max(z["h"] for z in c[-61:-1]),
                [f"최근 20일선 돌파 시도 {len(fails)}번 막힘", "그동안 저점은 안 깨짐", f"20일선({_w(m20)})까지 {(m20/t['c']-1)*100:.1f}% 남음"],
                f"20일선에 {len(fails)}번 막혔는데 저점은 안 무너졌고, 5일선과 20일선이 모이고 있어요. 다음 도전에서 뚫든 막히든 결정이 나는 자리입니다. "
                f"아직 20일선 아래라 확인된 건 아니니, 최근 저점을 기준으로 잡고 노려보세요. 막히고 흘러내리면 관심에서 빼면 됩니다.",
                f"최근 저점({_w(low)}) 이탈 시 정리", f"거래 1.5배 이상으로 20일선({_w(m20)}) 돌파", "매물대 근처에서 분할 익절")


PRE_RULES = [pre_cjj_a, pre_cjj_g, pre_cjj_j, pre_jmk_a, pre_jmk_c, pre_jmk_d, pre_jmk_f, pre_jmk_m, pre_jmk_r]


def run_pre(c):
    recent = c[-20:]
    if not recent or sum(x["c"] * x["v"] for x in recent) / len(recent) < PARAMS["x_min_amount"]:
        return []   # 거래 적은 종목은 차트가 예뻐도 거른다
    out = []
    for r in PRE_RULES:
        try:
            s = r(c)
        except (ZeroDivisionError, ValueError, KeyError, TypeError, IndexError):
            s = None
        if s:
            out.append(s)
    return out


def run_all(c):
    return rules.run_daily(c) + run_pre(c)


def stage(rule_ids, change):
    """early = 노려볼 자리, go = 이미 슈팅이 나와 타점이 지난 자리."""
    return "early" if change < PARAMS["x_gone"] and any(r not in SHOOTING for r in rule_ids) else "go"
