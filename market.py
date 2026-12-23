"""오늘의 시장: 테마 순위, 월별 달력, 상승·하락 종목 수, 개인·외국인·기관 수급.

테마 순위는 '평소 대비 몇 배'로 매긴다. 거래대금 크기로 매기면 삼성전자·SK하이닉스가 있는 반도체가 늘 1등이라서다.
- 거래대금은 종가 x 거래량으로 어림한 값이다. 오늘과 과거를 같은 방법으로 세야 배수가 맞는다.
- 지난 날의 테마는 '지금의' 테마 구성으로 다시 계산한다. 한 번 계산한 날은 저장해 두고 바꾸지 않는다.
- 여기서 정한 숫자는 모두 [추정]이다.
"""
from __future__ import annotations
import asyncio, datetime as dt, json, os
from bisect import bisect_left
from statistics import median

import daily, themes
from daily import KST

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "market.json")
BIG = {"005930": "삼성전자", "000660": "SK하이닉스"}   # 너무 커서 테마 합계를 덮는다. 따로 보여준다
PARAMS = {
    "floor": 50_000_000_000,        # 하루 500억이 안 되는 테마는 뺀다
    "members": 4,                   # 거래된 종목이 4개는 있어야 테마로 본다
    "same": 0.5,                    # 거래대금의 절반 넘게 겹치면 같은 테마로 보고 하나만 남긴다
    "leader": 0.05,                 # 대장주는 테마 거래대금의 5% 이상을 차지한 종목 중 가장 많이 오른 종목
    "strong": 0.55, "weak": 0.45,   # 오른 종목 비율
    "back": 66, "keep": 400,        # 처음 켤 때 되돌아볼 거래일 수, 보관할 날 수
}
# 장중에 '평소 하루'와 견주려면 그 시각까지 보통 얼마나 거래되는지가 필요하다. 어림한 값이다.
PACE = ((540, .02), (550, .12), (570, .22), (600, .33), (660, .47), (720, .57), (780, .65), (840, .75), (900, .88), (930, 1.0))

data = {"days": {}, "flow": {"date": "", "KOSPI": [], "KOSDAQ": []}, "idx": {"KOSPI": {}, "KOSDAQ": {}},
        "nets": {"KOSPI": [], "KOSDAQ": []}}       # nets: 최근 20일의 하루치 순매수, 오래된 날부터
markets: dict[str, str] = {}        # 종목 -> KOSPI / KOSDAQ
names: dict[str, str] = {}
large: set[str] = set()            # 대형주: 코스피 시가총액 1~100위 (거래소의 대형주 기준). 매매 목록에서 맨 뒤로 미룬다
state = {"at": None, "error": None, "key": None}


