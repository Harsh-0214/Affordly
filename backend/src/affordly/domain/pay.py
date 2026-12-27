"""Pay from work, found among the money that comes in.

`find_pay` says which rows are pay. `pay_summary` turns those rows into who pays, how much, how
often and when next. `pay_offer` decides if that is worth asking the person about.
"""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence, Set
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise
from statistics import median_low

from affordly.domain.accounts import AccountKind
from affordly.domain.bank_words import names_only_a_bank
from affordly.domain.categories import Category
from affordly.domain.ledger import Entry
from affordly.domain.periods import Month, PayFrequency, monthly_pay, next_pay_on_or_after
from affordly.domain.sorting_types import Row

PAID_INTO = frozenset({AccountKind.CHEQUING, AccountKind.SAVINGS})
LEAST_PAY_CENTS = 10_000
PAYS_FOR_A_PATTERN = 3
QUIET_DAYS = 45
RECENT_PAYS = 5
PAYS_FOR_A_RHYTHM = 8


def _words(*patterns: str) -> re.Pattern[str]:
    return re.compile("|".join(patterns))


# Payroll in so many words. It counts even from a tax office or a benefits office, who have staff
# to pay too.
_PAYROLL = _words(r"\bPAYROLL", r"\bSALARY\b", r"\bSALAIRE", r"\bPAIE\b", r"\bWAGES?\b")
_PAY = _words(r"\bPAY\b")
_WALLETS = _words(
    r"\b(APPLE|GOOGLE|G|SAMSUNG|SHOP|AMAZON|BILL|CARD|VISA|MASTERCARD|AMEX|AUTO|PRE)[ -]?PAY\b",
    r"\bPAY[ -]?(PAL|BRIGHT|BACK|PARKING)\b",
    r"\b(AFFIRM|KLARNA|AFTERPAY|SEZZLE)\b",
)
# Winnings and borrowed money. "PAYDIRECT" is how banks print money from betting sites.
_BETS_AND_LOANS = _words(
    r"\bPAY ?DIRECT\b(?! DEP)", r"\bGIGADAT", r"\bBET ?365", r"\bSTAKE\b", r"\bOLG\b",
    r"\bBCLC\b", r"\bPLAY ?NOW\b", r"\bLOTT?O", r"\bLOTTER", r"\bCASINO", r"\bPOKER",
    r"\bBETTING\b", r"\bPAY ?DAY", r"\bADVANCES?\b", r"\bLOANS?\b", r"\bMONEY MART\b",
)  # fmt: skip
_WEAK = _words(r"\bDIRECT DEP(OSIT)?\b", r"\bDIR\.? DEP\b", r"\bDEPOT DIRECT\b", r"\bDEP\b")

