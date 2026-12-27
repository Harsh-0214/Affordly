"""How Canadian banks word fees, card payments and moves between a person's own accounts.

Banks print the same thing in many ways, in English and French. Every function takes the
description as the bank wrote it. A negative amount is money out.
"""

import re
import unicodedata

# Companies that lend on cards but are not shops, so their name next to a card's name is safe
# in either order: "TD VISA" and "VISA DESJARDINS".
_BANK_NAMES = (
    "TD CANADA TRUST|TD|RBC|ROYAL BANK|BANQUE ROYALE|CIBC|BMO|BANK OF MONTREAL|"
    "BANQUE DE MONTREAL|SCOTIABANK|SCOTIA|BANK OF NOVA SCOTIA|BANQUE SCOTIA|NATIONAL BANK|"
    "BANQUE NATIONALE|NBC|BNC|DESJARDINS|TANGERINE|SIMPLII FINANCIAL|SIMPLII|MBNA|CAPITAL ONE|"
    "PC FINANCIAL|PCF|PC|PRESIDENT'?S CHOICE FINANCIAL|PRESIDENT'?S CHOICE|NEO FINANCIAL|NEO|"
    "BRIM|HOME TRUST|LAURENTIAN BANK|LAURENTIAN|BANQUE LAURENTIENNE|HSBC|ATB|VANCITY|"
    "COAST CAPITAL|MERIDIAN|SERVUS|COLLABRIA|FAIRSTONE|EQ BANK|WEALTHSIMPLE|TRIANGLE|CTFS|"
    "ROGERS BANK"
)
_BANK = rf"({_BANK_NAMES})"
# Shops and phone companies with their own card. "CANADIAN TIRE #123" is still a shop.
_STORE = (
    r"(CANADIAN TIRE( BANK)?|CDN TIRE|WAL-?MART|COSTCO|ROGERS|HUDSON'?S BAY|HBC|AMAZON|WESTJET)"
)
_NETWORK = r"(VISA|MASTER ?CARD|AMEX|AMERICAN EXPRESS)"
_PAID = r"(PAYMENTS?|PAYMT|PYMT|PMT|PAY|PAIEMENTS?|PMNT)"
_ANY_WORD = r"( [^ ]+)?"
# "MC" can also start a name, as in "MC DONALDS", so it needs more around it.
_SHORT = r"(MC|M/C)"

