"""내 종목 그룹. 폰을 바꿔도 남게 서버 파일에 저장하고, 그룹이 어떻게 엮였는지와 그룹에 없는 관련주를 계산한다."""
from __future__ import annotations
import json, os, re, statistics, threading, time, uuid

import daily, market, themes

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "groups.json")
data = {"groups": []}           # [{"id", "n", "s": [종목]}]
lock = threading.Lock()
MAX_GROUPS, MAX_STOCKS, MAX_NAME = 100, 200, 20

# [추정] 실제 자료를 보며 다듬을 값
PARAMS = {"days": 60,           # 같이 움직였는지 보는 거래일
          "wide": 120,          # 종목이 이보다 많은 분야는 너무 넓어서 엮인 이유로 치지 않는다
          "move": 0.55,         # 분야가 달라도 이만큼 같이 움직였으면 관련주로 본다
          "near": 0.35,         # '같이 움직였다'고 말할 수 있는 정도
          "alone": 0.10,        # 그룹 안에서 따로 노는 종목
          "surge": 0.02,        # 그룹이 시장보다 이만큼 더 오른 날
          "liquid": 1e9,        # 20일 평균 거래대금
          "top": 15}


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            data.update(json.load(f))
    except FileNotFoundError:
        pass
    except (OSError, ValueError):       # 깨진 파일을 빈 목록으로 덮어쓰지 않게 옆에 남긴다
        try:
            os.replace(PATH, PATH + ".bad")
        except OSError:
            pass


