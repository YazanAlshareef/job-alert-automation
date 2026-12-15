# Safety and legal notes

Last reviewed 2026-12-15.

## Secrets
- Keys live only in GitHub Actions secrets (`GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) or a local `.env.local` (gitignored).
- Errors never print request URLs or headers: Telegram errors report the exception type only, Gemini sends its key in a header and errors report status and a body excerpt.
- The daily workflow has `contents: write` only so it can commit `state/seen.json`. The CI workflow is read-only.
- Third-party actions are pinned to commit SHAs. Dependabot proposes updates weekly.
- Runs are serialised (`concurrency`) and time-limited (15 minutes) so a stuck run cannot pile up or burn minutes.

## Untrusted input
- Job postings are untrusted text. The prompt tells the model to treat them as data. Scores are clamped to 0-10, only ids we asked about are accepted, and the model has no tools, so the worst case from a hostile posting is a wrong score.
- RSS is parsed with `defusedxml` (no entity expansion), responses over 5 MB are refused, every request has a timeout, and 429/5xx/network errors are retried with backoff.

## Sources: terms
- Remotive: public API. Terms say link back, do not repost, and call a few times a day at most. We call once a day and only link to the original posting. The digest goes to the owner only.
- Arbeitnow: public API, robots.txt allowed it when added. Not re-verified since. Re-check before adding more calls.
- We Work Remotely RSS: public feed, same note. Check their terms before any use beyond a private digest.
- No scraping, no logins, no HTML pages fetched.

## Personal data
- `profile.json` is public in this repo and its `candidate` block is sent to Gemini on every run. It holds a CV-style summary, skills and preferences, with no contact details, address or employer names. Keep it that way: anything private goes in secrets, not the profile.
- Postings are third-party public data. They are kept only as ids in `state/seen.json`.
- Gemini API terms for the free tier may allow prompts to be used to improve Google products. Do not send anything you would not publish. A paid key avoids this.

## Dependencies
- `pip-audit` runs in CI against `requirements.txt` (requests, python-dotenv, defusedxml).
- Known: `orjson` (pulled in by `gradio` in other repos) has advisories with no fix released yet. This repo does not use gradio or orjson.

## Failure alerts
- A failed scheduled run emails the repo owner through GitHub's default Actions notifications. Keep those on.
