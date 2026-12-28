"""종목별 외국인·기관·프로그램·공매도·신용·유의사항. 종목마다 따로 물어봐야 해서 하루 한 번 모아 둔다."""
from __future__ import annotations
import asyncio, datetime as dt, json, os
import httpx

import daily
from daily import KST

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "flows.json")
LEAST = 300_000_000             # [추정] 20일 평균 거래대금 3억 원 이상만 모은다
RISKY = {"LIQUIDATION_TRADING", "OVERHEATED", "INVESTMENT_WARNING", "INVESTMENT_RISK"}
data = {"evening": "", "morning": "", "stocks": {}}


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            data.update(json.load(f))
    except (OSError, ValueError):
        pass


def save():
    with open(PATH + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(PATH + ".tmp", PATH)


def nets(recs, who):
    """[[날짜, 순매수 주식 수]] 최신순. 아직 안 나온 날은 뺀다."""
    return [[r["date"], int(r[who]["netBuyVolume"])] for r in recs if r.get(who)]


def streak(L):
    n = 0
    for _, v in L or []:
        if v <= 0:
            break
        n += 1
    return n


async def one(toss, sym, part):
    d = data["stocks"].setdefault(sym, {})
    if part == "morning":
        r = await toss.stock_records(sym, "credit-trades", 1)
        if r and r[0].get("marginLoan"):
            d["cr"] = float(r[0]["marginLoan"]["balanceRate"] or 0) * 100
        return
    r = await toss.stock_records(sym, "investor-trading", 10)
    d["f"], d["i"] = nets(r, "foreigner"), nets(r, "institution")
    r = await toss.stock_records(sym, "program-trades", 1)
    if r:
        d["pg"] = [r[0]["date"], sum(int(r[0][k]["netBuyVolume"]) for k in ("arbitrage", "nonArbitrage") if r[0].get(k))]
    r = await toss.stock_records(sym, "short-selling", 1)
    d["sh"] = float(r[0]["shortSellingAmountRate"]) * 100 if r and r[0].get("shortSellingAmountRate") else 0.0


async def collect(toss, part):
    syms, fails = daily.liquid(LEAST), 0
    sems = asyncio.Semaphore(6), asyncio.Semaphore(3)      # 한도가 서로 다른 조회라 따로 줄을 세운다

    async def run(sym, warn):
        nonlocal fails
        async with sems[warn]:
            try:
                if warn:
                    data["stocks"].setdefault(sym, {})["risk"] = bool(RISKY & set(await toss.warnings(sym)))
                else:
                    await one(toss, sym, part)
            except (httpx.HTTPError, KeyError, ValueError, TypeError):
                fails += 1

    jobs = [run(s, False) for s in syms] + ([run(s, True) for s in syms] if part == "evening" else [])
    await asyncio.gather(*jobs)
    print("flows:", part, len(syms), "stocks, failed", fails, flush=True)
    if syms and fails < len(jobs) / 2:
        data[part] = dt.datetime.now(KST).isoformat(timespec="seconds")
        data["stocks"] = {s: v for s, v in data["stocks"].items() if s in daily.data}
        save()


def due(now):
    """지금 모아야 할 것. 외국인·기관은 저녁 6시 넘어, 신용은 다음 날 아침에 확정된다."""
    if not daily.data:
        return None
    end = now.replace(hour=18, minute=5, second=0, microsecond=0)
    while end > now or end.weekday() >= 5:
        end -= dt.timedelta(days=1)
    if data["evening"] < end.isoformat():
        return "evening"
    # 평일 새벽에 전날 신용 자료가 올라온다 (금요일 것은 토요일 새벽)
    dawn = now.replace(hour=7, minute=0, second=0, microsecond=0)
    while dawn > now or dawn.weekday() in (6, 0):
        dawn -= dt.timedelta(days=1)
    return "morning" if data["morning"] < dawn.isoformat() else None


async def loop(toss):
    while True:
        await asyncio.sleep(60)
        part = due(dt.datetime.now(KST))
        if part and not daily.state["busy"]:
            try:
                await collect(toss, part)
            except Exception as e:
                print("flows:", type(e).__name__, e, flush=True)
                await asyncio.sleep(1800)
