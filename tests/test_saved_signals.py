"""서버를 다시 켜도 지난 일봉 목록이 남는지 확인한다."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server


def test_signals_survive_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "SAVED", str(tmp_path / "s.json"))
    monkeypatch.setattr(server, "state", {**server.state, "signals": [{"symbol": "A", "price": 1.0}], "scanned_at": "2026-12-22T15:40:00+09:00", "universe": 9})
    server.save_signals()
    server.state.update(signals=[], scanned_at=None, universe=0)
    server.load_signals()
    assert server.state["signals"] == [{"symbol": "A", "price": 1.0}] and server.state["universe"] == 9
    (tmp_path / "s.json").write_text("{broken")
    server.load_signals()                                   # 깨진 파일이어도 서버는 켜진다
    assert server.state["universe"] == 9
