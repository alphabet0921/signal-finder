"""실전 차트 퀴즈: 실제 종목을 타법이 나왔던 날로 되감아 매수 타점, 손절, 대응을 묻는다."""
from __future__ import annotations
import random

import pre_rules, rules

AFTER = 10          # 신호 뒤 며칠까지 보여줄지
BEFORE = 50
PER_RULE = 6
TAKE = 1.18         # 영상 기준 '당일 +18~20%면 대부분 매도'를 대응 문제의 익절선 상한으로 쓴다

# rule: (매수 타점, 손절 기준)
GUIDE = {
    "cjj_b": ("5일선까지 눌렸을 때 5일선 가격에서", "종가가 5일선 아래면 정리"),
    "cjj_c": ("거래가 줄며 10일선까지 눌렸을 때", "종가가 10일선 아래면 다음날 아침 정리"),
    "cjj_e": ("위꼬리 음봉 뒤 다시 5일선에 닿을 때", "종가가 5일선 아래면 정리"),
    "cjj_g": ("오른쪽 바닥이 더 높은 쌍바닥에서 20일선 위로 올라설 때", "오른쪽 바닥을 깨면 정리"),
    "cjj_j": ("거래가 줄며 10일선을 지키다 거래량이 다시 중심선을 넘을 때", "종가가 10일선 아래로 내려가 회복 못 하면 정리"),
    "jmk_b": ("5일선에 밑꼬리를 달고 양봉으로 지지할 때", "밑꼬리 단 날의 저점을 깨면 정리"),
    "jmk_c": ("20일선 지지 뒤 양봉으로 5일선에 올라탈 때", "20일선을 이탈하면 정리"),
    "jmk_d": ("바닥에서 음봉, 작은 봉 뒤 회복 양봉이 나올 때", "하락을 막아준 둘째 날 저점을 깨면 정리"),
    "jmk_f": ("역망치 저점을 지킨 채 다시 양봉이 나올 때", "역망치 저점을 깨면 정리"),
    "jmk_g": ("하락 출발 뒤 밑꼬리를 달고 양전할 때", "밑꼬리 단 날의 저점을 깨면 정리"),
    "jmk_h": ("장대양봉 뒤 거래가 줄며 5일선에서 지지할 때", "종가로 5일선 지지에 실패하면 정리"),
    "jmk_i": ("양봉 3개 뒤 거래가 급감한 도지에서", "마지막 양봉의 시가를 깨면 정리"),
    "jmk_j": ("큰 음봉을 막고 그 시가까지 넘어선 양봉에서", "음봉과 막은 양봉의 저점을 깨면 정리"),
    "jmk_k": ("강했던 대장주가 20일선을 되찾을 때", "최근 저점을 깨면 정리"),
    "jmk_l": ("바닥 첫 급등 뒤 거래를 줄이며 버틸 때", "첫 급등 날의 시가를 깨면 정리"),
    "jmk_m": ("모인 이평선 위로 거래가 조금 늘며 올라설 때", "이평선이 모인 자리를 이탈하면 정리"),
    "jmk_n": ("60·120일선 돌파 뒤 눌림에서 그 선이 지지될 때", "종가가 돌파한 가격대 아래면 정리"),
    "jmk_o": ("상한가 뒤 거래가 급감하며 그 자리를 지킬 때", "상한가 종가에서 크게 흘러내리면 정리"),
    "jmk_q": ("전저점을 지키고 이평선 위로 올라탈 때", "최근 저점을 깨면 정리"),
    "jmk_r": ("두 번 막힌 20일선을 거래와 함께 넘을 때", "20일선 아래로 다시 흘러내리면 정리"),
    "pre_cjj_g": ("쌍바닥의 오른쪽 바닥을 지키는 동안", "오른쪽 바닥을 깨면 정리"),
    "pre_cjj_j": ("기준 거래 뒤 거래가 마른 채 10일선 위에서 작은 봉으로 쉴 때", "종가가 10일선 아래로 내려가 회복 못 하면 정리"),
    "pre_jmk_a": ("골든크로스 뒤 20일선에서 음봉·양봉 지지가 나왔을 때", "종가가 20일선을 이탈하면 정리"),
    "pre_jmk_c": ("20일선에 밑꼬리를 달고 지지할 때", "20일선을 이탈하면 정리"),
    "pre_jmk_f": ("거래가 줄며 역망치 저점을 지키는 동안", "역망치 저점을 깨면 정리"),
    "pre_jmk_m": ("저점을 높이며 이평선이 모인 자리에서", "이평선이 모인 자리를 이탈하면 정리"),
    "pre_jmk_r": ("20일선 바로 아래에서 저점을 지키는 동안", "최근 저점을 깨면 정리"),
}


def outcome(after, close, stop, target):
    """신호 뒤 봉들에서 첫 사건을 찾는다: (cut|take|hold, 며칠째, 익절선)."""
    take = min(target if target > close * 1.05 else close * TAKE, close * TAKE)
    for j, x in enumerate(after, 1):
        if x["c"] < stop:
            return "cut", j, take
        if x["h"] >= take:
            return "take", j, take
    return "hold", len(after), take


def make(c, back, stock, chart_fn):
    """c 를 back 일 전으로 되감아 노려볼 자리였으면 문제를 만든다."""
    if back < AFTER or len(c) - back < 60:
        return None
    end = len(c) - back
    past, after = c[:end], c[end:end + AFTER]
    t = past[-1]
    sigs = [s for s in pre_rules.run_all(past) if s.rule in GUIDE and s.stop < t["c"] * 0.995]
    if not sigs or pre_rules.stage([s.rule for s in sigs], t["c"] / past[-2]["c"] - 1) != "early":
        return None
    s = random.choice(sigs)
    act, day, take = outcome(after, t["c"], s.stop, s.target)
    if act == "hold":
        day = 5   # 기준 안에서 움직이는 중간에 묻는다
    buy, cut = GUIDE[s.rule]
    return {"rule": s.rule, "name": s.name, "channel": s.channel, "stock": stock, "date": t["t"], "buy": buy, "cut": cut,
            "close": t["c"], "stop": s.stop, "take": round(take), "act": act, "day": day, "after": len(after),
            "ret": after[-1]["c"] / t["c"] - 1, "story": s.story, "chart": chart_fn(c[:end + AFTER], BEFORE + AFTER)}


class Pool:
    """타법마다 PER_RULE 개까지만 모은다."""
    def __init__(self):
        self.by = {}

    def add(self, case):
        if case:
            lst = self.by.setdefault(case["rule"], [])
            if len(lst) < PER_RULE:
                lst.append(case)
            else:
                lst[random.randrange(PER_RULE)] = case

    def pick(self, n):
        ids = random.sample(list(self.by), min(n, len(self.by)))   # 타법이 안 겹치게
        return [random.choice(self.by[k]) for k in ids]

    def __len__(self):
        return sum(map(len, self.by.values()))
