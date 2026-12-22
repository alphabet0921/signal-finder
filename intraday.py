"""장중 5분봉 감시: 거래가 몰리는 종목의 1분봉을 5분봉으로 묶어 3파 자리를 찾는다."""
from __future__ import annotations
import asyncio, datetime as dt, random, time
from zoneinfo import ZoneInfo
import httpx

import wave

KST = ZoneInfo("Asia/Seoul")
NAMES = {"ride": "5선", "break": "돌파"}
KEEP = 160              # 종목마다 들고 있을 5분봉 수
MAX_SYMBOLS = 400
SHOW = 84               # 차트에 보여줄 봉 수 (7시간)
OPEN, CLOSE = dt.time(8, 0), dt.time(20, 0)     # 정규장 + NXT
RANKS = (("MARKET_TRADING_AMOUNT", "realtime"), ("MARKET_TRADING_VOLUME", "realtime"), ("TOP_GAINERS", "1d"))


def to5(m1):
    """1분봉(오래된 것 -> 최신) -> 5분봉. 토스 1분봉의 시각은 봉이 끝나는 시각이다."""
    out = []
    for x in m1:
        s = dt.datetime.fromisoformat(x["t"]).astimezone(KST) - dt.timedelta(minutes=1)
        k = s.replace(minute=s.minute // 5 * 5, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")
        if out and out[-1]["t"] == k:
            b = out[-1]
            b["h"], b["l"], b["c"], b["v"] = max(b["h"], x["h"]), min(b["l"], x["l"]), x["c"], b["v"] + x["v"]
        else:
            out.append({"t": k, "o": x["o"], "h": x["h"], "l": x["l"], "c": x["c"], "v": x["v"]})
    return out


def join(old, new):
    """새로 받은 구간으로 뒤쪽을 갈아 끼운다. 새 구간의 첫 봉은 중간부터 받은 반쪽일 수 있어 버린다."""
    new = new[1:]
    if not new:
        return old
    return ([x for x in old if x["t"] < new[0]["t"]] + new)[-KEEP:]


def chart(c, w, buy_at=None, name="돌파"):
    start = max(0, len(c) - SHOW)
    at = {x["t"]: i - start for i, x in enumerate(c) if i >= start}
    marks = [(w["ts"]["s"], w["L0"], "0", "dn"), (w["ts"]["p"], w["wick"], "1", "up"), (w["ts"]["j"], w["L2"], "2", "dn")]
    if buy_at in at:
        marks.append((buy_at, c[start + at[buy_at]]["l"], name, "dn"))
    return {"unit": "봉",
            "d": [[x["t"][5:].replace("T", " "), x["o"], x["h"], x["l"], x["c"], round(x["v"])] for x in c[start:]],
            "ma": {n: [None if v is None else round(v, 1) for v in (wave.ma(c, n, i) for i in range(start, len(c)))] for n in (5, 20, 60)},
            "marks": [[at[t], v, tag, side] for t, v, tag, side in marks if t in at],
            "lines": [[w["hill"], "#191f28"]]}


class Watch:
    """종목별 5분봉과 오늘 나온 자리를 들고 있는다."""

    def __init__(self, names):
        self.names, self.bars, self.at, self.base = names, {}, {}, {}
        self.uni, self.day = set(), ""
        self.extra = lambda: ()           # 거래 상위가 아니어도 늘 볼 종목 (내일 아침 목록)
        self.now, self.past = {}, {}      # now: 지금 자리 {종목: 파동}, past: 오늘 나온 기록 {(종목, 1파 시각, 종류): 기록}
        self.scanned_at, self.error, self.busy = None, None, False

    def update(self, sym, c, now=None):
        """봉이 갱신된 종목을 다시 판단한다. 새 자리(5선 타기 시작, 언덕 돌파)가 나왔으면 True."""
        first, self.bars[sym] = sym not in self.bars, c
        day = c[-1]["t"][:10]
        if day > self.day:                # 새 거래일
            self.day, self.now, self.past, self.uni = day, {}, {}, set()
        self.now.pop(sym, None)
        if day != self.day:
            return False
        if first:                         # 처음 보는 종목은 아침부터 되감아 지나간 자리도 채운다
            for bar, w, kind in wave.replay(c, day):
                self._log(sym, bar, w, kind, False)
        now = now or dt.datetime.now(KST)
        if now.replace(tzinfo=None) - dt.datetime.fromisoformat(c[-1]["t"]) > dt.timedelta(minutes=12):
            return False                  # 장이 끝났거나 거래가 멈춘 종목
        w = wave.find(c)
        if not w:
            return False
        self.now[sym] = w
        return any([self._log(sym, c[-1], w, k, True) for k in wave.kinds(w)])

    def _log(self, sym, bar, w, kind, live):
        key = (sym, w["ts"]["p"], kind)
        if key in self.past:
            return False
        self.past[key] = {**w, "at": bar["t"], "paid": bar["c"], "live": live}
        return True

    def _card(self, sym, w, buy_at=None, name="돌파"):
        c = self.bars[sym]
        price, base = c[-1]["c"], self.base.get(sym)
        line, reasons = wave.why(w)
        return {"id": f"{sym}-{w['ts']['p']}", "symbol": sym, "stock": self.names.get(sym, sym), "stage": w["stage"], "ride": w["ride"], "price": price,
                "change": price / base - 1 if base else None, "line": line, "reasons": reasons, "to_hill": w["hill"] / price - 1,
                **{k: w[k] for k in ("entry", "stop", "last_stop", "t1", "t2")}, "chart": chart(c, w, buy_at, name)}

    def current(self):
        """5선 타는 중 먼저, 그다음 방금 넘은 자리, 그다음 언덕에 가까운 순서."""
        rank = {"ride": 0, "break": 1, "ready": 2}
        order = sorted(self.now.items(), key=lambda kv: (rank[kv[1]["stage"]], -self.bars[kv[0]][-1]["c"] / kv[1]["hill"]))
        out = []
        for s, w in order[:60]:
            kind = "ride" if w["ride"] else "break"
            out.append(self._card(s, w, (self.past.get((s, w["ts"]["p"], kind)) or {}).get("at"), NAMES[kind]))
        return out

    def count(self, kind):
        return sum(1 for k in self.past if k[2] == kind)

    def history(self, kind):
        """오늘 나온 자리들이 그 뒤 어떻게 됐는지. 손절이 먼저면 거기서 끝난 것으로 본다."""
        out = []
        rows = [(k[0], r) for k, r in self.past.items() if k[2] == kind]
        for sym, r in sorted(rows, key=lambda kv: kv[1]["at"], reverse=True):
            hi, end = r["paid"], "open"
            for x in self.bars[sym]:
                if x["t"] <= r["at"]:
                    continue
                if x["c"] < r["stop"]:    # 같은 봉에서 둘 다면 나쁜 쪽으로 센다
                    end = "stop"
                    break
                hi = max(hi, x["h"])
                if hi >= r["t1"]:
                    end = "target"
                    break
            d = self._card(sym, r, r["at"], NAMES[kind])
            d.update(at=r["at"][11:16], paid=r["paid"], live=r["live"], end=end, best=hi / r["paid"] - 1)
            out.append(d)
        return out


async def cycle(toss, w: Watch, on_break=None):
    """거래 상위 종목을 한 바퀴 돈다. 처음엔 종목당 4~5번, 그다음부터는 1번씩 조회한다."""
    rows = []
    for typ, dur in RANKS:
        rows += await toss.rankings(typ, dur)
    for r in rows:
        if r["symbol"] in w.names:        # 보통주만
            w.base[r["symbol"]] = float(r["price"]["basePrice"])
            if len(w.uni) < MAX_SYMBOLS:
                w.uni.add(r["symbol"])
    hits, fails = [], 0
    sem = asyncio.Semaphore(12)

    async def one(sym):
        nonlocal fails
        async with sem:
            t0, old = time.time(), w.bars.get(sym)
            gap = (t0 - w.at.get(sym, 0)) / 60
            try:
                if old and gap < 150:
                    c = join(old, to5(await toss.minute_candles(sym, int(gap) + 12)))
                else:
                    w.bars.pop(sym, None)
                    c = to5(await toss.minute_candles(sym, KEEP * 5))[1:][-KEEP:]
            except (httpx.HTTPError, KeyError, ValueError):
                fails += 1
                return
            w.at[sym] = t0
            if len(c) > 1 and w.update(sym, c):
                hits.append(sym)
            await asyncio.sleep(0)

    todo = sorted(w.uni | set(w.now) | {s for s in w.extra() if s in w.names})
    await asyncio.gather(*(one(s) for s in todo))
    if todo and fails == len(todo):
        raise RuntimeError("분봉을 하나도 못 받았어요")
    w.scanned_at = dt.datetime.now(KST).isoformat(timespec="seconds")
    if hits and on_break:
        await on_break([c for c in w.current() if c["symbol"] in hits])


async def loop(toss, w: Watch, ready, on_break=None):
    """평일 08:00~20:00에는 계속, 그 밖에는 켜졌을 때 한 번만(마지막 거래일 복기용) 돈다."""
    done = False
    while True:
        now, t0 = dt.datetime.now(KST), time.monotonic()
        if now.weekday() < 5 and OPEN <= now.time() <= CLOSE or not done:
            w.busy = True
            try:
                await ready()
                await cycle(toss, w, on_break)
                w.error, done = None, True
            except Exception as e:        # 한 바퀴 실패해도 다음 바퀴는 돈다
                w.error = f"{type(e).__name__}: {e}"
            w.busy = False
        else:
            w.now.clear()
        await asyncio.sleep(max(5, 60 - (time.monotonic() - t0)))


# ---------- 연습용 가짜 데이터 ----------
def mock_bars(seed, stop_at, now):
    """평평하다가 1파 -> 2파 -> 3파로 가는 5분봉. stop_at 봉에서 끊는다."""
    rnd = random.Random(seed)
    base = rnd.choice((4200, 9800, 23500, 61000, 187000))
    up, legs = rnd.uniform(0.03, 0.06), []
    legs += [(1.0, 1)] * 60
    legs += [(1 + up * (i + 1) / 9, 2) for i in range(9)]
    if seed % 2:        # 2파가 20선에서 버티고 5선을 타는 모양
        legs += [(1 + up * (1 - 0.6 * min(1, (i + 1) / 5)), 1.3) for i in range(9)] + [(1 + up * (0.4 + 0.08 * (i + 1)), 1.3) for i in range(4)]
    else:
        legs += [(1 + up * (1 - 0.85 * (i + 1) / 10), 1.3) for i in range(10)]
    legs += [(1 + up * (0.15 + 0.3 * (i + 1)), 2 + i) for i in range(8)]
    legs += [(1 + up * (2.4 - 0.05 * i), 2) for i in range(12)]
    out, p, t = [], base, now - dt.timedelta(minutes=5 * (stop_at - 1))
    for i, (m, v) in enumerate(legs[:stop_at]):
        c = base * m * (1 + rnd.uniform(-0.0015, 0.0015))
        out.append({"t": (t + dt.timedelta(minutes=5 * i)).strftime("%Y-%m-%dT%H:%M"), "o": p, "c": c,
                    "h": max(p, c) * (1 + rnd.uniform(0, 0.002)), "l": min(p, c) * (1 - rnd.uniform(0, 0.002)),
                    "v": 4e9 / base * v * rnd.uniform(0.8, 1.2) / 10})
        p = c
    return out


def mock_fill(w: Watch):
    now = dt.datetime.now(KST).replace(hour=14, minute=30, second=0, microsecond=0)
    for i, stop_at in enumerate((82, 82, 81, 81, 82, 81, 99, 99, 95, 99)):
        sym = f"7{i:05d}"
        w.names[sym] = f"분봉연습{i + 1}"
        c = mock_bars(i + 1, stop_at, now)
        w.base[sym] = c[0]["o"]
        w.update(sym, c, now)
    w.scanned_at = now.isoformat(timespec="seconds")
