"""How Canadian banks word fees, card payments and moves between a person's own accounts.

Banks print the same thing in many ways, in English and French. Every function takes the
description as the bank wrote it. A negative amount is money out.
"""

import re
import unicodedata

# Companies that lend on cards but are not shops, so their name next to a card's name is safe
# in either order: "TD VISA" and "VISA DESJARDINS".
_BANK = (
    r"(TD|TD CANADA TRUST|RBC|ROYAL BANK|BANQUE ROYALE|CIBC|BMO|BANK OF MONTREAL|"
    r"BANQUE DE MONTREAL|SCOTIA|SCOTIABANK|BANK OF NOVA SCOTIA|BANQUE SCOTIA|NATIONAL BANK|"
    r"BANQUE NATIONALE|NBC|BNC|DESJARDINS|TANGERINE|SIMPLII|SIMPLII FINANCIAL|MBNA|CAPITAL ONE|"
    r"PC|PCF|PC FINANCIAL|PRESIDENT'?S CHOICE|PRESIDENT'?S CHOICE FINANCIAL|NEO|NEO FINANCIAL|"
    r"BRIM|HOME TRUST|LAURENTIAN|LAURENTIAN BANK|BANQUE LAURENTIENNE|HSBC|ATB|VANCITY|"
    r"COAST CAPITAL|MERIDIAN|SERVUS|COLLABRIA|FAIRSTONE|EQ BANK|WEALTHSIMPLE|TRIANGLE|CTFS|"
    r"ROGERS BANK)"
)
# Shops and phone companies with their own card. "CANADIAN TIRE #123" is still a shop.
_STORE = (
    r"(CANADIAN TIRE( BANK)?|CDN TIRE|WAL-?MART|COSTCO|ROGERS|HUDSON'?S BAY|HBC|AMAZON|WESTJET)"
)
_NETWORK = r"(VISA|MASTER ?CARD|AMEX|AMERICAN EXPRESS)"
_PAID = r"(PAYMENTS?|PAYMT|PYMT|PMT|PAY|PAIEMENTS?|PMNT)"
_ANY_WORD = r"( [^ ]+)?"

_CARD_PAYMENT = re.compile(
    "|".join(
        (
            rf"\b({_BANK}|{_STORE}) ([A-Z]+ )?{_NETWORK}\b",
            rf"\b{_BANK} (MC|M/C)\b",
            rf"\b{_NETWORK} {_BANK}\b",
            rf"\b{_NETWORK}{_ANY_WORD}{_ANY_WORD} {_PAID}\b",
            rf"\b(PAYMENTS?|PYMT|PMT|PMNT|PAIEMENTS?|BILL PAY){_ANY_WORD} {_NETWORK}\b",
            r"\bCREDIT CARDS?\b",
            r"\bCARTES? DE CREDIT\b",
            r"\bCARD PRODUCTS\b",
            # These only lend on cards, so the name says enough. A bare "VISA" does not.
            r"\bAMEX( CARDS?| BANK| CANADA|$)",
            r"\bAMERICAN EXPRESS\b",
            r"\bMBNA\b",
            r"\bCAPITAL ONE\b",
            r"\bROGERS BANK\b",
            r"\bCANADIAN TIRE (BANK|FINANCIAL)\b",
        )
    )
)
_NOT_CARD_PAYMENT = re.compile(
    r"\bVISA DEBIT\b|\bDEBIT (VISA|MASTER ?CARD)\b|\b(VISA|MASTER ?CARD) DEBIT\b|\bPREPAID\b|"
    r"\bPREPAYEE?\b|\bGIFT ?CARDS?\b|\bCARTES?[ -]CADEAUX?\b|\bPOS\b|\bPURCHASE\b|\bACHAT\b|"
    r"\b(APPLE|GOOGLE|SAMSUNG) PAY\b|\bPAYPAL\b|\bINSUR|\bASSURANCE\b|\bPROTECTION\b|\bTRAVEL\b"
)

# Money onto a card that says it is a payment came from the person.
_ONTO_CARD = re.compile(r"\b(PAYMENTS?|PAYMT|PYMT|PMT|PMNT|PAIEMENTS?|THANK YOU|MERCI)\b")
_NOT_ONTO_CARD = re.compile(r"\bPAYPAL\b|\bGOOGLE PAY\b|\bAPPLE PAY\b|\bINTEREST\b")
_SENT_BACK = re.compile(
    rf"\b{_PAID} (REVERS|RETURN)|\b(RETURNED|REVERSED|DISHONOU?RED) {_PAID}\b|"
    rf"\b(REVERSAL|RETURN) OF {_PAID}\b"
)
_THANKS = re.compile(
    rf"\b{_PAID}( -)? (RECEIVED|RECU|THANK YOU|MERCI)\b|\b({_NETWORK}|CREDIT CARD) PAYMENT\b"
)

_MOVE = re.compile(
    r"(?<![A-Z0])TRANSFER|\bTFR\b|\bTRF\b|\bXFER\b|\bBR TO BR\b|\bVIREMENTS?\b|"
    r"\b(TO|FROM|VERS) (MY )?(SAVINGS?|CHEQUING|CHECKING|EPARGNE)\b|"
    r"\b(TFSA|RRSP|FHSA|CELI|REER|CELIAPP)( CONTRIBUTION| DEPOSIT| COTISATION)?\b|"
    rf"\bLOC {_PAID}\b|\bLINE OF CREDIT\b|(?<![A-Z0])(WEALTHSIMPLE|QUESTRADE)"
)
_NOT_MOVE = re.compile(r"\bTAX\b|\bTAXE\b|\bINSUR")

