from datetime import date, timedelta

from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.accounts import INVESTABLE, AccountKind
from affordly.domain.balance_history import balance_history

START = date(2026, 1, 1)
# No two neighbours are far enough apart to be a gap.
moved = st.dictionaries(
    st.integers(0, 60).map(lambda n: START + timedelta(days=n)),
    st.integers(-1_000_000, 1_000_000),
    min_size=2,
)
kinds = st.sampled_from([kind for kind in AccountKind if kind not in INVESTABLE])


@given(kinds, moved, st.integers(-1_000_000, 1_000_000), st.data())
def test_rolling_back_then_forward_returns_the_known_balance(
    kind: AccountKind, amounts: dict[date, int], balance: int, data: st.DataObject
) -> None:
    first, last = min(amounts), max(amounts)
    known_on = first + timedelta(days=data.draw(st.integers(0, (last - first).days)))
    [line] = balance_history(kind, {known_on: balance}, amounts, []).lines
    assert {point.day: point.cents for point in line}[known_on] == balance
    assert (line[0].day, line[-1].day) == (first, last)
    [forward] = balance_history(kind, {first: line[0].cents}, amounts, []).lines
    [back] = balance_history(kind, {last: line[-1].cents}, amounts, []).lines
    assert forward == back == line