def save():
    with open(PATH + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(PATH + ".tmp", PATH)


# ---------- 담기, 빼기 ----------
def flat(t):
    return re.sub(r"[\s·.]|\(주\)|㈜", "", t).upper()


def get(gid):
    return next((g for g in data["groups"] if g["id"] == gid), None)


def _make(name):
    name = " ".join(str(name or "").split())[:MAX_NAME]
    if not name:
        raise ValueError("그룹 이름을 적어 주세요.")
    for g in data["groups"]:
        if flat(g["n"]) == flat(name):
            return g
    if len(data["groups"]) >= MAX_GROUPS:
        raise ValueError(f"그룹은 {MAX_GROUPS}개까지 만들 수 있어요.")
    g = {"id": uuid.uuid4().hex[:8], "n": name, "s": []}
    data["groups"].append(g)
    return g


def _put(g, sym):
    if sym in g["s"] or len(g["s"]) >= MAX_STOCKS:
        return False
    g["s"].append(sym)
    return True


def parse(text):
    """붙여넣은 글 -> [(그룹 이름 또는 None, [종목 이름])]. '[반도체]', '# 반도체', '반도체: 가, 나' 가 그룹 이름이다."""
    out = [(None, [])]
    text = re.sub(r"[\u200b\ufeff`]", "", str(text or "")[:20000])
    text = re.sub(r"\s*(\[[^\[\]\n]+\])\s*", r"\n\1\n", text)     # 복사하다 줄바꿈이 사라져도 읽는다
    for line in text.splitlines():
        line = line.strip()
        head = re.fullmatch(r"\[(.+)\]|#\s*(.+)", line)
        pair = None if head else re.fullmatch(r"([^:,]+):(.*)", line)
        if head:
            out.append(((head[1] or head[2]).strip(), []))
            line = ""
        elif pair:
            out.append((pair[1].strip(), []))
            line = pair[2]
        out[-1][1].extend(x.strip() for x in re.split(r"[,\t]", line) if x.strip())
    return [x for x in out if x[0] or x[1]]


def add_text(text, gid=None):
    """이름을 한꺼번에 담는다. 못 찾은 이름은 비슷한 이름과 함께 돌려준다."""
    if not market.names:
        raise ValueError("종목 이름을 받는 중이에요. 1분 뒤에 다시 담아 주세요.")
    by = {flat(v): k for k, v in list(market.names.items())}
    added, miss, last = 0, [], gid
    parts = parse(text)
    if any(n is None for n, _ in parts) and not get(gid):
        raise ValueError("그룹 이름을 [반도체]처럼 먼저 적어 주세요.")
    for name, stocks in parts:
        g = get(gid) if name is None else _make(name)
        last = g["id"]
        for t in stocks:
            k = flat(t)
            sym = by.get(k) or (t if t in market.names else None)
            if sym:
                added += _put(g, sym)
            else:
                miss.append({"q": t[:30], "g": g["id"], "like": [[s, market.names[s]] for n, s in sorted(by.items(), key=lambda x: len(x[0])) if len(k) > 1 and k in n][:3]})
    return {"id": last, "added": added, "miss": miss[:50]}


def edit(b):
    op, out = b.get("op"), {}
    with lock:
        before = json.dumps(data["groups"])
        try:
            if op == "new":
                out = {"id": _make(b.get("n"))["id"]}
            elif op == "text":
                out = add_text(b.get("t"), b.get("id"))
            else:
                g = get(b.get("id"))
                if not g:
                    raise ValueError("없는 그룹이에요.")
                if op == "name":
                    n = " ".join(str(b.get("n") or "").split())[:MAX_NAME]
                    if not n or any(x is not g and flat(x["n"]) == flat(n) for x in data["groups"]):
                        raise ValueError("이미 있는 이름이거나 빈 이름이에요.")
                    g["n"] = n
                elif op == "del":
                    data["groups"].remove(g)
                elif op == "add":
                    if b.get("s") not in market.names:
                        raise ValueError("모르는 종목이에요.")
                    if b["s"] not in g["s"] and not _put(g, b["s"]):
                        raise ValueError(f"한 그룹에는 {MAX_STOCKS}개까지 담을 수 있어요.")
                elif op == "out":
                    g["s"] = [s for s in g["s"] if s != b.get("s")]
                else:
                    raise ValueError("모르는 요청이에요.")
            save()
        except BaseException:           # 저장까지 못 했으면 화면과 파일이 어긋나지 않게 되돌린다
            data["groups"] = json.loads(before)
            raise
    return out


# ---------- 같이 움직였는지 ----------
_memo = {"key": None, "at": 0, "out": {}}


def moves():
    """{종목: {날짜: 시장 가운데값을 뺀 등락률}}. 시장 전체가 오른 날을 '엮였다'고 착각하지 않게 뺀다."""
    last = daily.days()[-PARAMS["days"]:]
    key = (len(daily.data), last[-1] if last else 0)
    if _memo["key"] == key and time.monotonic() - _memo["at"] < 600:
        return _memo["out"]
    want, raw, day = set(last), {}, {}
    for s, b in list(daily.data.items()):
        d, c = b.d[-PARAMS["days"] - 1:], b.c[-PARAMS["days"] - 1:]
        raw[s] = r = {d[i]: c[i] / c[i - 1] - 1 for i in range(1, min(len(d), len(c))) if d[i] in want and c[i - 1]}
        for k, v in r.items():
            day.setdefault(k, []).append(v)
    mid = {k: statistics.median(v) for k, v in day.items()}
    out = {s: {k: v - mid[k] for k, v in r.items()} for s, r in raw.items()}
    _memo.update(key=key, at=time.monotonic(), out=out)
    return out


def corr(a, b):
    ks = [k for k in a if k in b]
    if len(ks) < 30:
        return None
    x, y = [a[k] for k in ks], [b[k] for k in ks]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sx, sy = sum((v - mx) ** 2 for v in x), sum((v - my) ** 2 for v in y)
    return sum((p - mx) * (q - my) for p, q in zip(x, y)) / (sx * sy) ** .5 if sx and sy else None


def mean(rows):
    day = {}
    for r in rows:
        for k, v in r.items():
            day.setdefault(k, []).append(v)
    return {k: sum(v) / len(v) for k, v in day.items() if len(v) * 2 >= len(rows)}


def fields(syms):
    """그룹 종목이 함께 든 좁은 분야. 같은 종목들로 묶인 상위 분야는 뺀다: [(id, 이름, 그룹 종목, 전체 수)]"""
    by, mem = {s["sectorId"]: s for s in themes.data["sectors"]}, themes.data["members"]
    need, own, got, used = 1 if len(syms) == 1 else 2, set(syms), [], []
    for k in sorted((k for k in mem if k in by), key=lambda k: len(mem[k])):
        ins = [s for s in syms if s in set(mem[k])] if own & set(mem[k]) else []
        if not by[k]["depth"] or len(ins) < need or not 1 < len(mem[k]) <= PARAMS["wide"] or set(ins) in used:
            continue
        used.append(set(ins))
        got.append((k, by[k]["name"], ins, len(mem[k])))
    return sorted(got, key=lambda x: (-len(x[2]), x[3]))


def usual(sym):
    b = daily.data[sym]
    L = [c * v for c, v in zip(b.c[-20:], b.v[-20:])]
    return sum(L) / len(L) if L else 0


def names(L, n=3):
    t = ", ".join(market.names.get(s, s) for s in L[:n])
    return t + (f" 외 {len(L) - n}개" if len(L) > n else "")


def related(gid):
    g = get(gid)
    syms = [s for s in (g or {"s": []})["s"] if s in daily.data]
    if not syms:
        return {"ties": [], "alone": [], "lead": None, "rows": []}
    P, mv, fs = PARAMS, moves(), fields(syms)
    whole = mean([mv[s] for s in syms if s in mv])
    surge = [k for k, v in whole.items() if v >= P["surge"]]
    # 그룹 안: 어느 분야로 묶였고, 누가 따로 노는지
    alone = []
    if len(syms) >= 3:
        for s in syms:
            r = corr(mv.get(s, {}), mean([mv[o] for o in syms if o != s and o in mv]))
            if r is not None and r < P["alone"]:
                alone.append([s, market.names.get(s, s)])
    rise = {s: daily.data[s].c[-1] / daily.data[s].c[-21] - 1 for s in syms if len(daily.data[s]) > 20 and daily.data[s].c[-21]}
    top = max(rise, key=rise.get, default=None)
    # 그룹 밖: 같은 분야이거나, 분야가 달라도 뚜렷하게 같이 움직인 종목
    inn = {}
    for f in fs:
        for s in themes.data["members"][f[0]]:
            inn.setdefault(s, []).append(f)
    own, rows = set(g["s"]), []
    for s, m in mv.items():
        if s in own or len(daily.data[s]) < 2:
            continue
        r, F = corr(m, whole), inn.get(s, [])
        if not F and (r or 0) < P["move"] or usual(s) < P["liquid"]:
            continue
        tie = max((len(f[2]) / len(syms) * (1 - f[3] / (2 * P["wide"])) for f in F), default=0)
        rows.append((tie + max(0, r or 0), s, r, F))
    out = []
    for sc, s, r, F in sorted(rows, key=lambda x: -x[0])[:P["top"]]:
        why, m = [], mv[s]
        for f in F[:2]:
            why.append(f"토스 '{f[1]}' 분야에 {names(f[2])}{'와 함께' if len(f[2]) > 3 else ' 종목과 함께'} 들어 있어요.")
        near = r is not None and r >= P["near"]
        hit = [k for k in surge if k in m]
        if near and len(hit) >= 3:
            why.append(f"최근 {P['days']}일 중 그룹이 시장보다 {P['surge']:.0%} 넘게 더 오른 {len(hit)}일 가운데 {sum(m[k] > 0 for k in hit)}일은 이 종목도 시장보다 더 올랐어요.")
        c = {o: corr(m, mv[o]) or 0 for o in syms if o in mv}
        best = max(c, key=c.get, default=None)
        if best and len(syms) > 1 and c[best] >= P["near"]:
            why.append(f"그룹에서는 {market.names.get(best, best)}의 주가와 가장 비슷하게 움직였어요.")
        elif not near:
            why.append("분야는 같지만 최근 주가는 그룹과 따로 움직였어요.")
        out.append({"s": s, "kind": "both" if F and near else "field" if F else "move", "field": F[0][1] if F else "", "why": why})
    return {"ties": [{"n": f[1], "in": [market.names.get(s, s) for s in f[2]], "all": f[3]} for f in fs[:4]], "alone": alone,
            "lead": [top, market.names.get(top, top), rise[top]] if top else None, "rows": out}


if __name__ == "__main__":      # 서버를 멈춘 채 붙여넣은 글로 바로 담는다: venv/bin/python groups.py < 글
    import sys
    try:
        market.names.update(market.load_names())
        load()
        got = edit({"op": "text", "t": sys.stdin.read()})
    except (OSError, ValueError) as e:
        sys.exit(f"담지 못했어요: {e}")
    for g in data["groups"]:
        print(f"{g['n']}: {len(g['s'])}종목")
    for m in got["miss"]:
        print(f"못 찾은 이름: {m['q']}" + (f" (비슷한 이름: {', '.join(n for _, n in m['like'])})" if m["like"] else ""))
