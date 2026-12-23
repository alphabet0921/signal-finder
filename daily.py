"""전 종목 일봉 저장소. 테마 계산, 달력, 검색식, 타법 점검이 모두 이 자료를 같이 쓴다.

- 처음 한 번만 전 종목을 길게 받고(10분 안팎), 그다음부터는 종목당 최근 며칠만 받아 잇는다.
- 작은 서버 메모리에 맞게 숫자 배열로 들고 있는다 (2,600종목 x 580일이 약 70MB).
- 장중에는 현재가와 누적 거래량으로 오늘 봉의 끝부분만 고친다.
"""
from __future__ import annotations
import asyncio, datetime as dt, json, os, struct
from array import array
from collections import Counter
from zoneinfo import ZoneInfo
import httpx

KST = ZoneInfo("Asia/Seoul")
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "daily.bin")
KEEP = 580                      # 480일선 + 검색식의 '며칠 전 기준'까지 볼 수 있는 길이
FIELDS = (("d", "i"), ("o", "f"), ("h", "f"), ("l", "f"), ("c", "f"), ("v", "d"))
MAGIC = b"SFD1"


class Bars:
    """한 종목의 일봉. d 는 날짜(ordinal), 오래된 것 -> 최신."""
    __slots__ = ("d", "o", "h", "l", "c", "v")

    def __init__(self, rows=()):
        for k, t in FIELDS:
            setattr(self, k, array(t))
        for x in rows:
            self.push(x)

    def push(self, x):
        self.d.append(dt.date.fromisoformat(x["t"]).toordinal())
        for k in "ohlcv":
            getattr(self, k).append(x[k])

    def __len__(self):
        return len(self.d)

    def cut(self, a, b=None):
        """[a:b] 구간만 남긴다."""
        for k, _ in FIELDS:
            setattr(self, k, getattr(self, k)[a:b])

    def rows(self, n=KEEP):
        a = max(0, len(self) - n)
        return [{"t": dt.date.fromordinal(d).isoformat(), "o": o, "h": h, "l": l, "c": c, "v": v}
                for d, o, h, l, c, v in zip(self.d[a:], self.o[a:], self.h[a:], self.l[a:], self.c[a:], self.v[a:])]


data: dict[str, Bars] = {}
state = {"at": None, "ver": 0, "busy": False, "done": 0, "total": 0}
_lock = asyncio.Lock()


def stored():
    """저장된 파일을 한 종목씩 읽는다. 먼저 받은 시각을 내놓고, 그다음부터 (종목, Bars)."""
    with open(PATH, "rb") as f:
        if f.read(4) != MAGIC:
            raise ValueError("daily.bin")
        head = json.loads(f.read(struct.unpack("<I", f.read(4))[0]))
        yield head["at"]
        for sym, n in head["syms"]:
            b = Bars()
            for k, _ in FIELDS:
                getattr(b, k).fromfile(f, n)
            yield sym, b


def load():
    try:
        it = stored()
        at = next(it)
        data.update(dict(it))
        state["at"] = at
        state["ver"] += 1
    except (OSError, ValueError, KeyError, EOFError, struct.error):
        pass                    # 파일이 깨졌으면 처음부터 다시 받는다


def save():
    rows = list(data.items())
    # 쓰는 동안 장중 갱신으로 길이가 달라져도 파일이 어긋나지 않게 길이를 먼저 고정한다
    head = json.dumps({"at": state["at"], "syms": [[s, len(b)] for s, b in rows]}).encode()
    with open(PATH + ".tmp", "wb") as f:
        f.write(MAGIC + struct.pack("<I", len(head)) + head)
        for (_, b), (_, n) in zip(rows, json.loads(head)["syms"]):
            for k, _ in FIELDS:
                getattr(b, k)[:n].tofile(f)
    os.replace(PATH + ".tmp", PATH)


def candles(sym, n=KEEP):
    b = data.get(sym)
    return b.rows(n) if b else []


_days = {"key": None, "out": []}


def days(n=70):
    """최근 거래일(ordinal). 거래정지나 장전 거래에 흔들리지 않게, 종목의 30% 이상이 가진 날만 센다."""
    key = (state["ver"], len(data), n)
    if _days["key"] != key:
        cnt = Counter(d for b in list(data.values()) for d in b.d[-n:])
        most = max(cnt.values(), default=0)
        _days.update(key=key, out=sorted(d for d, k in cnt.items() if k >= most * .3)[-n:])
    return _days["out"]


def last_day():
    return (days() or [0])[-1]


