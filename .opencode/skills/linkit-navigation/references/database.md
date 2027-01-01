# Database schema & state machine (core/models.py, core/state.py)

All datetimes are naive UTC (`utcnow()`). Enums are VARCHAR(32) **without CHECK constraints** —
adding an enum member needs no migration. `Base.type_annotation_map` maps `dict[str, Any]`,
`list[str]`, `list[dict[str, Any]]` to JSON columns.

## Enums (models.py)

- **JobState** (L24): `discovered, enriched, filtered_out, ranked, scored, below_threshold,
  awaiting_review, queued_apply, tailored, applying, needs_user, applied, failed, skipped`
- **Outcome** (L41, set only after `applied`): `no_reply, rejected, interview, offer, hired, declined`
- **JobKind** (L52): `job, gig`
- **GigPay** (L59): `fixed, hourly`
- **Difficulty** (L64): `easy, mid, hard`
- **Tier** (L72): `high, mid, low`
- **RunStatus** (L78): `running, paused, done, failed, cancelled`
- **ActionKind** (L325): `unknown_question, confirm_submit, confirm_email, captcha,
  validation_error, login_issue, two_factor, apply_by_hand, apply_in_browser, knockout, send_proposal`
- **ActionStatus** (L339): `open, resolved, dismissed`

## Tables

| Table (line) | Key columns |
|---|---|
| `runs` (L91) | id, status (RunStatus), pause_reason, reason_code, reason_params, stages (list), started_at, finished_at, stats |
| `jobs` (L105) | id, run_id FK, source, **url (unique, normalized)**, title, company, location, description, posted_at, ats, dedupe_hash (idx), kind (idx), **state (idx)**, tier, score, outcome, outcome_at, data (JSON extras + AI reasons), created_at, updated_at |
| `gigs` (L139) | job_id PK FK (CASCADE), budget_min/max, currency, pay, duration, proposals, client_country/rating/spend, skills, language, difficulty, est_hours |
| `job_sightings` (L161) | unique (job_id, run_id), seen_at, url, source — repost history |
| `job_events` (L175) | job_id FK, at, from_state, to_state, message, **code** (stable id UI translates), params, artifacts |
| `action_items` (L~350) | job_id FK, kind (ActionKind), status (ActionStatus), question, answer, group_key, screenshot paths, created_at |
| `profile` (single row) | name, email, phone, location, authorized_countries, visa_countries, notice_period, salary, etc. |
| `locked_facts` | employers, titles, degrees, schools — immutable CV facts |
| `answer_bank` | wording, answer, scope (general/per-role/per-company), category+subcategory (AI topic of general questions, opt-in `apply.answer_categories`), embedding; never sensitive |
| `vault_entries` | host, login, encrypted secret (AES-GCM), created_at |
| `boards` | discovered board metadata (Common Crawl / find-board) |
| `devices` | phone iroh key, token, relay, last_seen |
| `settings` / `app_meta` | key-value config persisted in DB |

## State machine — core/state.py

`ALLOWED: dict[JobState, set[JobState]]` is the single source of truth. Terminal states:
`applied, failed, skipped, below_threshold, filtered_out`. Park codes map to `ActionKind`;
every transition writes a `job_events` row. Idempotent + resumable per stage (see config-cli.md).