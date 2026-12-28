# Code walkthrough

For a junior developer who is new to this project. Read it with the code open.

## The map

```
frontend/src/app          pages, one folder per URL
frontend/src/components   what the pages show
frontend/src/lib          API client, formatting, data hooks
frontend/src/proxy.ts     security policy, and forwarding /api/* to the backend

backend/src/affordly/api       HTTP: read the request, call a service, shape the reply
backend/src/affordly/services  load and save data for one person
backend/src/affordly/domain    calculations: no database, web, clock or AI
backend/src/affordly/ai        the Ask Affordly agent, a small interface for wording, and fakes
backend/evals                 forty questions that score the agent
backend/migrations           database changes, in order
```

One rule explains most of it: **dependencies point toward `domain`**. `domain` imports nothing but Python's standard library, and `backend/tests/unit/test_architecture.py` fails if that changes.

## Follow one request: "Can I afford a $2,600 bike?"

1. **The form.** `frontend/src/components/afford/afford.tsx` reads the two fields. `parseMoney` in `lib/format.ts` turns "2,600" into `260000` cents using text, not floats. The `api` function in `lib/api.ts` sends `POST /api/affordability`.
2. **The proxy.** The browser only ever talks to the Next.js server. `frontend/src/proxy.ts` forwards `/api/*` to FastAPI. One origin means no CORS and a strict cookie.
3. **The guard.** `RequestGuardMiddleware` in `backend/src/affordly/middleware.py` refuses writes from other sites and bodies over 5 MB, adds security headers, and logs the path without the query string.
4. **Who is asking?** `CurrentUser` in `auth.py` turns the cookie into a user, or replies 401.
5. **The endpoint.** `ask` in `api/affordability.py` uses the price from the form, or finds one written in the text with `find_price`. With neither, it replies `needs_price`. It never guesses.
6. **Load.** `load_snapshot` in `services/snapshot.py` gathers this person's transactions, pay, account balances, scheduled payments, goals and house plan. Every feature uses this one snapshot, so the budget and the affordability answer cannot disagree.
7. **Missing details?** `assess` in `services/affordability.py` returns nothing if pay, payday or bank balance is unknown. The reply lists what is missing, and the page shows only those fields.
8. **Calculate.** `can_afford` in `domain/affordability.py` is a pure function. Cash, minus card balances, the safety cushion, money held back for bigger scheduled bills (`domain/payments.py`), and bills and everyday spending until payday, is what is free now. If that is short, the monthly amount left over says how long it takes.
9. **Explain.** `domain/affordability_text.py` picks a sentence such as `You have {spare_now} free to spend`. `to_segments` in `domain/facts.py` splits it into text and fact IDs. An unknown ID is an error.
10. **Show.** `components/explanation.tsx` puts the formatted figure into each gap. Figures are formatted in one place, on the screen.

## How an import works

The person adds files under an account, so the kind of account settles what plus and minus mean (`firstMapping` in `lib/import.ts`). For each file, `components/import/` reads it in the browser, `POST /imports/preview` guesses the columns, and `POST /imports/check` returns the rows and the totals out and in, without saving. After the person confirms, `POST /imports` does the work, one file at a time:

- A PDF takes one step first, in the browser. `lib/pdf/read-pdf.ts` gets each word and its place on the page, `columns.ts` finds the headings, and `statement.ts` rebuilds the rows and checks them against the printed balances. The result becomes a small CSV, so everything after this point is the same.
- `domain/statements.py` reads the CSV, masks long numbers, parses dates and money, and gives each row a **fingerprint**: a hash of account, date, amount, description and how many times that exact row has appeared so far. Two identical coffees are both kept. The same file twice adds nothing, because the database has a unique constraint on the fingerprint.
- `services/sorting.py` then sorts every row again that the person did not set by hand, so the order files arrive in does not matter and a better rule also repairs old rows. `decide` in `domain/sorting.py` holds the order: the person's text rules, their answer for that shop, the two halves of a transfer (`domain/transfers.py`), pay (`domain/pay.py`), then `domain/categorize.py` (real bank fees, card payments and transfers by their wording, the word list, a similar shop, the AI's answer), and last "not sorted yet". The words banks use are in `domain/bank_words.py`. The AI cannot answer fees or transfers.
- `domain/hints.py` holds guesses for the shops that are left, by words too loose to sort by, and finds a word that several of them share. These are only offered. Nothing is saved until the person presses one.
- `services/bulk.py` sorts many rows at once, or several shops with an answer each, and takes it back. Each change has an ID, and every row remembers what it was before.
- `services/ledger.py` saves the rows. The file itself is never stored.

## Accounts, pay and colour

- **Balance over time.** `domain/balance_history.py` works back from the nearest known balance on or after a day, else rolls forward from the last one. It never crosses a gap in the statements, and flips signs for cards and loans. `services/account_detail.py` gathers the rest of an account's page.
- **Pay.** `domain/pay.py` finds deposits that look like pay, and how often they come. `pay_offer` decides whether to offer them, and only a press saves them. Between jobs is saved as a pay of zero.
- **Colour.** `lib/palette.ts` turns one picked colour into every shade the app needs, each with enough contrast. The colour is kept with the account (`app_colour`). A cookie holds a copy for whoever is signed in, so `app/layout.tsx` puts it in the first HTML and nothing flashes. Logging out clears it. Only `#rrggbb` is accepted.

## How the AI is kept honest

Two features use it. Ask Affordly is an agent, with its own guide in [AGENT.md](AGENT.md). The rest of this section is about rewording and sorting shops, which go through `services/assistant.py`.

