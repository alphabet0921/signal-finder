"""토스증권 Open API 클라이언트 (시세 조회 전용, 주문 기능 없음)."""
from __future__ import annotations
import asyncio, time
import httpx

BASE = "https://openapi.tossinvest.com"


class RateLimiter:
    def __init__(self, per_sec: float):
        self.gap = 1.0 / per_sec
        self.next = 0.0
        self.lock = asyncio.Lock()

    async def wait(self):
        async with self.lock:
            now = time.monotonic()
            if self.next > now:
                await asyncio.sleep(self.next - now)
            self.next = max(now, self.next) + self.gap


class Toss:
    def __init__(self, client_id: str, client_secret: str):
        self.cid, self.secret = client_id, client_secret
        self.token, self.token_exp = None, 0.0
        self.http = httpx.AsyncClient(base_url=BASE, timeout=15)
        # 문서의 그룹별 한도보다 조금 낮게
        self.lim = {"chart": RateLimiter(18), "data": RateLimiter(10), "rank": RateLimiter(4),
                    "index": RateLimiter(8), "index_chart": RateLimiter(4), "flow": RateLimiter(8),
                    "stock_all": RateLimiter(0.8), "sector": RateLimiter(3), "stock": RateLimiter(3)}
        self.tok_lock = asyncio.Lock()

    async def _token(self):
        async with self.tok_lock:
            if self.token and time.time() < self.token_exp - 60:
                return self.token
            r = await self.http.post("/oauth2/token", data={
                "grant_type": "client_credentials", "client_id": self.cid, "client_secret": self.secret})
            r.raise_for_status()
            j = r.json()
            self.token = j["access_token"]
            self.token_exp = time.time() + int(j.get("expires_in", 3600))
            return self.token

    async def get(self, path, group, **params):
        for attempt in range(3):
            await self.lim[group].wait()
            tok = await self._token()
            r = await self.http.get(path, params=params, headers={"Authorization": f"Bearer {tok}"})
            if r.status_code == 429:
                await asyncio.sleep(1 + attempt)
                continue
            if r.status_code == 401:
                self.token = None
                continue
            r.raise_for_status()
            return r.json().get("result")
        r.raise_for_status()

    async def daily_candles(self, symbol, count=560):
        """일봉 count개 (240·480일선 계산+차트용으로 기본 560개, 200개씩 나눠 조회)."""
        out, before = [], None
        while len(out) < count:
            params = dict(symbol=symbol, interval="1d", count=min(200, count - len(out)))
            if before:
                params["before"] = before
            res = await self.get("/api/v1/candles", "chart", **params)
            out += [{"t": x["timestamp"][:10], "o": float(x["openPrice"]), "h": float(x["highPrice"]),
                     "l": float(x["lowPrice"]), "c": float(x["closePrice"]), "v": float(x["volume"])}
                    for x in res["candles"]]
            before = res.get("nextBefore")
            if not before or not res["candles"]:
                break
        seen, uniq = set(), []
        for x in out:
            if x["t"] not in seen:
                seen.add(x["t"]); uniq.append(x)
        uniq.reverse()  # 오래된 것 -> 최신
        return uniq

    async def minute_candles(self, symbol, count):
        """1분봉 count개 (오래된 것 -> 최신). 거래가 없던 분은 빠질 수 있다."""
        out, before = {}, None
        while len(out) < count:
            params = dict(symbol=symbol, interval="1m", count=min(200, count - len(out)))
            if before:
                params["before"] = before
            res = await self.get("/api/v1/candles", "chart", **params)
            size = len(out)
            for x in res["candles"]:
                out[x["timestamp"]] = {"t": x["timestamp"], "o": float(x["openPrice"]), "h": float(x["highPrice"]),
                                       "l": float(x["lowPrice"]), "c": float(x["closePrice"]), "v": float(x["volume"])}
            before = res.get("nextBefore")
            if not before or len(out) == size:
                break
        return [out[k] for k in sorted(out)]

    async def older_minutes(self, symbol, before):
        """before 보다 앞선 1분봉 한 쪽(최대 200개, 오래된 것 -> 최신)."""
        res = await self.get("/api/v1/candles", "chart", symbol=symbol, interval="1m", count=200, before=before)
        return sorted(({"t": x["timestamp"], "o": float(x["openPrice"]), "h": float(x["highPrice"]), "l": float(x["lowPrice"]),
                        "c": float(x["closePrice"]), "v": float(x["volume"])} for x in res["candles"]), key=lambda x: x["t"])

    async def rankings(self, type_, duration="realtime", count=100):
        res = await self.get("/api/v1/rankings", "rank", type=type_, marketCountry="KR",
                             duration=duration, count=count, excludeInvestmentCaution="true")
        return res["rankings"]

    async def all_stocks(self, market):
        return await self.get("/api/v1/stocks/all", "stock_all", market=market,
                              securityType="STOCK", commonShare="true")

    async def sectors(self):
        return (await self.get("/api/v1/sectors", "sector"))["sectors"]

    async def shares(self, symbols):
        """{종목: 상장주식수}"""
        out = {}
        for i in range(0, len(symbols), 200):
            for s in await self.get("/api/v1/stocks", "stock", symbols=",".join(symbols[i:i + 200])):
                out[s["symbol"]] = float(s["sharesOutstanding"])
        return out

    async def nxt(self, symbols):
        """{종목: 넥스트레이드에서 거래되는지}. 모르면 None"""
        out = {}
        for i in range(0, len(symbols), 200):
            for s in await self.get("/api/v1/stocks", "stock", symbols=",".join(symbols[i:i + 200])):
                d = s.get("koreanMarketDetail") or {}
                ok = d.get("nxtSupported")
                out[s["symbol"]] = None if ok is None else bool(ok and not d.get("nxtTradingSuspended"))
        return out

    async def sector_rankings(self):
        res = await self.get("/api/v1/sectors/rankings", "sector", type="TOP_GAINERS",
                             marketCountry="KR", duration="1d")
        return res.get("rankings", []) if isinstance(res, dict) else res

    async def sector_stocks(self, sector_id):
        res = await self.get(f"/api/v1/sectors/{sector_id}/stocks", "sector", marketCountry="KR")
        return res["stocks"]

    async def prices(self, symbols):
        """[(종목, 시각, 현재가)]"""
        out = []
        for i in range(0, len(symbols), 200):
            for x in await self.get("/api/v1/prices", "data", symbols=",".join(symbols[i:i + 200])):
                if x.get("timestamp"):
                    out.append((x["symbol"], x["timestamp"], float(x["lastPrice"])))
        return out

    async def index_prices(self):
        res = await self.get("/api/v1/market-indicators/prices", "index", symbols="KOSPI,KOSDAQ")
        return {x["symbol"]: (x["timestamp"][:10], float(x["lastPrice"])) for x in res if x.get("timestamp")}

    async def index_days(self, symbol, count=200):
        """{날짜: 종가}"""
        res = await self.get(f"/api/v1/market-indicators/{symbol}/candles", "index_chart", interval="1d", count=count)
        return {x["timestamp"][:10]: float(x["closePrice"]) for x in res["candles"]}

    async def index_flow(self, symbol):
        """최근 20일, 최신순: [(날짜, 갱신 시각, [개인, 외국인, 기관] 순매수 금액)]"""
        res = await self.get(f"/api/v1/market-indicators/{symbol}/investor-trading", "index", interval="1d", count=20)
        return [(r["date"], r["updatedAt"], [int(r[k]["buyAmount"]) - int(r[k]["sellAmount"]) for k in ("individual", "foreigner", "institution")])
                for r in res["records"]]

    async def stock_records(self, symbol, kind, count):
        """kind: investor-trading, program-trades, short-selling, credit-trades. 최신순."""
        return (await self.get(f"/api/v1/stocks/{symbol}/{kind}", "flow", count=count))["records"]

    async def warnings(self, symbol):
        return [x["warningType"] for x in await self.get(f"/api/v1/stocks/{symbol}/warnings", "stock")]
