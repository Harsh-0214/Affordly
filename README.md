# Affordly

Plain answers about your money, for everyday people in Canada.

Most money apps show charts and leave you to work out what they mean. Affordly answers the questions people actually ask: *Where does my money go? Can I afford this? How far away is a house?* You bring a CSV or PDF statement from your bank. There is no bank login, and a demo with made-up data needs no signup.

![Overview: spending this month, what is safe to spend, tips and coming bills](docs/screenshots/overview-desktop.png)

| Can I afford this? | House planner | On a phone |
|---|---|---|
| ![Answer: not yet, with the date it becomes affordable](docs/screenshots/afford-desktop.png) | ![House planner: cash and income gaps](docs/screenshots/house-desktop.png) | ![Affordability answer on a phone](docs/screenshots/afford-phone.png) |

| Worth it or waste? | Accounts and scheduled payments | Dark mode |
|---|---|---|
| ![Worth it or waste: what is easy to cut, with a tip for each](docs/screenshots/worth-it-desktop.png) | ![Accounts: what you have, what you owe and scheduled payments](docs/screenshots/accounts-desktop.png) | ![The overview in dark mode](docs/screenshots/overview-dark-desktop.png) |

> Affordly gives general information, not financial advice.

## What it does

1. **Import** several bank, savings and card statements at once, as CSV or PDF, each under its own account. Check what was read, and skip rows you already have.
2. **Overview**: what is safe to spend until payday, where the month went, bills in the next 30 days, and what you kept.
3. **Spending** by category, including categories you make yourself. Correct one once and it is remembered.
4. **Worth it or waste?** Points out fees, delivery apps, forgotten subscriptions and small habits, with a tip for each. You say what is worth it, and it tracks what you cut.
5. **Budget** built from your real spending and your pay, with targets you can change.
6. **Can I afford this?** Yes, not yet or no, with the reason, the effect on your goals, and a date. No price? It asks.
7. **Accounts and scheduled payments.** Type in your chequing, savings, TFSA and card balances, and bills such as life insurance every January. Answers take off what you owe and hold money back for what is coming.
8. **Goals** with progress, the monthly amount needed, and a projected date.
9. **House planner**: down payment, closing costs, what your income supports, the gap, and what would close it.
10. **Tips** from your own numbers.

It has light and dark themes, and follows your device until you pick one.

An optional AI helper can reword an explanation or suggest categories for unknown shops. Everything works without it.

## Run it

You need [Docker](https://docs.docker.com/get-docker/) with Compose, and Git.

```bash
git clone https://github.com/harsh-0214/affordly.git
```

```bash
cd affordly
```

```bash
docker compose up --build --wait
```

Open <http://localhost:3000> and press **Try the demo**. Stop it with `docker compose down`. Add `--volumes` to erase the data too.

### Turn on the AI helper (optional)

Copy `.env.example` to `.env` and set `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL`. Start the app again, then switch the helper on in **Settings**. To see the buttons without a key, set `AI_MODE=fake`, which returns canned text.

## How it is built

```mermaid
flowchart LR
    B[Browser] -->|same origin| N[Next.js<br/>pages, security policy]
    N -->|/api/*| H
    subgraph F[FastAPI, one process]
        H[api<br/>HTTP, sessions, limits] --> S[services<br/>database, one user at a time]
        S --> D[domain<br/>pure calculations]
        S --> A[ai<br/>small interface]
    end
    S --> P[(PostgreSQL)]
    A -.->|optional| X[Anthropic API]
    A -.->|drafts are checked by| D
```

[docs/WALKTHROUGH.md](docs/WALKTHROUGH.md) follows a request through the code. [docs/PLAN.md](docs/PLAN.md) has the data model, API and assumptions.

### Key decisions and trade-offs

| Decision | Why | Cost |
|---|---|---|
| All maths is pure Python, in `domain/`, with no database, clock or AI | Easy to test, and the same input always gives the same answer | Some mapping code between layers |
| Money is integer cents. Mortgage maths uses `Decimal` | Floats lose cents | None worth noting |
| The AI returns text with fact IDs such as `{spare_now}`, never figures | A wrong number cannot reach the user. Any digit, number word or unknown ID is refused, and the built-in text is shown | AI wording is sometimes refused when it was harmless |
| PDFs are read in the browser with `pdfjs-dist`, Mozilla's PDF reader | The file, with its name, address and account number, never reaches the server, and a harmful PDF cannot either | One more dependency, loaded only when someone picks a PDF |
| No queue or cache, only Postgres | Far less to run and understand | Rate limits are counted in the database, so each limited request adds one small write |
| Reads load all of a person's transactions and compute in Python | One tested implementation, no duplicate SQL logic | Slower with very large histories. The limit is 100,000 rows each |
| Sessions in the database, not JWTs | They can be revoked at once | One query per request |
| Motion is plain CSS, and the spending chart is a small hand-written SVG | No animation or chart library to ship, and people who ask for less motion get none | Fewer ready-made chart types |
| Light and dark are one set of colour names with two values each, and the choice is a cookie | The server sends the right theme at once, so nothing flashes | Needs a browser from 2024 or later |
| Mortgage rules in [one JSON file](backend/src/affordly/domain/mortgage_rules.json) with sources and a last-checked date | Rules change, and people can see where each came from | Someone must keep it current |

## Tests

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), Node 22 and a PostgreSQL server for these. This one is separate from the app's own database:

