# Ask Affordly: plan

A person asks a question in their own words, such as "Can I buy $249 AirPods and still make my trip in June?". Claude picks which of our calculations to run, reads the results, and answers in plain language. Claude never does the maths and never touches the database.

Written before the code. [AGENT.md](AGENT.md) describes what was built.

## What becomes a tool

Each tool is a thin wrapper in `services/agent_tools.py`. It reads the snapshot that is already loaded for the signed-in person.

| Tool | Existing function | Input |
|---|---|---|
| `get_monthly_surplus` | `monthly_surplus`, pulled out of `can_afford` | none |
| `get_safe_to_spend` | `assess(snapshot, 0)`, the same sum as the overview | none |
| `get_upcoming_bills` | `upcoming_bills` | `days`, 1 to 90 |
| `get_goals` | `project_goal` | none |
| `simulate_purchase` | `assess` and the new `check_goal` | `prices`, `goal`, `needed_by` |

Two pieces of domain code are missing, and get tests first:

- `monthly_surplus`: the sum exists inside `can_afford`. It moves to its own function that `can_afford` calls, so there is still one copy.
- `check_goal`: whether a purchase and a goal by a date both fit. The answer today covers the purchase only.

## Flow

```
Browser -> POST /api/ask -> session, consent, limits -> load snapshot
        -> loop: Claude picks tools -> we run them -> results go back
        -> check every figure, date and the verdict -> retry once -> built-in answer
```

- `ai/agent.py`: the loop, using the official SDK and `messages.create`. No framework.
- `domain/claims.py`: finds amounts, dates and counts in text, and says which are not backed up.
- `services/ask.py`: runs the agent, and holds the built-in answer.
- `api/ask.py`: the endpoint. It streams one JSON line for each step, then the reply.

## API changes

`POST /api/ask` with `{question, price_cents?}`. No schema change and no migration. The model comes from `ANTHROPIC_MODEL`, which already exists, and `AGENT_DAILY_LIMIT` is new.

## UI changes

A new page, `/ask`, first under "Plan ahead". It has example questions, the step in progress, the answer, and "How I worked this out" with every fact, marking the ones used. If the price is missing, it shows a price field. The privacy text in Settings must change, because questions and goal names are now sent.

## Limits

| Limit | Value |
|---|---|
| Model calls for one question | 6 |
| Output tokens for one call | 4,000 |
| Tokens for one question | 40,000 |
| Time for one question | 45 seconds |
| Questions for one person | 20 an hour |
| Questions for the server | `AGENT_DAILY_LIMIT` a day |

## Risks

| Risk | Answer |
|---|---|
| Claude makes up a figure | Every amount, date and count is checked. One retry, then the built-in answer |
| Claude contradicts our verdict | The verdict must be one that `simulate_purchase` returned |
| Claude guesses a price | The tool refuses a price that is not in the question |
| A shop name holds instructions | Names travel in a `name` field and never count as evidence for a figure. Tools can only read |
| One person reaches another's data | No tool takes a user ID or has a database session |
| Private data leaks | Tools send only what they need. People's names in transfers are removed. Logs hold only a reason code |
| Cost runs away | The limits above |
| The API is down, or there is no key | The built-in answer, from the same calculations |
| The person did not agree to this | The AI helper must be on, and the page says what is sent |

A refusal goes to the built-in answer, not to a second model. We already have a correct answer, so there is no reason to send the data twice.

## Tests

- Unit: `monthly_surplus`, `check_goal`, claims (with Hypothesis), tools, every stop reason, limits, API errors.
- Integration: fake client through the real endpoint, consent, rate limits, one person against another, injection through a shop name and through the question, nothing private in the logs.
- Browser: ask, missing price, AI off, error, at phone and desktop sizes, with axe.
- Evals: 40 synthetic cases in `backend/evals/`, 10 held back. Expected answers come from domain code. A real run needs approval first, because it costs money.
