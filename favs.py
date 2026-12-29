"""오늘의 관심종목: 직접 고른 종목들의 움직임과 섹터별 돈 흐름을 한 화면에 모은다."""
from __future__ import annotations
import asyncio, datetime as dt, json, os, random, time
from zoneinfo import ZoneInfo
import httpx

KST = ZoneInfo("Asia/Seoul")
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "favorites.json")
OPEN, CLOSE = dt.time(7, 59), dt.time(20, 1)    # NXT 프리마켓 08:00 ~ 애프터마켓 20:00
FAST, SLOW = 2, 20                               # 현재가 조회 간격(초): 화면을 보고 있을 때 / 아닐 때
MAX_ITEMS = 100
# 거래 터짐: 단타 검색기 v2.7의 1분봉 조건
SURGE_FROM, SURGE_X, SURGE_WON, SURGE_UP = "09:30", 8, 3e8, 0.01

TITLE = "12/29 영상 기준"
# (섹터, 종목명, 다른 표기). 이름 앞의 ?는 자막이 불분명해 추정한 종목
DEFAULT = [(g, *x) for g, rows in {
    "태양광": [("서진시스템",), ("HD현대에너지솔루션", "현대에너지솔루션"), ("한화솔루션",), ("OCI홀딩스",), ("SK이터닉스",)],
    "원전": [("두산에너빌리티",), ("보성파워텍",), ("?SNT에너지",), ("삼미금속",), ("지투파워",)],
    "바이오": [("넥스아이",), ("쓰리빌리언",), ("뉴로핏",), ("씨어스", "씨어스테크놀로지"), ("블루엠텍",), ("아이엠바이오로직스",),
             ("지니너스",), ("지아이이노베이션",), ("?삼천당제약",)],
    "통신·전선": [("대원전선",), ("일진전기",), ("HFR", "에이치에프알")],
    "우주": [("스피어",), ("에이치브이엠", "HVM"), ("나라스페이스테크놀로지", "나라스페이스"), ("AP위성", "에이피위성"), ("미래에셋벤처투자",)],
    "반도체·AI": [("인터엑스",), ("노타",), ("SV인베스트먼트", "에스브이인베스트먼트"), ("HB솔루션", "에이치비솔루션")],
    "로봇": [("빅웨이브로보틱스",), ("로보티즈",), ("씨메스로보틱스", "씨메스"), ("네오오토",), ("?삼현",)],
    "신규·개별": [("데스틴파워",), ("덕산넵코어스",), ("다비오",), ("디티에스", "DTS")],
    "건설": [("금호건설",)],
}.items() for x in rows]

norm = lambda s: "".join(str(s).split()).upper()


def find(names, *tries):
    """종목명이나 코드로 종목코드를 찾는다. 이름이 바뀐 경우를 위해, 그 이름으로 시작하는 종목이 하나뿐이면 그것으로 본다."""
    by = {norm(v): k for k, v in names.items()}
    keys = [norm(t) for t in tries if norm(t)]
    for k in keys:
        if k in names:
            return k
        if k in by:
            return by[k]
    for k in keys:
        like = [s for n, s in by.items() if len(k) >= 2 and n.startswith(k)]
        if len(like) == 1:
            return like[0]
    return None


def minute(t, back=0):
    return (dt.datetime.fromisoformat(t).astimezone(KST) - dt.timedelta(minutes=back)).strftime("%Y-%m-%dT%H:%M")


def group_bars(bars, n):
    """1분봉 -> n분봉. bars의 t는 봉이 시작한 시각(분)이다."""
    out = []
    for x in bars:
        k = f"{x['t'][:14]}{int(x['t'][14:]) // n * n:02d}"
        if out and out[-1]["t"] == k:
            b = out[-1]
            b["h"], b["l"], b["c"], b["v"] = max(b["h"], x["h"]), min(b["l"], x["l"]), x["c"], b["v"] + x["v"]
        else:
            out.append({**x, "t": k})
    return out


