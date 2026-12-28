"""종목별 테마(토스 섹터)와 상장주식수. 하루 한 번 받아 파일로 저장해 둔다."""
from __future__ import annotations
import json, os, time
import httpx

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "themes.json")
DAY = 20 * 3600
data = {"at": 0, "themes": {}, "shares": {}, "sectors": [], "members": {}}


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            data.update(json.load(f))
    except (OSError, ValueError):
        pass


def label(sectors, members, top=3):
    """가장 좁은 테마부터 종목당 top개. 이미 붙은 테마의 상위 분류는 뺀다."""
    by = {s["sectorId"]: s for s in sectors}
    order = sorted((k for k in members if k in by), key=lambda k: (-by[k]["depth"], len(members[k])))
    out, hidden = {}, {}
    for k in order:
        ups, p = [], by[k]["parentSectorId"]
        while p in by and p not in ups:
            ups.append(p)
            p = by[p]["parentSectorId"]
        for sym in members[k]:
            if k in hidden.get(sym, ()):
                continue
            hidden.setdefault(sym, set()).update(ups)
            if len(out.setdefault(sym, [])) < top and by[k]["name"] not in out[sym]:
                out[sym].append(by[k]["name"])
    return out


async def refresh(toss, symbols):
    """오래됐으면 새로 받는다. 섹터마다 한 번씩 조회해서 1~2분쯤 걸린다."""
    if time.time() - data["at"] < DAY and data["members"]:
        return
    data["shares"] = await toss.shares(symbols) or data["shares"]
    sectors, members = await toss.sectors(), {}
    for s in sectors:
        try:
            members[s["sectorId"]] = [x["symbol"] for x in await toss.sector_stocks(s["sectorId"])]
        except httpx.HTTPError:
            continue
    data.update(themes=label(sectors, members) or data["themes"], at=time.time())
    if members:
        data.update(sectors=[{k: s[k] for k in ("sectorId", "name", "depth", "parentSectorId")} for s in sectors], members=members)
    with open(PATH + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(PATH + ".tmp", PATH)


def tag(card):
    """카드에 테마와 시가총액을 붙인다."""
    n = data["shares"].get(card["symbol"])
    return {**card, "themes": data["themes"].get(card["symbol"], []), "cap": n * card["price"] if n else None}
