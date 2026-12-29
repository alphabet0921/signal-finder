"""테스트가 실제 저장 파일(daily.bin 등)을 건드리지 않게, 테스트마다 빈 저장소를 준다."""
import asyncio, os, sys
import pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import daily, flows, groups, law, market, screener, themes, trade


@pytest.fixture(autouse=True)
def world(tmp_path, monkeypatch):
    for m in (daily, market, flows, trade, groups, law):
        monkeypatch.setattr(m, "PATH", str(tmp_path / m.__name__))
    monkeypatch.setattr(daily, "data", {})
    monkeypatch.setattr(daily, "state", {**daily.state, "at": None, "ver": 0})
    monkeypatch.setattr(daily, "_lock", asyncio.Lock())
    monkeypatch.setattr(market, "data", {"days": {}, "flow": {"date": "", "KOSPI": [], "KOSDAQ": []}, "idx": {"KOSPI": {}, "KOSDAQ": {}}, "nets": {"KOSPI": [], "KOSDAQ": []}})
    monkeypatch.setattr(market, "markets", {})
    monkeypatch.setattr(market, "large", set())
    monkeypatch.setattr(themes, "data", {"at": 0, "themes": {}, "shares": {}, "sectors": [], "members": {}})
    monkeypatch.setattr(flows, "data", {"evening": "", "morning": "", "stocks": {}})
    monkeypatch.setattr(trade, "data", {"at": None, "day": "", "night": [], "swing": [], "past": [], "ver": trade.VER})
    monkeypatch.setattr(groups, "data", {"groups": []})
    monkeypatch.setattr(law, "data", {"asof": "", "final": False, "picks": [], "stats": {}, "history": []})
    monkeypatch.setattr(groups, "_memo", {"key": None, "at": 0, "out": {}})
    monkeypatch.setattr(screener, "hits", {})
    monkeypatch.setattr(daily, "_days", {"key": None, "out": []})
    monkeypatch.setattr(screener, "pool", {"bars": {}, "now": {}, "m1": {}})
    screener._cache.clear()
    screener._mins.clear()
