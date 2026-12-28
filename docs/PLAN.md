# Affordly: plan

Affordly is a personal finance web app for everyday people in Canada. It turns bank statements (CSV or PDF) into plain answers: where the money goes, what a budget could look like, whether a purchase is affordable, and how far away a house is.

## Scope

In scope: CSV and PDF import, built-in and own categories, spending worth cutting, coming bills, recurring charges, monthly comparison, budget, "Can I afford this?", savings goals, house planner, tips, optional AI wording, export, account deletion, and a no-signup demo.

Out of scope: bank connections, tax advice, shared households, multiple currencies, native apps, email delivery (so no password reset yet), and deployment.

## Assumptions

1. All money is Canadian dollars.
2. Statement dates are calendar dates with no time zone. "Today" is worked out in the user's own IANA time zone. Timestamps are stored in UTC.
3. A user has one main pay amount. They enter take-home pay, not gross. The house planner asks for gross income separately because lenders use gross.
4. Statements rarely contain a reliable balance, so the user types in the cash they have now.
5. Credit card payments and transfers between own accounts are not spending. Refunds reduce spending in their category.
6. Rate limits are counted in Postgres, because a host such as Vercel runs many copies of the API at once.
7. AI is off until the server has a key and a model, and the user switches it on.
8. Money to spend is the total of accounts marked "I spend from this", less card balances. Without any, it is the single amount the person typed, which we ask for after card debt.
9. A yearly or one-time bill is saved for over 12 months and a quarterly one over 3. Whatever those months will not cover by the due date is held back now.
10. A scheduled payment with the same rhythm, an amount within 10% and a date within 5 days of a charge found in the statements is the same bill, and counts once.
11. What counts as a waste is a rule of thumb (`domain/worth.py`). Needs are never called a waste, and the person's own opinion always wins. Usual spending at a shop is taken from up to the last 90 days.

## Architecture

A modular monolith: one Next.js frontend, one FastAPI backend, one PostgreSQL database.

```
Browser ── same origin ──> Next.js ── /api/* rewrite ──> FastAPI ──> PostgreSQL
                                                          │
                                                          └─(optional)─> Anthropic API
```

Backend layers, with dependencies pointing inward only:

| Layer | Folder | May import |
|---|---|---|
| HTTP | `affordly/api` | services, domain types |
| Services | `affordly/services` | models, domain, ai interface |
| AI | `affordly/ai` | domain types |
| Domain | `affordly/domain` | standard library only |

`tests/unit/test_architecture.py` enforces the domain rule.

### Extra dependencies and why

| Dependency | Reason |
|---|---|
| fastapi-users | Established auth library: password hashing, sessions, user management. |
| limits | Reads limits such as "20 per 15 minutes". The counting is one SQL statement. |
| SWR | Caching and revalidation for client data. |
| radix-ui | Accessible dialog behaviour (focus trap, escape, labelling). |
| openapi-typescript (dev) | Frontend types come from the API schema, so they cannot drift. |
| tesseract.js | Reads portfolio screenshots in the browser, so the picture never leaves the device. |
| Hypothesis (dev) | Property-based tests for money and dates. |

No queue, cache server or extra service is needed.

## Data model

| Table | Main columns |
|---|---|
| `user` | id, email, hashed_password, is_demo, expires_at, time_zone, ai_enabled, overview_layout |
| `access_token` | token digest, user_id, created_at |
| `profile` | user_id, pay_cents, pay_frequency, next_pay_date, cash_cents, cash_updated_on, cushion_cents |
| `account` | id, user_id, name, kind, balance_cents, balance_updated_on, is_spendable |
| `transaction` | id, user_id, account_id, posted_on, description, merchant_key, amount_cents, category, category_source, fingerprint, is_manual |
| `holding` | id, user_id, account_id, symbol, name, quantity, value_cents, cost_cents, priced_on, listing, checked_at |
| `merchant_rule` | user_id, merchant_key, category, source (user or ai) |
| `custom_category` | key, user_id, name, is_need |
| `merchant_opinion` | user_id, merchant_key, opinion (keep or cut), decided_on, before_cents |
| `budget_target` | user_id, category, target_cents |
| `scheduled_payment` | id, user_id, name, amount_cents, frequency, first_date |
| `goal` | id, user_id, name, target_cents, saved_cents, monthly_cents, deadline |
| `house_plan` | user_id plus the planner inputs |