```bash
docker run --name affordly-test-db --detach --publish 5432:5432 --env POSTGRES_USER=affordly --env POSTGRES_PASSWORD=affordly --env POSTGRES_DB=affordly_test postgres:17-alpine
```

Backend: unit, property-based and integration tests against real PostgreSQL.

```bash
cd backend && uv sync && uv run ruff check . && uv run mypy && uv run pytest
```

Frontend: checks, unit tests and build.

```bash
cd frontend && npm ci && npm run lint && npm run typecheck && npm test && npm run build
```

Browser tests, on phone and desktop sizes, including automated accessibility checks:

```bash
cd frontend && npx playwright install chromium && E2E_DATABASE_URL=postgresql+asyncpg://affordly:affordly@localhost:5432/affordly_test npm run e2e
```

GitHub Actions runs all of this, plus formatting, migration and API schema drift checks, on every push.

## Privacy

- The uploaded file is read once in memory and never stored. Long numbers, such as card numbers, are masked before anything is saved.
- Logs hold the method, path, status and time. No transactions, search text or tokens.
- Session tokens are stored as digests, so a leaked database holds no usable sessions.
- The AI is off until the server has a key *and* the person turns it on. It then gets only the computed facts behind one answer, or the names of shops the app could not sort. It never gets emails, account names, goal names, item names or whole statements. Shop names come from bank text, so an unusual payment description could contain a person's name. E-transfers are always left out.
- Settings has a full export (JSON), a transactions export (CSV, safe from formula injection) and account deletion, which removes every row at once.

## Put it online

### Vercel

[vercel.json](vercel.json) runs both halves in one Vercel project, on one domain. `/api/*` goes to FastAPI and everything else to Next.js. Each deployment runs the database migrations first.

1. Create a Vercel project from this repository, with the framework preset **Services**.
2. Under **Storage**, add a Neon Postgres database in Washington, D.C. (`iad1`) and connect it to the project's Production environment. This sets `DATABASE_URL`.
3. Set these for Production: `ENVIRONMENT=production`, `COOKIE_SECURE=true`, `TRUSTED_PROXY_HOPS=1`, and `APP_ORIGIN` as the exact site address, such as `https://example.vercel.app`. Logging in and saving fail if `APP_ORIGIN` is wrong.
4. Turn off preview deployments, or give them their own database. Otherwise a preview would migrate the live one.
5. Deploy.

### Anywhere else

At the least, set `ENVIRONMENT=production` (it then refuses unsafe settings), serve it over HTTPS with `COOKIE_SECURE=true` and the right `APP_ORIGIN`, choose a real database password, set `TRUSTED_PROXY_HOPS` to the number of proxies in front of it (at 0, all visitors share one set of sign-up and login limits), and set up backups.

## Known limitations

- **No password reset or email verification**, because the app sends no email. Signing up also reveals whether an email already has an account.
- **The live Anthropic API was never called while building this.** The client is tested against a local stand-in, so try it with your own key before relying on it.
- **Mortgage rules were checked through search excerpts of official pages**, because the build environment could not open those sites. Two rules are marked "not confirmed" in the app: the premium for loans over 25 years, and provincial tax on mortgage insurance.
- The house planner uses a flat 4% for closing costs. It does not work out land transfer tax, GST/HST on new homes or first-time buyer credits.
- A PDF statement updates its account balance only when its rows add up to the printed one and it is newer than the balance already there. CSV files never do, so those balances are typed in by hand. Savings are shown as they are, with no interest or TFSA room worked out.
- A yearly bill paid in the last three months can count twice for a while: once in usual spending and once in what is set aside for the next one. This errs on the careful side.
- **PDF import tests use made-up statements** laid out like those of the big Canadian banks. When a statement prints running balances, or a card prints its previous and new balance, the app checks the rows against them. Otherwise, compare the totals yourself.
- A warning about a missing statement is a guess from three quiet weeks or more in a busy account.
- A payment that bounced is counted as money moved. If the first try was filed as spending, that spending stays counted.
- PDFs must be in English and hold real text. Scans, photos and locked files are refused.
- The same dates imported once as CSV and once as PDF count twice, because banks word the two differently.
- There are no bank connections.
- One pay amount per person, one-time purchases only, and Canadian dollars only.
- If a file ends partway through a day, and the next export lists that day's identical purchases in full, matching relies on how many times the row appears. Two banks' files for one account can also describe the same purchase differently, which imports it twice.
- Common Canadian shops are recognised by a word list. Small local shops start as "Not sorted yet".