def surge(bars):
    """오늘 거래가 터진 마지막 1분봉의 시각. 앞 10분에 빠진 분은 거래 0으로 센다."""
    at = None
    for i, x in enumerate(bars):
        if i == 0 or x["t"][11:] < SURGE_FROM:
            continue
        lo = (dt.datetime.fromisoformat(x["t"]) - dt.timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M")
        avg = sum(b["v"] for b in bars[max(0, i - 10):i] if b["t"] >= lo) / 10
        if avg > 0 and x["v"] >= SURGE_X * avg and x["v"] * x["c"] >= SURGE_WON and x["c"] / bars[i - 1]["c"] - 1 >= SURGE_UP:
            at = x["t"]
    return at


def flow(bars, now):
    """(누적 거래대금, 최근 5분 거래대금, 그 앞 30분의 5분 평균 대비 배수). 9시 전에는 프리마켓, 뒤에는 9시부터만 센다."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    start = f"{day}T{'08:00' if hm < '09:00' else '09:00'}"
    b = [x for x in bars if x["t"] >= start]
    cut = lambda m: (now - dt.timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%M")
    won = lambda lo, hi: sum(x["v"] * x["c"] for x in b if lo <= x["t"] < hi)
    last, base = won(cut(5), "9"), max(cut(35), start)
    mins = (now.replace(tzinfo=None) - dt.timedelta(minutes=5) - dt.datetime.fromisoformat(base)).total_seconds() / 60
    prev = won(base, cut(5))
    return won(start, "9"), last, last / (prev / mins * 5) if mins >= 10 and prev else None


class Favs:
    def __init__(self, names):
        self.names, self.title = names, TITLE
        self.items = []                   # [{g, name, aka, guess}]
        self.px, self.closes, self.bars, self.nxt = {}, {}, {}, {}
        self.at, self.day_at = {}, {}     # 분봉, 일봉을 마지막으로 받은 때
        self.seen, self.price_at, self.error = 0.0, None, None
        self.load()

    # ---------- 목록 ----------
    def load(self):
        try:
            with open(PATH, encoding="utf-8") as f:
                d = json.load(f)
            self.items, self.title = [{k: x[k] for k in ("g", "name", "aka", "guess")} for x in d["items"]], d["title"]
        except (OSError, ValueError, KeyError, TypeError):
            self.items = [{"g": g, "name": n.lstrip("?"), "aka": list(aka), "guess": n[0] == "?"} for g, n, *aka in DEFAULT]

    def save(self):
        with open(PATH + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"title": self.title, "items": self.items}, f, ensure_ascii=False)
        os.replace(PATH + ".tmp", PATH)

    def resolved(self):
        """[(종목코드 또는 None, 항목)], 같은 종목은 한 번만"""
        out, had = [], set()
        for x in self.items:
            s = find(self.names, x["name"], *x["aka"])
            if s is None or s not in had:
                had.add(s)
                out.append((s, x))
        return out

    def symbols(self):
        return [s for s, _ in self.resolved() if s]

    def add(self, text, g):
        """쉼표나 줄바꿈으로 나눈 이름들을 넣는다. 못 찾은 이름을 돌려준다."""
        had, miss = set(self.symbols()), []
        for t in [t.strip() for t in text.replace("\n", ",").split(",")]:
            if not t:
                continue
            s = find(self.names, t)
            if not s or len(self.items) >= MAX_ITEMS:
                miss.append(t)
            elif s not in had:
                had.add(s)
                self.items.append({"g": g or "직접 추가", "name": self.names[s], "aka": [], "guess": False})
        self.save()
        return miss

    def remove(self, key):
        self.items = [x for x in self.items if key not in (x["name"], find(self.names, x["name"], *x["aka"]))]
        self.save()

    # ---------- 시세 ----------
    def put_bars(self, s, m1):
        """토스 1분봉의 시각은 봉이 끝나는 때라 1분 당겨 시작 시각으로 둔다. 마지막 거래일 것만 남긴다."""
        d = self.bars.setdefault(s, {})
        for x in m1:
            d[minute(x["t"], 1)] = {**x, "t": minute(x["t"], 1)}
        if d:
            day = max(d)[:10]
            self.bars[s] = {k: d[k] for k in sorted(d) if k[:10] == day}

    def base(self, s, day):
        """그날의 기준가 = 그 전 거래일 종가"""
        return next((c for t, c in reversed(self.closes.get(s, [])) if t < day), None)

    def row(self, s, x, now):
        bars, (price, ts) = list(self.bars.get(s, {}).values()), self.px.get(s, (None, None))
        if price is None and bars:
            price, ts = bars[-1]["c"], bars[-1]["t"]
        r = {"symbol": s, "stock": self.names[s], "g": x["g"], "guess": x["guess"], "nxt": self.nxt.get(s), "price": price}
        if price is None:
            return r
        day = ts[:10] if ts else (self.closes.get(s) or [[now.strftime("%Y-%m-%d")]])[-1][0]
        base, live = self.base(s, day), day == now.strftime("%Y-%m-%d")
        r.update(day=day, live=live, at=ts and ts[11:16], change=price / base - 1 if base else None)
        bars = [b for b in bars if b["t"][:10] == day]
        if not bars:
            return r
        hi, vol = max(max(b["h"] for b in bars), price), sum(b["v"] for b in bars)
        r.update(high=price / hi - 1, vwap=price / (sum(b["v"] * (b["h"] + b["l"] + b["c"]) / 3 for b in bars) / vol) - 1 if vol else None,
                 surge=(surge(bars) or "")[11:] or None, spark=[b["c"] for b in group_bars(bars, 5)] + [price])
        if live:
            cut = (now - dt.timedelta(minutes=3)).strftime("%Y-%m-%dT%H:%M")
            old = [b for b in bars if b["t"] < cut]
            r["m3"] = price / old[-1]["c"] - 1 if old else None
            r["won"], r["won5"], r["x"] = flow(bars, now)
        else:
            r["won"] = sum(b["v"] * b["c"] for b in bars)
        return r

    def view(self, now=None):
        now, got = now or dt.datetime.now(KST), self.resolved()
        rows = [self.row(s, x, now) for s, x in got if s]
        groups = {}
        for r in rows:
            groups.setdefault(r["g"], []).append(r)
        out = []
        for g, rs in groups.items():
            ch = [r["change"] for r in rs if r.get("change") is not None]
            won5, usual = sum(r.get("won5") or 0 for r in rs), sum(r["won5"] / r["x"] for r in rs if r.get("x"))
            hot = sum(r["won5"] for r in rs if r.get("x"))
            out.append({"g": g, "n": len(rs), "up": sum(c > 0 for c in ch), "change": sum(ch) / len(ch) if ch else None,
                        "won": sum(r.get("won") or 0 for r in rs), "won5": won5, "x": hot / usual if usual else None})
        return {"title": self.title, "price_at": self.price_at, "error": self.error, "rows": rows, "groups": out,
                "missing": [x["name"] for s, x in got if not s] if self.names else []}

    def chart(self, s, n):
        c = group_bars(list(self.bars.get(s, {}).values()), n)
        start = max(0, len(c) - 78)
        cl = [x["c"] for x in c]
        return {"unit": "봉", "d": [[x["t"][11:], x["o"], x["h"], x["l"], x["c"], round(x["v"])] for x in c[start:]],
                "ma": {k: [round(sum(cl[i - k + 1:i + 1]) / k, 1) if i >= k - 1 else None for i in range(start, len(c))] for k in (5, 20, 60)}}


async def prices(toss, f: Favs):
    syms = f.symbols()
    for i in range(0, len(syms), 200):
        for p in await toss.prices(syms[i:i + 200]):
            f.px[p["symbol"]] = (float(p["lastPrice"]), p.get("timestamp"))
    f.price_at = dt.datetime.now(KST).isoformat(timespec="seconds")


async def candles(toss, f: Favs, on):
    """일봉은 날마다 한 번, 1분봉은 처음에 하루치, 그 뒤로는 빠진 만큼만 받는다."""
    today, sem = dt.datetime.now(KST).strftime("%Y-%m-%d"), asyncio.Semaphore(4)

    async def one(s):
        async with sem:
            try:
                if f.day_at.get(s) != today:
                    f.closes[s] = [(x["t"], x["c"]) for x in await toss.daily_candles(s, 5)]
                    f.day_at[s] = today
                t0 = time.time()
                gap = (t0 - f.at.get(s, 0)) / 60
                if on or s not in f.at:
                    f.put_bars(s, await toss.minute_candles(s, int(gap) + 5 if gap < 180 else 720))
                    f.at[s] = t0
            except (httpx.HTTPError, KeyError, ValueError):
                pass                       # 다음 바퀴에 다시 받는다

    syms = f.symbols()
    new = [s for s in syms if s not in f.nxt]
    if new:
        try:
            got = await toss.nxt(new)
            f.nxt.update({s: got.get(s) for s in new})
        except (httpx.HTTPError, KeyError, ValueError, TypeError):
            pass
    await asyncio.gather(*(one(s) for s in syms))


def trading(now=None):
    now = now or dt.datetime.now(KST)
    return now.weekday() < 5 and OPEN <= now.time() <= CLOSE


async def price_loop(toss, f: Favs, ready):
    first = True
    while True:
        busy = time.time() - f.seen < 30
        try:
            await ready()
            if trading() or first or any(s not in f.px for s in f.symbols()):
                await prices(toss, f)
                first = False
            f.error = None
        except Exception as e:             # 한 번 실패해도 계속 돈다
            f.error = f"현재가: {type(e).__name__}"
        await asyncio.sleep((FAST if busy else SLOW // 4) if trading() else SLOW)


async def candle_loop(toss, f: Favs):
    while True:
        try:
            if f.names:
                await candles(toss, f, trading())
        except Exception as e:
            print("favs:", type(e).__name__, e)
        await asyncio.sleep(15 if f.names else 2)


# ---------- 연습용 가짜 데이터 ----------
def mock_fill(f: Favs):
    now = dt.datetime.now(KST)
    end = now if now.strftime("%H:%M") >= "10:00" else now - dt.timedelta(hours=now.hour + 9)
    for i, x in enumerate(f.items):
        s, rnd = f"5{i:05d}", random.Random(i)
        f.names[s] = x["name"]
        p = base = rnd.choice((4200, 9800, 23500, 61000))
        f.closes[s] = [((end - dt.timedelta(days=1)).strftime("%Y-%m-%d"), base)]
        t, m1 = end.replace(hour=9, minute=0, second=0, microsecond=0), []
        while t <= end:
            k = 12 if t.minute == 40 and i % 6 == 0 else 1
            c = p * (1 + rnd.uniform(-.003, .0032) + (.02 if k > 1 else 0))
            m1.append({"t": (t + dt.timedelta(minutes=1)).isoformat(), "o": p, "h": max(p, c), "l": min(p, c), "c": c, "v": 6e7 / base * k * rnd.uniform(.5, 1.5)})
            p, t = c, t + dt.timedelta(minutes=1)
        f.put_bars(s, m1)
        f.px[s], f.nxt[s] = (round(p), end.isoformat()), i % 3 > 0
    f.price_at = now.isoformat(timespec="seconds")