_NEVER = _words(
    # Money from a person, or money that comes back.
    r"\bE[ -]?(TRANSFER|TRF|TFR)", r"\bINTERAC\b", r"\bEMT\b",
    r"\bRETURN(ED)?\b", r"\bNSF\b", r"\bREVERS(AL|ED)\b", r"\bREFUND", r"\bRFND\b",
    r"\bREMBOURSEMENT", r"\bREBATE", r"\bCASH ?BACK\b", r"\bREWARDS?\b",
    # Money the bank pays.
    r"\bINTERESTS?\b", r"\bINTERETS?\b", r"\bDIVIDENDE?S?\b", r"\bDIV\b",
    # Money the person took to the bank.
    r"\bCASH\b", r"\bCHEQUES?\b", r"\bCHECK\b", r"\bCHQ\b", r"\bMOBILE DEP", r"\bREMOTE DEP",
    r"\b(ATM|ABM)\b", r"\bCOUNTER DEP", r"\bBRANCH DEP",
)  # fmt: skip
_BENEFITS = _words(
    r"\b(GST|HST|CCB|CRA|ARC(?!')|EI|CPP|QPP|RRQ|RPC|OAS|GIS|WSIB|WCB|CNESST|OTB|CAI|ODSP|AISH)\b",
    r"\bWORKSAFE", r"\bTRILLIUM\b", r"\bCARBON\b", r"\bCLIMATE ACTION\b", r"\bCHILD (BEN|TAX)",
    r"\bCANADA (CHILD|PENSION)\b", r"\bEMPLOYMENT INS", r"\bOLD AGE\b", r"\bPENSION\b",
    r"\bCANADA\b.*\bAE\b", r"\bAE CANADA\b", r"\bASSURANCE[ -]EMPLOI\b",
    r"\bSOCIAL ASSIST", r"\bONTARIO WORKS\b", r"\bTAX\b", r"\bBENEFITS?\b",
)  # fmt: skip
_GOVERNMENT = _words(
    r"\bGOU?V\b", r"\bGOVT\b", r"\bGOVERNMENT\b", r"\bGOUVERNEMENT\b", r"\bPROV(INCE)?\b",
    r"\bMINISTRY\b", r"\bSERVICE CANADA\b", r"\bRECEIVER GENERAL\b", r"\bTREASURY\b",
    r"\bREVENUE?\b", r"^CANADA$",
)  # fmt: skip
# Regular money that is not from a job, unless it says it is pay.
_NOT_AN_EMPLOYER = _words(
    r"\bTRANSFER", r"\b(TFR|TRF|TSF)\b", r"\bTFR-", r"\bBR TO BR\b", r"\bVIREMENT\b",
    r"\bPAYMENT", r"\bPYMT\b", r"\bWEALTHSIMPLE\b", r"\bQUESTRADE\b", r"\bRRSP\b", r"\bTFSA\b",
    r"\bRENT\b", r"\bLOYER\b", r"\bLEASE\b", r"\bLOAN\b", r"\bMORTGAGE\b", r"\bSTUDENT\b",
    r"\bOSAP\b", r"\bBURSARY\b", r"\bSUPPORT\b", r"\bALIMONY\b", r"\bPAYPAL\b", r"\bSTRIPE\b",
    r"\bINSURANCE\b", r"\bASSURANCE\b", r"\bSUN ?LIFE\b", r"\bMANULIFE\b", r"\bCANADA LIFE\b",
    r"\bBLUE CROSS\b", r"\bGREEN SHIELD\b", r"\bCLAIMS?\b",
)  # fmt: skip
_COMPANY = _words(
    r"\b(INC|LTD|LTEE|LIMITED|LIMITEE|CORP|CORPORATION|LLC|LLP|CO|COMPANY|GROUP|GROUPE|HOLDINGS|"
    r"ENTERPRISES|SERVICES|SOLUTIONS|CONSULTING|STAFFING|STUDIOS?|DESIGN|TECHNOLOGIES|LOGISTICS|"
    r"CONSTRUCTION|FOODS|HOSPITAL|UNIVERSITY|COLLEGE|SCHOOL|FOUNDATION)\b"
)
_NOT_A_NAME = _words(
    r"\bPAYROLL( DEP(OSIT)?)?\b", r"\bSALARY\b", r"\bSALAIRE\b", r"\bPAIE\b", r"\bWAGES?\b",
    r"\bPAY\b", r"\bDIRECT\b", r"\bDIR\b", r"\bDEP(OSITS?)?\b", r"\bDEPOT\b", r"\bCREDIT\b",
    r"\bMISC\b", r"\bMEMO\b", r"\bDD\b",
)  # fmt: skip


def _plain(text: str) -> str:
    """Upper case without accents."""
    split = unicodedata.normalize("NFKD", text.upper())
    return " ".join("".join(ch for ch in split if not unicodedata.combining(ch)).split())


def employer_name(merchant: str) -> str:
    """Who pays, without the bank's own words. Empty when the bank gives no name."""
    left = re.sub(r"[/*.:]+", " ", _NOT_A_NAME.sub(" ", _plain(merchant)))
    return " ".join(left.split()).strip(" -")


def _says_payroll(text: str) -> bool:
    return bool(_PAYROLL.search(text))


def _could_be_pay(text: str) -> bool:
    if _NEVER.search(text):
        return False
    return _says_payroll(text) or not any(
        words.search(text) for words in (_BENEFITS, _WALLETS, _BETS_AND_LOANS)
    )


def _is_from_work(text: str) -> bool:
    return not (
        _GOVERNMENT.search(text) or _NOT_AN_EMPLOYER.search(text) or names_only_a_bank(text)
    )


def find_pay(
    rows: Sequence[Row], moves: Set[str], spending_shops: Set[str] = frozenset()
) -> set[str]:
    """The IDs of rows that are pay. Moves between own accounts never are.

    Where the person said a shop is spending, only payroll in so many words says otherwise.
    """
    pay: set[str] = set()
    unclear: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        if row.amount_cents <= 0 or row.kind not in PAID_INTO or row.id in moves:
            continue
        text = _plain(row.description)
        if not _could_be_pay(text):
            continue
        if _says_payroll(text):
            pay.add(row.id)
        elif row.merchant in spending_shops:
            continue
        elif _PAY.search(text):
            pay.add(row.id)
        elif _is_from_work(text):
            has_weak_word = bool(_WEAK.search(text))
            if has_weak_word and _COMPANY.search(text):
                pay.add(row.id)
            elif has_weak_word or employer_name(row.merchant):
                unclear[row.merchant].append(row)
    for deposits in unclear.values():
        pay.update(_regular(deposits))
    return pay