def stale(now):
    """다시 받아야 하는가. 장중에는 15분, 그 밖에는 마지막 장이 끝난 뒤 받은 적이 있으면 그대로 쓴다."""
    if not state["at"]:
        return True
    at = dt.datetime.fromisoformat(state["at"])
    if now.weekday() < 5 and dt.time(9) <= now.time() < dt.time(20, 5):
        return now - at > dt.timedelta(minutes=15)
    end = now.replace(hour=20, minute=5, second=0, microsecond=0)
    while end > now or end.weekday() >= 5:
        end -= dt.timedelta(days=1)
    return at < end


def join(b: Bars, rows):
    """최근 봉을 잇는다. 겹치는 날의 종가가 다르면(액면분할 등으로 수정주가가 바뀜) False."""
    if not rows or not len(b):
        return False
    new = {dt.date.fromisoformat(x["t"]).toordinal(): x for x in rows}
    first = min(new)
    if first > b.d[-1]:
        return False            # 사이가 비었다
    i = len(b)
    while i and b.d[i - 1] >= first:
        i -= 1
    # 마지막 봉은 장중 값일 수 있으니 비교에서 뺀다
    for j in range(i, len(b) - 1):
        x = new.get(b.d[j])
        if x is None or abs(b.c[j] - x["c"]) > x["c"] * 0.001:
            return False
    if i == len(b) - 1 and len(b) > 1:
        return False            # 확인할 완성 봉이 하나도 안 겹친다
    b.cut(0, i)
    for k in sorted(new):
        b.push(new[k])
    if len(b) > KEEP:
        b.cut(len(b) - KEEP)
    return True


async def sync(toss, symbols, full=True):
    """symbols 의 일봉을 최신으로 맞춘다. full 이면 목록에 없는 종목은 버리고 끝난 시각을 남긴다."""
    async with _lock:
        today = dt.datetime.now(KST).date().toordinal()
        sem, fails = asyncio.Semaphore(8), 0
        state.update(busy=True, done=0, total=len(symbols))

        async def one(sym):
            nonlocal fails
            async with sem:
                b = data.get(sym)
                try:
                    if b and len(b) > 2:
                        n = min(200, today - b.d[-1] + 4)
                        if join(b, await toss.daily_candles(sym, n)):
                            return
                    rows = await toss.daily_candles(sym, KEEP)
                    if rows:
                        data[sym] = Bars(rows)
                except (httpx.HTTPError, KeyError, ValueError, TypeError):
                    fails += 1
                finally:
                    state["done"] += 1

        try:
            await asyncio.gather(*(one(s) for s in symbols))
        finally:
            state["busy"] = False
        state["ver"] += 1
        if full and symbols and fails < len(symbols) * 0.1:
            keep = set(symbols)
            for s in [s for s in data if s not in keep]:
                del data[s]
            state["at"] = dt.datetime.now(KST).isoformat(timespec="seconds")
            await asyncio.to_thread(save)
        if fails:
            print("daily: failed", fails, "of", len(symbols), flush=True)


def apply_prices(rows, now):
    """장중 현재가로 오늘 봉을 고친다. rows: [(종목, 시각, 가격)]"""
    today = now.date()
    for sym, ts, p in rows:
        b = data.get(sym)
        if not b or not len(b) or p <= 0 or ts[:10] != today.isoformat():
            continue
        if b.d[-1] == today.toordinal():
            b.c[-1], b.h[-1], b.l[-1] = p, max(b.h[-1], p), min(b.l[-1], p)
        elif b.d[-1] < today.toordinal():       # 첫 봉. 시가는 다음 일봉 조회 때 정확한 값으로 바뀐다
            b.push({"t": today.isoformat(), "o": p, "h": p, "l": p, "c": p, "v": 0.0})
    state["ver"] += 1


def apply_volumes(vols, now):
    today = now.date().toordinal()
    for sym, v in vols.items():
        b = data.get(sym)
        if b and len(b) and b.d[-1] == today and v > b.v[-1]:
            b.v[-1] = v
    state["ver"] += 1


def usual(b: Bars, e, n=20):
    """e 번째 봉 바로 앞 n일의 평균 거래대금 (종가 x 거래량)."""
    a = max(0, e - n)
    return sum(map(float.__mul__, b.c[a:e].tolist(), b.v[a:e].tolist())) / (e - a) if e - a >= 5 else None


def liquid(least):
    """최근 20일 평균 거래대금이 least 원 이상인 종목."""
    return [s for s, b in data.items() if len(b) > 21 and (usual(b, len(b)) or 0) >= least]