def save_names(got):
    """점검 도구(why.py)가 쓸 이름표. 토스는 접속 열쇠를 새로 받으면 앞의 것을 끊어서, 도구가 따로 접속하면 서버와 부딪힌다."""
    path = os.path.join(os.path.dirname(PATH), "names.json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump({s: [n, markets.get(s)] for s, n in got.items()}, f, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def load_names():
    with open(os.path.join(os.path.dirname(PATH), "names.json"), encoding="utf-8") as f:
        got = json.load(f)
    markets.update({s: m for s, (_, m) in got.items()})
    return {s: n for s, (n, _) in got.items()}


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            data.update(json.load(f))
    except (OSError, ValueError):
        pass


def save():
    for d in sorted(data["days"])[:-PARAMS["keep"]]:
        del data["days"][d]
    with open(PATH + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(PATH + ".tmp", PATH)


def pace(now, day):
    """now 까지 보통 하루 거래의 몇 할이 끝났는가. 지난 날이면 1."""
    if day != now.date().isoformat():
        return 1.0
    m, last = now.hour * 60 + now.minute, PACE[0]
    if m <= last[0]:
        return last[1]
    for p in PACE[1:]:
        if m < p[0]:
            return last[1] + (p[1] - last[1]) * (m - last[0]) / (p[0] - last[0])
        last = p
    return 1.0


def rows_at(day):
    """{종목: (거래대금, 평소 거래대금, 등락률)}. 그날 거래가 없던 종목은 빠진다."""
    o, out = dt.date.fromisoformat(day).toordinal(), {}
    for sym, b in list(daily.data.items()):
        i = bisect_left(b.d, o)
        if i < 1 or i >= len(b.d) or b.d[i] != o or not b.c[i - 1]:
            continue
        out[sym] = (b.c[i] * b.v[i], daily.usual(b, i), b.c[i] / b.c[i - 1] - 1)
    return out


def table(rows, part=1.0):
    """테마 순위 5개. 절반 넘게 오른 테마를 먼저, 그 안에서 평소 대비 배수가 큰 순서."""
    P, all_ = PARAMS, []
    for s in themes.data["sectors"]:
        if s["depth"] == 0:             # 대분류는 너무 넓다
            continue
        m = [x for x in themes.data["members"].get(s["sectorId"], ()) if x in rows and x not in BIG and rows[x][1]]
        if len(m) < P["members"]:
            continue
        amt, use = sum(rows[x][0] for x in m), sum(rows[x][1] for x in m)
        if amt < P["floor"] * part or not use:
            continue
        up = sum(rows[x][2] > 0 for x in m)
        all_.append({"id": s["sectorId"], "n": s["name"], "m": m, "amt": amt, "x": amt / use / part, "chg": median(rows[x][2] for x in m),
                     "up": up, "cnt": len(m), "ok": up * 2 >= len(m)})
    all_.sort(key=lambda t: (not t["ok"], -t["x"]))
    out = []
    for t in all_:
        mine = set(t["m"])
        if any(sum(rows[x][0] for x in mine & set(o["m"])) > P["same"] * min(t["amt"], o["amt"]) for o in out):
            continue
        out.append(t)
        if len(out) == 5:
            break
    for t in out:
        top = sorted(t.pop("m"), key=lambda x: -rows[x][0])[:10]
        heavy = [x for x in top if rows[x][0] >= t["amt"] * P["leader"]] or top[:1]
        lead = max(heavy, key=lambda x: rows[x][2])
        top.sort(key=lambda x: (x != lead, -rows[x][2]))
        t["st"] = [[x, names.get(x, x), round(rows[x][2], 4), round(rows[x][0]), round(rows[x][0] / rows[x][1] / part, 2)] for x in top]
        t.update(amt=round(t["amt"]), x=round(t["x"], 2), chg=round(t["chg"], 4))
        del t["ok"]
    return out


def mood(br, idx):
    u, d = sum(b[0] for b in br), sum(b[2] for b in br)
    r = u / (u + d) if u + d else .5
    way = sum(x for x in idx if x is not None)
    return "강한 장" if r >= PARAMS["strong"] and way > 0 else "약한 장" if r <= PARAMS["weak"] and way < 0 else "보통 장"


def index_change(m, day):
    d = data["idx"][m]
    prev = max((k for k in d if k < day), default=None)
    return round(d[day] / d[prev] - 1, 5) if day in d and prev else None


def make(day, now):
    part, rows = pace(now, day), rows_at(day)
    br = []
    for m in ("KOSPI", "KOSDAQ"):
        c = [r[2] for s, r in rows.items() if markets.get(s) == m]
        br.append([sum(x > 0 for x in c), sum(x == 0 for x in c), sum(x < 0 for x in c)])
    big = [rows[s] for s in BIG if s in rows and rows[s][1]]
    idx = [index_change(m, day) for m in ("KOSPI", "KOSDAQ")]
    return {"idx": idx, "br": br, "mood": mood(br, idx), "th": table(rows, part),
            "big": [round(sum(r[0] for r in big) / sum(r[1] for r in big) / part, 2), round(sum(r[0] for r in big)), round(sum(r[2] for r in big) / len(big), 4)] if big else None,
            "part": part < 1}


def days_known():
    """최근 거래일들 (YYYY-MM-DD)."""
    return [dt.date.fromordinal(d).isoformat() for d in daily.days()[-PARAMS["back"]:]]


def rebuild(now):
    """최신 날은 늘 다시, 지난 날은 비었거나 장중에 멈춘 값일 때만 계산한다."""
    if not daily.data or not daily.state["at"] or not themes.data["members"]:
        return False                    # 전 종목을 다 받기 전에 계산하면 모자란 값이 달력에 남는다
    known = days_known()
    for day in known:
        old = data["days"].get(day)
        # 지수 값이 없던 날도 다시 채운다
        if day == known[-1] or not old or old["part"] or None in old["idx"]:
            if day in data["idx"]["KOSPI"] or not data["idx"]["KOSPI"] or day == known[-1]:
                data["days"][day] = make(day, now)
    state["at"] = now.isoformat(timespec="seconds")
    return True


def theme_of(sym, day, least=1.3):
    """그날 돈이 몰린(평소의 least 배 이상) 주도 테마에 든 종목이면 (테마, 대장주인가). 순위가 앞선 테마부터 본다."""
    for th in (data["days"].get(day) or {}).get("th", []):
        if th["x"] >= least and sym not in BIG and (sym in themes.data["members"].get(th["id"], ()) or any(s[0] == sym for s in th["st"])):
            return th, bool(th["st"]) and th["st"][0][0] == sym
    return None


def size_up(closes):
    """종가로 시가총액을 매겨 대형주를 다시 정한다. closes: {종목: 종가}"""
    n = themes.data["shares"]
    caps = {s: n[s] * p for s, p in closes.items() if s in n and markets.get(s) == "KOSPI"}
    large.clear()
    large.update(BIG, sorted(caps, key=caps.get, reverse=True)[:100])


def add_flow(market, rec):
    """토스가 주는 건 하루 누적값 하나뿐이라, 바뀔 때마다 모아 하루 흐름을 만든다."""
    f = data["flow"]
    if not rec:
        return
    day, at, net = rec
    if day < f["date"]:
        return
    if day > f["date"]:
        f.update(date=day, KOSPI=[], KOSDAQ=[])
    L, t = f[market], at[11:16]
    if L and L[-1][1:] == net:
        return
    if L and L[-1][0] == t:
        L[-1] = [t, *net]
    else:
        L.append([t, *net])


def thin(L, n=120):
    return L if len(L) <= n else [L[round(i * (len(L) - 1) / (n - 1))] for i in range(n)]


def view(now, live):
    days, last = data["days"], max(data["days"], default=None)
    f = data["flow"]
    return {"at": state["at"], "error": state["error"], "day": last, "live": live and last == now.date().isoformat(),
            "today": now.date().isoformat(), "now": days.get(last),
            "days": {d: [v["th"][0]["n"], v["th"][0]["x"], v["idx"][1]] if v["th"] else ["", 0, v["idx"][1]] for d, v in days.items()},
            "flow": {"date": f["date"], "KOSPI": thin(f["KOSPI"]), "KOSDAQ": thin(f["KOSDAQ"]), "past": data["nets"]},
            "load": {k: daily.state[k] for k in ("busy", "done", "total")}}


async def index_refresh(toss):
    for m in ("KOSPI", "KOSDAQ"):
        d = data["idx"][m]
        d.update(await toss.index_days(m, 200 if len(d) < 100 else 10))
        for k in sorted(d)[:-PARAMS["keep"]]:
            del d[k]


async def loop(toss, ready):
    """1분마다. 장중에는 현재가·거래량으로 오늘 봉을 고치고, 지수와 수급은 저녁까지 받는다."""
    n, saved, idx_at = 0, None, None
    while True:
        now = dt.datetime.now(KST)
        live = now.weekday() < 5 and dt.time(9) <= now.time() < dt.time(15, 31)
        try:
            await ready()
            if not idx_at or now - idx_at > dt.timedelta(hours=1):
                await index_refresh(toss)
                idx_at = now
            if live or n == 0 or (now.weekday() < 5 and dt.time(15, 31) <= now.time() < dt.time(20, 10)):
                for m, (day, p) in (await toss.index_prices()).items():
                    data["idx"][m][day] = p
                for m in ("KOSPI", "KOSDAQ"):
                    recs = await toss.index_flow(m)
                    if recs:
                        add_flow(m, recs[0])
                        data["nets"][m] = [[d, *net] for d, _, net in reversed(recs)]
            if live and daily.data:
                daily.apply_prices(await toss.prices(sorted(daily.data)), now)
                if n % 2 == 0:
                    daily.apply_volumes(await volumes(toss), now)
            if state["key"] != daily.state["ver"] and not daily.state["busy"]:
                key = daily.state["ver"]
                if await asyncio.to_thread(rebuild, now):
                    state["key"] = key
            if n % 10 == 0 or not live and saved != state["key"]:
                saved = state["key"]
                save()
            state["error"] = None
        except Exception as e:          # 한 번 실패해도 다음 1분에 다시 한다
            state["error"] = f"{type(e).__name__}: {e}"
            print("market:", state["error"], flush=True)
        n += 1
        await asyncio.sleep(max(5, 60 - (dt.datetime.now(KST) - now).total_seconds()))


async def volumes(toss):
    """대분류 섹터만 훑으면 전 종목의 오늘 누적 거래량이 나온다."""
    out = {}
    for s in themes.data["sectors"]:
        if s["depth"] == 0:
            for x in await toss.sector_stocks(s["sectorId"]):
                if x.get("volume"):
                    out[x["symbol"]] = float(x["volume"])
    return out
