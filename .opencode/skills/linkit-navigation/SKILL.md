---
name: linkit-navigation
description: >
  Map of the LinKit-All codebase for exploring, auditing, or fixing any part of it:
  where each subsystem, API route, frontend page, source plugin, test, fixture, and doc
  lives, plus grep recipes that locate code without reading whole large files, and the
  repo's invariants (state machine, plugin registry, i18n, dry-run tests).
  Use when you need to find files, trace a feature end-to-end, or decide where a change
  belongs in this repo (backend src/linkit_all, Angular frontend, browser extension,
  tests, docs, scripts).
---

# LinKit-All navigation map

Python package `linkit_all` (CLI `linkit`), Angular frontend, MV3 browser extension.
Read `CLAUDE.md` first for hard constraints; this skill is the *file* map.

## Deep reference tables (`references/`)

Concrete data baked in so you never scan a big file blind — open the matching doc first:

| File | Contains |
|---|---|
| `references/api.md` | Every endpoint + handler line number across all 5 routers (`routes.py`, `assist.py`, `devices.py`, `push.py`, `suggest.py`). |
| `references/database.md` | All 19 SQLAlchemy tables, enum members with line numbers, and the `ALLOWED` state-machine / park codes. |
| `references/config-cli.md` | `LINKIT_*` settings, every CLI command + `run <stage>` lines, pipeline stages, 18 prompt templates, source plugin counts, quirks hosts, i18n namespace counts. |

These are snapshots; verify a line number with the grep recipe below if a file shifted.

## Repo at a glance

```
src/linkit_all/      backend (all Python lives here)
frontend/            Angular 21 app -> builds into src/linkit_all/static
src/linkit_all/extension/   LinKIt Fill MV3 extension (plain JS, mirrors apply/agent/snapshot.js)
tests/               unit/ (113), unit/sources/ (284), fixtures/ (~250 per-site HTML/JSON), e2e/ (dry-run only)
docs/                MkDocs Material site (mkdocs.yml nav); docs/compare, docs/launch, docs/usability
scripts/             dataset builders, LibreOffice bundler, site builder, demo recorder
brand/, landing/     branding assets and marketing landing page
pyproject.toml       hatchling; entry point linkit = linkit_all.cli:app
```

## Backend map (`src/linkit_all/`)

| Module | Purpose | Key files |
|---|---|---|
| `api/` | FastAPI routers | `routes.py` (**2.5k lines**, prefix `/api`, all REST+WS), `app.py` (mounts 5 routers), `runner.py` (run control), `assist.py` (extension fill/email), `devices.py`+`tunnel.py`+`push.py` (phone), `security.py`, `events.py`, `suggest.py` |
| `core/` | config, DB, state machine | `models.py` (SQLAlchemy `Mapped` models), `state.py` (the `ALLOWED` transition dict — single source of truth), `config.py` (pydantic-settings, env prefix `LINKIT_`), `db.py`, `scheduler.py`, `runs.py`, `profile.py`, `presets.py`, `infer.py`, `names.py`, `places.py`, `geo.py`, `sponsors.py`, `fx.py`, `backup.py`, `tools.py` (browser_path), `chrome.py`, `search.py`, `sightings.py`, `log.py` (redaction), `migrations/versions/` (Alembic) |
| `providers/` | LLM adapters | `base.py` (`LLMProvider.complete(prompt, schema)`), `codex_cli.py`, `claude_cli.py`, `litellm_api.py`, `free.py`, `prompts/*.j2` (18 Jinja prompts) |
| `sources/` | discovery plugins | `__init__.py` (**registry docs — read first**), `base.py` (`Source`), `ats_detector.py`, `common.py`, `parsing.py`, `tasks.py`, `http.py`, `browser_extract.py`, `jsonld.py`, `careers.py`, `posts.py`, `telegram.py`, `manual.py`, `health.py`, `liveness.py`, `store.py`, `resolve.py`, `runner.py`, `discovery.py`, `jobspy_sites.py`, `labels.py`, `text.py`; subpackages `ats/` (~130 vendor plugins), `aggregators/` (~60), `boards/` (~26), `companies/` (~57), `gigs/` (7), `linkedin_posts/` (5) |
| `matching/` | rules, rank, score, trust | `rules.py` (hard filters), `rank.py` (cosine+skills), `score.py` (AI batch), `reasons.py`, `facts.py`, `trash.py`, `audit.py`, `years.py`, `deadline.py`, `gigs.py`, `trust/` + `trust_stage.py` (scam/ghost) |
| `tailor/` | CV patching | `pipeline.py`, `patches.py`, `docx/segments.py`, `latex/`, `render/libreoffice.py`+`latex.py`, `verify/facts.py`+`layout.py` |
| `apply/` | auto-apply | `runner.py` (**1.8k lines**, the park codes live here), `handlers/` (greenhouse, lever, ashby + `base.py`), `agent/__init__.py` (generic form agent + `snapshot.js`), `knockout.py`, `quirks.py` (per-host), `probe.py`, `form.py`, `browser.py`, `answers.py`, `assist.py`, `email_apply.py`, `email_send/`, `email_verify/` (IMAP + `microsoft.py`), `followup.py`, `replies.py`, `google_signin.py`, `prose.py`, `accounts/`, `vault/` |
| `reports/` | funnel + exports | single module |
| `cli.py` | Typer app | `serve`, `doctor`, `run <stage>`, `ai-check`, `apply-probe`, `filter-audit`, `why-missed`, `seed-boards`, `discover-boards`, `find-board`, `source-check`, `install-libreoffice`, `backup`, `restore` |
| `pipeline.py`, `bench/`, `gigs/`, `data/` | stage orchestration, benchmarks, gig sources, bundled datasets | |

