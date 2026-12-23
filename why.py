"""종목 이름을 주면, 우리 규칙이 그 종목을 왜 골랐는지 또는 왜 뺐는지 보여준다.

서버에서:  python why.py 비에이치아이 쿠콘 ...            최근 5일을 하루씩 자세히
         python why.py --at=2026-12-22 비에이치아이 ...  그날 종가 기준으로 짧게
서버가 저장해 둔 파일만 읽고 토스에는 접속하지 않는다. 유튜버가 본 종목과 우리 목록의 차이를 맞춰 볼 때 쓴다.
"""
from __future__ import annotations
import difflib, os, sys, time

import daily, flows, market, morning, pre_rules, rules, themes, trade

DAYS = 5            # 최근 며칠을 하루씩 되감아 볼지
RANK = {"r5": "5일 상승률", "r20": "20일 상승률", "amt": "거래대금", "x": "거래 배수", "big": "20일 최대 상승"}


def wait_names(sec=90):
    """서버가 방금 켜졌으면 이름표를 만들 때까지 기다린다."""
    for i in range(sec):
        try:
            return market.load_names()
        except (OSError, ValueError):
            if not i:
                print("서버가 종목 이름을 받는 중이에요. 잠시만요.", flush=True)
            time.sleep(1)
    sys.exit("서버에서 종목 이름을 못 받았어요. 사이트가 열리는지 확인해 주세요.")


def find(q, names):
    """(종목, 비슷한 이름들). 딱 맞거나, 그 글자로 시작하는 이름이 하나뿐일 때만 고른다."""
    key = lambda s: s.replace(" ", "").upper()
    hit = [s for s, n in names.items() if key(q) in (s, key(n))] or [s for s, n in names.items() if key(n).startswith(key(q))]
    if len(hit) == 1:
        return hit[0], []
    return None, [names[s] for s in hit[:5]] or difflib.get_close_matches(q, names.values(), 5, .4)


def feats(c):
    t, use = c[-1], rules.vavg(c)
    back = lambda n: t["c"] / c[-n - 1]["c"] - 1 if len(c) > n else None
    return {"r5": back(5), "r20": back(20), "amt": t["c"] * t["v"], "x": t["v"] / use if use else None,
            "big": max((c[-i]["c"] / c[-i - 1]["c"] - 1 for i in range(1, min(20, len(c) - 1) + 1)), default=None)}


def explain(sym, name, c):
    """하루하루 어떤 타법에 걸렸고 어느 목록에서 왜 빠졌는지."""
    out = []
    for back in range(min(DAYS, len(c) - 2)):
        d = c[:len(c) - back]
        t, p = d[-1], d[-2]
        sigs = pre_rules.run_all(d)
        night, swing = trade.Build().feed(sym, name, d, sigs)
        i = len(d) - 1
        am = ("상장 60일 미만" if len(d) < 60 else "거래 부족" if not morning.lively(d, i) else "급등 뒤 조용함 아님" if not morning.quiet(d, i) else
              "선·손절 자리 없음" if not morning.levels(d) else "" if morning.pick(d) else "타법 안 맞음")
        out.append(f" {t['t'][5:]} {(t['c'] / p['c'] - 1) * 100:+.1f}% {t['c'] * t['v'] / 1e8:,.0f}억 x{feats(d)['x'] or 0:.1f} [{','.join(s.rule for s in sigs) or '-'}]"
                   f" 종베:{night or 'O'} / 스윙:{swing or 'O'} / 단타:{am or 'O'}")
    return out


