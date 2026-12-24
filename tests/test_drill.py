import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import drill
from test_box import bar, setup


def test_make_hides_future_and_grades():
    c = setup(9480, 60_000)
    c += [bar(i, 9480, 9800 if i == 29 else 9500, 50_000) for i in range(27, 40)]
    qs = drill.make({"A": c}, {"A": "테스트"})
    buy = next(q for q in qs if q["answer"] == "break")
    assert buy["end"] == "target" and len(buy["after"]["d"]) == len(buy["question"]["d"]) + drill.AHEAD
    assert buy["question"]["d"][-1][0] == "11:10"
