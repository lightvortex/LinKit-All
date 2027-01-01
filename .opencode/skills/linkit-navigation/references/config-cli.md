# Settings, CLI, pipeline stages, prompts, bundled data

## Settings — `core/config.py` (env prefix `LINKIT_`, pydantic-settings)

`get_settings()` is `@lru_cache`d. Key defaults:

| Field | Env var | Default |
|---|---|---|
| data_dir | LINKIT_DATA_DIR | platformdirs `user_data_dir("linkit-all")` |
| log_level | LINKIT_LOG_LEVEL | INFO |
| dev_origins | LINKIT_DEV_ORIGINS | [] (e.g. http://localhost:4200 for `ng serve`) |
| remote_enabled | LINKIT_REMOTE_ENABLED | False (phone companion, off by default) |
| phone_relay | LINKIT_PHONE_RELAY | None (own iroh relay vs n0 public) |
| provider | LINKIT_PROVIDER | `codex_cli` (Literal: codex_cli, claude_cli, litellm, free) |
| model | LINKIT_MODEL | None (CLI default; required for litellm) |
| api_key | LINKIT_API_KEY | SecretStr, None |
| api_base | LINKIT_API_BASE | None (OpenAI-compatible local: Ollama, LM Studio) |
| free_keys | LINKIT_FREE_KEYS | [] list[FreeKey] (id, key, account_id, enabled) — order = fallback order |
| llm_concurrency | LINKIT_LLM_CONCURRENCY | 1 (ge=1, le=3) |
| llm_timeout_s | LINKIT_LLM_TIMEOUT_S | 300 |
| ms_client_id | LINKIT_MS_CLIENT_ID | Azure public-client id; "" turns Outlook sign-in off |
| tailor_max_growth | LINKIT_TAILOR_MAX_GROWTH | 0.10 (per segment, chars) |
| tailor_max_word_change | LINKIT_TAILOR_MAX_WORD_CHANGE | 0.15 (whole CV) |
| tailor_min_ssim | LINKIT_TAILOR_MIN_SSIM | 0.85 (per page vs original PDF) |
| embedding_model | LINKIT_EMBEDDING_MODEL | sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 |
| lo_bundle_url / lo_bundle_sha256 | LINKIT_LO_* | pinned LibreOffice zip (Windows x64) |

Properties: `db_path` = data_dir/linkit.db, `log_dir` = data_dir/logs.
Other data-dir layout: CVs, tailored versions, screenshots, traces, `models/` (embeddings),
daily DB backups (newest 7), VAPID keys.

Apply/search knobs are not env vars: `core/search.py` `SearchConfig` (one JSON row in the
`search_config` table, edited in Settings). E.g. `apply.answer_categories` — AI topic-sorting of
general answer-bank questions (`apply/assist.py` `classify_questions`, same-category lookup floor
0.85 vs 0.93 base), off by default — and `apply.auto_assisted` (drive ban-risk sites, headed only).

## CLI — `cli.py` (Typer, entry point `linkit = linkit_all.cli:app`)

Top-level commands:
| Command | Purpose |
|---|---|
| `serve` | Run FastAPI + Uvicorn (web UI) |
| `doctor` | Check external tools (LibreOffice, Chromium, Tectonic) |
| `jobs` | List jobs/gigs (`--tier`, `--state`, `--limit`, `--kind`) |
| `tailor` | Tailor CV for a JD (`tailor jd.txt`) |
| `discover-boards` | Discover job boards (Common Crawl) |
| `seed-boards` | Seed the boards table |
| `find-board` | Find a board by query |
| `source-check` | Health-check every enabled source |
| `filter-audit` | Audit the trust/scam filter |
| `why-missed` | Explain why a job was filtered |
| `apply-probe` | Probe an ATS handler against a URL |
| `backup` / `restore` | DB backups |
| `ai-check` | Verify the AI provider sign-in |
| `install-libreoffice <zip>` | Install bundled LibreOffice |

`linkit run <stage>` subcommands (`run_app`, L44): `discover` (L304), `enrich` (L418),
`rank` (L424), `score` (L431), `apply` (L520).

## Pipeline — `pipeline.py`

`STAGES = ("discover", "enrich", "rank", "score", "apply")` (L21). Frontend mirror in
`frontend/src/app/types.ts` L5. Functions: `ai_settings` (L40), `api_key_getter` (L56),
`_get_embedder` (L76), `check_sources` (L87), `run_stage` (L118), `_run_stage` (L147),
`_after_apply` (L229), `finish_run` (L263). Run control (pause/resume/cancel) is `api/runner.py`
(`RunState` L43, `PipelineRunner` L59, `RunBusy`/`RunBlocked` errors).

## Prompts — `providers/prompts/*.j2` (18 templates)

Score, tailor patch, form-field plan, screening answers, question categories, cover body,
missing-facts, site recipe.
Jinja2; rendered by `providers/` adapters. Never send sensitive answers (scrubbed in `apply/answers/scrub.py`).

## Bundled offline data — `src/linkit_all/data/`

Places, titles, companies, skills, FX rates, visa sponsor lists (UK/NL/US H-1B/CA LMIA),
arabnamer name list. No network on suggestion endpoints (`api/suggest.py`).

## Source plugin counts — `sources/`

ats: 135 · aggregators: 63 · boards: 26 · companies: 55 · gigs: 6 · linkedin_posts: 4.
Auto-registry in each package's `__init__.py`; helpers in `sources/common.py`, `parsing.py`, `tasks.py`.
ATS URL routing: `sources/ats_detector.py` matches each plugin's `url_patterns` tuple.

## Apply quirks — `apply/quirks.py` (`_BY_HOST`, L24)

`myworkdayjobs.com`/`myworkdaysite.com`/`workday.com` → `type_keys`; `lever.co` →
`trusted_ticks_only`; `ashbyhq.com` → `email_merge`; SuccessFactors → `stored_profile`.

## i18n — `frontend/src/app/i18n/en.ts` (source of truth, ~1,594 keys)

Namespaces by count: settings 243, setup 180, live 136, welcome 93, park 80, detail 70,
actions 60, report 57, trust 50, fin 43, golive 42, review 41, jobs 40, shell 36, src 29,
common 29, answers 27, smart 24, vault 23, home 23, phone 22, gigs 21, source 20, sheet 20,
reason 19, ans 18, free 17, lo 13, ai 13, posted 11, run 10, pair 9, privacy 8, places 7,
jump 7, gate 7, fix 7, sponsor 6, needs 6, log 6, tags 4, mode 3, push 1.
Placeholders are `{name}`, filled by `I18n.t(key, { name })`.