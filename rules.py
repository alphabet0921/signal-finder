"""두 유튜버의 일봉 매매 규칙(타법).

영상 자막 분석 결과(youtube-analysis/rules-summary.md)를 그대로 옮겼습니다.
- 숫자 기준은 PARAMS에 모았습니다. [추정] 표시는 영상 예시를 보고 정한 값이라 바꿔도 됩니다.
- 각 규칙은 일봉 리스트(오래된 것 -> 최신, 키 t,o,h,l,c,v)를 받아 Signal 또는 None을 돌려줍니다.
- 고정 % 손절은 영상에 없어서, 모든 손절은 이평선/패턴 기준입니다.
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict

PARAMS = {
    "vol_avg_days": 20,
    # A. 240/480 대량 돌파 (초절정)
    "a_vol_mult": 20.0,        # [추정] 영상 예시 20~40배, 10배 단발은 "의미 없다"
    "a_below_ratio": 0.8,      # 최근 60일 중 80% 이상 240일선 아래
    "a_ma_gap": 0.10,          # [추정] 240·480 간격 10% 이내(모여 있어야 함)
    # B. 5일선 급등주 (초절정)
    "b_surge_vol": 10.0,       # 최근 10일 안 거래량 10배 장대양봉
    "b_surge_pct": 0.15,       # [추정] 장대양봉 +15% 이상
    "b_ma5_slope": 0.15,       # [추정] 5일선 5일 상승률(45도 기울기 대체)
    "b_touch": 0.02,
    "b_take": 0.18,            # 당일 +18~20%면 70% 매도
    # C. 10일선 눌림 (초절정)
    "c_rise": 0.30,            # [추정] 20일 고점이 20일 저점보다 30% 이상
    "c_touch": 0.02,
    "c_vol_ratio": 0.5,        # [추정] 고점일 거래량의 50% 미만(거래량 줄이며 조정)
    # D. 핵탄두 (초절정)
    "d_up": 0.25,
    "d_drop": 0.15,
    # E. 고수 패턴 (초절정)
    "e_wick": 1.5,
    # F. 240·480 역망치 훑기 (초절정)
    "f_days": 60, "f_hits": 3, "f_wick": 1.5,   # [추정] 영상 예시 4번 훑기
    # G. 매집봉 + 쌍바닥 (초절정)
    "g_min_gap": 40, "g_mjb_vol": 10.0,   # [추정]
    # H. 계단식 거래량 (초절정)
    "h_steps": 4, "h_vol_end": 4.0,   # [추정]
    # I. 조폭 캔들 (초절정)
    "i_vol": 5.0,   # [추정]
    # J. 거래량 법칙 (초절정). 영상은 숫자를 말하지 않고 차트에 선만 그어서 아래 값은 모두 [추정]
    "v_days": 25, "v_base_vol": 5.0, "v_base_pct": 0.08,   # [추정] 최근 25일 안, 평소 5배 거래의 +8% 양봉이 기준
    "v_line": 0.5,             # [추정] 중심선: 판서에서 기준 막대의 가운데쯤에 그은 선
    "v_rest": 3,               # [추정] 기준 봉에서 3일 이상 지난 뒤부터 본다 (며칠 쉴지는 주포만 안다)
    # 주마카세 A. 20일선 음봉·양봉 지지 후 재돌파
    "j_cross_vol": 5.0,        # [추정]
    "j_touch": 0.03,           # [추정]
    "j_today_vol": 3.0,        # [추정]
    # 주마카세 B. 5일선 밑꼬리 지지 (준비된 차트)
    "jb_touch": 0.015,         # [추정] 저가가 5일선 ±1.5% 안 ("정확하게 밑꼬리")
    "jb_tail": 1.0,            # [추정] 아랫꼬리 >= 몸통
    "jb_vol_max": 3.0,         # [추정] 아직 거래가 크게 안 터짐 (20일 평균 3배 미만)
    # 주마카세 C. 20일선 밑꼬리 지지 후 5일선 올라타기
    "jc_lookback": 5,          # [추정] 최근 5일 안에 20일선 밑꼬리 지지
    "jc_touch": 0.02,          # [추정]
    # 주마카세 D. 샛별형 (바닥권 상승 반전)
    "jd_drop": 0.15,           # [추정] 바닥권: 최근 40일 고점 대비 -15% 이상 빠진 상태
    "jd_big": 0.03,            # [추정] 첫날 음봉 몸통 3% 이상
    "jd_small": 0.015,         # [추정] 둘째날 단봉(도지 포함) 몸통 1.5% 이하
    "jd_recover": 0.5,         # 셋째날 양봉이 첫날 음봉 몸통의 절반 이상 회복
    # 주마카세 E·F. 저점 역망치
    "je_drop": 0.30,           # [추정] 충분한 가격조정: 120일 고점 대비 -30% 이상
    "je_box": 0.25,            # [추정] 바닥 횡보: 역망치 전 20일 고저폭 25% 이내
    "je_wick": 2.0,            # [추정] 윗꼬리 >= 몸통 x2
    "je_intraday": 0.10,       # [추정] 장중 +10% 이상 올라갔다 밀림 (예시는 장중 25%, 종가 7%)
    "je_vol": 5.0,             # [추정] 평소 대비 확실한 대량 거래
    "jf_days": 7,              # [추정] 역망치 이후 며칠 안에 재상승 신호를 볼지
    # 주마카세 G. 하락 출발 후 밑꼬리 양전 (시장보다 강한 종목)
    "jg_gap_down": 0.01,       # [추정] 시가가 전일 종가보다 1% 이상 낮게 출발
    "jg_strong_days": 10,      # [추정] 최근 10일 안에 상한가급(+25%) 또는 5일선 타는 추세
    "jg_strong_pct": 0.25,
    # 주마카세 H. 장대양봉 후 거래 급감 눌림 5일선 지지 (4번)
    "jh_days": 8, "jh_surge_pct": 0.12, "jh_dry": 0.5,   # [추정]
    # 주마카세 I. 적삼병 후 도지 (5번)
    "ji_3up_pct": 0.12, "ji_doji_body": 0.015, "ji_dry": 0.5,   # [추정]
    # 주마카세 J. 음봉→양봉 막기→양봉 넘어섬 (6번)
    "jj_bear": 0.04, "jj_vol_max": 2.0,   # [추정]
    # 주마카세 K. 강했던 대장주 조정 후 20일선 재지지 (7번)
    "jk_limit_ups": 2, "jk_drop": 0.25,   # [추정]
    # 주마카세 L. 바닥 첫 급등 후 거래 줄인 조정 (8번)
    "jm_squeeze": 0.05, "jm_box": 0.30, "jm_vol_lo": 1.3, "jm_vol_hi": 5.0,   # [추정] 9번 박스권 저점 상승
    "jn_days": 10, "jn_vol": 2.0,   # [추정] 10번 60·120 돌파 후 지지
    "jo_days": 3, "jo_dry": 0.5, "jo_hold": 0.07,   # [추정] 12번 상한가 후 거래 급감
    "jp_bears": 3, "jp_vol": 1.5, "jp_min_up": 0.04,   # [추정] 12번 음봉 3일 소화
    "jq_drop": 0.20, "jq_vol": 1.2,   # [추정] 13번 전저점 지키고 5일선 턴
    "jr_vol": 1.5, "jr_squeeze": 0.05,   # [추정] 14번 20일선 세 번째 도전
    "jl_days": 15, "jl_surge_pct": 0.20, "jl_prior_drop": 0.35,   # [추정]
}

TAB_INFO = {
    "cjj_a": ("240·480일선 대량 돌파", "초절정매집차트"),
    "cjj_b": ("5일선 급등주 눌림", "초절정매집차트"),
    "cjj_c": ("10일선 눌림", "초절정매집차트"),
    "cjj_d": ("핵탄두", "초절정매집차트"),
    "cjj_e": ("고수 패턴", "초절정매집차트"),
    "cjj_f": ("240·480 역망치 훑기", "초절정매집차트"),
    "cjj_g": ("매집봉 + 쌍바닥", "초절정매집차트"),
    "cjj_h": ("계단식 거래량", "초절정매집차트"),
    "cjj_i": ("바닥 조폭 캔들", "초절정매집차트"),
    "cjj_j": ("거래량 법칙 완성", "초절정매집차트"),
    "jmk_a": ("20일선 지지 후 재돌파", "주마카세"),
    "jmk_b": ("5일선 밑꼬리 지지", "주마카세"),
    "jmk_c": ("20일선 지지 후 5일선 올라타기", "주마카세"),
    "jmk_d": ("샛별형 바닥 반전", "주마카세"),
    "jmk_e": ("저점 역망치 (관심 등록)", "주마카세"),
    "jmk_f": ("저점 역망치 후 재상승", "주마카세"),
    "jmk_g": ("하락 출발 후 밑꼬리 양전", "주마카세"),
    "jmk_h": ("장대양봉 후 거래 급감 눌림", "주마카세"),
    "jmk_i": ("적삼병 후 도지", "주마카세"),
    "jmk_j": ("음봉 막고 넘어선 양봉", "주마카세"),
    "jmk_k": ("강했던 대장주 20일선 재지지", "주마카세"),
    "jmk_l": ("바닥 첫 급등 후 조용한 조정", "주마카세"),
    "jmk_m": ("저점 높인 박스권 이평 수렴 상승턴", "주마카세"),
    "jmk_n": ("60·120일선 돌파 후 지지 확인", "주마카세"),
    "jmk_o": ("상한가 후 거래 급감 자리 지킴", "주마카세"),
    "jmk_p": ("음봉 3일 소화하는 양봉", "주마카세"),
    "jmk_q": ("전저점 지키고 이평선 올라타기", "주마카세"),
    "jmk_r": ("20일선 세 번째 도전 돌파", "주마카세"),
}

SOURCES = {
    "cjj_a": ["qR_5P3kG38A", "FTB7JCTdd0k", "rcjYU5UD7vM"],
    "cjj_b": ["DikOJzgf9qY", "9RWdo2lgEPM", "9o02mC-MQe4"],
    "cjj_c": ["uPhb1wZYJQg", "VL5HBl2B9Sg", "TCYErJ1R_-k"],
    "cjj_d": ["ikcEuJbBJoU"],
    "cjj_e": ["9RWdo2lgEPM", "DikOJzgf9qY"],
    "cjj_f": ["FTB7JCTdd0k", "yV-BbuSMndg"],
    "cjj_g": ["g1gs9v5O3Cc", "9mIK2FpOS68", "qR_5P3kG38A"],
    "cjj_h": ["TCYErJ1R_-k"],
    "cjj_i": ["83XUhcB5eBw"],
    "cjj_j": ["avXScV5dl20"],
    "jmk_a": ["FN8fhlOqezs"],
    "jmk_b": ["GideZqItZ7k"],
    "jmk_c": ["GideZqItZ7k", "FN8fhlOqezs"],
    "jmk_d": ["eXzCkQch2Io"],
    "jmk_e": ["X4yjAb7isXA"],
    "jmk_f": ["X4yjAb7isXA"],
    "jmk_g": ["vLfD50_sLU8"],
    "jmk_h": ["ASsrg7Xk1C0"],
    "jmk_i": ["fhK8N8XC4OA"],
    "jmk_j": ["MhUTDZ0W5Ds"],
    "jmk_k": ["fwBV_2p1V3c"],
    "jmk_l": ["pk4EBxyT3so"],
    "jmk_m": ["IFTI_ucMPis"],
    "jmk_n": ["LtZv7ygWMCU"],
    "jmk_o": ["X36Hi0jr6vs"],
    "jmk_p": ["X36Hi0jr6vs"],
    "jmk_q": ["o1bGyFveaMQ"],
    "jmk_r": ["1KmKRYnu0Fo"],
}


@dataclass
class Signal:
    rule: str
    name: str
    channel: str
    entry: float
    stop: float
    target: float
    reasons: list[str] = field(default_factory=list)
    story: str = ""
    stop_rule: str = ""
    take_rule: str = ""
    sources: list[str] = field(default_factory=list)
    confirmed: bool = True
    trigger: str = ""   # 돌파 전 자리에서 무엇이 나오면 확인인지

    def to_dict(self):
        return asdict(self)


def _w(x):
    return f"{x:,.0f}원"


def ma(c, n, back=0):
    end = len(c) - back
    if end < n:
        return None
    return sum(x["c"] for x in c[end - n:end]) / n


def vavg(c, back=0, n=20):
    end = len(c) - back - 1   # 당일 제외 직전 n일
    if end < n:
        return None
    return sum(x["v"] for x in c[end - n:end]) / n


def _mk(rule, entry, stop, target, reasons, story, stop_rule, take_rule):
    name, ch = TAB_INFO[rule]
    return Signal(rule, name, ch, round(entry), round(stop), round(target), reasons, story,
                  stop_rule, take_rule, SOURCES[rule])


# ---------------- 초절정매집차트 ----------------
def cjj_a(c):
    P = PARAMS
    if len(c) < 482:
        return None
    t, y = c[-1], c[-2]
    m240, m480 = ma(c, 240), ma(c, 480)
    p240, p480 = ma(c, 240, 1), ma(c, 480, 1)
    av = vavg(c)
    if not av:
        return None
    mult = t["v"] / av
    below = sum(1 for i in range(2, 62) if c[-i]["c"] < (ma(c, 240, i - 1) or 0)) / 60
    gap = abs(m240 - m480) / m480
    if (t["c"] > m240 and t["c"] > m480 and y["c"] <= max(p240, p480) and mult >= P["a_vol_mult"]
            and below >= P["a_below_ratio"] and gap <= P["a_ma_gap"]):
        low = min(x["l"] for x in c[-250:])
        months = sum(1 for i in range(2, min(len(c), 250)) if c[-i]["c"] < (ma(c, 240, i - 1) or 1e18)) / 21
        return _mk("cjj_a", t["c"], m240, low * 2,
                   [f"종가가 240일선({_w(m240)})·480일선({_w(m480)}) 동시 돌파",
                    f"거래량 평소의 {mult:.0f}배 (기준 {P['a_vol_mult']:.0f}배)",
                    f"최근 60일 중 {below*100:.0f}% 기간 240일선 아래 횡보",
                    f"240·480 간격 {gap*100:.1f}% (모여 있음)"],
                   f"약 {months:.0f}개월 동안 240일선 밑에서 거래 없이 바닥을 다졌습니다. 오늘 평소 {mult:.0f}배 거래량이 터지면서 "
                   f"240일선·480일선을 한 번에 뚫었어요. 거래량 없는 돌파는 다시 내려오지만, 이건 대량 거래를 동반한 돌파라 "
                   f"주포가 모아놓고 올리는 자리입니다. 매집 바닥이 {_w(low)}이니 최소 2배인 {_w(low*2)}까지 열려 있고, "
                   f"종가가 240일선({_w(m240)}) 밑으로 내려오면 정리합니다.",
                   "종가가 240일선 아래로 마감하면 정리", "매집 바닥(250일 최저가)의 2배")
    return None


def cjj_b(c):
    P = PARAMS
    if len(c) < 40:
        return None
    t = c[-1]
    m5, m5_5 = ma(c, 5), ma(c, 5, 5)
    surge = None
    for i in range(2, 12):
        x, p = c[-i], c[-i - 1]
        av = vavg(c, i - 1)
        if av and x["v"] >= P["b_surge_vol"] * av and x["c"] / p["c"] - 1 >= P["b_surge_pct"]:
            surge = x
            break
    two_down = c[-1]["c"] < c[-1]["o"] and c[-2]["c"] < c[-2]["o"]
    if (surge and m5_5 and m5 / m5_5 - 1 >= P["b_ma5_slope"] and t["l"] <= m5 * (1 + P["b_touch"])
            and t["c"] >= m5 and not two_down):
        return _mk("cjj_b", m5, m5, m5 * (1 + P["b_take"]),
                   [f"{surge['t']} 거래량 {P['b_surge_vol']:.0f}배+ 장대양봉 슈팅",
                    f"5일선 5일 상승률 {(m5/m5_5-1)*100:.0f}% (가파른 기울기)",
                    f"오늘 5일선({_w(m5)})까지 눌렸다가 종가는 5일선 위"],
                   f"박스권에서 오래 모으다가 {surge['t'][5:].replace('-', '월 ')}일에 거래량 터지면서 슈팅한 5일선 급등주입니다. "
                   f"오늘 5일선까지 눌렀다가 종가는 5일선 위에서 끝냈어요. 진짜 급등주는 5일선을 안 깨고 갑니다. "
                   f"5일선 {_w(m5)} 근처가 매수 자리고, 종가가 5일선 깨지면 미련 없이 정리합니다.",
                   "종가가 5일선 아래면 당일 종가에 매도 (장중 이탈은 무시). 음봉 2개 연속이면 무조건 매도",
                   "당일 +18~20% 나오면 70% 매도")
    return None


def cjj_c(c):
    P = PARAMS
    if len(c) < 30:
        return None
    t = c[-1]
    m10 = ma(c, 10)
    w = c[-21:-1]
    hi_bar = max(w, key=lambda x: x["h"])
    lo = min(x["l"] for x in w)
    if (hi_bar["h"] >= lo * (1 + P["c_rise"]) and t["l"] <= m10 * (1 + P["c_touch"]) and t["c"] >= m10
            and t["v"] < hi_bar["v"] * P["c_vol_ratio"] and hi_bar is not c[-2]):
        return _mk("cjj_c", m10, m10, hi_bar["h"],
                   [f"20일 안에 +{(hi_bar['h']/lo-1)*100:.0f}% 1차 슈팅 (고점 {_w(hi_bar['h'])})",
                    f"거래량 줄이며 조정 (고점일 대비 {t['v']/hi_bar['v']*100:.0f}%)",
                    f"10일선({_w(m10)}) 지지하며 마감"],
                   f"1차 슈팅 뒤 거래량 줄이면서 10일선까지 조정이 왔습니다. 장중에 5일선은 깨져도 진짜 세력주는 10일선을 지켜줘요. "
                   f"10일선 {_w(m10)}에서 버티는 걸 확인했으니 여기가 기다리던 자리입니다. "
                   f"종가로 10일선 깨지면 다음날 아침에 나옵니다.",
                   "종가가 10일선 아래면 다음날 아침 매도", f"전고점({_w(hi_bar['h'])}) 돌파 시 50% 매도")
    return None


def cjj_d(c):
    P = PARAMS
    if len(c) < 25:
        return None
    a, b, t, p = c[-3], c[-2], c[-1], c[-4]
    if (a["c"] / p["c"] - 1 >= P["d_up"] and b["c"] < b["o"] and b["l"] / b["h"] - 1 <= -P["d_drop"]
            and t["c"] / b["c"] - 1 >= P["d_up"]):
        m5 = ma(c, 5)
        return _mk("cjj_d", t["c"], m5, t["c"] * 1.3,
                   [f"그제 +{(a['c']/p['c']-1)*100:.0f}%", f"어제 고가 대비 {(b['l']/b['h']-1)*100:.0f}% 밀린 음봉",
                    f"오늘 다시 +{(t['c']/b['c']-1)*100:.0f}%"],
                   "상한가 → 큰 음봉으로 물량 털고 → 다시 상한가. 양-음-양 핵탄두 패턴입니다. "
                   "음봉 때 겁먹고 던진 물량을 다 받아서 다시 올린 거라 세력이 확실히 있는 종목이에요. "
                   f"5일선 {_w(m5)}을 깨지 않는 한 끌고 가는 자리입니다.",
                   "종가가 5일선 아래면 정리", "고점에서 장대음봉·양아치·똥침 나오면 매도 (목표가 표시는 +30% 참고값)")
    return None


def cjj_e(c):
    P = PARAMS
    if len(c) < 25:
        return None
    y, t = c[-2], c[-1]
    ybody = abs(y["c"] - y["o"]) or y["c"] * 0.001
    ywick = y["h"] - max(y["o"], y["c"])
    m5 = ma(c, 5)
    if (y["c"] < y["o"] and ywick >= P["e_wick"] * ybody and t["o"] > y["c"] and t["c"] < t["o"]
            and t["v"] < y["v"] and t["c"] > m5):
        return _mk("cjj_e", m5, m5 * 0.97, max(y["h"], t["h"]),
                   ["어제 위꼬리 음봉", "오늘 갭 상승 후 밀린 음봉",
                    f"오늘 거래량이 어제의 {t['v']/y['v']*100:.0f}% (물량 안 나옴)", "종가 5일선 위"],
                   "어제 위꼬리 음봉에 오늘 갭 띄우고 밀렸는데, 거래량은 오히려 줄었어요. 둘이 짜고 친 고수 패턴입니다. "
                   f"물량이 안 나왔다는 거라 다음 5일선({_w(m5)}) 터치가 매수 자리입니다.",
                   "종가가 5일선 아래면 정리 (손절가는 5일선 -3% 참고값)", "직전 고점 재돌파")
    return None


def cjj_f(c):
    """240·480일선 역망치 훑기: 바닥 매집 구간에서 위꼬리로 장기선을 여러 번 훑으며 매물 정리 → 관심."""
    P = PARAMS
    if len(c) < 482:
        return None
    t = c[-1]
    hits = []
    for i in range(1, P["f_days"] + 1):
        x = c[-i]
        line = min(ma(c, 240, i - 1), ma(c, 480, i - 1))
        body = abs(x["c"] - x["o"]) or x["c"] * 0.002
        wick = x["h"] - max(x["o"], x["c"])
        if x["h"] >= line and max(x["o"], x["c"]) < line and wick >= P["f_wick"] * body:
            hits.append(x)
    if len(hits) < P["f_hits"]:
        return None
    m240, m480 = ma(c, 240), ma(c, 480)
    if abs(m240 / m480 - 1) > P["a_ma_gap"] or t["c"] > max(m240, m480):
        return None
    low = min(z["l"] for z in c[-P["f_days"]:])
    if min(z["l"] for z in c[-20:]) < low * 1.0001 and len(c) > 0 and min(z["l"] for z in c[-20:]) < min(z["l"] for z in c[-P["f_days"]:-20]):
        return None
    lo250 = min(z["l"] for z in c[-250:])
    return _mk("cjj_f", t["c"], low, lo250 * 2,
               [f"최근 {P['f_days']}일 동안 240·480일선을 역망치 위꼬리로 {len(hits)}번 훑음", f"240·480일선 간격 {abs(m240/m480-1)*100:.1f}% (모여 있음)",
                "저점은 더 안 낮아짐", "아직 장기선 아래 (돌파 전 단계)"],
               f"240일선, 480일선 아래에서 역망치 위꼬리로 장기선을 {len(hits)}번이나 훑었어요. 세력이 위에 있는 매물을 정리하면서 물량을 모으는 매집 흔적입니다. "
               f"두 선도 모여 있어서, 나중에 대량 거래로 한 번에 뚫어주면 큰 시세가 나올 수 있는 자리예요. 지금은 매수가 아니라 관심종목에 넣고 "
               f"240·480일선을 20배 이상 거래로 돌파하는 날을 기다리세요.",
               f"훑기 구간 저점({_w(low)}) 깨면 매집 실패로 보고 관심 해제",
               f"목표가 = 바닥 최저가 2배({_w(lo250*2)}). 돌파 후엔 240일선 이탈 시 청산")


def cjj_g(c):
    """매집봉 + 쌍바닥: 신저가 뒤 첫 대량 거래 캔들(매집봉), 오른쪽 바닥이 더 높은 쌍바닥, 오늘 다시 들어 올림."""
    P = PARAMS
    if len(c) < 260:
        return None
    t = c[-1]
    win = c[-250:]
    li = min(range(len(win) - 25), key=lambda j: win[j]["l"])
    if li > len(win) - P["g_min_gap"]:
        return None
    l1 = win[li]["l"]
    after = win[li + 1:-1]
    av = vavg(c, len(win) - li - 1) or 1
    mjb = next((z for z in after if z["v"] >= av * P["g_mjb_vol"]), None)
    if not mjb:
        return None
    l2 = min(z["l"] for z in c[-25:-1])
    if not (l1 * 1.03 <= l2 <= l1 * 1.25):
        return None
    if min(z["l"] for z in c[-25:-1]) > mjb["h"]:
        return None
    m20 = ma(c, 20)
    if not (t["c"] > t["o"] and t["c"] > m20 and t["c"] / l2 - 1 <= 0.15):
        return None
    return _mk("cjj_g", t["c"], l2, l1 * 2,
               [f"1년 최저가 {_w(l1)} ({win[li]['t']})", f"이후 첫 대량 거래 매집봉 {mjb['t']} (거래 {mjb['v']/av:.0f}배)",
                f"오른쪽 바닥 {_w(l2)}이 왼쪽보다 {(l2/l1-1)*100:.0f}% 높음 (쌍바닥)", "오늘 20일선 위로 올라선 양봉"],
               f"신저가를 찍은 뒤 {mjb['t'][5:].replace('-', '월 ')}일 처음으로 대량 거래가 터진 매집봉이 나왔어요. 매집봉이 있어야 매집 종목으로 봅니다. "
               f"그 뒤 다시 눌렸는데 오른쪽 바닥이 왼쪽 바닥보다 높은 쌍바닥을 만들었고, 오늘 20일선 위로 올려줬어요. 좋은 매집의 모양이에요. "
               f"목표가는 바닥 최저가의 2배로 잡고, 잘 된 매집이면 3~4배도 갑니다.",
               f"오른쪽 바닥({_w(l2)}) 깨면 쌍바닥 무효 → 정리",
               f"1차 목표 바닥 2배({_w(l1*2)}). 급등 시 50% 팔고 나머지는 이평선 기준으로 밀고 가기")


def cjj_h(c):
    """계단식 거래량: 바닥권에서 거래량이 단계적으로 커지며 종가도 계속 높아짐 = 세력 진입 신호."""
    P = PARAMS
    if len(c) < 250:
        return None
    t = c[-1]
    n = P["h_steps"]
    seg = c[-n:]
    if not all(seg[j]["v"] > seg[j - 1]["v"] * 1.15 and seg[j]["c"] > seg[j - 1]["c"] for j in range(1, n)):
        return None
    av = vavg(c, n - 1) or 1
    if seg[-1]["v"] < av * P["h_vol_end"] or seg[0]["v"] > av * 3:
        return None
    m240 = ma(c, 240)
    if t["c"] > m240 * 1.05 or t["c"] / c[-n - 1]["c"] - 1 > 0.30:
        return None
    lo = min(z["l"] for z in seg)
    return _mk("cjj_h", t["c"], lo, m240 + (m240 - min(z["l"] for z in c[-250:])),
               [f"{n}일 연속 거래량 계단식 증가 (마지막 날 평소의 {seg[-1]['v']/av:.0f}배)", f"{n}일 연속 종가 상승", "240일선 아래 바닥권"],
               f"바닥권에서 거래량이 하루하루 계단처럼 커지면서 종가도 계속 높아지고 있어요. 세력이 들어오는 신호입니다. "
               f"아직 240일선 아래라 매집 구간이고, 240·480일선을 대량 거래로 뚫는지 지켜볼 자리예요. 5일선 타법으로 5일선 가격에 지정가로 접근할 수 있습니다.",
               f"계단 구간 저점({_w(lo)}) 이탈 시 정리",
               "진폭파동 1차 목표 = 240일선 + (240일선 − 최저가)")


def cjj_i(c):
    """조폭 캔들: 바닥에서 전날 캔들을 통째로 감싸는 대량 거래 양봉."""
    P = PARAMS
    if len(c) < 250:
        return None
    y, t = c[-2], c[-1]
    av = vavg(c) or 1
    if not (t["c"] > t["o"] and t["o"] <= y["l"] * 1.005 and t["c"] >= y["h"] and t["v"] >= av * P["i_vol"]):
        return None
    if t["c"] / y["c"] - 1 < 0.05:
        return None
    m240 = ma(c, 240)
    lo250 = min(z["l"] for z in c[-250:])
    if t["c"] > m240 * 1.1 or t["l"] > lo250 * 1.4:
        return None
    return _mk("cjj_i", t["c"], t["l"], lo250 * 2,
               ["오늘 양봉이 어제 캔들을 통째로 감쌈 (조폭 캔들)", f"거래량 평소의 {t['v']/av:.0f}배", "1년 바닥권, 240일선 근처 아래"],
               f"바닥권에서 어제 캔들을 통째로 감싸버리는 대량 거래 양봉, 조폭 캔들이 나왔어요. 평소의 {t['v']/av:.0f}배 거래가 실렸으니 누군가 작정하고 들어온 거예요. "
               f"다음날 바로 추격하기보다 5일선·10일선 눌림에서 지정가로 잡는 게 초절정 방식입니다.",
               f"조폭 캔들 저점({_w(t['l'])}) 깨면 정리",
               f"목표가 바닥 2배({_w(lo250*2)}). 고점 장대음봉·양아치 캔들 나오면 즉시 매도")


def _law_base(c, end):
    """end 번째 봉(뒤에서부터) 앞쪽의 기준 거래량 봉을 찾아 (뒤에서부터의 번호, 평소 대비 배수)를 준다."""
    P = PARAMS
    lo, hi = end + P["v_rest"], end + P["v_days"]
    if len(c) < hi + 25:
        return None
    i = max(range(end + 1, hi + 1), key=lambda k: c[-k]["v"])   # 가장 큰 거래량 봉이 기준
    x, p, av = c[-i], c[-i - 1], vavg(c, i - 1)
    if i < lo or not av or x["v"] < av * P["v_base_vol"] or x["c"] <= x["o"] or x["c"] / p["c"] - 1 < P["v_base_pct"]:
        return None
    return i, x["v"] / av


def _limit_dot(c, i):
    """점상한가: 거래가 거의 없이 붙어 있어 거래량을 계산할 수 없다."""
    x, p = c[-i], c[-i - 1]
    return x["c"] / p["c"] - 1 >= 0.25 and (x["h"] - x["l"]) / x["c"] < 0.005


def _law_hold(c, base, end):
    """기준 봉 다음부터 end 봉까지 10일선을 지켰는지. 하루 이탈은 다음날 바로 회복하면 봐준다."""
    if any(_limit_dot(c, i) for i in range(end, base + 1)):
        return False
    under = [c[-i]["c"] < ma(c, 10, i - 1) for i in range(base - 1, end - 1, -1)]
    if any(a and b for a, b in zip(under, under[1:])) or under[-1]:
        return False
    return ma(c, 10, end - 1) > ma(c, 10, end + 2)


def _law_done(c, end=1):
    """end 번째 봉에서 거래량 법칙이 완성됐으면 (기준 봉 번호, 배수, 쉰 날수)."""
    P = PARAMS
    got = _law_base(c, end)
    if not got:
        return None
    base, mult = got
    line, t = c[-base]["v"] * P["v_line"], c[-end]
    rest = 0
    while end + 1 + rest < base and c[-(end + 1 + rest)]["v"] < line:
        rest += 1
    if rest < P["v_rest"] - 1 or t["v"] < line or t["c"] <= t["o"] or not _law_hold(c, base, end):
        return None
    return base, mult, rest


def cjj_j(c):
    """거래량 법칙: 기준 대량 거래 → 거래 줄이며 10일선 관리 → 거래량이 중심선을 다시 넘는 양봉."""
    P = PARAMS
    if len(c) < 60:
        return None
    got = _law_done(c)
    if not got:
        return None
    base, mult, rest = got
    t, b, m10 = c[-1], c[-base], ma(c, 10)
    more = sum(1 for e in range(2, 41) if _law_done(c, e))
    hi = max(x["h"] for x in c[-61:-1])
    return _mk("cjj_j", t["c"], m10, hi if hi > t["c"] * 1.05 else t["c"] * 1.18,
               [f"{b['t']} 기준 거래량 (평소의 {mult:.0f}배)", f"이후 {rest}일 동안 거래량이 중심선 아래로 감소",
                f"오늘 거래량이 기준의 {t['v']/b['v']*100:.0f}% (중심선 {P['v_line']*100:.0f}% 통과)", f"10일선({_w(m10)}) 종가 관리"]
               + ([f"최근 40일 안에 법칙 완성이 {more}번 더 있음 (복합 패턴)"] if more else []),
               f"{b['t']}에 큰 거래가 들어온 뒤, 거래를 줄이면서 10일선 위에서 종가를 관리해 줬어요. 오늘 거래량이 다시 중심선을 넘으면서 거래량 법칙이 완성됐습니다. "
               f"거래량을 줄이면서 버티는 게 올리는 것보다 어렵다고 했어요. 다만 내일 갈지 모레 갈지는 아무도 모르니, 10일선 {_w(m10)}을 지키는지만 보세요.",
               f"종가가 10일선({_w(m10)}) 아래로 내려가고 바로 회복하지 못하면 전량 정리",
               "10일선을 지키는 동안 보유, 큰 양봉이 나오면 물량 줄이기 (앞 고점이 가까우면 목표 표시는 +18% 참고값)")


# ---------------- 주마카세 ----------------
def jmk_a(c):
    P = PARAMS
    if len(c) < 60:
        return None
    t = c[-1]
    av = vavg(c)
    m5, m20 = ma(c, 5), ma(c, 20)
    cross_i = None
    for i in range(2, 31):
        a5, a20, b5, b20 = ma(c, 5, i - 1), ma(c, 20, i - 1), ma(c, 5, i), ma(c, 20, i)
        avi = vavg(c, i - 1)
        if a5 and b5 and a5 > a20 and b5 <= b20 and avi and c[-i]["v"] >= P["j_cross_vol"] * avi:
            cross_i = i
            break
    if not cross_i or not av:
        return None
    seg = c[-cross_i:-1]
    near = [x for x in seg if abs(x["l"] / (ma(c, 20, len(c) - c.index(x) - 1) or x["l"]) - 1) <= P["j_touch"]]
    has_down = any(x["c"] < x["o"] for x in near)
    has_up = any(x["c"] > x["o"] for x in near)
    if has_down and has_up and t["v"] >= P["j_today_vol"] * av and t["c"] > m5 and t["c"] > m20:
        prev_hi = max(x["h"] for x in seg)
        return _mk("jmk_a", t["c"], m20, prev_hi,
                   [f"{c[-cross_i]['t']} 거래량 터지며 5일선이 20일선 골든크로스",
                    "이후 20일선 부근에서 음봉 지지 → 양봉 지지",
                    f"오늘 거래량 {t['v']/av:.1f}배 붙으며 5일선·20일선 위로"],
                   "충분히 기간조정·가격조정 받고 털기까지 나온 뒤에, 없던 거래가 터지면서 처음 이평선을 뚫었던 종목입니다. "
                   "이후 20일선까지 눌렸는데 음봉 지지, 양봉 지지로 바닥을 한 번 더 확인해 줬고, "
                   f"오늘 다시 거래가 붙으면서 5일선 위로 올라탔어요. 이 패턴이면 해볼 만합니다. 20일선({_w(m20)}) 깨지면 정리.",
                   "20일선 이탈 시 정리", f"전고점({_w(prev_hi)}) 돌파가 다음 목표")
    return None


def _rising(c, n, back=5):
    a, b = ma(c, n), ma(c, n, back)
    return a and b and a > b


def jmk_b(c):
    """대한광통신 예시: 5·20일선 위 우상향 종목이 5일선에 정확히 밑꼬리 달고 상승턴, 거래는 아직 덜 터짐."""
    P = PARAMS
    if len(c) < 40:
        return None
    t = c[-1]
    m5, m20, av = ma(c, 5), ma(c, 20), vavg(c)
    body = abs(t["c"] - t["o"]) or t["c"] * 0.002
    tail = min(t["o"], t["c"]) - t["l"]
    if (av and m5 > m20 and _rising(c, 20) and abs(t["l"] / m5 - 1) <= P["jb_touch"] and t["c"] > m5
            and tail >= P["jb_tail"] * body and t["c"] >= t["o"] and t["v"] < P["jb_vol_max"] * av):
        prev_hi = max(x["h"] for x in c[-21:-1])
        return _mk("jmk_b", t["c"], t["l"], prev_hi,
                   ["5일선·20일선 위에서 우상향 (20일선 상승 중)", f"오늘 5일선({_w(m5)})에 정확히 밑꼬리 달고 양봉",
                    f"거래량 {t['v']/av:.1f}배 (아직 크게 안 터짐, 준비된 차트)"],
                   f"20일선 위에 있는 종목이 시장보다 강한 종목이고요, 이 종목은 오늘 5일선에 정확하게 밑꼬리 달면서 상승턴 움직임을 보여주고 있어요. "
                   f"아직 거래도 터지지 않았고 차트도 준비된 차트인 만큼, 더 많은 거래가 터지면서 추가 상승이 나오는지 보시면 되겠습니다. "
                   f"5일선 부근에서 잡았다면 들고 가시고, 오늘 저점 {_w(t['l'])} 이탈하면 리스크 관리 후 다시 회복할 때 보면 됩니다.",
                   f"오늘 저점({_w(t['l'])}) 이탈 시 리스크 관리, 가격 회복하면 다시 보기",
                   "거래 터지면서 추가 상승 나오면 수익 실현 관점")
    return None


def jmk_c(c):
    """매드업·3빌리언·TLB 예시: 20일선에 밑꼬리 달며 지지 성공 → 5일선 올라타며 상승."""
    P = PARAMS
    if len(c) < 40:
        return None
    t = c[-1]
    m5, m20 = ma(c, 5), ma(c, 20)
    touch = None
    for i in range(2, P["jc_lookback"] + 2):
        x = c[-i]
        mm = ma(c, 20, i - 1)
        tail = min(x["o"], x["c"]) - x["l"]
        if mm and abs(x["l"] / mm - 1) <= P["jc_touch"] and x["c"] >= mm and tail > 0:
            touch = (x, mm)
            break
    y = c[-2]
    if (touch and _rising(c, 20, 10) and t["c"] > m5 > m20 * 0.995 and y["c"] <= (ma(c, 5, 1) or 0) * 1.01
            and t["c"] > t["o"]):
        x, mm = touch
        prev_hi = max(z["h"] for z in c[-41:-1])
        return _mk("jmk_c", t["c"], m20, prev_hi,
                   [f"{x['t']} 20일선({_w(mm)})에 밑꼬리 달며 지지 성공", "저점 높이며 20일선 타고 우상향",
                    f"오늘 5일선({_w(m5)}) 위로 올라탐"],
                   f"지수가 20일선 지지하고 반등하는 자리에서는 개별 종목도 20일선 지지하고 올라오는 종목들이 많이 나와요. "
                   f"이 종목도 정확하게 20일선에 밑꼬리를 달면서 지지를 시도해 줬고, 지지에 성공하면서 오늘 5일선에 올라타 주는 흐름입니다. "
                   f"전고점 {_w(prev_hi)} 돌파 여부 보시면 되고, 20일선 이탈하면 리스크 관리하고 다시 차트 만들 때 보는 겁니다. 종목과 사랑에 빠지지 마세요.",
                   f"20일선({_w(m20)}) 이탈 시 리스크 관리, 다시 회복할 때 재진입",
                   f"전고점({_w(prev_hi)}) 돌파 시 추세 유지, 거래 크게 터지면 수익 챙기기")
    return None


def jmk_d(c):
    """가온전선·레인보우로보틱스 예시: 충분히 빠진 바닥권에서 음봉 → 단봉(방어) → 음봉 절반 이상 회복하는 양봉."""
    P = PARAMS
    if len(c) < 45:
        return None
    a, b, t = c[-3], c[-2], c[-1]
    hi40 = max(x["h"] for x in c[-43:-3])
    drop = 1 - a["c"] / hi40
    abody = a["o"] - a["c"]
    mid = a["c"] + abody * P["jd_recover"]
    if not (drop >= P["jd_drop"] and a["c"] < a["o"] and abody / a["o"] >= P["jd_big"]
            and abs(b["c"] - b["o"]) / b["o"] <= P["jd_small"] and t["c"] > t["o"] and t["c"] >= mid):
        return None
    av = vavg(c)
    m5, m20, m60 = ma(c, 5), ma(c, 20), ma(c, 60)
    vol_up = av and t["v"] > max(a["v"], b["v"])
    full = t["c"] >= a["o"]
    res = [x for x in (m5, m20, m60) if x and x > t["c"]]
    nxt = min(res) if res else hi40
    reasons = [f"40일 고점 대비 -{drop*100:.0f}% 빠진 바닥권", "음봉 → " + ("양단봉" if b["c"] >= b["o"] else "단봉/도지") + "로 하락 방어",
               f"오늘 양봉이 첫날 음봉 몸통의 {min(1,(t['c']-a['c'])/abody)*100:.0f}% 회복" + (" (완전히 소화)" if full else ""),
               "거래량 늘며 완성" if vol_up else "거래량은 아직 덜 붙음 (확인 필요)"]
    return _mk("jmk_d", t["c"], b["l"], nxt, reasons,
               f"충분히 하락한 바닥권에서 큰 음봉이 나오고, 다음날 단봉으로 누군가 하락을 막아줬어요. 그리고 오늘 양봉이 "
               f"{'첫날 음봉을 완전히 소화해' if full else '첫날 음봉 몸통의 절반 이상을 회복해'} 주면서 샛별형이 완성됐습니다. "
               f"{'거래까지 늘어줬으니 확률이 더 높아요. ' if vol_up else '거래가 더 늘어주는지 꼭 확인하세요. '}"
               f"다만 캔들 하나로 사면 안 되고 시장, 테마 순서로 먼저 확인하시고요. 하락을 막아준 둘째날 저점 {_w(b['l'])} 이탈하면 "
               f"계획이 틀린 거니 일단 대응 후 다시 보는 겁니다.",
               f"하락을 막아준 둘째날 저점({_w(b['l'])}) 이탈 시 리스크 관리. 양전 후 다시 시가 이탈하며 음전해도 대응",
               f"다음 저항선({_w(nxt)}) 돌파 여부 확인. 급등형으로 강하게 오르면 수익 먼저 챙기기")


def _low_hammer(c, i):
    """c[-i]가 저점 역망치인지 검사. (역망치 봉, 거래량 배수, 하락률) 또는 None."""
    P = PARAMS
    if len(c) < 130 + i:
        return None
    x, p = c[-i], c[-i - 1]
    body = abs(x["c"] - x["o"]) or x["c"] * 0.002
    upper = x["h"] - max(x["o"], x["c"])
    hi120 = max(z["h"] for z in c[-i - 120:-i])
    pre = c[-i - 20:-i]
    box = max(z["h"] for z in pre) / min(z["l"] for z in pre) - 1
    av = vavg(c, i - 1)
    if not av:
        return None
    drop = 1 - x["c"] / hi120
    if (drop >= P["je_drop"] and box <= P["je_box"] and upper >= P["je_wick"] * body
            and x["h"] / p["c"] - 1 >= P["je_intraday"] and x["v"] >= P["je_vol"] * av):
        return x, x["v"] / av, drop
    return None


def jmk_e(c):
    """오늘 저점 역망치가 나온 종목: 바로 매수가 아니라 관심종목 등록 신호."""
    h = _low_hammer(c, 1)
    if not h:
        return None
    x, vm, drop = h
    p = c[-2]
    return _mk("jmk_e", x["h"], x["l"], x["h"] * 1.15,
               [f"고점 대비 -{drop*100:.0f}% 충분한 가격조정 + 바닥 횡보", f"장중 +{(x['h']/p['c']-1)*100:.0f}%까지 갔다가 종가 {((x['c']/p['c'])-1)*100:+.0f}% (긴 윗꼬리)",
                f"거래량 평소의 {vm:.0f}배"],
               f"충분히 빠지고 바닥에서 옆으로 기던 종목에 오늘 평소 {vm:.0f}배 거래가 들어오면서 장중 크게 올랐다가 밀려 저점 역망치가 나왔어요. "
               f"아무도 관심 없던 종목에 처음으로 강한 매수세가 들어왔다는 흔적, 잠자던 주식이 깨어나는 신호일 수 있습니다. "
               f"다만 이건 매수 신호가 아니라 관심종목에 넣어두는 첫 번째 신호예요. 역망치 저점 {_w(x['l'])}을 지켜주고, "
               f"고점 {_w(x['h'])}을 다시 돌파하는 흐름이 나오는지 지켜보세요.",
               f"역망치 저점({_w(x['l'])}) 이탈하면 들어온 매수세가 의미 없음 → 관심 해제",
               f"역망치 고점({_w(x['h'])}) 돌파가 진짜 매수 확인 (목표 표시는 +15% 참고값)")


def jmk_f(c):
    """플라즈맵·지니틱스·고려산업 예시: 역망치 저점 지키며 거래 줄여 갭 메움 → 이평선(5·20 수렴)에 밑꼬리 → 더 큰 거래로 급등."""
    P = PARAMS
    t = c[-1]
    for i in range(2, P["jf_days"] + 2):
        h = _low_hammer(c, i)
        if not h:
            continue
        x, vm, drop = h
        after = c[-i + 1:]
        if min(z["l"] for z in after) < x["l"]:
            return None
        m5, m20 = ma(c, 5), ma(c, 20)
        tail = min(t["o"], t["c"]) - t["l"]
        body = abs(t["c"] - t["o"]) or t["c"] * 0.002
        near_ma = min(abs(t["l"] / m5 - 1), abs(t["l"] / m20 - 1)) <= 0.03
        if t["c"] > t["o"] and (t["h"] >= x["h"] or (near_ma and tail >= 0.5 * body)) and t["c"] > max(x["o"], x["c"]):
            broke = t["h"] >= x["h"]
            return _mk("jmk_f", t["c"], x["l"], t["c"] * 1.15,
                       [f"{x['t']} 저점 역망치 (거래량 {vm:.0f}배)", f"이후 역망치 저점({_w(x['l'])}) 한 번도 이탈 안 함",
                        "오늘 역망치 고점 돌파" if broke else "오늘 이평선에 밑꼬리 달고 양봉",
                        f"오늘 거래량 {t['v']/(x['v'] or 1)*100:.0f}% (역망치 날 대비)"],
                       f"{x['t'][5:].replace('-', '월 ')}일 바닥에서 대량 거래와 함께 저점 역망치가 나왔던 종목이에요. 그 뒤로 역망치 저점을 철저히 지켜줬고, "
                       f"오늘 {'역망치 고점까지 돌파해 줬습니다. 처음 들어왔던 매수세가 의미 있는 거래였다는 걸 입증한 거예요' if broke else '이평선에 밑꼬리를 달고 다시 양봉으로 올라와 줬습니다'}. "
                       f"역망치 뒤에 나오는 가장 좋은 흐름이고, 더 많은 거래가 붙어주는지 보시면 됩니다. 역망치 저점 {_w(x['l'])} 이탈하면 의미 없어지니 정리하세요.",
                       f"역망치 저점({_w(x['l'])}) 이탈 시 정리",
                       "더 큰 거래 터지며 급등하면 수익 챙기기 (목표 표시는 +15% 참고값)")
        return None
    return None


def jmk_g(c):
    """미래생명자원·빛과전자 예시: 이미 강한 종목이 하락 출발 → 지켜야 할 자리에서 밑꼬리 → 시가 회복·양전, 5일선 위."""
    P = PARAMS
    if len(c) < 40:
        return None
    t, y = c[-1], c[-2]
    m5, m20 = ma(c, 5), ma(c, 20)
    strong_up = any(c[-i]["c"] / c[-i - 1]["c"] - 1 >= P["jg_strong_pct"] for i in range(2, P["jg_strong_days"] + 2))
    riding = m5 > m20 and _rising(c, 5, 3)
    tail = min(t["o"], t["c"]) - t["l"]
    body = abs(t["c"] - t["o"]) or t["c"] * 0.002
    if ((strong_up or riding) and t["o"] <= y["c"] * (1 - P["jg_gap_down"]) and t["c"] > y["c"] and t["c"] > t["o"]
            and t["c"] > m5 and tail >= 0.3 * body):
        why = "최근 상한가급 급등으로 이미 시장에 신호를 준 종목" if strong_up else "5일선 타며 상승 추세 유지 중"
        return _mk("jmk_g", t["c"], t["l"], max(x["h"] for x in c[-21:-1]),
                   [why, f"오늘 {(t['o']/y['c']-1)*100:.1f}% 하락 출발", f"저점 {_w(t['l'])}에서 밑꼬리 달고 양전 마감 ({(t['c']/y['c']-1)*100:+.1f}%)",
                    f"종가 5일선({_w(m5)}) 위"],
                   f"{why}이에요. 오늘 하락 출발했는데 지켜야 할 자리를 훼손하지 않고, 밑꼬리를 달면서 시가를 회복하고 양전으로 마감했어요. "
                   f"강한 종목이라고 매번 빨간불로 시작하지 않습니다. 오히려 시장이 약할 때는 이렇게 하락 출발 뒤 저점 지키고 시가 회복하는 종목이 더 좋은 기회를 줘요. "
                   f"오늘 저점 {_w(t['l'])} 깨면 손절, 안 깨면 홀딩. 수익 줄 때는 확실하게 챙기세요.",
                   f"오늘 저점({_w(t['l'])}) 깨면 손절, 안 깨면 홀딩",
                   "급등 나오면 일단 수익 챙기기. 이후 거래 급감하며 5일선 갭 메우면 다시 기회")
    return None


def _big_up(c, i, pct):
    return c[-i]["c"] / c[-i - 1]["c"] - 1 >= pct


def jmk_h(c):
    """파세코·위닉스 예시(4번): 테마 장대양봉 후 거래 급감 조정 → 5일선 근처 지지 양봉 = 매수 신호."""
    P = PARAMS
    if len(c) < 40:
        return None
    t, y = c[-1], c[-2]
    k = next((i for i in range(3, P["jh_days"] + 2) if _big_up(c, i, P["jh_surge_pct"])), None)
    if not k:
        return None
    big = c[-k]
    pull = c[-k + 1:-1]
    m5 = ma(c, 5)
    if not pull or max(z["v"] for z in pull) > big["v"] * P["jh_dry"]:
        return None
    if min(z["l"] for z in pull + [t]) < big["o"]:
        return None
    if not (t["c"] > t["o"] and abs(t["l"] / m5 - 1) <= 0.025 and t["c"] >= m5):
        return None
    return _mk("jmk_h", t["c"], min(t["l"], m5 * 0.98), max(z["h"] for z in c[-k:]) * 1.05,
               [f"{big['t']} 장대양봉 {(big['c']/c[-k-1]['c']-1)*100:+.0f}%", f"이후 {len(pull)}일 조정, 거래량이 장대양봉 날의 {max(z['v'] for z in pull)/big['v']*100:.0f}% 이하로 급감",
                "장대양봉 시가 아래로 안 내려옴", f"오늘 5일선({_w(m5)}) 근처에서 지지하고 양봉"],
               f"{big['t'][5:].replace('-', '월 ')}일 장대양봉으로 먼저 신호를 준 종목이에요. 그 뒤 거래량이 확 줄면서 조정이 아주 잘 나와줬고, "
               f"오늘 5일선 근처까지 눌렸다가 지지해 주는 모습입니다. 거래 급감하면서 나오는 조정, 여기가 바로 매수 신호예요. 계속 써먹을 수 있는 형태니 잘 기억해 두세요. "
               f"다만 다음날 갭이 크게 뜨면 시가 지지를 못 할 때 음봉이 나오기 쉬우니, 차라리 갭을 메워주고 올라가는 게 더 안정적입니다.",
               f"5일선 지지 실패(종가 {_w(m5*0.98)} 아래) 시 손절",
               "고점에서 대량 거래 터지면 매도. 분봉 2파에서 거래 안 붙고 고점 낮아지면 무조건 매도")


def jmk_i(c):
    """신풍제약 예시(5번): 털기 후 적삼병 → 거래 급감 도지로 과열·5일선 이격 해소 → 다음날 거래 터지면 급등."""
    P = PARAMS
    if len(c) < 70:
        return None
    t = c[-1]
    three = c[-4:-1]
    if not all(z["c"] > z["o"] for z in three) or three[-1]["c"] / c[-5]["c"] - 1 < P["ji_3up_pct"]:
        return None
    if not all(three[j]["c"] > three[j - 1]["c"] for j in (1, 2)):
        return None
    rng = (t["h"] - t["l"]) or 1
    if abs(t["c"] - t["o"]) > rng * 0.3 or abs(t["c"] / t["o"] - 1) > P["ji_doji_body"]:
        return None
    if t["v"] > max(z["v"] for z in three) * P["ji_dry"]:
        return None
    m5 = ma(c, 5)
    if t["l"] < three[-1]["o"]:
        return None
    av = vavg(c, 4) or 1
    base = c[-70:-5]
    tri = sum(1 for z in base if z["v"] >= av * 3 and z["c"] > z["o"])
    shake = min(z["l"] for z in c[-25:-4]) <= min(z["l"] for z in c[-70:-25])
    rs = ["적삼병: 3일 연속 양봉 " + f"{(three[-1]['c']/c[-5]['c']-1)*100:+.0f}%", f"오늘 도지 캔들 (거래량 적삼병 최대치의 {t['v']/max(z['v'] for z in three)*100:.0f}%)",
          f"5일선({_w(m5)})과 이격 메우는 중"]
    if tri >= 2:
        rs.append(f"앞 횡보 구간 대량 양봉 {tri}번 (삼각산 = 에너지 저장소)")
    if shake:
        rs.append("적삼병 직전 최저가 털기 구간")
    return _mk("jmk_i", t["c"], min(t["l"], three[-1]["o"]), t["c"] * 1.2, rs,
               f"3일 연속 양봉 적삼병이 크게 나와줬고, 오늘은 거래가 급감하면서 하루 종일 한 가격대에서 꼼짝 안 하는 도지 캔들이 나왔어요. "
               f"주포가 가격을 관리하고 있다는 뜻이고, 과열도 식히고 5일선과 벌어진 간격도 메워주는 역할입니다. 오늘 영상에서 가장 중요한 캔들이라고 했던 그 형태예요. "
               f"{'앞쪽 횡보 구간에 대량 양봉 삼각산까지 있으니 더 강하게 오를 수 있는 자리입니다. ' if tri >= 2 else ''}"
               f"다음날 거래가 터지면 상승, 안 터지면 하루 정도 더 조정 받는 경우가 많아요. 시간외 단일가 상승이 나오면 더 좋습니다.",
               f"적삼병 마지막 양봉 시가({_w(three[-1]['o'])}) 이탈 시 손절",
               "거래 터지며 급등 나오면 수익 챙기기. 이미 급등 나온 뒤에는 신규 진입 금지")


def jmk_j(c):
    """네이처셀·엑셀세라퓨틱스 예시(6번): 지수 급락일 음봉 → 양봉으로 막고 → 양봉이 음봉 몸통 넘어섬, 거래는 아직 덜 터짐."""
    P = PARAMS
    if len(c) < 30:
        return None
    a, b, t = c[-3], c[-2], c[-1]
    if not (a["c"] / a["o"] - 1 <= -P["jj_bear"] and b["c"] > b["o"] and b["l"] >= a["l"] * 0.99
            and t["c"] > t["o"] and t["c"] > a["o"]):
        return None
    av = vavg(c) or 1
    if t["v"] > av * P["jj_vol_max"]:
        return None
    if t["c"] / b["c"] - 1 > 0.08:
        return None
    return _mk("jmk_j", t["c"], min(a["l"], b["l"]), t["c"] * 1.2,
               [f"{a['t']} 장대음봉 {(a['c']/a['o']-1)*100:.0f}% (털기)", f"{b['t']} 양봉으로 막아줌", f"오늘 양봉이 음봉 시가({_w(a['o'])}) 넘어섬",
                f"거래량 평소의 {t['v']/av:.1f}배 (아직 안 터짐)"],
               f"시장이 빠질 때 음봉 나오고, 다음날 양봉으로 막아주고, 오늘 양봉이 그 음봉을 넘어섰어요. 지수보다 강하게 움직인 종목의 전형적인 모양입니다. "
               f"아직 거래가 안 터져서 상승폭이 모자란 건데, 일단 자리는 만들어 놓은 거예요. 음봉을 못 넘은 종목보다 좋은 조건이고, 거래만 터지면 충분히 급등이 가능한 자리입니다. "
               f"단, 내일 종합지수가 다시 급락하지 않는지 먼저 보세요.",
               f"음봉·양봉 저점({_w(min(a['l'], b['l']))}) 깨면 손절",
               "거래 터지며 급등 시 분할 익절. 리스크 있는 종목은 감당할 금액만")


def jmk_k(c):
    """서산 예시(7번): 연속 상한가 대장주 → 충분한 조정 → 20일선 이탈 후 재지지(음봉지지·양봉지지) → 강한 반등 한 번."""
    P = PARAMS
    if len(c) < 80:
        return None
    t = c[-1]
    ups = [i for i in range(10, 61) if _big_up(c, i, 0.25)]
    if len(ups) < P["jk_limit_ups"]:
        return None
    peak = max(z["h"] for z in c[-61:-5])
    low = min(z["l"] for z in c[-10:])
    if low / peak - 1 > -P["jk_drop"]:
        return None
    m20 = ma(c, 20)
    broke = any(c[-i]["c"] < ma(c, 20, i - 1) for i in range(2, 11))
    if not (broke and t["c"] >= m20 and t["l"] <= m20 * 1.03 and t["c"] >= t["o"] * 0.995):
        return None
    return _mk("jmk_k", t["c"], low, peak * 0.85,
               [f"최근 3개월 상한가급 급등 {len(ups)}번 (대장주)", f"고점 대비 -{(1-low/peak)*100:.0f}% 충분한 조정",
                "20일선 한 번 이탈 후 다시 지지", "음봉·양봉으로 자리 지키는 중"],
               f"상한가를 여러 번 기록하며 테마를 이끌었던 대장주예요. 이렇게 강했던 종목은 한 번에 다 팔 수가 없기 때문에, 충분히 빠진 뒤 어디선가 지지해 주면 "
               f"최소 한 번은 강한 반등을 주는 경우가 많습니다. 20일선에서 지지하는 척하다 한 번 더 이탈해 개미를 털고, 오늘 다시 20일선 위로 지지해 주는 모습이에요. "
               f"단, 아무 급락주나가 아니라 테마 중심이었고 재료가 아직 살아 있는지 꼭 같이 보세요.",
               f"최근 저점({_w(low)}) 이탈 시 손절",
               "급등 나오면 욕심 부리지 말고 수익 지키기 관점. 잘 파는 게 더 중요")


def jmk_l(c):
    """아주IB투자·미래에셋벤처투자 예시(8번): 바닥권 첫 거래 급등(+20%) → 거래 줄이며 조정, 저점 안 낮춤, 이평선 이격 해소 → 거래만 오면 뜰 자리."""
    P = PARAMS
    if len(c) < 130:
        return None
    t = c[-1]
    k = next((i for i in range(3, P["jl_days"] + 2) if _big_up(c, i, P["jl_surge_pct"])), None)
    if not k:
        return None
    big = c[-k]
    prior = c[-k - 120:-k]
    if min(z["l"] for z in prior[-40:]) > max(z["h"] for z in prior) * (1 - P["jl_prior_drop"]):
        return None
    av = vavg(c, k - 1) or 1
    if big["v"] < av * 5:
        return None
    pull = c[-k + 1:]
    if max(z["v"] for z in pull[1:] or pull) > big["v"] * 0.5:
        return None
    if min(z["l"] for z in pull) < big["o"]:
        return None
    m5, m20 = ma(c, 5), ma(c, 20)
    if abs(t["c"] / m5 - 1) > 0.04:
        return None
    return _mk("jmk_l", t["c"], big["o"], big["h"] * 1.1,
               [f"충분한 가격·기간 조정 후 {big['t']} 바닥권 첫 급등 {(big['c']/c[-k-1]['c']-1)*100:+.0f}% (거래 {big['v']/av:.0f}배)",
                "이후 거래량 크게 줄이며 주가 유지", "저점 안 낮추고 급등 시가 위 유지", f"5일선({_w(m5)}) 이격 해소"],
               f"충분히 빠지고 오래 쉬던 종목에 그동안 없던 거래가 들어오면서 {big['t'][5:].replace('-', '월 ')}일 첫 급등이 나왔어요. 나 이제 갈 거다라고 시장에 사인을 보낸 거죠. "
               f"그 뒤 조정에서 거래량을 크게 줄이면서 주가를 유지했고, 저점도 더 낮추지 않고 이평선과의 갭도 충분히 줄였습니다. 다시 거래만 들어오면 떠줄 수 있는 자리예요. "
               f"같은 테마 종목이 같은 차트를 만들고 있다면 어느 쪽에 거래가 먼저 붙는지 비교해 보세요.",
               f"첫 급등 시가({_w(big['o'])}) 이탈 = 시나리오 이탈 → 손절",
               "급등 나오면 수익 챙기며 보기. 시나리오 밖으로 나가면 무조건 리스크 관리")


def jmk_m(c):
    """SK이터닉스 예시(9번): 하락 후 박스권에서 저점 높이며 이평선 수렴 → 지지 후 상승턴, 거래 조금씩 증가."""
    P = PARAMS
    if len(c) < 90:
        return None
    t = c[-1]
    l1, l2, l3 = (min(z["l"] for z in c[-10 * k - 1:-10 * (k - 1) - 1 or None]) for k in (1, 2, 3))
    if not (l1 > l2 > l3):
        return None
    m5, m20, m60 = ma(c, 5), ma(c, 20), ma(c, 60)
    if max(m5, m20, m60) / min(m5, m20, m60) - 1 > P["jm_squeeze"]:
        return None
    box = c[-31:-1]
    if max(z["h"] for z in box) / min(z["l"] for z in box) - 1 > P["jm_box"]:
        return None
    av = vavg(c) or 1
    if not (t["c"] > t["o"] and t["c"] > max(m5, m20, m60) and P["jm_vol_lo"] <= t["v"] / av <= P["jm_vol_hi"]):
        return None
    return _mk("jmk_m", t["c"], min(m20, m60) * 0.98, max(z["h"] for z in c[-121:-1]),
               ["박스권에서 저점을 계속 높임 (최근 30일 저점 3단 상승)", f"5·20·60일선이 {(max(m5,m20,m60)/min(m5,m20,m60)-1)*100:.1f}% 안으로 수렴",
                "오늘 지지 후 모든 이평선 위로 상승턴", f"거래량 평소의 {t['v']/av:.1f}배 (조금씩 늘기 시작)"],
               "하락 뒤 박스권에서 오르락내리락하는데, 거래가 계속 붙으면서 저점을 하나씩 높여왔어요. 저점을 높이다 보니 이평선이 자연스럽게 한곳으로 모였고, "
               "오늘 지지 후 상승턴하면서 거래가 조금씩 늘기 시작했습니다. 일봉이 합격된 자리라 거래만 터지는지 보면 되는 종목이에요. "
               "이런 종목이 5일선을 타기 시작하면 5일선에 붙을 때 사고, 5일선에서 멀어지면 파는 전략으로 끌고 갈 수 있습니다.",
               f"이평선 수렴 자리({_w(min(m20, m60))}) 아래로 이탈 시 손절",
               "5일선 타는 동안 홀딩. 고점에서 대량 거래·매물대 도달·고점 피뢰침 나오면 수익 실현")


def jmk_n(c):
    """로보스타 예시(10번): 저점 상승턴 후 60·120일선 매물대 돌파 → 눌림에서 돌파한 가격대 지지 확인 = 신규 진입 자리."""
    P = PARAMS
    if len(c) < 140:
        return None
    t = c[-1]
    for i in range(2, P["jn_days"] + 2):
        lvl = max(ma(c, 60, i - 1), ma(c, 120, i - 1))
        pv = max(ma(c, 60, i), ma(c, 120, i))
        x, px = c[-i], c[-i - 1]
        if not (px["c"] < pv and x["c"] > lvl):
            continue
        av = vavg(c, i - 1) or 1
        if x["v"] < av * P["jn_vol"]:
            return None
        after = c[-i + 1:]
        if any(z["c"] < lvl * 0.97 for z in after):
            return None
        if not (t["l"] <= lvl * 1.03 and t["c"] >= lvl and t["c"] >= t["o"] and t["v"] < x["v"]):
            return None
        return _mk("jmk_n", t["c"], lvl * 0.97, max(z["h"] for z in c[-i:]) * 1.1,
                   [f"{x['t']} 60·120일선 매물대 돌파 (거래 {x['v']/av:.1f}배)", f"돌파 가격대({_w(lvl)}) 위에서 눌림",
                    "오늘 돌파 자리 지지 확인 + 거래 감소", "저점부터 상승턴한 추세 유지"],
                   f"바닥에서 상승턴한 뒤 {x['t'][5:].replace('-', '월 ')}일 거래와 함께 60·120일선 매물대를 돌파했어요. 그 뒤 주가를 눌러주면서, 오늘 돌파했던 가격대가 "
                   f"이제 지지대 역할을 해주는 걸 확인했습니다. 저점에서 못 잡았다면 급등할 때 따라가지 말고, 바로 이렇게 눌림에서 지지 확인 후 노리는 자리예요. "
                   f"다만 저점 진입이 아니니 오르면 오르는 대로, 내리면 내리는 대로 더 빠르게 대응해야 합니다.",
                   f"돌파 가격대({_w(lvl)}) 종가 이탈 시 손절",
                   "앞 고점 매물대 근처에서는 대량 거래가 터져야 소화. 고점 긴 윗꼬리 반복되면 매도")
    return None


def jmk_o(c):
    """엔젤로보틱스·시매스 예시(12번 상한가 법칙): 급락장에도 지켜낸 상한가 → 다음날 거래 급감하며 주가 유지 = 조정, 다시 거래 붙으면 2차 상승."""
    P = PARAMS
    if len(c) < 30:
        return None
    t = c[-1]
    for k in range(2, P["jo_days"] + 2):
        x = c[-k]
        if not _big_up(c, k, 0.25) or x["h"] / x["c"] - 1 > 0.02:
            continue
        after = c[-k + 1:]
        if max(z["v"] for z in after) > x["v"] * P["jo_dry"]:
            return None
        if min(z["c"] for z in after) < x["c"] * (1 - P["jo_hold"]):
            return None
        return _mk("jmk_o", t["c"], x["o"] if x["o"] > x["c"] * 0.8 else x["c"] * 0.9, x["c"] * 1.25,
                   [f"{x['t']} 상한가 마감 (+{(x['c']/c[-k-1]['c']-1)*100:.0f}%, 끝까지 지킴)", f"이후 {len(after)}일 거래량 상한가 날의 {max(z['v'] for z in after)/x['v']*100:.0f}% 이하로 급감",
                    f"상한가 종가({_w(x['c'])}) 근처에서 주가 유지"],
                   f"{x['t'][5:].replace('-', '월 ')}일 상한가를 잡고 끝까지 지켜낸 종목이에요. 그 뒤 거래가 급감하면서 주가를 지켜주고 있으니, 털리는 게 아니라 조정으로 판단할 수 있습니다. "
                   f"상한가 종목은 모아두고 관리하라고 했던 이유가 이거예요. 이 자리를 지키면서 거래가 다시 급증하면 위로 강한 2차 상승이 나올 수 있으니 관심종목으로 보세요. "
                   f"갭 메워줄 때 바로 갈 수도 있고, 하루 정도 쉬고 갈 수도 있어요.",
                   f"상한가 종가에서 {P['jo_hold']*100:.0f}% 넘게 흘러내리면 관점 버림",
                   "거래 터지며 급등 시: 상한가 날 거래량에 버금가거나 더 크면 일단 수익 챙기기")
    return None


def jmk_p(c):
    """코스피·CP시스템 예시(12번): 음봉 여러 개를 단 하루 강한 양봉으로 소화 = 힘이 응축됐다 터진 트리거."""
    P = PARAMS
    if len(c) < 30:
        return None
    t = c[-1]
    bears = c[-1 - P["jp_bears"]:-1]
    if not all(z["c"] < z["o"] for z in bears):
        return None
    if not (t["c"] > t["o"] and t["c"] >= bears[0]["o"] and t["c"] / c[-2]["c"] - 1 >= P["jp_min_up"]):
        return None
    av = vavg(c) or 1
    if t["v"] < av * P["jp_vol"]:
        return None
    lo = min(z["l"] for z in bears + [t])
    half = t["o"] + (t["c"] - t["o"]) / 2
    return _mk("jmk_p", t["c"], half, max(z["h"] for z in c[-41:-1]),
               [f"직전 {len(bears)}일 연속 음봉", f"오늘 양봉이 {len(bears)}일 음봉을 한 번에 소화 (첫 음봉 시가 {_w(bears[0]['o'])} 위 마감)",
                f"거래량 평소의 {t['v']/av:.1f}배"],
               f"{len(bears)}일 동안 음봉이 이어졌는데, 오늘 단 하루 강한 양봉으로 그 음봉들을 다 소화해 줬어요. 그만큼 힘이 응축됐다가 터졌다는 뜻이고, "
               f"장전된 총알이 남아 있을 가능성이 크다고 볼 수 있습니다. 다음날 갭 크게 뜨면 따라가지 말고, 눌림이나 하락 출발 때 기회를 보세요. "
               f"오늘 양봉의 절반 이상을 힘없이 반납하면 의미가 없어집니다.",
               f"오늘 양봉 절반({_w(half)}) 아래로 힘없이 밀리면 손절",
               "앞 고점 매물대 근처에선 수익 챙기기. 갭 크게 뜬 날 추격 금지")


def jmk_q(c):
    """빛과전자·마키나락스 예시(13번): 지수 하락에도 전저점 안 깨고 5일선 턴 → 캔들이 이평선 위로 올라탐 = 다음 상승 준비."""
    P = PARAMS
    if len(c) < 60:
        return None
    t = c[-1]
    l_old = min(z["l"] for z in c[-45:-15])
    l_new = min(z["l"] for z in c[-15:-1])
    if l_new < l_old:
        return None
    m5, m5y, m5yy = ma(c, 5), ma(c, 5, 1), ma(c, 5, 2)
    if not (m5 > m5y and m5y <= m5yy * 1.002):
        return None
    m10, m20 = ma(c, 10), ma(c, 20)
    if not (t["c"] > t["o"] and t["c"] > max(m5, m10, m20)):
        return None
    if max(z["h"] for z in c[-60:-15]) / l_new - 1 < P["jq_drop"]:
        return None
    av = vavg(c) or 1
    if t["v"] < av * P["jq_vol"]:
        return None
    return _mk("jmk_q", t["c"], l_new, max(z["h"] for z in c[-60:-1]),
               [f"최근 저점({_w(l_new)})이 전저점({_w(l_old)}) 안 깸", "5일선 하락→상승 턴", "캔들이 5·10·20일선 위로 올라탐",
                f"거래량 평소의 {t['v']/av:.1f}배"],
               f"충분히 조정받은 종목이 시장이 빠질 때도 전저점을 깨지 않고 버텨줬어요. 오늘 5일선을 턴시키면서 캔들이 이평선 위로 올라타는 흐름이 나왔습니다. "
               f"지수보다 강한 흐름이고, 이렇게 완전히 올라타 주는 걸 확인하고 관점을 잡는 자리예요. 테마 재료가 살아 있다면 다음 거래 붙을 때 크게 갈 수 있습니다. "
               f"단, 하루 거래가 몇만 주밖에 안 되는 종목은 차트가 예뻐도 원칙대로 안 움직이니 거르세요.",
               f"전저점({_w(l_new)}) 이탈 시 손절",
               "60·120일선 도전 자리에서 돌파·지지 확인. 막히면 수익 챙기기")


def jmk_r(c):
    """레몬헬스케어 예시(14번): 20일선 저항에 두 번 막혀도 저점 안 깨고 5일선 탐 → 이평선 수렴 자리에서 세 번째 도전에 돌파."""
    P = PARAMS
    if len(c) < 40:
        return None
    t = c[-1]
    fails = [i for i in range(2, 12) if c[-i]["h"] >= ma(c, 20, i - 1) and c[-i]["c"] < ma(c, 20, i - 1)]
    if len(fails) < 2:
        return None
    if min(z["l"] for z in c[-11:-1]) < min(z["l"] for z in c[-21:-11]):
        return None
    m5, m20 = ma(c, 5), ma(c, 20)
    av = vavg(c) or 1
    if not (t["c"] > m20 and t["c"] > t["o"] and t["c"] > m5 and t["v"] >= av * P["jr_vol"]):
        return None
    if abs(m5 / m20 - 1) > P["jr_squeeze"]:
        return None
    return _mk("jmk_r", t["c"], m20 * 0.98, max(z["h"] for z in c[-61:-1]),
               [f"최근 20일선 돌파 시도 {len(fails)}번 실패 (윗꼬리)", "그동안 저점 안 깨고 5일선 타며 추세 유지", "5·20일선 수렴 구간",
                f"오늘 20일선 돌파 + 거래량 평소의 {t['v']/av:.1f}배"],
               f"20일선 돌파를 {len(fails)}번 시도했다가 막혔는데, 그동안 저점은 무너지지 않았고 5일선을 타며 추세를 지켜줬어요. 이평선이 모인 자리에서 "
               f"오늘 세 번째 도전에 마침내 저항선을 뚫어줬습니다. 세 번째는 뚫든 막히든 결정이 나는 자리인데, 뚫어줬으니 탄력이 붙을 수 있어요. "
               f"이제 20일선이 지지선 역할을 해주는지 보세요. 앞쪽 매물대가 있으면 장중에 많이 흔들 수 있습니다.",
               f"20일선({_w(m20)}) 다시 아래로 흘러내리면 손절",
               "거래 계속 붙으면 홀딩, 거래 끊기면 하루 이틀 쉼. 매물대 근처에선 분할 익절")


DAILY_RULES = [cjj_a, cjj_b, cjj_c, cjj_d, cjj_e, cjj_f, cjj_g, cjj_h, cjj_i, cjj_j, jmk_a, jmk_b, jmk_c, jmk_d, jmk_e, jmk_f, jmk_g, jmk_h, jmk_i, jmk_j, jmk_k, jmk_l, jmk_m, jmk_n, jmk_o, jmk_p, jmk_q, jmk_r]


def run_daily(candles):
    out = []
    for r in DAILY_RULES:
        try:
            s = r(candles)
        except (ZeroDivisionError, ValueError, KeyError, TypeError):
            s = None
        if s:
            out.append(s)
    return out
