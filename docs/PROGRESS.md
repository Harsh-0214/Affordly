# Progress

Read this first when picking the work up again. The plan is in [PLAN.md](PLAN.md).

| Milestone | State |
|---|---|
| M1 Setup, auth, demo, CI | Done |
| M2 Import and categories | Done |
| M3 Dashboard and recurring charges | Done |
| M4 Budget | Done |
| M5 Can I afford this? | Done |
| M6 Goals and house planner | Done |
| M7 AI explanations | Done (checked against a local stand-in, not the live API) |
| M8 Polish, security, docs | Done |
| PDF statements | Done, tested on made-up layouts only |
| Accounts, scheduled payments, light and dark themes | Done, added after the review rounds |
| Own categories, Worth it or waste?, safe to spend and coming bills | Done, added after the review rounds |
| Tracker redesign: month by month, everything at once, one-drop import, automatic sorting, typed entries, investments from screenshots | Done, screenshots tested on made-up pictures and one real one |
| Learn: lessons, quick tips and a chat | Done, chat tested with a scripted client |
| Ask Affordly agent | Built and tested with a scripted client. No real eval run yet, see [AGENT.md](AGENT.md) |
| Review rounds | See [REVIEW.md](REVIEW.md) |

## Checks

Backend, from `backend/`:

```bash
uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run pytest
```

Frontend, from `frontend/`:

```bash
npm run format:check && npm run lint && npm run typecheck && npm test && npm run build && npm run e2e
```

After changing the API, run `uv run python -m affordly.openapi` in `backend/` and `npm run types` in `frontend/`.
