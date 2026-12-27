"""Typed access to lessons.json: what Learn teaches, and what the chat may lean on.

It also finds the lesson that fits a question, so the chat still helps with the AI off.
"""

import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from importlib.resources import files


@dataclass(frozen=True)
class Source:
    name: str
    url: str


@dataclass(frozen=True)
class KeyNumber:
    label: str
    value: str


@dataclass(frozen=True)
class Question:
    question: str
    answer: str


@dataclass(frozen=True)
class Move:
    title: str
    text: str


@dataclass(frozen=True)
class Lesson:
    id: str
    group: str
    title: str
    hook: str
    summary: str
    words: tuple[str, ...]
    """What people call it, for finding it. Never shown."""
    numbers: tuple[KeyNumber, ...]
    questions: tuple[Question, ...]
    moves: tuple[Move, ...]
    traps: tuple[str, ...]
    sources: tuple[Source, ...]

    def as_text(self) -> str:
        return "\n".join(
            [
                f"## {self.title} (id: {self.id})",
                self.summary,
                *(f"- {number.label}: {number.value}" for number in self.numbers),
                *(f"Q: {item.question}\nA: {item.answer}" for item in self.questions),
                *(f"Tip: {move.title}. {move.text}" for move in self.moves),
                *(f"Watch out: {trap}" for trap in self.traps),
            ]
        )


@dataclass(frozen=True)
class QuickTip:
    text: str
    lesson: str
    months: tuple[int, ...]
    """When it matters most. Empty means any time."""
    until: date | None
    """The last day it is true."""


@dataclass(frozen=True)
class Library:
    last_verified: date
    how_verified: str
    lessons: tuple[Lesson, ...]
    tips: tuple[QuickTip, ...]

    def as_text(self) -> str:
        return "\n\n".join(lesson.as_text() for lesson in self.lessons)

    def find(self, lesson_id: str) -> Lesson | None:
        return next((lesson for lesson in self.lessons if lesson.id == lesson_id), None)


def load_library() -> Library:
    data = json.loads(files("affordly.domain").joinpath("lessons.json").read_text("utf-8"))
    return Library(
        last_verified=date.fromisoformat(data["last_verified"]),
        how_verified=data["how_verified"],
        lessons=tuple(
            Lesson(
                id=item["id"],
                group=item["group"],
                title=item["title"],
                hook=item["hook"],
                summary=item["summary"],
                words=tuple(item["words"]),
                numbers=tuple(KeyNumber(**number) for number in item["numbers"]),
                questions=tuple(Question(**question) for question in item["questions"]),
                moves=tuple(Move(**move) for move in item["moves"]),
                traps=tuple(item["traps"]),
                sources=tuple(Source(**source) for source in item["sources"]),
            )
            for item in data["lessons"]
        ),
        tips=tuple(
            QuickTip(
                text=tip["text"],
                lesson=tip["lesson"],
                months=tuple(tip.get("months", ())),
                until=date.fromisoformat(tip["until"]) if "until" in tip else None,
            )
            for tip in data["tips"]
        ),
    )


LIBRARY = load_library()


def tips_for(today: date, count: int = 3) -> list[QuickTip]:
    """Tips for the time of year first, then others that change each day."""
    true_today = [tip for tip in LIBRARY.tips if tip.until is None or today <= tip.until]
    seasonal = [tip for tip in true_today if today.month in tip.months]
    others = [tip for tip in true_today if not tip.months]
    start = today.toordinal() % len(others)
    # Always leave room for one that is new today.
    return (seasonal[: count - 1] + others[start:] + others[:start])[:count]


_COMMON_WORDS = (
    "a about am an and any are as at be been but by can could did do does for from get give "
    "had has have how i if in into is it its just like make me mean more much my need of on "
    "or our out should so some tell than that the their them then there these they thing this "
    "to up use want was we what when where which who why will with would you your best good "
    "work works canada canadian money account accounts explain happen happens long many one "
    "take put year"
)
_COMMON = frozenset(_COMMON_WORDS.split())
_BROAD = re.compile(
    r"^\W*(what('?s| is| are)|explain|tell me about|how (do|does) .* work)\b", re.IGNORECASE
)


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower().replace("'", "").replace("’", ""))
    return [_singular(word) for word in words]


def _singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def _useful(text: str) -> set[str]:
    return {word for word in _tokens(text) if word not in _COMMON}


def _phrase(text: str) -> str:
    return f" {' '.join(_tokens(text))} "


_ANSWERS = [(lesson, item) for lesson in LIBRARY.lessons for item in lesson.questions]
_SEEN = Counter(word for _, item in _ANSWERS for word in _useful(item.question + " " + item.answer))


def closest_answer(question: str) -> tuple[Lesson, str] | None:
    """The lesson and answer that fit this question best, or None if nothing is close."""
    asked, phrase = _useful(question), _phrase(question)

    def rarity(words: set[str]) -> int:
        return sum((len(_ANSWERS) // _SEEN[word]).bit_length() for word in words if _SEEN[word])

    best_score = 0
    best: tuple[Lesson, str] | None = None
    for lesson, item in _ANSWERS:
        named = [word for word in lesson.words if _phrase(word) in phrase]
        in_question = asked & _useful(item.question)
        if not named and len(in_question) < 2:
            continue
        score = (
            sum(3 + 2 * len(word.split()) for word in named)
            + 3 * rarity(in_question)
            + rarity(asked & _useful(item.answer))
        )
        # "What is a TFSA?" asks about the whole topic, unless we answer just that.
        whole_topic = (
            _BROAD.search(question) is not None
            and asked <= {token for word in named for token in _tokens(word)}
            and not (item.question.startswith("What is") and asked <= _useful(item.question))
        )
        if score > best_score:
            best_score = score
            best = (lesson, lesson.summary if whole_topic else item.answer)
    return best