def _regular(deposits: Sequence[Row]) -> set[str]:
    """Deposits from one place that come like pay does: often, on time, and much the same."""
    big_enough = [row for row in deposits if row.amount_cents >= LEAST_PAY_CENTS]
    if len(big_enough) < PAYS_FOR_A_PATTERN:
        return set()
    middle = median_low(row.amount_cents for row in big_enough)
    alike = [row for row in big_enough if middle <= row.amount_cents * 2 <= middle * 4]
    # One odd bonus is fine. Amounts all over the place are not a paycheque.
    if len(alike) * 4 < len(big_enough) * 3:
        return set()
    days = sorted({row.posted_on for row in alike})
    if len(days) < PAYS_FOR_A_PATTERN or not _is_steady(days):
        return set()
    return {row.id for row in alike}


def _is_steady(days: Sequence[date]) -> bool:
    """Weekly, every two weeks or twice a month. Monthly could be a pension, rent or support."""
    gaps = [(later - earlier).days for earlier, later in pairwise(days)]
    typical = median_low(gaps)
    allowed = next(
        (range(low, high) for low, high in ((6, 9), (12, 18)) if low <= typical < high), None
    )
    return allowed is not None and sum(gap not in allowed for gap in gaps) * 4 <= len(gaps)


@dataclass(frozen=True)
class PaySource:
    name: str
    """In capitals, as the bank prints it. Empty if the bank gives no name."""
    amount_cents: int
    frequency: PayFrequency | None
    """None when there is no clear rhythm, such as casual shifts."""
    last_payday: date
    next_payday: date | None
    varies: bool
    recent_paydays: tuple[date, ...]

    @property
    def monthly_cents(self) -> int:
        """What it comes to in a month. With no rhythm we only count the one payment."""
        if self.frequency is None:
            return self.amount_cents
        return monthly_pay(self.amount_cents, self.frequency)


def pay_summary(entries: Iterable[Entry], today: date) -> list[PaySource]:
    """Everyone who pays this person now, the largest first."""
    by_source: dict[str, dict[date, int]] = defaultdict(lambda: defaultdict(int))
    for entry in entries:
        if entry.category == Category.PAY and entry.amount_cents > 0 and entry.posted_on <= today:
            # Pay can be split between two accounts on the same day.
            by_source[employer_name(entry.merchant)][entry.posted_on] += entry.amount_cents
    sources = [
        _source(name, paid, today)
        for name, paid in by_source.items()
        if (today - max(paid)).days <= QUIET_DAYS
    ]
    return sorted(sources, key=lambda source: (-source.monthly_cents, source.name))


def _source(name: str, paid: dict[date, int], today: date) -> PaySource:
    days = sorted(paid)
    recent = [paid[day] for day in days[-RECENT_PAYS:]]
    usual = median_low(recent)
    # A payday moved for a weekend or a holiday comes a few days early. It is not due again.
    after = max(today, days[-1] + timedelta(days=4))
    frequency, next_payday = _rhythm(days[-PAYS_FOR_A_RHYTHM:], after)
    return PaySource(
        name=name,
        amount_cents=usual,
        frequency=frequency,
        last_payday=days[-1],
        next_payday=next_payday,
        varies=any(abs(cents - usual) * 50 > usual for cents in recent),
        recent_paydays=tuple(days[-PAYS_FOR_A_RHYTHM:]),
    )


