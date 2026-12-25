# Review

Each round reads the whole repository as a skeptical senior engineer, a security reviewer and a first-time user on a phone.

## Round 1

| Severity | Finding | Result |
|---|---|---|
| High | One row dated 9999 made the overview, budget and affordability pages fail for that account, with no way to fix it. | Fixed. Rows more than a week ahead are skipped and reported. |
| High | Masking long numbers took time that grew with the square of the cell length. One crafted file could tie up the server for minutes. | Fixed. Text is shortened first. |
| High | The rate limiter trusted `X-Forwarded-For`, so a made-up header avoided every limit. Found while testing in Docker. | Fixed. The header is ignored unless `TRUSTED_PROXY_HOPS` is set, and logins are also limited per account. |
| High | The default safety cushion ignored spending that was not sorted yet. If that was the rent, the app could say "yes" too easily. | Fixed. Unsorted spending counts as essential. |
| Medium | Dates such as 2026-03-04 showed as "[number]" in the import preview, where people are asked to check them. | Fixed. |
| Medium | A wrong import could not be undone. | Fixed. Settings lists imported accounts and can remove one. |
| Medium | The bank balance field did not say to leave out money saved for goals, which could count it twice. | Fixed in the wording. |
| Medium | Demos were only deleted when someone started another, although the app says they disappear after a day. | Fixed. Old demos and sessions are cleared every hour. |
| Medium | Field errors could show library text, such as a search pattern. | Fixed. |
| Low | Two imports creating the same account at once could fail. | Fixed. |
| Low | Someone could lock a person out of logging in for 15 minutes by guessing their password 20 times. | Accepted. The alternative is unlimited guessing. |
| Low | Signing up reveals that an email already has an account. | Accepted until the app can send email. |

## Round 2

The API was fuzzed with about 4,000 generated requests, an account was loaded with 100,000 transactions (every page answered in about a second), and every page was used at 320 px with only a keyboard.

| Severity | Finding | Result |
|---|---|---|
| Medium | A login email containing a null character caused a server error. | Fixed. It is refused like any wrong login, and a second fuzz run found no server errors. |

## Round 3

Done after the visual redesign, covering the new look, the spending chart and the animations at 320, 375, 768 and 1440 px, with a pointer, with only a keyboard and with reduced motion.

| Severity | Finding | Result |
|---|---|---|
| Low | The spending chart ended at day 30 in a 31-day month. | Fixed, with a test. |
| Low | The chart's focus ring touched the labels below it. | Fixed. |
| Low | Firefox shows lists arriving together instead of one after another, because it may lack a newer CSS feature. Not tested there. | Accepted. Nothing is lost but the effect. |

Nothing above low was found, so the reviews stop here.
