"""나만의 단타 검색기 서버.

- 토스증권 API로 거래대금/거래량/급상승 상위 종목을 모아 일봉 조건(타법)을 검사합니다.
- 결과는 폰 웹(/)에서 확인합니다. 새로 걸린 종목은 텔레그램으로도 보낼 수 있습니다(선택).
- TOSS_CLIENT_ID 가 없으면 연습용 가짜 데이터(MOCK)로 동작합니다.

실행:  uvicorn server:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations
import asyncio, base64, datetime as dt, json, os, random, secrets, time
from zoneinfo import ZoneInfo
import httpx
from fastapi import FastAPI, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse

import cases, intraday, law, lessons, morning, pre_rules, rules, themes
from toss import Toss

KST = ZoneInfo("Asia/Seoul")
HERE = os.path.dirname(os.path.abspath(__file__))
CID, SECRET = os.getenv("TOSS_CLIENT_ID"), os.getenv("TOSS_CLIENT_SECRET")
APP_PASSWORD = os.getenv("APP_PASSWORD", "")
TG_TOKEN, TG_CHAT = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
SCAN_MIN = int(os.getenv("SCAN_INTERVAL_MIN", "30"))
SCAN_INTRADAY = os.getenv("SCAN_INTRADAY", "0") == "1"  # 기본: 장 마감 후 확정 일봉으로만 점검
MOCK = not (CID and SECRET)

app = FastAPI()
app.add_middleware(GZipMiddleware, minimum_size=2000)
state = {"signals": [], "scanned_at": None, "universe": 0, "error": None, "mock": MOCK, "running": False, "provisional": False}
toss_client: Toss | None = None
pool = cases.Pool()
names: dict[str, str] = {}
seen: set[str] = set()
watch = intraday.Watch(names)
watch.extra = lambda: [p["symbol"] for p in morning.data["picks"] + law.data["picks"]]


# ---------- 로그인(간단한 비밀번호) ----------
@app.middleware("http")
async def auth(request: Request, call_next):
    if APP_PASSWORD:
        h = request.headers.get("authorization", "")
        ok = False
        if h.startswith("Basic "):
            try:
                _, pw = base64.b64decode(h[6:]).decode().split(":", 1)
                ok = secrets.compare_digest(pw, APP_PASSWORD)
            except Exception:
                ok = False
        if not ok:
            return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="screener"'})
    return await call_next(request)


# ---------- 시장 시간 ----------
def market_open(now=None):
    now = now or dt.datetime.now(KST)
    if now.weekday() >= 5:
        return False
    return dt.time(8, 50) <= now.time() <= dt.time(15, 40)


# ---------- 스캔 ----------
async def load_names(toss: Toss):
    if not names:
        for m in ("KOSPI", "KOSDAQ"):
            for s in await toss.all_stocks(m):
                names[s["symbol"]] = s["name"]


# 오늘 뜨거운 종목만 보면 거래가 줄며 조용히 눌리는 종목을 놓친다. 최근 1주~3개월에 돈이 몰렸던 종목까지 본다.
UNIVERSE = [("MARKET_TRADING_AMOUNT", d) for d in ("realtime", "1w", "1mo", "3mo")] + \
           [("MARKET_TRADING_VOLUME", d) for d in ("realtime", "1w", "1mo")] + \
           [("TOP_GAINERS", d) for d in ("1d", "1w", "1mo", "3mo")] + [("TOP_LOSERS", "1mo")]


async def scan_real(toss: Toss):
    await load_names(toss)
    uni: set[str] = set()
    for typ, dur in UNIVERSE:
        try:
            uni.update(r["symbol"] for r in await toss.rankings(typ, dur) if r["symbol"] in names)  # 보통주만
        except httpx.HTTPError:
            if dur in ("realtime", "1d"):   # 기본 범위가 안 되면 오류로 알리고, 넓힌 범위는 건너뛴다
                raise
    uni.update(s for s in {*watch.extra(), *law.tracked()} if s in names)   # 어제 목록은 순위에서 빠졌어도 결과를 복기한다
    out, n, fresh, eve = [], 0, cases.Pool(), morning.Build(dt.datetime.now(KST))
    laws = law.Build(eve.now)
    sem = asyncio.Semaphore(8)   # 일봉을 한꺼번에 들고 있지 않게 (작은 서버 메모리)

    async def one(sym):
        nonlocal n
        async with sem:
            try:
                c = await toss.daily_candles(sym)
            except httpx.HTTPError:
                return
            if len(c) < 2:
                return
            n += 1
            out.extend(pack(sym, c, sig) for sig in pre_rules.run_all(c))
            await asyncio.sleep(0)
            eve.feed(sym, names[sym], c)
            await asyncio.sleep(0)
            laws.feed(sym, names[sym], c)
            for back in random.sample(range(cases.AFTER, 90), 2):   # 퀴즈용으로 과거 이틀만 되감아 본다
                await asyncio.sleep(0)
                fresh.add(cases.make(c, back, names[sym], case_chart))

    await asyncio.gather(*(one(s) for s in sorted(uni)))
    laws.finish()
    if eve.finish() and morning.data["final"] and eve.evening:
        await notify_morning()
    if len(fresh):
        global pool
        pool = fresh
    return out, n


def merge(sigs):
    """한 종목에 여러 타법이 겹치면 카드 하나로 묶고, 겹친 근거를 모두 붙인다 (겹칠수록 신뢰도 ↑)."""
    by = {}
    for s in sigs:
        by.setdefault(s["symbol"], []).append(s)
    out = []
    for lst in by.values():
        ids = {s["rule"] for s in lst}   # 같은 타법의 직전 모양과 완성 모양이 같이 걸리면 하나로 센다
        lst = [s for s in lst if pre_rules.PARENT.get(s["rule"]) not in ids]
        # 지지 자리를 앞에, 슈팅은 그다음, 관심 등록형은 뒤로
        lst.sort(key=lambda s: (s["rule"] in ("jmk_e", "cjj_f"), s["rule"] in pre_rules.SHOOTING, s["rule"]))
        main = dict(lst[0])
        main["also"] = [{k: s[k] for k in ("rule", "name", "channel", "story", "reasons", "stop_rule", "take_rule", "sources",
                                            "entry", "stop", "target", "trigger")} for s in lst[1:]]
        main["n_match"] = len(lst)
        main["rules"] = [s["rule"] for s in lst]
        main["stage"] = pre_rules.stage(main["rules"], main["change"])
        main["channels"] = sorted({s["channel"] for s in lst})
        if any(s["chart"]["ma"].get(240) for s in lst):
            main["chart"] = next(s["chart"] for s in lst if s["chart"]["ma"].get(240))
        out.append(main)
    out.sort(key=lambda s: (-s["n_match"], s["channel"], s["rule"], -s["change"]))
    return out


def pack(sym, c, sig):
    t, p = c[-1], c[-2] if len(c) > 1 else c[-1]
    d = sig.to_dict()
    d.update(symbol=sym, stock=names.get(sym, sym), price=t["c"], change=t["c"] / p["c"] - 1,
             date=t["t"], chart=chart_data(c, long=sig.rule in ("cjj_a", "cjj_f", "pre_cjj_a")))
    return d


CHART_DAYS = 60


def case_chart(c, days):
    return lessons._chart(c, days)


def chart_data(c, long=False):
    """카드용 일봉 차트: 최근 60일 OHLCV + 이평선(5·10·20, 240·480 돌파 타법이면 240·480도)."""
    closes = [x["c"] for x in c]
    start = max(0, len(c) - CHART_DAYS)
    ma = {}
    for n in ((5, 10, 20, 240, 480) if long else (5, 10, 20)):
        ma[n] = [round(sum(closes[i - n + 1:i + 1]) / n) if i >= n - 1 else None for i in range(start, len(c))]
    return {"d": [[x["t"], round(x["o"]), round(x["h"]), round(x["l"]), round(x["c"]), round(x["v"])] for x in c[start:]],
            "ma": ma}


# ---------- 연습용 가짜 데이터 ----------
MOCK2 = ("cjj_e", "cjj_g", "cjj_h", "cjj_i", "cjj_j", "jmk_h", "jmk_i", "jmk_j", "jmk_k", "jmk_l", "jmk_m", "jmk_n", "jmk_o", "jmk_p", "jmk_q", "jmk_r")
MOCK_NAMES = ["가나전자", "다라바이오", "마바로봇", "사아반도체", "자차에너지", "카타통신", "파하소재", "한빛테크", "누리광통신", "푸른AI", "새봄전선", "하늘바이오", "별빛로봇", "미래사료", "한결전기", "온새미바이오", "다온광통신", "해솔AI", "가람소재", "나래우주", "미르로보틱스", "도담헬스", "라온양자", "마루전선", "보람반도체", "새길제약", "아라테크", "초록매집", "바다소재", "구름전자", "들꽃제약", "은하기계", "솔빛화학"]


def _bar(p, rnd, drift=0.0, vol=1e5, amp=0.012):
    o = p * (1 + rnd.uniform(-0.008, 0.008))
    c = o * (1 + drift + rnd.uniform(-amp, amp))
    return {"o": o, "h": max(o, c) * (1 + rnd.uniform(0, 0.012)), "l": min(o, c) * (1 - rnd.uniform(0, 0.012)),
            "c": c, "v": vol * rnd.uniform(0.7, 1.3)}


def fake_candles(seed, pattern):
    rnd = random.Random(seed)
    out, p = [], 20000.0
    n = 500
    for i in range(n - 40):
        if pattern == "cjj_a":
            drift, amp = -0.0004, 0.01
        else:
            drift, amp = (-0.0025, 0.02) if i < 300 else (0.0, 0.012)
        b = _bar(p, rnd, drift, amp=amp)
        out.append(b); p = b["c"]
    def add(drift, vol=1e5, **kw):
        nonlocal p
        b = _bar(p, rnd, drift, vol); b.update(kw); out.append(b); p = b["c"]; return b
    if pattern == "cjj_a":
        for _ in range(39):
            add(-0.0004)
        m240 = sum(x["c"] for x in out[-240:]) / 240
        m480 = sum(x["c"] for x in out[-480:]) / 480
        top = max(m240, m480) * 1.06
        out.append({"o": p, "h": top * 1.02, "l": p * 0.99, "c": top, "v": 2.6e6})
    elif pattern == "cjj_b":
        for _ in range(30): add(0.0)
        add(0.25, 1.5e6); add(0.12, 8e5); add(0.10, 6e5); add(0.06, 4e5)
        for _ in range(4): add(0.03, 3e5)
        m5 = sum(x["c"] for x in out[-5:]) / 5
        out.append({"o": p * 0.99, "h": p * 1.01, "l": m5 * 0.995, "c": max(m5 * 1.01, p * 0.985), "v": 2.5e5})
    elif pattern == "cjj_c":
        for _ in range(22): add(0.0)
        for d in (0.08, 0.09, 0.1, 0.07, 0.05):
            add(d, 4e5)
        for _ in range(11): add(-0.012, 1.2e5)
        m10 = sum(x["c"] for x in out[-10:]) / 10
        out.append({"o": m10 * 1.005, "h": m10 * 1.03, "l": m10 * 0.995, "c": m10 * 1.02, "v": 1.1e5})
    elif pattern == "cjj_d":
        for _ in range(36): add(0.0)
        a = add(0.0, 2e6); a["c"] = a["o"] * 1.3; a["h"] = a["c"]; p = a["c"]
        b = {"o": p * 1.05, "h": p * 1.1, "l": p * 0.88, "c": p * 0.9, "v": 3e6}; out.append(b); p = b["c"]
        out.append({"o": p, "h": p * 1.3, "l": p * 0.99, "c": p * 1.3, "v": 2.4e6})
    elif pattern == "jmk_a":
        for _ in range(14): add(-0.004)
        add(0.15, 9e5); add(0.06, 4e5); add(0.03, 2e5)
        for _ in range(9): add(-0.015, 1.1e5)
        m20 = sum(x["c"] for x in out[-20:]) / 20
        out.append({"o": m20 * 1.01, "h": m20 * 1.02, "l": m20 * 0.99, "c": m20 * 1.0, "v": 1e5}); p = m20
        out.append({"o": m20 * 0.995, "h": m20 * 1.02, "l": m20 * 0.985, "c": m20 * 1.01, "v": 1e5}); p = m20 * 1.01
        for _ in range(11): add(0.0, 1e5, )
        out.append({"o": p, "h": p * 1.09, "l": p * 0.995, "c": p * 1.08, "v": 5e5})
    elif pattern == "jmk_b":
        for _ in range(39): add(0.006)
        m5 = (sum(x["c"] for x in out[-4:]) + p) / 5
        out.append({"o": p * 0.998, "h": p * 1.02, "l": m5 * 0.998, "c": p * 1.012, "v": 1.3e5})
    elif pattern == "jmk_d":
        for _ in range(25): add(0.003)
        for _ in range(12): add(-0.018)
        a = {"o": p * 1.005, "h": p * 1.01, "l": p * 0.95, "c": p * 0.955, "v": 1.4e5}; out.append(a); p = a["c"]
        b = {"o": p * 0.995, "h": p * 1.01, "l": p * 0.985, "c": p * 1.003, "v": 1.1e5}; out.append(b); p = b["c"]
        out.append({"o": p * 1.005, "h": p * 1.06, "l": p * 1.0, "c": a["o"] * 0.995, "v": 2.2e5})
    elif pattern in ("jmk_e", "jmk_f"):
        for _ in range(180): add(-0.004)
        for _ in range(25): add(0.0, 6e4)
        lo = p
        out.append({"o": p, "h": p * 1.25, "l": p * 0.99, "c": p * 1.06, "v": 9e5}); hammer = out[-1]; p = hammer["c"]
        if pattern == "jmk_f":
            add(-0.01, 2e5); add(-0.005, 1.5e5)
            out[-1]["l"] = max(out[-1]["l"], hammer["l"] * 1.01); out[-2]["l"] = max(out[-2]["l"], hammer["l"] * 1.01)
            out.append({"o": p, "h": hammer["h"] * 1.03, "l": p * 0.99, "c": hammer["h"] * 1.02, "v": 1.2e6})
    elif pattern in MOCK2:
        def B(o, h, l, cl, v=1e5):
            nonlocal p
            out.append({"o": o, "h": max(h, o, cl), "l": min(l, o, cl), "c": cl, "v": v}); p = cl
        def M(n):
            return sum(x["c"] for x in out[-n:]) / n
        def flat(k, v=1e5, d=0.0):
            for _ in range(k):
                B(p, p * 1.006, p * 0.994, p * (1 + d), v)
        if pattern == "cjj_e":
            flat(30, 1e5, 0.004); q = p
            B(q * 1.01, q * 1.06, q * 0.99, q * 0.995, 3e5)
            B(q * 1.01, q * 1.02, q * 0.99, q * 0.998, 2e5)
        elif pattern == "cjj_g":
            for _ in range(60): B(p, p * 1.004, p * 0.99, p * 0.993, 1e5)
            l1 = p * 0.99
            B(p, p * 1.12, p * 0.995, p * 1.08, 1.5e6)
            for _ in range(30): B(p, p * 1.01, p * 0.99, p * 1.0, 1.5e5)
            for _ in range(20): B(p, p * 1.003, max(p * 0.99, l1 * 1.06), max(p * 0.994, l1 * 1.07), 1e5)
            B(p, p * 1.06, p * 0.998, p * 1.05, 3e5)
        elif pattern == "cjj_h":
            flat(20, 5e4)
            for v in (8e4, 1.2e5, 2e5): B(p, p * 1.02, p * 0.995, p * 1.015, v)
            B(p, p * 1.04, p * 0.995, p * 1.035, 3.5e5)
        elif pattern == "cjj_i":
            flat(20)
            B(p, p * 1.005, p * 0.98, p * 0.985, 1e5); y = out[-1]
            B(y["l"], y["h"] * 1.06, y["l"] * 0.998, y["h"] * 1.05, 8e5)
        elif pattern == "cjj_j":
            flat(30, 1e5, 0.001); B(p, p * 1.13, p * 0.998, p * 1.12, 1.5e6)
            for k in range(6): B(p, p * 1.008, p * 0.992, p * (1.004 if k % 2 else 0.998), 3e5 - 3e4 * k)
            B(p, p * 1.045, p * 0.998, p * 1.035, 1.1e6)
        elif pattern == "jmk_h":
            flat(30); B(p, p * 1.16, p, p * 1.15, 1.5e6)
            for _ in range(4): B(p, p * 1.003, p * 0.985, p * 0.99, 3e5)
            m5 = (sum(x["c"] for x in out[-4:]) + p) / 5
            B(m5 * 0.998, m5 * 1.03, m5 * 0.99, m5 * 1.02, 4e5)
        elif pattern == "jmk_i":
            flat(70)
            for _ in range(3): B(p, p * 1.055, p * 0.998, p * 1.05, 6e5)
            B(p * 1.001, p * 1.02, p * 0.99, p * 1.003, 2e5)
        elif pattern == "jmk_j":
            flat(30); q = p
            B(q, q * 1.003, q * 0.94, q * 0.95, 1.5e5); B(q * 0.95, q * 0.975, q * 0.945, q * 0.97, 1.2e5)
            B(q * 0.97, q * 1.015, q * 0.965, q * 1.01, 1.3e5)
        elif pattern == "jmk_k":
            flat(30)
            for _ in range(3): B(p, p * 1.25, p, p * 1.25, 2e6)
            for _ in range(3): B(p, p * 1.06, p * 0.99, p * 1.05, 8e5)
            for _ in range(20): B(p, p * 1.005, p * 0.975, p * 0.98, 3e5)
            flat(15, 2e5)
            m20 = (sum(x["c"] for x in out[-19:]) + p * 1.03) / 20
            B(m20 * 0.995, m20 * 1.02, m20 * 0.99, max(m20 * 1.01, p * 1.03), 3e5)
        elif pattern == "jmk_l":
            for _ in range(60): B(p, p * 1.004, p * 0.99, p * 0.992, 1e5)
            flat(40, 5e4); q = p
            B(q, q * 1.24, q, q * 1.22, 8e5)
            for _ in range(5): B(p, p * 1.004, p * 0.993, p * 0.995, 1e5)
            m5 = M(5); B(m5 * 0.995, m5 * 1.01, m5 * 0.99, m5 * 1.005, 1.1e5)
        elif pattern == "jmk_m":
            flat(60); base = p
            for j in range(30):
                q = base * (1 + 0.0015 * j); B(q, q * 1.01, q * 0.99, q * 1.001, 1e5)
            B(p, p * 1.035, p * 0.995, p * 1.03, 2e5)
        elif pattern == "jmk_n":
            for _ in range(60): B(p, p * 1.003, p * 0.993, p * 0.996, 1e5)
            for _ in range(8): B(p, p * 1.006, p * 0.998, p * 1.004, 1e5)
            lvl0 = max(M(60), M(120)); B(p, lvl0 * 1.1, p * 0.995, lvl0 * 1.08, 6e5)
            lvl = max(M(60), M(120))
            for f in (1.06, 1.04, 1.03): B(p, p * 1.005, lvl * f * 0.995, lvl * f, 2e5)
            B(lvl * 1.005, lvl * 1.03, lvl * 1.001, lvl * 1.02, 1.5e5)
        elif pattern == "jmk_o":
            flat(30); B(p, p * 1.30, p, p * 1.30, 2e6)
            B(p, p * 1.03, p * 0.97, p * 0.99, 6e5); B(p, p * 1.02, p * 0.98, p * 1.005, 4e5)
        elif pattern == "jmk_p":
            flat(30, 1e5, 0.002)
            for _ in range(3): B(p, p * 1.003, p * 0.975, p * 0.98, 1.2e5)
            q = out[-3]["o"]; B(p, q * 1.03, p * 0.995, q * 1.02, 2.5e5)
        elif pattern == "jmk_q":
            for _ in range(30): B(p, p * 1.003, p * 0.985, p * 0.988, 1e5)
            for _ in range(14): B(p, p * 1.006, p * 0.997, p * 1.002, 1e5)
            for _ in range(3): B(p, p * 1.002, p * 0.996, p * 0.997, 1e5)
            B(p, p * 1.045, p * 0.998, p * 1.04, 1.6e5)
        elif pattern == "jmk_r":
            flat(30)
            for _ in range(15): B(p, p * 1.003, p * 0.99, p * 0.993, 1e5)
            for _ in range(6): B(p, p * 1.004, p * 0.998, p * 1.001, 1e5)
            for k in range(8):
                m20 = M(20)
                if k in (2, 5):
                    B(p, m20 * 1.01, p * 0.997, min(p * 1.004, m20 * 0.995), 1.4e5)
                else:
                    B(p, p * 1.006, p * 0.998, p * 1.003, 1e5)
            m20 = M(20); B(p, m20 * 1.04, p * 0.998, m20 * 1.03, 2e5)
    elif pattern == "jmk_g":
        for _ in range(30): add(0.008)
        out.append({"o": p * 0.975, "h": p * 1.04, "l": p * 0.95, "c": p * 1.03, "v": 2e5})
    elif pattern == "jmk_c":
        for _ in range(30): add(0.006)
        for _ in range(5): add(-0.012)
        m20 = sum(x["c"] for x in out[-20:]) / 20
        out.append({"o": m20 * 1.01, "h": m20 * 1.02, "l": m20 * 0.995, "c": m20 * 1.012, "v": 1.2e5}); p = m20 * 1.012
        add(0.002); add(0.002)
        m5 = sum(x["c"] for x in out[-4:]) / 4
        out.append({"o": p, "h": p * 1.05, "l": p * 0.995, "c": p * 1.04, "v": 2e5})
    else:
        for _ in range(40): add(0.0)
    out = out[-n:]
    for i, x in enumerate(out):
        x["t"] = (dt.date.today() - dt.timedelta(days=len(out) - 1 - i)).isoformat()
    return out


async def scan_mock():
    pats = ["cjj_a", "cjj_b", "cjj_c", "cjj_d", "cjj_e", "cjj_f", "cjj_g", "cjj_h", "cjj_i", "cjj_j", "jmk_a", "none", "none", "none", "jmk_b", "jmk_c", "jmk_d", "jmk_e", "jmk_f", "jmk_g", "jmk_h", "jmk_i", "jmk_j", "jmk_k", "jmk_l", "jmk_m", "jmk_n", "jmk_o", "jmk_p", "jmk_q", "jmk_r"]
    out = []
    for i, n in enumerate(MOCK_NAMES):
        sym = f"9{i:05d}"
        names[sym] = n
        c = fake_candles({"jmk_a": 8, "jmk_b": 8, "jmk_c": 1, "jmk_e": 1}.get(pats[i % len(pats)], i + 1), pats[i % len(pats)])
        for sig in rules.run_daily(c):
            out.append(pack(sym, c, sig))
    # 돌파 전 자리: 돌파 연습 차트에서 마지막 며칠을 잘라 그 직전 모습을 보여준다
    for j, (pat, seed, cut) in enumerate((("cjj_g", 1, 1), ("cjj_j", 1, 1), ("jmk_a", 3, 1), ("jmk_c", 5, 3), ("jmk_d", 1, 1), ("jmk_f", 1, 1), ("jmk_r", 3, 3))):
        sym, c = f"8{j:05d}", [{**x, "v": x["v"] * 10} for x in lessons._candles(pat, seed)[:-cut]]
        names[sym] = f"연습종목{j + 1}"
        out.extend(pack(sym, c, sig) for sig in pre_rules.run_all(c))
    for i in range(200):   # 연습용 퀴즈 문제
        pool.add(cases.make(fake_candles(i, "none"), random.randrange(cases.AFTER, 60), f"연습종목{i}", case_chart))
    return out, len(MOCK_NAMES)


async def notify(new):
    if not (TG_TOKEN and TG_CHAT and new):
        return
    lines = [f"🔔 {s['stock']} · {s['name']} ({s['channel']})\n{s.get('story','')}\n진입 {s['entry']:,} / 손절 {s['stop']:,} / 목표 {s['target']:,}"
             for s in new[:10]]
    async with httpx.AsyncClient(timeout=10) as h:
        await h.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                     data={"chat_id": TG_CHAT, "text": "\n\n".join(lines)})


SAVED = os.path.join(HERE, "signals.json")
KEEP_KEYS = ("signals", "scanned_at", "universe", "provisional")


def save_signals():
    with open(SAVED + ".tmp", "w", encoding="utf-8") as f:
        json.dump({k: state[k] for k in KEEP_KEYS}, f, ensure_ascii=False)
    os.replace(SAVED + ".tmp", SAVED)


def load_signals():
    """다시 켰을 때 새 점검이 끝나기 전까지 지난 목록을 보여준다."""
    try:
        with open(SAVED, encoding="utf-8") as f:
            old = json.load(f)
        state.update({k: old[k] for k in KEEP_KEYS})
    except (OSError, ValueError, KeyError):
        pass


async def scan_once(toss):
    state["running"] = True
    try:
        sigs, n = await (scan_mock() if MOCK else scan_real(toss))
        sigs = [s for s in merge(sigs) if s["stage"] == "early"]   # 슈팅이 이미 나온 종목은 추천에서 뺀다
        today = dt.date.today().isoformat()
        key = lambda s: f"{today}:{s['symbol']}:{'+'.join(s['rules'])}"
        new = [s for s in sigs if key(s) not in seen]
        for s in sigs:
            seen.add(key(s))
        now = dt.datetime.now(KST)
        state.update(provisional=now.weekday() < 5 and dt.time(9, 0) <= now.time() < dt.time(15, 30))   # 오늘 봉이 아직 미완성
        state.update(signals=sigs, universe=n, scanned_at=dt.datetime.now(KST).isoformat(timespec="seconds"),
                     error=None)
        if not MOCK:
            save_signals()
        await notify(new)
    except Exception as e:  # 스캔 실패해도 서버는 계속
        state["error"] = f"{type(e).__name__}: {e}"
    finally:
        state["running"] = False


async def refresh_prices(toss):
    """카드에 뜬 종목의 현재가·등락률만 갱신 (조건 판단은 그대로)."""
    sigs = state.get("signals") or []
    if toss is None or not sigs:
        return
    async def one(s):
        try:
            c = await toss.daily_candles(s["symbol"], count=2)
            if len(c) >= 2:
                s["price"], s["change"] = c[-1]["c"], c[-1]["c"] / c[-2]["c"] - 1
        except Exception:
            pass
    await asyncio.gather(*(one(s) for s in sigs))
    state["price_at"] = dt.datetime.now(KST).isoformat(timespec="seconds")


async def loop():
    global toss_client
    toss = toss_client = None if MOCK else Toss(CID, SECRET)
    await scan_once(toss)
    pre_done = closed_done = nxt_done = None
    while True:
        await asyncio.sleep(60)
        now = dt.datetime.now(KST)
        # 평일 08:00~20:00(정규장+NXT) 10분마다 카드 가격 갱신
        if now.weekday() < 5 and dt.time(8, 0) <= now.time() <= dt.time(20, 0) and now.minute % 10 == 0:
            await refresh_prices(toss)
        # 종가 베팅용: 마감 전(14:50)에 그때까지의 봉으로 미리 점검
        if now.weekday() < 5 and dt.time(14, 50) <= now.time() < dt.time(15, 20) and pre_done != now.date():
            pre_done = now.date()
            await scan_once(toss)
        # 장 마감 직후(15:35) 확정 일봉으로 점검
        elif now.weekday() < 5 and now.time() >= dt.time(15, 35) and closed_done != now.date():
            closed_done = now.date()
            await scan_once(toss)
        # NXT 애프터마켓 종료(20:00) 후 한 번 더 점검
        elif now.weekday() < 5 and now.time() >= dt.time(20, 10) and nxt_done != now.date():
            nxt_done = now.date()
            await scan_once(toss)
        elif SCAN_INTRADAY and market_open() and now.minute % SCAN_MIN == 0:
            await scan_once(toss)


async def notify_morning():
    if not (TG_TOKEN and TG_CHAT and morning.data["picks"]):
        return
    lines = [f"🌙 {p['stock']} · {p['key_name']} {p['key']:,} 위에서 시작하면\n손절 {p['stop']:,} / 목표 {p['target']:,}" for p in morning.data["picks"]]
    async with httpx.AsyncClient(timeout=10) as h:
        await h.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                     data={"chat_id": TG_CHAT, "text": "내일 아침 볼 종목\n\n" + "\n\n".join(lines)})


async def notify_waves(cards):
    if not (TG_TOKEN and TG_CHAT and cards):
        return
    lines = [f"⚡ {c['stock']} · 5분봉 {'5선 타는 중' if c['ride'] else '1파 언덕 돌파'}\n{c['line']}\n매수 {c['entry']:,} / 손절 {c['stop']:,} / 목표 {c['t1']:,}" for c in cards[:10]]
    async with httpx.AsyncClient(timeout=10) as h:
        await h.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage", data={"chat_id": TG_CHAT, "text": "\n\n".join(lines)})


def mock_morning():
    """연습용: 상한가 뒤 자리를 지키는 가짜 종목 세 개."""
    morning.PATH = os.devnull + ".mock"
    now, cards = dt.datetime.now(KST), []
    for k in range(3):
        rnd, c, p = random.Random(k), [], 9000.0 * (k + 1)
        steps = [-0.001] * 470 + [0.002] * 16 + [0.24, 0.06, -0.01]
        for i, r in enumerate(steps):
            q = p * (1 + r + rnd.uniform(-0.006, 0.006))
            c.append({"t": (now.date() - dt.timedelta(days=len(steps) - i)).isoformat(), "o": p * (1 + r * 0.2), "c": q, "h": max(p, q) * 1.012,
                      "l": min(p, q) * 0.99, "v": 4e10 / p * (0.05 if i < 486 else (0.7, 1, 0.4)[i - 486])})
            p = q
        sym = f"6{k:05d}"
        names[sym] = f"아침연습{k + 1}"
        got = morning.pick(c)
        if got:
            cards.append(morning.card(sym, names[sym], c, got))
    morning.data.update(asof=c[-1]["t"], final=True, picks=cards, stats={"pick": [120, 66, 58, 0.36], "all": [9000, 3900, 3800, -18.0]}, history=[
        {"asof": c[-2]["t"], "rows": [
            {"symbol": "1", "stock": "복기연습1", "date": c[-1]["t"], "start": "above", "crossed": True, "open": 10000, "high": 0.12, "low": -0.003, "close": 0.02},
            {"symbol": "2", "stock": "복기연습2", "date": c[-1]["t"], "start": "below", "crossed": False, "open": 5000, "high": 0.01, "low": -0.04, "close": -0.03}]}])


def mock_law():
    """연습용: 거래량 법칙 대기·완성 종목 다섯 개. 거래대금 기준을 넘도록 거래량만 키운다."""
    law.PATH = os.devnull + ".mock"
    cards = []
    for k, cut in enumerate((0, 1, 0, 1, 1)):
        sym = f"5{k:05d}"
        names[sym] = f"거래량연습{k + 1}"
        for seed in range(k * 40 + 1, k * 40 + 41):
            c = [{**x, "v": x["v"] * 10} for x in lessons._candles("cjj_j", seed)]
            c = c[:-cut] if cut else c
            got = law.pick(c)
            if got:
                cards.append(law.card(sym, names[sym], c, got))
                break
    cards.sort(key=lambda p: (-p["score"], p["risk"]))
    law.data.update(asof=max(p["asof"] for p in cards), final=True, picks=cards, stats={"pick": [80, 41, 0.9], "all": [9000, 4300, 40.0]}, history=[
        {"asof": cards[0]["chart"]["d"][-3][0], "rows": [
            {"symbol": "1", "stock": "복기연습1", "asof": "", "price": 10000, "done": True, "days": 2, "now": 0.03, "best": 0.07, "worst": -0.01, "cut": False},
            {"symbol": "2", "stock": "복기연습2", "asof": "", "price": 5000, "done": False, "days": 2, "now": -0.05, "best": 0.01, "worst": -0.06, "cut": True}]}])


async def theme_loop():
    themes.load()
    while True:
        try:
            await load_names(toss_client)
            await themes.refresh(toss_client, sorted(names))
        except Exception as e:   # 테마가 없어도 추천은 나와야 한다
            print("themes:", type(e).__name__, e)
        await asyncio.sleep(1800)


tasks = []   # 참조를 잡아두지 않으면 돌던 작업이 사라질 수 있다


@app.on_event("startup")
async def _start():
    if not MOCK:
        morning.load()
        law.load()
        load_signals()
    tasks.append(asyncio.create_task(loop()))
    if MOCK:
        mock_morning()
        mock_law()
        intraday.mock_fill(watch)
        for i, sym in enumerate(watch.bars):   # 연습용 테마·시총
            themes.data["themes"][sym] = [["HBM", "반도체 장비"], ["로봇"], ["바이오", "비만치료제"]][i % 3]
            themes.data["shares"][sym] = 3e11 * (i + 1) / watch.base[sym]
        return
    while toss_client is None:
        await asyncio.sleep(0)
    tasks.append(asyncio.create_task(intraday.loop(toss_client, watch, lambda: load_names(toss_client), notify_waves)))
    tasks.append(asyncio.create_task(theme_loop()))


@app.get("/api/signals")
async def api_signals():
    return JSONResponse({**state, "signals": [themes.tag(s) for s in state["signals"]], "params": rules.PARAMS, "tabs": rules.TAB_INFO,
                         "market_open": market_open()})


@app.get("/api/morning")
async def api_morning():
    """저녁에 뽑은 내일 아침 볼 종목. 장이 열리면 지금 어느 시나리오인지도 붙인다."""
    today = dt.datetime.now(KST).date().isoformat()
    d = morning.data
    return JSONResponse({"mock": MOCK, "asof": d["asof"], "final": d["final"], "stats": d["stats"], "history": d["history"], "error": state["error"],
                         "cards": [{**themes.tag(p), "live": morning.live(p, watch.bars.get(p["symbol"]), today)} for p in d["picks"]]})


@app.get("/api/law")
async def api_law():
    """거래량 법칙으로 고른 내일 볼 종목 (최대 5개)."""
    today, d = dt.datetime.now(KST).date().isoformat(), law.data
    return JSONResponse({"mock": MOCK, "asof": d["asof"], "final": d["final"], "stats": d["stats"], "history": d["history"], "error": state["error"],
                         "cards": [{**themes.tag(p), "live": law.live(p, watch.bars.get(p["symbol"]), today)} for p in d["picks"]]})


@app.get("/api/waves")
async def api_waves(past: str = ""):
    """5분봉 3파 자리. past=ride|break 이면 오늘 나온 그 종류 자리의 결과."""
    return JSONResponse({"mock": MOCK, "day": watch.day, "scanned_at": watch.scanned_at, "error": watch.error, "busy": watch.busy,
                         "universe": len(watch.bars), "n_past": {k: watch.count(k) for k in intraday.NAMES},
                         "cards": [themes.tag(c) for c in (watch.history(past) if past in intraday.NAMES else watch.current())]})


CHECK_DAYS = 15


@app.get("/api/check")
async def api_check(q: str):
    """종목 하나를 최근 15일로 되감아, 그날 저녁에 봤다면 어떤 조건에 걸렸을지 보여준다."""
    key = q.replace(" ", "").upper()
    try:
        if toss_client:
            await load_names(toss_client)
        sym = next((k for k, v in names.items() if key and key in (k, v.replace(" ", "").upper())), None)
        if not sym:
            like = [v for v in names.values() if key and key in v.replace(" ", "").upper()][:8]
            return JSONResponse({"found": False, "like": like})
        if toss_client:
            c = await toss_client.daily_candles(sym, 560 + CHECK_DAYS)
        else:
            c = lessons._candles("jmk_r", 3)
    except httpx.HTTPError as e:
        return JSONResponse({"found": False, "like": [], "error": type(e).__name__})
    days = []
    for back in range(min(CHECK_DAYS, len(c) - 2)):
        d = c[:len(c) - back]
        ids = [s.rule for s in pre_rules.run_all(d)]
        ch = d[-1]["c"] / d[-2]["c"] - 1
        days.append({"date": d[-1]["t"], "close": d[-1]["c"], "change": ch, "rules": ids,
                     "stage": pre_rules.stage(ids, ch) if ids else None})
        await asyncio.sleep(0)
    return JSONResponse({"found": True, "symbol": sym, "name": names[sym], "days": days, "chart": chart_data(c)})


@app.get("/api/cases")
async def api_cases():
    return JSONResponse({"mock": MOCK, "cases": pool.pick(5), "guide": cases.GUIDE})


@app.get("/api/lessons")
def api_lessons():   # 첫 계산이 몇 초 걸릴 수 있어 스레드에서 돌게 async 를 쓰지 않는다
    return JSONResponse(lessons.build())


@app.get("/")
async def index():
    return FileResponse(os.path.join(HERE, "static", "index.html"))