def _rhythm(days: Sequence[date], after: date) -> tuple[PayFrequency | None, date | None]:
    """How often pay comes, and the first payday from `after` on."""
    if len(days) < 2:
        return None, None
    typical = median_low((later - earlier).days for earlier, later in pairwise(days))
    if 6 <= typical <= 8:
        anchor, off = _best_anchor(days, 7)
        if _fits(off, days):
            return PayFrequency.WEEKLY, next_pay_on_or_after(anchor, PayFrequency.WEEKLY, after)
    elif 12 <= typical <= 18:
        anchor, off_grid = _best_anchor(days, 14)
        pair, off_dates = _best_dates(days)
        # Every two weeks is far more common, so it wins a tie.
        if sum(off_grid) <= sum(off_dates):
            if _fits(off_grid, days):
                following = next_pay_on_or_after(anchor, PayFrequency.BIWEEKLY, after)
                return PayFrequency.BIWEEKLY, following
        elif _fits(off_dates, days):
            months = (Month.of(after), Month.of(after).shift(1))
            coming = [day for month in months for day in _in_month(pair, month) if day >= after]
            return PayFrequency.SEMIMONTHLY, min(coming)
    elif 26 <= typical <= 35:
        # Pay moves a day or two earlier for a weekend, so the latest date is the real one.
        usual_day = max(days[-3:], key=lambda day: day.day)
        return PayFrequency.MONTHLY, next_pay_on_or_after(usual_day, PayFrequency.MONTHLY, after)
    return None, None


def _fits(off: Sequence[int], days: Sequence[date]) -> bool:
    return sum(days_off > 2 for days_off in off) * 4 <= len(days)


def _best_anchor(days: Sequence[date], step: int) -> tuple[date, list[int]]:
    """The payday whose steady count of days fits the others best, and how far off each one is."""

    def off(anchor: date) -> list[int]:
        past = [(day - anchor).days % step for day in days]
        return [min(count, step - count) for count in past]

    return _closest(sorted(days, reverse=True), off)


def _best_dates(days: Sequence[date]) -> tuple[tuple[int, int], list[int]]:
    """The two dates of the month that fit best, such as the 15th and the last day."""

    def off(pair: tuple[int, int]) -> list[int]:
        result = []
        for day in days:
            months = (Month.of(day).shift(shift) for shift in (-1, 0, 1))
            planned = (due for month in months for due in _in_month(pair, month))
            result.append(min(_days_off(day, due) for due in planned))
        return result

    # The usual pairs come first, so they win when several fit.
    usual = [(15, 31), (1, 15), (1, 16)]
    others = [(first, first + apart) for apart in (15, 14, 16) for first in range(1, 16)]
    return _closest(usual + others, off)


def _closest[T](options: Sequence[T], off: Callable[[T], list[int]]) -> tuple[T, list[int]]:
    best = min(options, key=lambda option: sum(off(option)))
    return best, off(best)


def _in_month(pair: tuple[int, int], month: Month) -> list[date]:
    return [date(month.year, month.month, min(day, month.days)) for day in pair]


def _days_off(day: date, planned: date) -> int:
    """Banks do not pay on weekends, so the Friday before or the Monday after is on time."""
    if planned.weekday() >= 5:
        friday = planned - timedelta(days=planned.weekday() - 4)
        if day in {friday, friday + timedelta(days=3)}:
            return 0
    return abs((day - planned).days)


@dataclass(frozen=True)
class KnownPay:
    """What the person typed or accepted, and what they said no to."""

    cents: int | None
    frequency: PayFrequency | None
    declined_cents: int | None
    declined_from: str | None = None
    """The `employer_key` they said no to. None covers everyone."""
    out_of_work_since: date | None = None
    """Set while they are between jobs, if we know the day they told us."""


def employer_key(name: str) -> str:
    """An employer's name, short enough to store."""
    return name[:60]


def _started_since(source: PaySource, day: date) -> bool:
    """One payday could be the last cheque from the job that ended. Two are a job."""
    return sum(payday > day for payday in source.recent_paydays) >= 2


def pay_offer(sources: Sequence[PaySource], known: KnownPay) -> PaySource | None:
    """The pay worth asking about, or None. Saying no holds until the pay really changes."""
    since = known.out_of_work_since
    current = [s for s in sources if s.frequency and (not since or _started_since(s, since))]
    if not current:
        return None
    # Only ever the largest, or saying no to one job would bring up the next.
    largest = current[0]
    said_no = known.declined_from in (None, employer_key(largest.name))
    if known.declined_cents and said_no and _is_close(largest.amount_cents, known.declined_cents):
        return None
    if known.cents is None or known.frequency is None:
        return largest
    if known.frequency == largest.frequency and _is_close(largest.amount_cents, known.cents):
        return None
    # Someone with two jobs may have typed what both come to.
    together = sum(source.monthly_cents for source in sources if source.frequency)
    if len(sources) > 1 and _is_close(together, monthly_pay(known.cents, known.frequency)):
        return None
    return largest


def _is_close(found: int, told: int) -> bool:
    """Within 10%."""
    return abs(found - told) * 10 <= told
