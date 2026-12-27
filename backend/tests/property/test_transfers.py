from datetime import date, timedelta

from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.accounts import AccountKind
from affordly.domain.categorize import merchant_key
from affordly.domain.sorting import decide
from affordly.domain.sorting_types import Row
from affordly.domain.transfers import MAX_DAYS_APART, pair_moves

ACCOUNTS = (
    ("everyday", AccountKind.CHEQUING),
    ("rainy day", AccountKind.SAVINGS),
    ("visa", AccountKind.CREDIT_CARD),
    ("mastercard", AccountKind.CREDIT_CARD),
)
WORDS = (
    "TD VISA PREAUTH PYMT",
    "PAYMENT THANK YOU",
    "TFR-TO 6112",
    "DEPOSIT",
    "KESTREL & CO",
    "WINNERS #221",
    "INTERAC E-TRANSFER SAM",
    "RETAIL INTEREST",
    "NORTHSHORE PAYROLL",
)


def build(key: int, account: tuple[str, AccountKind], day: int, words: str, cents: int) -> Row:
    posted_on = date(2026, 3, 1) + timedelta(days=day)
    return Row(str(key), account[0], account[1], posted_on, words, merchant_key(words), cents)


# Few amounts and days, so ties and competing halves come up all the time.
histories = st.lists(
    st.tuples(
        st.sampled_from(ACCOUNTS),
        st.integers(0, 9),
        st.sampled_from(WORDS),
        st.sampled_from([-5_000, 5_000, -700, 700]),
    ),
    max_size=25,
).map(lambda found: [build(key, *item) for key, item in enumerate(found)])


@given(histories, st.randoms())
def test_the_order_rows_arrive_in_never_matters(rows: list[Row], rng: object) -> None:
    shuffled = list(rows)
    rng.shuffle(shuffled)  # type: ignore[attr-defined]
    assert pair_moves(rows) == pair_moves(shuffled)
    assert decide(rows, set(), {}, {}, []) == decide(shuffled, set(), {}, {}, [])


@given(histories)
def test_every_pair_is_one_to_one_equal_and_close(rows: list[Row]) -> None:
    by_id = {row.id: row for row in rows}
    pairs = pair_moves(rows)
    for one, other in pairs.items():
        assert pairs[other] == one
        assert by_id[one].amount_cents == -by_id[other].amount_cents
        assert by_id[one].account_id != by_id[other].account_id
        assert abs(by_id[one].posted_on - by_id[other].posted_on).days <= MAX_DAYS_APART
