"""Decides whether a query result matches the correct answer.

Results are compared, not SQL text, because many different queries are correct.

- Column names and column order do not matter.
- Extra columns are allowed (for example an id next to a name).
- Extra or missing rows are not allowed.
- Row order matters only for questions that ask for a ranking or date order.
- Numbers may differ by normal rounding: 0.005, or 0.01% for large values.
"""

import math
from itertools import permutations


def is_correct(rows: list[list], item: dict) -> bool:
    expected = item["answer"]
    if len(rows) != len(expected):
        return False
    if not expected:
        return True
    if item.get("swappable"):  # pairs such as (A, B) and (B, A) mean the same
        rows = [_sort_text(row) for row in rows]
        expected = [_sort_text(row) for row in expected]

    match_rows = _match_in_order if item["ordered"] else _match_any_order
    expected_columns = list(zip(*expected, strict=True))
    actual_columns = list(zip(*rows, strict=True))
    wanted = range(len(expected_columns))
    # Skip column pairs that cannot match, so wide results stay fast.
    possible = {
        (e, a)
        for e in wanted
        for a in range(len(actual_columns))
        if match_rows([[v] for v in actual_columns[a]], [[v] for v in expected_columns[e]])
    }
    useful = sorted({a for _, a in possible})
    return any(
        all((e, a) in possible for e, a in zip(wanted, choice, strict=True))
        and match_rows([[row[a] for a in choice] for row in rows], expected)
        for choice in permutations(useful, len(expected_columns))
    )


def _match_in_order(actual: list[list], expected: list[list]) -> bool:
    return all(_same_row(a, e) for a, e in zip(actual, expected, strict=True))


def _match_any_order(actual: list[list], expected: list[list]) -> bool:
    remaining = list(actual)
    for row in expected:
        index = next((i for i, other in enumerate(remaining) if _same_row(other, row)), None)
        if index is None:
            return False
        remaining.pop(index)
    return True


def _same_row(actual: list, expected: list) -> bool:
    return all(_same_value(a, e) for a, e in zip(actual, expected, strict=True))


def _same_value(actual, expected) -> bool:
    if _is_number(actual) and _is_number(expected):
        if isinstance(actual, int) and isinstance(expected, int):
            return actual == expected
        return math.isclose(actual, expected, rel_tol=1e-4, abs_tol=0.005)
    return type(actual) is type(expected) and actual == expected


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _sort_text(row: list) -> list:
    text = iter(sorted(value for value in row if isinstance(value, str)))
    return [next(text) if isinstance(value, str) else value for value in row]
