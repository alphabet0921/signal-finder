import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import paper


def test_resample_uses_end_time():
    m1 = [{"t": f"2026-12-24T09:0{i}:00+09:00", "o": i, "h": i + 1, "l": i - 1, "c": i, "v": 10} for i in range(1, 7)]
    three = paper.resample(m1, 3)
    assert [x["t"][11:] for x in three] == ["09:00", "09:03"] and three[0]["v"] == 30 and three[0]["c"] == 3
    assert len(paper.resample(m1, 1)) == 6 and len(paper.view(three)["d"]) == 2
