import datetime as dt, json, random
import pytest
import daily, groups, market, themes


def fill(series):
    """{종목: 하루 등락률 목록} -> 저장소."""
    day0 = dt.date(2026, 9, 1)
    for s, rs in series.items():
        p, rows = 10000.0, []
        for i, r in enumerate(rs):
            p *= 1 + r
            rows.append({"t": (day0 + dt.timedelta(days=i)).isoformat(), "o": p, "h": p, "l": p, "c": p, "v": 1e6})
        daily.data[s] = daily.Bars(rows)
        market.names[s] = s


@pytest.fixture
def stocks(monkeypatch):
    monkeypatch.setattr(market, "names", {})
    rnd = random.Random(1)
    wave = [rnd.gauss(0, .03) for _ in range(80)]
    noise = lambda k: [rnd.gauss(0, k) for _ in range(80)]
    ride = lambda: [a + b for a, b in zip(wave, noise(.005))]
    fill({"가": ride(), "나": ride(), "다": [-.3 * w for w in wave], "동행": ride(), "같은분야": noise(.02), "넓은분야": noise(.02), **{f"x{i}": noise(.01) for i in range(150)}})
    themes.data.update(sectors=[{"sectorId": "0", "name": "대분류", "depth": 0, "parentSectorId": None}, {"sectorId": "1", "name": "장비", "depth": 1, "parentSectorId": "0"},
                                {"sectorId": "2", "name": "너무 넓음", "depth": 1, "parentSectorId": "0"}],
                       members={"0": list(daily.data), "1": ["가", "나", "같은분야"], "2": ["가", "나", "넓은분야"] + [f"x{i}" for i in range(150)]})


def test_paste_makes_groups_and_reports_unknown_names(monkeypatch):
    monkeypatch.setattr(market, "names", {"1": "삼성전자", "2": "SK하이닉스", "3": "한미반도체", "4": "레인보우로보틱스"})
    r = groups.edit({"op": "text", "t": "[반도체]\n삼성전자\nsk 하이닉스, 한미반도\n로봇: 레인보우로보틱스, 삼성전자\n"})
    assert [(g["n"], g["s"]) for g in groups.data["groups"]] == [("반도체", ["1", "2"]), ("로봇", ["4", "1"])]
    assert r["added"] == 4 and r["miss"][0]["q"] == "한미반도" and r["miss"][0]["like"] == [["3", "한미반도체"]]
    groups.edit({"op": "text", "t": "[반도체]\n삼성전자\n한미반도체"})       # 다시 붙여도 두 번 담기지 않는다
    assert groups.data["groups"][0]["s"] == ["1", "2", "3"]
    kept = json.dumps(groups.data)
    groups.data["groups"] = []
    groups.load()
    assert json.dumps(groups.data) == kept


def test_edit_refuses_bad_input_and_rolls_back(monkeypatch):
    monkeypatch.setattr(market, "names", {"1": "가"})
    gid = groups.edit({"op": "new", "n": "하나"})["id"]
    for b in ({"op": "text", "t": "가"}, {"op": "add", "id": gid, "s": "없음"}, {"op": "new", "n": " "}, {"op": "name", "id": "없음", "n": "x"}):
        with pytest.raises(ValueError):
            groups.edit(b)
    monkeypatch.setattr(groups, "save", lambda: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        groups.edit({"op": "add", "id": gid, "s": "1"})
    assert groups.data["groups"][0]["s"] == []


def test_broken_file_is_kept_aside():
    open(groups.PATH, "w").write("{")
    groups.load()
    assert open(groups.PATH + ".bad").read() == "{"


def test_related_explains_why(stocks):
    gid = groups.edit({"op": "text", "t": "[내것]\n가\n나\n다"})["id"]
    r = groups.related(gid)
    got = {x["s"]: x for x in r["rows"]}
    assert got["동행"]["kind"] == "move" and "일은 이 종목도" in got["동행"]["why"][0]
    assert got["같은분야"]["kind"] == "field" and "'장비' 분야" in got["같은분야"]["why"][0]
    assert "넓은분야" not in got and not set(got) & {"가", "나", "다"}
    assert r["ties"] == [{"n": "장비", "in": ["가", "나"], "all": 3}] and r["alone"] == [["다", "다"]]


def test_empty_group_has_no_related(stocks):
    assert groups.related(groups.edit({"op": "new", "n": "빈"})["id"])["rows"] == []


def test_paste_survives_lost_line_breaks_and_code_fences():
    want = [("로봇", ["가", "나 다"]), ("AI 의료", ["라"])]
    for t in ("[로봇] 가, 나 다 [AI 의료] 라", "```\n[로봇]\n가, 나 다\n\n[AI 의료]\n라\n```", "[로봇]\r\n가\r\n나 다\r\n[AI 의료]\r\n라"):
        assert groups.parse(t) == want


def test_paste_waits_for_names(monkeypatch):
    monkeypatch.setattr(market, "names", {})
    with pytest.raises(ValueError, match="1분 뒤"):
        groups.edit({"op": "text", "t": "[로봇]\n가"})
    assert groups.data["groups"] == []
