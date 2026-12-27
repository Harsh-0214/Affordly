"""What tips sound like: a friend who is on your side, and a little silly about it.

Jokes are about habits and wallets, never about a person's body, health or worth. Trouble with
money is not a joke either, so tips about debt or mistakes stay kind and plain. Figures are never
written here, because only the app turns a fact into a figure.
"""

from calendar import month_name

from affordly.domain.categories import Category
from affordly.domain.periods import Month

# Said before "this month than last month!" or "in March than in February!".
MORE: dict[str, str] = {
    Category.HOUSING: "Home cost you a lot more",
    Category.GROCERIES: "Your grocery cart got a lot heavier",
    Category.DINING: "You ate out a lot more",
    Category.TRANSPORT: "You spent a lot more getting around",
    Category.UTILITIES: "Phone and utilities took a bigger bite",
    Category.INSURANCE: "Insurance cost you a lot more",
    Category.HEALTH: "You spent more on your health",
    Category.SUBSCRIPTIONS: "Your subscriptions have been multiplying: you paid more",
    Category.SHOPPING: "Somebody went shopping! You spent a lot more",
    Category.ENTERTAINMENT: "You had a lot more fun",
    Category.PERSONAL: "You treated yourself a lot more",
    Category.EDUCATION: "You spent a lot more on learning",
    Category.TRAVEL: "You were on the move! Travel cost more",
    Category.GIVING: "You were extra generous: you gave more",
    Category.FEES: "The bank helped itself to more of your money",
}
MORE_OF_ANYTHING = "{category} cost you a lot more"

# Two each, so the same nudge does not come back every month.
SUGGESTIONS: dict[str, tuple[str, str]] = {
    Category.HOUSING: (
        "check if this was a one-time thing. If it is here to stay, let's give it room in your"
        " budget.",
        "look over the bill line by line. Landlords and lenders make mistakes too.",
    ),
    Category.GROCERIES: (
        "raid the freezer before you shop. There is a free dinner hiding in there somewhere.",
        "write a list and never shop hungry. Hungry you is a very big spender.",
    ),
    Category.DINING: (
        "try to eat in a little more. Your kitchen misses you, and your wallet will thank you!",
        "swap one takeout night a week for something homemade. Chef you, happy wallet!",
    ),
    Category.TRANSPORT: (
        "walk the short trips or share a ride. Your podcast queue could use the time anyway.",
        "bunch your errands into one trip. One loop, less gas, more couch.",
    ),
    Category.UTILITIES: (
        "call your phone company and ask for a better deal. Ten awkward minutes, months of"
        " savings.",
        "check your plan. If you never use all that data, stop paying for it!",
    ),
    Category.INSURANCE: (
        "get two other quotes. Nothing makes an insurer friendlier than a rival.",
        "ask about bundling. Boring phone call, very exciting savings.",
    ),
    Category.HEALTH: (
        "look after yourself first. Then check if a health plan could pay some of it back.",
        "keep the receipts. Some of this may come back to you at tax time.",
    ),
    Category.SUBSCRIPTIONS: (
        "cancel the one you forgot you had. Yes, that one.",
        "pick your favourite and pause the rest. They will take you back, they always do.",
    ),
    Category.SHOPPING: (
        "leave it in the cart overnight. If you forget about it, you just got a hundred percent"
        " off!",
        "try a no-buy week. Your closet is full of things that miss you.",
    ),
    Category.ENTERTAINMENT: (
        "mix in a free night or two. Board games are cheap, and bragging rights are priceless.",
        "pick the one thing you are most excited for and skip the maybes.",
    ),
    Category.PERSONAL: (
        "finish the bottles you already own. We know there are three on the go.",
        "stretch the time between visits by a week. Nobody will notice, except your wallet.",
    ),
    Category.EDUCATION: (
        "check the library first. All that knowledge, zero dollars.",
        "look for used books or a student price. Smart shopping counts as homework.",
    ),
    Category.TRAVEL: (
        "start a trip goal. The next getaway feels better when it is already paid for.",
        "play tourist in your own city. No bags, no lineups, no roaming fees.",
    ),
    Category.GIVING: (
        "pick a giving amount you love and stick to it. Kind to them, kind to you.",
        "set a little aside each month, so birthdays stop sneaking up on you.",
    ),
    Category.FEES: (
        "ask your bank to drop the fees. The worst they can say is no.",
        "look at a no-fee account. Your bank has had enough snacks.",
    ),
}
ANY_SUGGESTION = (
    "pick one small thing to skip. Future you is already saying thanks!",
    "set a target for it in your budget, and we will cheer you on.",
)


def suggestion(category: str, month: Month, *, is_partial: bool) -> str:
    """Said about the month to come, or as plain advice when looking back at an older one."""
    text = SUGGESTIONS.get(category, ANY_SUGGESTION)[month.month % 2]
    return f"Next month, {text}" if is_partial else text[0].upper() + text[1:]


def more_than_before(category: str, month: Month, *, is_partial: bool) -> str:
    start = MORE.get(category, MORE_OF_ANYTHING)
    if is_partial:
        return f"{start} this month than last month!"
    return f"{start} in {month_name[month.month]} than in {month_name[month.shift(-1).month]}!"