# Money sent to a person could be rent, a gift or anything else, so we never guess.
_PERSON_TO_PERSON = re.compile(r"\bE-?(TRANSFER|TFR)|VIREMENT INTERAC")

_FEE = re.compile(
    r"\b(TRANSFER|TFR|TRF|XFER|SEND|ANNUAL|MONTHLY|MTHLY|MONTHLY PLAN|ACCOUNT|ATM|ABM|ITEM|NSF|"
    r"CASH ADVANCE|LATE|WIRE|STOP PAYMENT|OVERDRAFT|OVER-?LIMIT|OVER LIMIT|PAYMENT|PYMT|"
    r"CREDIT CARD|ADDITIONAL CARD|"
    r"CHEQUE|DISHONOU?RED|INACTIVE|FOREIGN TRANSACTION|INTERAC TRANSACTION|ABM TRANSACTION|"
    r"CURRENCY CONVERSION) FEES?\b|"
    r"\bSERVICE CHARGE|"
    r"\bFRAIS (BANCAIRES?|MENSUELS?|ANNUELS?|INTERAC|VIREMENT|"
    r"DE (SERVICE|GESTION|TENUE|TRANSACTION|VIREMENT|RETARD|PAIEMENT|COMPTE|CREDIT|GUICHET))\b"
)
_INTEREST = re.compile(r"\bINTERESTS?\b|\bINTERETS?\b|\bINT CHARGE")
_LATE = re.compile(rf"\bLATE {_PAID}\b|\b{_PAID} EN RETARD\b")

_PAYROLL = re.compile(r"\bPAYROLL\b|\bSALARY\b|\bSALAIRE\b|\bPAIE\b|\bPAY/PAY\b|\bDIRECT DEPOSIT\b")
_GOVERNMENT = re.compile(
    r"\bCANADA (CHILD|PENSION|FED|PRO|RIT|CARBON|WORKERS)|\bGOUV|\bGOV'?T?\b|\bGST\b|\bHST\b|"
    r"\bCRA\b|\bCCB\b|\bEI CANADA\b|\bEI BENEFIT|\bCPP\b|\bOAS\b|\bGIS\b|\bWSIB\b|\bTRILLIUM\b|"
    r"\bREVENU QUEBEC\b|\bRRQ\b|\bCARBON REBATE\b"
)
_MONEY_BACK = re.compile(
    r"\bREFUND|\bREMBOURSEMENT|\bREVERSAL\b|\bREBATE\b|\bCASH ?BACK\b|\bREMISE\b|\bADJUSTMENT\b"
)
_CASH_OR_CHEQUE = re.compile(r"\b(ATM|ABM|CASH|CHEQUE|CHQ|MOBILE DEPOSIT|GUICHET)\b")


def fold(text: str) -> str:
    """Upper case without accents, so "Métro" and "METRO" match."""
    if text.isascii():
        return " ".join(text.upper().split())
    decomposed = unicodedata.normalize("NFKD", text.upper())
    return " ".join("".join(ch for ch in decomposed if not unicodedata.combining(ch)).split())


def is_person_to_person(description: str) -> bool:
    return bool(_PERSON_TO_PERSON.search(fold(description)))


def is_fee(description: str, amount_cents: int) -> bool:
    """A charge from the bank itself, even when it names a payment or a transfer.

    Interest coming in was earned, so only interest going out counts.
    """
    text = fold(description)
    if _FEE.search(text):
        return True
    if amount_cents > 0 or "MORTGAGE" in text or "HYPOTHEQUE" in text:
        return False
    return bool(_INTEREST.search(text) or _LATE.search(text))


def is_card_payment(description: str, amount_cents: int, *, on_card: bool) -> bool:
    """Paying off the person's own card, seen from the account it came from or from the card."""
    text = fold(description)
    if is_fee(text, amount_cents):
        return False
    if on_card:
        if amount_cents < 0:
            return bool(_SENT_BACK.search(text))
        return bool(_ONTO_CARD.search(text)) and not (
            _NOT_ONTO_CARD.search(text) or _MONEY_BACK.search(text)
        )
    if _PERSON_TO_PERSON.search(text) or _NOT_CARD_PAYMENT.search(text):
        return False
    return bool((_CARD_PAYMENT if amount_cents < 0 else _THANKS).search(text))


def is_move_wording(description: str, amount_cents: int) -> bool:
    """Words for a transfer between accounts. An e-transfer usually goes to someone else."""
    text = fold(description)
    return bool(_MOVE.search(text)) and not (
        _PERSON_TO_PERSON.search(text)
        or _NOT_MOVE.search(text)
        or _PAYROLL.search(text)
        or _GOVERNMENT.search(text)
        or _INTEREST.search(text)
        or is_fee(text, amount_cents)
    )


def cannot_be_a_move(description: str) -> bool:
    """Wording that says where the money came from or went, and it was not the person."""
    text = fold(description)
    return any(
        pattern.search(text)
        for pattern in (
            _FEE,
            _INTEREST,
            _LATE,
            _PAYROLL,
            _GOVERNMENT,
            _MONEY_BACK,
            _CASH_OR_CHEQUE,
        )
    )