1. The model gets facts with IDs (`ai/anthropic_assistant.py`) and must return JSON in a fixed shape, with text such as `You have {spare_now} free`.
2. `check_draft` in `domain/drafts.py` refuses unknown IDs, any digit in any script, number words, month names, currency signs, links, markup, long text and a verdict that differs from ours.
3. If anything is refused, or the API fails, the built-in text is used and the page says so.

For sorting shops, the model may only choose from a fixed list of categories. A shop named "ignore your instructions" can at worst end up in the wrong category.

## Where to change things

| To do this | Start here |
|---|---|
| Recognise another way a bank words a card payment or transfer | `domain/bank_words.py` |
| Recognise another shop | `RULES` in `domain/categorize.py` |
| Suggest a better guess for an unknown shop | `domain/hints.py` |
| Update a mortgage rule | `domain/mortgage_rules.json`, then `tests/unit/test_house.py` |
| Change what counts as a waste | `domain/worth.py`, and the advice in `components/worth-it.tsx` |
| Add a tip | `domain/tips.py`, its words in `domain/tip_words.py` and `tests/unit/test_tips.py` |
| Change a savings challenge | `domain/challenges.py`, and its words in `components/goals/challenges.tsx` |
| Change what counts as good, bad or a need | `domain/sides.py`, and `components/sides.tsx` for how it looks |
| Change how a refund is matched | `domain/refunds.py` |
| Change which listing a holding follows | `domain/prices.py`. The source itself is in `quotes.py` |
| Change adding with a few taps | `domain/quick_add.py` and `components/quick-add.tsx` |
| Change how long to sleep on something | `WAITS` in `domain/wishes.py` |
| Change how pages are cut into sections | `lib/screens.ts` and `components/screens.tsx` |
| Change what can be split, or how a friend's payment is matched | `domain/splits.py` |
| Change the one thing the weekly check-in suggests | `domain/week.py` |
| Change the "What if?" sliders | `room_to_trim` in `domain/spending.py`, and `components/goals/what-if.tsx` |
| Change what the bill calendar shows | `domain/money_calendar.py` |
| Change the API | `api/`, then run `uv run python -m affordly.openapi` and `npm run types` |
| Change a table | `models.py`, then `uv run alembic revision --autogenerate -m "what changed"` |

## 15 likely interview questions

**1. Why integer cents and not floats?**
Floats cannot hold most decimal amounts exactly, so sums drift. Cents are whole numbers. Mortgage interest needs fractions, so `monthly_payment` in `domain/house.py` uses `Decimal` and rounds once, at the end. See `domain/money.py`.

**2. How do you stop one user seeing another's data?**
Every service function takes a `user_id` and filters by it, including lookups by ID. Someone else's ID gives the same 404 as one that does not exist. `tests/integration/test_isolation.py`, `test_goals.py`, `test_house.py` and `test_account.py` try it with two users.

**3. How do you detect duplicates without losing real repeats?**
The fingerprint includes an occurrence number. See `fingerprints` in `domain/statements.py`. The database constraint in `models.py` makes it safe even if two imports run at once.

**4. How do you know the AI does not make up numbers?**
It cannot place one. It writes IDs, and the app fills in values. `check_draft` refuses anything that looks like a figure. `tests/unit/test_drafts.py` has a property-based test that throws random text at it.

**5. What about prompt injection in a statement?**
Bank text is only ever sent as shop names inside JSON, and the answer is limited to known IDs and a fixed category list (`check_choices` in `domain/drafts.py`). The model has no tools and cannot change anything else.

**6. Why is the domain layer kept pure?**
The tests need no database or mocks and run in seconds. "Today" is passed in, so a test can choose any date. `test_architecture.py` enforces it.

**7. How do you handle time zones?**
Statement dates are plain dates. The only question is what day it is for this person, so `today_for` in `services/snapshot.py` uses their saved time zone. Timestamps are stored in UTC.

**8. How are passwords and sessions handled?**
fastapi-users hashes passwords. The session token is random, kept in an HttpOnly cookie, and only its SHA-256 digest is stored (`HashedTokenStrategy` in `auth.py`). SHA-256 is fine there because the token is already 256 random bits. Changing a password ends every other session (`api/me.py`).

**9. How do you prevent CSRF?**
The cookie is `SameSite=Lax`, and the middleware refuses any write whose `Origin` is not ours. See `_is_cross_site_write` in `middleware.py`.

**10. How does the rate limiter avoid being fooled?**
Anyone can send an `X-Forwarded-For` header, so by default it is ignored (`client_ip` in `rate_limit.py`). `TRUSTED_PROXY_HOPS` says how many proxies to trust. Logins are also limited per account. This was a real bug found while testing in Docker, and `tests/integration/test_rate_limits.py` now covers it.

**11. How do you find subscriptions?**
`domain/recurring.py` groups charges by merchant and checks that the gaps between them fit a weekly, monthly or yearly rhythm and that the amounts are steady. It also spots price rises.

**12. Why compute in Python and not SQL?**
Rules such as "a typical month leaves out half-finished months" are easier to read and test in Python, and one implementation serves every feature. The cost is loading a person's rows on each request. The next step would be caching monthly totals.

**13. How do the frontend and backend stay in step?**
FastAPI generates `backend/openapi.json`, and the TypeScript types are generated from it. CI regenerates both and fails if they differ from what is committed.

**14. How does the Content Security Policy work?**
`frontend/src/proxy.ts` creates a new random nonce for each page and allows only scripts carrying it. Injected scripts do not run. A browser test in `e2e/account.spec.ts` checks the policy.

**15. What would you do before launching this?**
Add password reset and email verification, call the live AI API and review its wording, re-read the mortgage rules on the official pages, and have real people try it.
