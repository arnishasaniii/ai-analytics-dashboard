# Security and Privacy Review

*9 December 2026. Not legal advice. Items marked **LEGAL** need review by someone qualified in EU/US privacy law.*

## 1. Data flows

| Data | Where it goes | Stored? | Who processes it |
|---|---|---|---|
| Uploaded file contents | Streamlit server memory (US) | No; held only for the session | Streamlit / Snowflake (host) |
| Column names, types, ranges; optionally the top 5 values per text column | Groq (US), only when the user asks a question | Per Groq policy unless ZDR is on | Groq |
| Share-link snapshot (KPIs, findings text, chart aggregates; **no rows**) | GitHub Gist (unlisted) | Yes, until deleted | GitHub |
| Public Google Sheet URL | Fetched from Google | No | Google |
| Saved-view settings | Encoded in the URL | In the user's link only | — |
| Recent dashboards | Browser localStorage | On device | — |
| Errors (if `SENTRY_DSN` set) | Sentry (US) | Yes | Sentry |
| Visitor ID for AI limits | Salted hash of the IP, in memory | Not persisted | — |
| Weekly digest (owner only) | GitHub Actions → Resend | Email logs at Resend | Resend |

## 2. Security assessment

| Area | Status | Notes |
|---|---|---|
| Code execution from AI | ✓ Safe | No exec/eval; plans validated against an allow-list (`ai/query_plan.py`) |
| SSRF via Google Sheets | ✓ Safe | Host fixed to docs.google.com; final host checked |
| File parsing | ◐ | Size limit enforced. Excel parsing uses openpyxl/xlrd. Add a row/column cap to protect shared memory (P1) |
| Formula injection in exports | ✗ **confirmed bug** | `reports/excel.py` uses xlsxwriter, whose default turns any text starting with `=` into a live formula. Verified: an uploaded cell `=1+1` becomes a formula in the Excel export. A crafted cell from a shared or third-party file could run when the user opens the report. **Fix (P0): `strings_to_formulas: False` in the writer options, plus a `'` prefix for `=`, `+`, `-`, `@` text in the CSV download** |
| Share snapshots | ✓ | Validated on load; text clipped; no rows. Snapshot findings may contain **product or customer names** (e.g. "Customer X is your top customer") → strip customer identifiers from snapshots (P1) |
| Secrets | ✓ | Read from Streamlit secrets / GitHub secrets; `secrets.toml` gitignored; never logged |
| Dependencies | ✓ | Dependabot + pip-audit + CodeQL weekly; 0 open alerts on 9 Dec 2026 |
| Abuse of AI quota | ✓ | Per-visitor and global caps; right-most public IP |
| Sentry | ✓ | `core/monitoring.py` sets `send_default_pii=False` and `include_local_variables=False`, so dataframes in local variables are not attached |
| HTML injection from data | ✓ | No `unsafe_allow_html=True` anywhere; Streamlit escapes HTML. Data values can still add markdown formatting (e.g. a product named `**x**`), which is cosmetic only (P3) |

## 3. Privacy and GDPR

**Roles.** When a merchant uploads an order export, it contains their customers' personal data (names, emails, addresses).
The merchant is the **controller**; TesseraAnalysis (you, as the operator) acts as a **processor** for that session.
Processors must offer terms (GDPR Art. 28) to business users. **LEGAL:** decide whether a short Data Processing
Addendum is needed for the free tool, or whether the app should tell users to remove personal columns before upload.

**Transfers.** Processing happens on US servers (Streamlit, Groq). EU→US transfers need a legal basis (EU-US Data Privacy
Framework participation by the vendor, or standard contractual clauses). **LEGAL:** check each vendor's DPF status and
terms; the privacy page currently lists the vendors and regions, which is the right start.

**Minimisation (actions we can take without a lawyer):**
1. **Drop personal columns on load** that no analysis uses (email, phone, address lines, names) — keep a hashed customer
   ID only. P0: it reduces what is held in memory and what can leak into exports and snapshots.
2. Never send personal-column sample values to the AI (FEATURE_SPECIFICATIONS §11).
3. Customer lists ("gone quiet") show the store's own customer ID or email only if the user opts in to "Show customer
   contact details", default off.
4. Local storage for briefings: aggregates only.
5. Turn on **Groq Zero Data Retention** (you need to do this in the Groq console).

**Browser-only processing** (architecture review §4) would remove the server from the data path for uploads, which is
the strongest answer to all of the above.

## 4. Items that need you

| Item | Why |
|---|---|
| Turn on Groq ZDR | Account setting only you can change |
| Legal review of Terms + Privacy for processor role and transfers | **LEGAL** |
| Impressum (if targeting Germany/Austria) | Requires your real name and address; your decision |
