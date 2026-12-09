# Security

## Reporting a problem

Please report security problems privately, not in a public issue: on the repository page open
**Security → Report a vulnerability**. You'll get a reply within a few days, and a fix as soon as
possible. Thank you for helping keep the app safe.

## How the app is protected

- **No accounts and no stored files.** Uploaded files are read in memory for the visit only; there
  is no database of user data or passwords to steal.
- **The AI can't run code.** In "Ask your data" the model returns a small structured plan (columns,
  aggregation, filters). The app checks every part of it against the file's real columns and an
  allow-list, then computes the answer itself. Nothing the model writes is executed.
- **Limits.** Files up to 25 MB and 500,000 rows. AI questions are limited per visitor and per day
  in total; the visitor's address is taken from the hosting proxy, so it can't be faked to get
  around the limit.
- **Safe display.** Text from files and from the AI is escaped before it is shown; links and images
  in AI answers are removed.
- **Secrets** live only in the hosting's secret settings, never in the code. Error details are not
  shown to visitors.
- **Shared links** are unlisted GitHub gists: they can't be found or guessed, but anyone who has the
  link can open the shared report.
- **Automatic checks.** Every change runs the tests, a package vulnerability check (pip-audit) and
  GitHub's CodeQL code scanner; Dependabot proposes package updates every week.

## Known limits of the free hosting

The app runs on Streamlit Community Cloud's free tier: one small shared machine with no firewall of
its own. A determined person could slow it down with many large uploads; it recovers on restart.