_CARD_PAYMENT = re.compile(
    "|".join(
        (
            # "TD CASH BACK VISA", "ROGERS WORLD ELITE MASTERCARD".
            rf"\b({_BANK}|{_STORE}) ([A-Z'&+-]+ ){{0,3}}({_NETWORK}|{_SHORT})\b",
            rf"\b({_NETWORK}|{_SHORT}) {_BANK}\b",
            rf"\b{_SHORT} {_PAID}\b",
            rf"\b(PAYMENTS?|PYMT|PMT|PMNT|PAIEMENTS?|BILL PAY) {_SHORT}$",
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
# Something bought, whoever sold it.
_PURCHASE = re.compile(
    r"\bPOS\b|\bPURCHASE\b|\bACHAT\b|\bCONTACTLESS\b|\bSANS CONTACT\b|\bINTERAC FLASH\b|"
    r"\b(VISA|MASTER ?CARD|MC) DEBIT\b|\bDEBIT (VISA|MASTER ?CARD|MC)\b"
)
_NOT_CARD_PAYMENT = re.compile(
    r"\bPREPAID\b|\bPREPAYEE?\b|\bGIFT ?CARDS?\b|\bCARTES?[ -]CADEAUX?\b|"
    r"\b(APPLE|GOOGLE|SAMSUNG) PAY\b|\bPAYPAL\b|\bINSUR|\bASSURANCE\b|\bPROTECTION\b|\bTRAVEL\b"
)

# Money onto a card that says it is a payment came from the person. Thanks alone do not say so.
_ONTO_CARD = re.compile(r"\b(PAYMENTS?|PAYMT|PYMT|PMT|PMNT|PAIEMENTS?)\b")
_NOT_ONTO_CARD = re.compile(r"\bPAYPAL\b|\bGOOGLE PAY\b|\bAPPLE PAY\b|\bINTEREST\b")
_SENT_BACK = re.compile(
    rf"\b{_PAID} (REVERS|RETURN)|\b(RETURNED|REVERSED|DISHONOU?RED) {_PAID}\b|"
    rf"\b(REVERSAL|RETURN) OF {_PAID}\b"
)
_THANKS = re.compile(
    rf"\b{_PAID}( -)? (RECEIVED|RECU|THANK YOU|MERCI)\b|\b({_NETWORK}|CREDIT CARD) PAYMENT\b"
)

_TRANSFER = r"((?<![A-Z0])TRANSFERT?|\b(TFR|TRF|TRSF|XFER)\b)"
_OWN_ACCOUNT = (
    r"\b(TO|FROM|VERS|DE) (MY |MON |L')?"
    r"(SAVINGS?|CHEQUING|CHECKING|EPARGNE|COMPTE (CHEQUES?|EPARGNE))\b"
)
_INTO_PLAN = r"(CONTRIBUTION|DEPOSIT|COTISATION|DEPOT|VERSEMENT)"
_MOVE = re.compile(
    rf"{_TRANSFER}|\[CW\] ?TF\b|\bBR TO BR\b|{_OWN_ACCOUNT}|"
    r"\bENTRE (MES )?(COMPTES|FOLIOS)\b|\b(TFSA|RRSP|FHSA)\b|"
    # CELI is also part of shop names, so it has to say that money went in.
    rf"\b({_INTO_PLAN}|VERS|VIREMENT)( AU?| MON| LE)? (CELI|REER|CELIAPP)\b|"
    rf"\b(CELI|REER|CELIAPP) {_INTO_PLAN}\b|"
    rf"\bLOC {_PAID}\b|\bLINE OF CREDIT\b|(?<![A-Z0])(WEALTHSIMPLE|QUESTRADE)"
)
# The same word is used for paying other people, so on its own it needs the other half.
_VIREMENT = re.compile(r"\bVIREMENTS?\b")
# On a card, "AIRPORT TRANSFER" is a ride. Only these move borrowed money.
_MOVE_OFF_CARD = re.compile(
    rf"\bBALANCE TRANSFER|\bTRANSFERT DE SOLDE\b|\bCASH ADVANCE\b.*{_TRANSFER}|"
    rf"{_TRANSFER}.*\bCASH ADVANCE\b|{_OWN_ACCOUNT}"
)
_NOT_MOVE = re.compile(r"\bTAX\b|\bTAXE\b|\bINSUR|\bAIRPORT\b|\bAEROPORT\b|\bSHUTTLE\b")

# Money sent to a person could be rent, a gift or anything else, so we never guess unless the note
# says it is rent.
_PERSON_TO_PERSON = re.compile(
    r"\bE[- ]?(TRANSFER|TRNSFR|TFR|TRF|TRSF|TFER|XFER)|"
    r"\bINTERAC( -)? (TRANSFER|TRNSFR|TFR|TRF|TRSF|XFER|VIREMENT)|\bVIREMENTS? (PAR )?INTERAC\b|"
    r"\bENTRE PERSONNES\b|"
    # "VIREMENT ... /A JEAN", but not to a savings account.
    r"\bVIREMENT\b.*[ /](A|AU|DE|POUR) "
    r"(?!(MON |MES |MA |L'|LA |LE )?"
    rf"({_BANK}\b|COMPTE|EPARGNE|CHEQUE|CELI|REER|FONDS|SOLDE|FOLIO|VISA|MASTERCARD|PRET|MARGE|CREDIT|CARTE))"
    r"[A-Z]"
)
_RENT = re.compile(r"(?<!CAR )\b(RENT|LOYER)\b(?! A CAR)")
# Shop names are stored without "INTERAC" in front, so what is left may still name a person.
_MAY_NAME_A_PERSON = re.compile(rf"^({_TRANSFER}|VIREMENT)")

# Words that say nothing about who paid. Anything else could be an employer or a shop.
_GENERIC = (
    r"ACCESD|ACCOUNT|ACCT|AUTHORIZED|AUTO|AUTOMATIC|BANKING|BR|BRANCH|COMPTE|CPTE|CR|CREDIT|DEBIT|"
    r"DEP|DEPOSIT|DEPOT|DIVERS|DR|EFT|ELECTRONIC|ELECTRONIQUE|FDS|FROM|FUNDS|IN|INTERNET|MB|MEMO|"
    r"MISC|MOBILE|NO|ONLINE|OUT|PAD|PHONE|PRE|PREAUTH|PREAUTHORIZED|REF|RETRAIT|TELEPHONE|TO|WEB|"
    r"WITHDRAWAL|WWW|X+|\w*\d\w*"
)
_GENERIC_IN = re.compile(_GENERIC)
_GENERIC_OUT = re.compile(rf"{_GENERIC}|BILL|FACTURE|{_PAID}")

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
_CASH_OR_CHEQUE = re.compile(r"\b(ATM|ABM|CASH(?! ADVANCE)|CHEQUE|CHQ|MOBILE DEPOSIT|GUICHET)\b")
_CASH_BACK_CARD = re.compile(r"\bCASH ?BACK\b")
_BANK_WORDS = re.compile(rf"\b{_BANK}\b")
# These hold money too, but do not lend on cards.
_OTHER_BANKS = re.compile(r"\b(KOHO|WISE|EQ|REVOLUT|MOTUS ?BANK|MOTUSBANK|ALTERNA|OAKEN)\b")
_AROUND_A_BANK = re.compile(
    r"BANK|BANQUE|OF|DU|FINANCIAL|FINANCIERE|TRUST|CANADA|INC|LTD|PAYMENTS?|DIRECT|SAVINGS?|UNION"
)


def fold(text: str) -> str:
    """Upper case without accents, so "Métro" and "METRO" match."""
    if text.isascii():
        return " ".join(text.upper().split())
    decomposed = unicodedata.normalize("NFKD", text.upper())
    return " ".join("".join(ch for ch in decomposed if not unicodedata.combining(ch)).split())


def is_person_to_person(description: str) -> bool:
    return bool(_PERSON_TO_PERSON.search(fold(description)))


def is_rent_to_a_person(description: str) -> bool:
    """An e-transfer whose note says what it was for, as in "E-TRANSFER RENT M SINGH"."""
    return is_person_to_person(description) and bool(_RENT.search(fold(description)))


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
    if is_fee(text, amount_cents) or _PURCHASE.search(text):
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


def names_a_card(description: str) -> bool:
    """Whether it says which card, such as "WALMART MASTERCARD PAYMENT"."""
    return bool(_CARD_PAYMENT.search(fold(description)))


def is_move_wording(description: str, amount_cents: int, *, on_card: bool = False) -> bool:
    """Words for a transfer between accounts. An e-transfer usually goes to someone else.

    A loan or a line of credit is not a card here, since nobody shops with one.
    """
    text = fold(description)
    if on_card and amount_cents < 0:
        found = _MOVE_OFF_CARD.search(text)
    else:
        found = _MOVE.search(text) or _VIREMENT.search(text)
    return bool(found) and not (
        _PERSON_TO_PERSON.search(text)
        or _PURCHASE.search(text)
        or _NOT_MOVE.search(text)
        or _PAYROLL.search(text)
        or _GOVERNMENT.search(text)
        or _INTEREST.search(text)
        or is_fee(text, amount_cents)
    )


def needs_other_half(description: str) -> bool:
    """A bare "VIREMENT" may go to anyone, so it is a move only when the other half turns up."""
    text = fold(description)
    return bool(_VIREMENT.search(text)) and not _MOVE.search(text)


def may_name_a_person(merchant: str) -> bool:
    """For a stored shop name, which has lost words such as "INTERAC" from its start."""
    return is_person_to_person(merchant) or bool(_MAY_NAME_A_PERSON.search(fold(merchant)))


def says_nothing(description: str, amount_cents: int) -> bool:
    """Only words such as "DEPOSIT", a bank's name or numbers, so it could be either account."""
    text = _BANK_WORDS.sub(" ", fold(description))
    generic = _GENERIC_OUT if amount_cents < 0 else _GENERIC_IN
    return all(generic.fullmatch(word) for word in re.split(r"[^A-Z0-9]+", text) if word)


def names_only_a_bank(description: str) -> bool:
    """A bank and nobody else, such as "TANGERINE". It is most likely the person's own money."""
    text = fold(description)
    left = _OTHER_BANKS.sub(" ", _BANK_WORDS.sub(" ", text))
    return left != text and all(
        _AROUND_A_BANK.fullmatch(word) or _GENERIC_IN.fullmatch(word)
        for word in re.split(r"[^A-Z0-9]+", left)
        if word
    )


def cannot_be_a_move(description: str) -> bool:
    """Wording that says where the money came from or went, and it was not the person."""
    text = fold(description)
    if names_a_card(text):
        # "TD CASH BACK VISA" is the name of a card, not money back.
        text = _CASH_BACK_CARD.sub(" ", text)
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
            _PURCHASE,
        )
    )