def brief(sym, name, c):
    """휴대폰 캡처 한 장에 12종목이 담기게 종목당 세 줄로 줄인 것."""
    f, p = feats(c), lambda x: "-" if x is None else f"{x * 100:+.0f}"
    s, t, i = trade.spark(c, 60), c[-1], len(c) - 1
    ago = next((k for k in range(len(c)) if s and c[-1 - k]["t"] == s[0]["t"]), 0)
    m = {n: rules.ma(c, n) for n in (5, 20, 60)}
    gap = " ".join(f"{n}선{p(t['c'] / v - 1)}" for n, v in m.items() if v)
    sigs = pre_rules.run_all(c)
    night, swing = trade.Build().feed(sym, name, c, sigs)
    dry = t["v"] / max(x["v"] for x in c[-10:])
    day3 = "O" if len(c) >= 60 and morning.pick(c) else "X"
    return [f"{name[:9]} {p(t['c'] / c[-2]['c'] - 1)}% 5일{p(f['r5'])} 20일{p(f['r20'])} 힘{morning.drive(c)[0]:g} 거래{dry * 100:.0f}%",
            f" 고점{p(t['c'] / max(x['h'] for x in c[-60:]) - 1)} {gap} 터짐{f'{ago}일전{p(s[1])}' if s else '없음'}",
            f" {','.join(x.rule for x in sigs) or '타법없음'} 종{night or 'O'}/스{swing or 'O'}/단{day3}"]


def shape(sym, c):
    """그 종목의 생김새 한 줄: 이평선과의 거리, 가장 크게 터진 날, 60일 고점에서 얼마나 내려왔는지."""
    t = c[-1]
    lines = " ".join(f"{n}:{(t['c'] / m - 1) * 100:+.0f}" for n in (5, 10, 20, 60, 112, 224, 448) if (m := rules.ma(c, n)))
    s, cap = trade.spark(c, 60), themes.data["shares"].get(sym)
    fl = flows.data["stocks"].get(sym, {})
    burst = f"{s[0]['t'][5:]} {s[1] * 100:+.0f}% x{s[2]:.0f}" if s else "없음"
    size = f"{cap * t['c'] / 1e8:,.0f}억" if cap else "?"
    return (f" 이평% {lines} | 60일고점 {(t['c'] / max(x['h'] for x in c[-60:]) - 1) * 100:.0f}%"
            f" | 터진날 {burst} | 시총 {size}"
            f" | 외인{flows.streak(fl.get('f'))} 기관{flows.streak(fl.get('i'))}")


def main(asked, names, at=None):
    """at 을 주면 그날 종가까지만 보고 짧게 보여준다."""
    for m in (market, flows, themes):
        m.load()
    want, got = {}, {}
    for q in asked:
        sym, like = find(q, names)
        if sym:
            want[sym] = names[sym]
        else:
            print(f"? {q}: 이름을 못 찾음. 비슷한 이름: {', '.join(like) or '없음'}")
    it = daily.stored()
    print("일봉 받은 시각", next(it), "· 숫자는 종가 기준")
    board, closes = {k: [] for k in RANK}, {}
    for sym, b in it:               # 작은 서버라 전 종목을 한꺼번에 올리지 않는다
        if sym in want:
            got[sym] = b.rows()
        c = b.rows(25)
        if c:
            closes[sym] = c[-1]["c"]
        if len(c) > 2 and sym in names:
            for k, v in feats(c).items():
                if v is not None:
                    board[k].append(v)
    market.size_up(closes)
    for sym, name in want.items():
        c = got.get(sym)
        if not c or len(c) < 3:
            print(f"# {name}: 저장된 일봉이 없음")
            continue
        if at:
            c = [x for x in c if x["t"] <= at]
            print(*brief(sym, name, c) if len(c) > 2 else [f"{name}: {at}에는 자료가 없음"], sep="\n")
            continue
        f = feats(c)
        rank = " ".join(f"{n} {sum(v > f[k] for v in board[k]) + 1}위" for k, n in RANK.items() if f[k] is not None)
        print(f"# {name}{' (대형주)' if sym in market.large else ''} {len(c)}일치 | {rank}", shape(sym, c), *explain(sym, name, c), sep="\n")


if __name__ == "__main__":
    if not os.path.exists(daily.PATH):
        sys.exit("아직 종목을 다 받지 못했어요. 시장 탭의 진행률이 끝난 뒤 다시 실행해 주세요.")
    args = sys.argv[1:]
    at = args.pop(0)[5:] if args and args[0].startswith("--at=") else None
    main(args, wait_names(), at)
