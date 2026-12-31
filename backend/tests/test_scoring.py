import json
from pathlib import Path

import pytest
from scoring import is_correct


def item(answer, ordered=False, **extra):
    return {"answer": answer, "ordered": ordered, **extra}


BIKES = [["Bikes", 10.5], ["Clothing", 20.25]]


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        pytest.param(BIKES, item(BIKES), id="identical"),
        pytest.param(BIKES[::-1], item(BIKES), id="row order ignored"),
        pytest.param([[10.5, "Bikes"], [20.25, "Clothing"]], item(BIKES), id="column order"),
        pytest.param([[1, "Bikes", 10.5], [2, "Clothing", 20.25]], item(BIKES), id="extra column"),
        pytest.param([[38.18]], item([[38.1807]]), id="rounded to two decimals"),
        pytest.param([[4]], item([[4.0]]), id="whole number as decimal"),
        pytest.param([], item([]), id="both empty"),
        pytest.param([["B", "A", 5]], item([["A", "B", 5]], swappable=True), id="swapped pair"),
    ],
)
def test_correct(rows, expected):
    assert is_correct(rows, expected)


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        pytest.param([[41]], item([[42]]), id="wrong number"),
        pytest.param([[1000001]], item([[1000000]]), id="counts must be exact"),
        pytest.param(BIKES[:1], item(BIKES), id="missing row"),
        pytest.param([*BIKES, ["Bikes", 10.5]], item(BIKES), id="extra row"),
        pytest.param(BIKES[::-1], item(BIKES, ordered=True), id="wrong ranking"),
        pytest.param([["Bikes", 20.25], ["Clothing", 10.5]], item(BIKES), id="values mixed up"),
        pytest.param([["Bikes"], ["Clothing"]], item(BIKES), id="missing column"),
        pytest.param([[0.3818]], item([[38.1807]]), id="fraction instead of percentage"),
        pytest.param([[None]], item([[0]]), id="null is not zero"),
        pytest.param([[True]], item([[1]]), id="true is not one"),
        pytest.param([], item([[0]]), id="no rows"),
    ],
)
def test_incorrect(rows, expected):
    assert not is_correct(rows, expected)


def test_every_saved_answer_matches_itself():
    path = Path(__file__).parent.parent / "evals" / "questions.json"
    for question in json.loads(path.read_text(encoding="utf-8")):
        assert is_correct(question["answer"], question)