A `category` column holds a built-in name, or the key of a `custom_category` such as `own_1f2e…`. Removing one sorts its purchases again. Money is `BIGINT` cents. Negative means money out. Every table except `user` has a `user_id` with `ON DELETE CASCADE`. Raw CSV text is never stored.

**Duplicates.** A row's fingerprint is a hash of account, date, amount, description and its occurrence number within the file. Two identical coffees on one day are both kept. Importing the same file again adds nothing.

## API

All paths start with `/api`. Errors always look like `{"error": {"code", "message", "fields?"}}`.

| Area | Endpoints |
|---|---|
| Session | `POST /auth/register`, `/auth/login`, `/auth/logout`, `/demo` |
| Me | `GET/PATCH /me`, `POST /me/password`, `POST /me/delete`, `GET /me/export`, `GET /me/export/transactions` |
| Profile | `GET/PATCH /profile` |
| Import | `POST /imports/preview`, `POST /imports/check`, `POST /imports` |
| Accounts | `GET/POST /accounts`, `GET /accounts/net-worth`, `PUT/DELETE /accounts/{id}` |
| Scheduled payments | `GET/POST /payments`, `PUT/DELETE /payments/{id}` |
| Transactions | `GET /transactions`, `PATCH /transactions/{id}/category`, `POST /transactions/sort-with-ai` |
| Categories | `GET/POST /categories`, `PUT/DELETE /categories/{key}` |
| Insights | `GET /insights/overview`, `GET /upcoming` |
| Worth it | `GET /worth-it`, `GET /worth-it/picture`, `PUT /worth-it/opinions`, `POST /transactions/verdict` |
| Refunds | `GET /refunds`, `PUT/DELETE /refunds/{id}`, `POST /refunds/{id}/back` |
| Subscriptions | `GET /subscriptions` |
| Quick add | `GET /quick-add` |
| Investments | `GET/PUT /investments`, `POST /investments/prices`, `GET /investments/prices/{symbol}`, `GET /investments/usd-rate` |
| Sleep on it | `GET/POST /wishes`, `DELETE /wishes/{id}`, `POST /wishes/{id}/decision` |
| Budget | `GET /budget`, `PUT/DELETE /budget/targets/{category}` |
| Affordability | `POST /affordability`, `POST /affordability/explain` |
| Goals | `GET/POST /goals`, `PUT/DELETE /goals/{id}`, `POST /goals/{id}/deposits` |
| House | `GET/PUT/DELETE /house`, `POST /house/explain`, `GET /house/rules` |

## AI boundary

1. Code computes facts, each with an ID, such as `spare_now = $420.00`.
2. The model receives facts and returns sentences with placeholders, such as `You have {spare_now} to spare.`
3. The validator rejects unknown IDs, any digit, number words, currency symbols, links and a verdict that differs from the computed one.
4. The app fills in the values. On any failure the user sees the built-in template.

For categories, the model may only choose from the fixed list. A malicious merchant name can at worst cause a wrong category, which the user can fix.

## Risks

| Risk | Response |
|---|---|
| Canadian mortgage rules change | One versioned file with source URLs, dates and a status for each rule. The app shows them. |
| PDF statements have no real columns | Text is placed by its position under the headings. Rows are checked against the printed running balance, and the person sees every row and the totals before importing. |
| Bank CSV formats vary | Column mapping with suggestions, a preview, and tests for several layouts including files with no header. |
| Day/month order is ambiguous | Detect every format that fits. If more than one does, ask the user. |
| Wrong recurring matches | Require a steady rhythm and steady amounts. Say how each match was found. |
| Prompt or formula injection | Fixed output schema, no AI-written figures, masked long numbers, escaped CSV export. |
| Users over-trust results | Show assumptions beside projections and say it is general information, not financial advice. |

## Milestones

M1 setup, auth, demo, CI · M2 import and categories · M3 dashboard and recurring · M4 budget · M5 affordability · M6 goals and house · M7 AI explanations · M8 polish, security, docs · then up to three review rounds.

Progress is tracked in `docs/PROGRESS.md`.