## Frontend map (`frontend/src/app/`)

Standalone components, signals; no NgModules. Pages in `pages/`, shared pieces in `components/`.

- `api.ts` — typed fetch wrapper (`ApiError` carries server `code`); `net.ts` — PC transport
  (fetch+WebSocket), **replaced by `net.phone.ts` in the phone build** (angular.json `phone` config → `dist/phone`).
- `live.ts` — live run state (WS) shared by pages; `remote.ts`/`remote.phone.ts` — phone-mode gating.
- `types.ts` — shared types incl. `APPLY_STAGES`, `SEARCH_STAGES`, `setupDone`.
- `i18n.ts` + `i18n/en.ts` (**source of truth**, ~1,594 keys) + `i18n/ar.ts` — keys namespaced by page
  (`settings.*`, `setup.*`, `live.*`, `welcome.*`, `actions.*`, … plus `common.*`/`shell.*`); placeholders `{name}`. Full namespace counts in `references/config-cli.md`.
- `pages/`: `welcome.ts`, `home.ts`, `live.ts`, `jobs.ts`, `job-detail.ts`, `review.ts`, `actions.ts` (**972 lines**, Needs-you/Action Center), `report.ts`, `settings/`, `pair.ts`, `needs-you.ts`.
- `components/`: `golive`, `libreoffice-card`, `ai-connect`, `answer-sheet`, `patch-diff`, `quick-jump`, `vault-gate`, `toast`, `tabs`, `combo`, `chip-select`, `tag-input`, `phone-input`, `place-picker`, `places-list`, `countries`, `privacy`, `key-form`, `email-connect`, `more-menu`, `all-clear`.
- Build: `cd frontend && npx ng build` → `src/linkit_all/static` (Angular 22 needs Node ≥ 24.15). Phone build: `npm run build:phone`.

## Tests & fixtures

- `tests/unit/test_*.py` — one file per area, named after the module it tests (`test_apply_routes.py`, `test_answers.py`…). `tests/unit/conftest.py` for shared fixtures.
- `tests/unit/sources/test_<plugin>.py` — one per source plugin (284 files); helper `boards_util.py`.
- `tests/fixtures/<site>/` — saved HTML/JSON per ATS/board (~250 dirs); parser tests load these. **New source plugin ⇒ new fixture dir + unit test.**
- `tests/e2e/` — dry-run only, never real submit (`test_apply_generic.py`, `test_agent_form.py`, …); `tests/e2e/ui/` for UI flows.
- `tests/fixtures/golden/` — golden outputs; `latex/` — CV fixtures.

## Docs

`docs/` mirrors features: `setup.md`, `sources.md`, `matching.md`, `trust.md`, `tailoring.md`,
`applying.md`, `action-center.md`, `scheduling-reports.md`, `phone.md`, `linkedin-posts.md`,
`cli.md`, `privacy.md`, `troubleshooting.md`, `results.md`, `scorecard.md`, `free-ai.md`,
`development.md`; plans in `career-ops-borrow-plan.md` / `job-ops-borrow-plan.md`.
Nav order = `mkdocs.yml`. New UI strings ⇒ update `docs/` + both i18n files.

## Lookup recipes (don't read whole big files)

> For exact line numbers of API routes, DB tables, CLI commands or prompts, open the matching
> `references/*.md` first. These grep recipes are for when the code moved since the snapshot.

