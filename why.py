"""종목 이름을 주면, 우리 규칙이 그 종목을 왜 골랐는지 또는 왜 뺐는지 보여준다.

서버에서:  python why.py 비에이치아이 쿠콘 ...
저장된 일봉만 읽는다(서버는 그대로 돌아간다). 유튜버가 본 종목과 우리 목록의 차이를 맞춰 볼 때 쓴다.
"""
from __future__ import annotations
import asyncio, difflib, os, sys

import daily, flows, market, morning, pre_rules, rules, themes, trade
from toss import Toss

DAYS = 5            # 최근 며칠을 하루씩 되감아 볼지
RANK = {"r5": "5일 상승률", "r20": "20일 상승률", "amt": "거래대금", "x": "거래 배수", "big": "20일 최대 상승"}


def env():
    """서비스는 systemd 가 .env 를 넣어 주지만, 직접 실행할 때는 없어서 읽어 둔다."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"), encoding="utf-8") as f:
            for line in f:
                k, eq, v = line.strip().partition("=")
                if eq and not k.startswith("#"):
                    os.environ.setdefault(k.strip(), v.strip().strip("\"'"))
    except OSError:
        pass


async def get_names():
    toss = Toss(os.environ["TOSS_CLIENT_ID"], os.environ["TOSS_CLIENT_SECRET"])
    try:
        out = {}
        for m in ("KOSPI", "KOSDAQ"):
            for s in await toss.all_stocks(m):
                out[s["symbol"]], market.markets[s["symbol"]] = s["name"], m
        return out
    finally:
        await toss.http.aclose()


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


def main(asked, names):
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
        f = feats(c)
        rank = " ".join(f"{n} {sum(v > f[k] for v in board[k]) + 1}위" for k, n in RANK.items() if f[k] is not None)
        print(f"# {name}{' (대형주)' if sym in market.large else ''} {len(c)}일치 | {rank}", shape(sym, c), *explain(sym, name, c), sep="\n")


if __name__ == "__main__":
    env()
    if not os.path.exists(daily.PATH):
        sys.exit("아직 종목을 다 받지 못했어요. 시장 탭의 진행률이 끝난 뒤 다시 실행해 주세요.")
    main(sys.argv[1:], asyncio.run(get_names()))