```bash
# API endpoints (routes.py is 2.5k lines — grep the decorator)
grep -n '@router\.\(get\|post\|put\|patch\|delete\|websocket\)' src/linkit_all/api/routes.py
# What a route does: read 20 lines around the match, not the file.

# Job state machine / legal transitions
sed -n '/^ALLOWED/,/^}/p' src/linkit_all/core/state.py

# Park codes (needs_user reasons) — all defined in apply/runner.py
grep -roE '"(needs_[a-z_]+|unknown_question|confirm_[a-z]+|captcha|validation_error|login_issue|two_factor|apply_[a-z_]+|knockout|vault_locked|google_needed)"' src/linkit_all --include='*.py' | sort -u

# DB columns / models
grep -n 'Mapped\[' src/linkit_all/core/models.py

# Settings (every config knob = LINKIT_<NAME> env)
grep -n ': .* = ' src/linkit_all/core/config.py | head -60

# Source plugin contract + registry rules (read the module docstring, ~40 lines)
sed -n '1,45p' src/linkit_all/sources/__init__.py
# Which ATS handles a URL / its slug patterns
grep -n 'url_patterns' src/linkit_all/sources/ats/*.py | head
# Is a source registered? name/kind/default_on
grep -n 'name\s*=\|kind\s*=\|default_on' src/linkit_all/sources/<pkg>/<plugin>.py

# Apply handler for an ATS
ls src/linkit_all/apply/handlers/   # greenhouse.py lever.py ashby.py base.py

# AI prompts (all model-facing text)
ls src/linkit_all/providers/prompts/*.j2

# Frontend: find a UI string / where it's used (namespaces: settings, setup, live, welcome, actions, common, shell…)
grep -oE "'[a-z]+\." frontend/src/app/i18n/en.ts | sort | uniq -c | sort -rn
grep -rn "t('<key>'" frontend/src/app --include='*.ts'

# CLI commands
grep -n '@app.command' src/linkit_all/cli.py

# Alembic migrations
ls src/linkit_all/core/migrations/versions/

# Which test covers a module
ls tests/unit | grep <module>; ls tests/unit/sources | grep <plugin>

# Per-site quirks / known hosts
grep -n '"' src/linkit_all/apply/quirks.py | head -30
```

## Conventions & invariants

- **Plugin = one module, no shared file edits.** Sources register automatically via
  `sources/__init__.py` (a bad import is logged and skipped). ATS plugins carry `url_patterns`
  so `ats_detector` routes pasted URLs automatically.
- **State transitions only via `core/state.py::transition`** — it writes the `job_events` row.
  Terminal states: `filtered_out`, `applied`, `skipped`. Tier lives in `jobs.tier`.
- **i18n**: `en.ts` is the fallback/source of truth; every new key needs an `ar.ts` counterpart.
  UI words follow CLAUDE.md §7 (Practice mode / Applying for real / Needs you / Strong-Possible-Weak).
- **No fabricated CV facts, no AI answers for sensitive questions** (CLAUDE.md §2) — enforced in
  `tailor/verify/facts.py` and `apply/answers.py` (`scrub`).
- **Dry-run never clicks final Submit**; e2e tests are dry-run only.
- Type hints everywhere; ruff + mypy clean; every new logic path gets a test.
- Frontend output is committed (`src/linkit_all/static`) — rebuild with `npx ng build` after UI changes.

## Task → where to look

| You're doing… | Start at |
|---|---|
| New source plugin | `sources/<kind>/` + `tests/fixtures/<site>/` + `tests/unit/sources/test_<site>.py` |
| New ATS apply handler | `apply/handlers/<ats>.py` (extend `base.Handler`) + fixture in `tests/fixtures/<ats>/` |
| New API endpoint | `api/routes.py` (grep decorator first) + `frontend/src/app/api.ts` |
| New UI page/string | `frontend/src/app/pages/` + `i18n/en.ts` + `i18n/ar.ts` + `docs/` |
| State/tier change | `core/state.py` + `core/models.py` + migration in `core/migrations/versions/` |
| Scoring/filter rules | `matching/rules.py`, `matching/score.py`, `matching/trust/` |
| CV tailoring logic | `tailor/patches.py` → `tailor/docx/` → `tailor/verify/` |
| Screening questions/answers | `apply/answers.py` (+ `answers/scrub`), answer bank in DB; topic classify + category lookup in `apply/assist.py` (`CATEGORIES`, `classify_questions`, `lookup`) |
| Email applications | `apply/email_apply.py`, `apply/email_send/`, `apply/email_verify/` |
| Phone features | `api/devices.py`, `api/tunnel.py`, `frontend/src/app/net.phone.ts`, `docs/phone.md` |
| Doctor/setup checks | `cli.py` (`doctor`) + `core/tools.py` + `core/lo_install.py` |

## Delegating to subagents

- **Launch at most one subagent at a time.** Wait for its result before starting the next.
- Give each subagent the `file:line` pointers from this map (or `AUDIT_FINDINGS.md`-style refs) so it
  opens the right file first; tell it which grep recipe to use for large files.
- Never paste whole 1k+ line files (`api/routes.py`, `apply/runner.py`, `pages/actions.ts`) into a
  subagent prompt — point at the line range.