# API surface (every endpoint, with line numbers)

`src/linkit_all/api/app.py` mounts 5 routers: `routes.py` (`/api`), `suggest.py` (`/api`),
`assist.py` (`/api/assist`), `devices.py` (`/api/phone`), `push.py` (`/api/phone/push`).
Run control lives in `api/runner.py` (no routes — `routes.py` `/runs` endpoints call `PipelineRunner`).
The WebSocket event bus is `api/events.py` (`EventBus`, 300-event history deque, per-device queues).
`api/security.py` = `LocalOnly` dependency (127.0.0.1 guard).

## routes.py — prefix `/api` (~2,560 lines)

### Status, profile, CV, tools
| Line | Endpoint |
|---|---|
| 211 | GET `/status` |
| 316 | GET `/profile` |
| 329 | PUT `/profile` |
| 346 | POST `/profile/cv` (upload) |
| 369 | POST `/profile/cv/approve` |
| 379 | GET `/profile/cv/segments` |
| 387 | GET `/profile/cv/pdf` |
| 411 | GET `/tools/libreoffice` |
| 417 | POST `/tools/libreoffice/install` (202) |
| 1373 | GET `/profile/answers` |
| 1380 | PUT `/profile/answers` |

### Search, presets, go-live, schedule
| Line | Endpoint |
|---|---|
| 433 | GET `/search` |
| 445 | PUT `/search` |
| 476 | GET `/presets` |
| 491 | GET `/golive` |
| 565 | GET `/schedule` |

### AI provider
| Line | Endpoint |
|---|---|
| 572 | GET `/ai` |
| 608 | GET `/ai/local` |
| 615 | GET `/ai/free` |
| 639 | POST `/ai/check` |

### Setup inference (core/infer.py)
| Line | Endpoint |
|---|---|
| 764 | GET `/infer` |
| 774 | POST `/infer/ai-fill` |
| 829 | POST `/infer/apply` |

### Jobs
| Line | Endpoint |
|---|---|
| 936 | GET `/jobs` |
| 971 | GET `/jobs/export.csv` |
| 986 | DELETE `/jobs/all` |
| 1045 | GET `/jobs/{job_id}` |
| 1083 | GET `/jobs/{job_id}/tailored.pdf` |
| 1100 | GET `/jobs/{job_id}/events/{event_id}/screenshot/{n}` |
| 1122 | POST `/jobs/actions` (bulk approve/reject) |
| 1182 | POST `/jobs/{job_id}/outcome` |
| 1215 | POST `/jobs/{job_id}/trust` |
| 1249 | POST `/jobs/trust/filter-ghost` |
| 2466 | POST `/jobs/add` |
| 2500 | POST `/jobs/pdf-text` |

### Runs, events, report
| Line | Endpoint |
|---|---|
| 1275 | GET `/runs` |
| 1293 | POST `/runs` (202) |
| 1307 | POST `/runs/cancel` |
| 1312 | GET `/report` |
| 1331 | GET `/report/export.csv` |
| 1341 | GET `/report/export.pdf` |
| 1351 | WEBSOCKET `/events` |
| 2054 | GET `/live/screenshot` |

### Action Center (needs-you queue)
| Line | Endpoint |
|---|---|
| 1419 | GET `/actions` |
| 1431 | GET `/actions/{item_id}/screenshot/{n}` |
| 1441 | POST `/actions/{item_id}/browser` (201) |
| 1465 | DELETE `/actions/{item_id}/browser` (204) |
| 1470 | GET `/actions/login-sites` |
| 1508 | POST `/actions/login-sites/open` (201) |
| 1762 | POST `/actions/retry-code` |
| 1780 | GET `/actions/groups` |
| 1836 | POST `/actions/answer-group` |
| 1904 | PUT `/actions/{item_id}/email-draft` |
| 1927 | PUT `/actions/{item_id}/proposal` |
| 1953 | POST `/actions/{item_id}/rewrite` |
| 2019 | POST `/actions/{item_id}` |

### Google / LinkedIn post sign-in
| Line | Endpoint |
|---|---|
| 1536 | GET `/linkedin/google-check` |
| 1544 | POST `/linkedin/google-check` (201) |
| 1557 | POST `/google/sign-in` (201) |
| 1581 | DELETE `/linkedin/google-check` (204) |

### Answer bank
| Line | Endpoint |
|---|---|
| 1633 | GET `/answers` |
| 1642 | PUT `/answers/{answer_id}` |
| 1657 | DELETE `/answers/{answer_id}` (204) |

### Vault
| Line | Endpoint |
|---|---|
| 2087 | GET `/vault` |
| 2102 | POST `/vault/create` (201) |
| 2114 | POST `/vault/unlock` |
| 2123 | POST `/vault/lock` |
| 2130 | DELETE `/vault/entries/{entry_id}` (204) |
| 2135 | POST `/vault/entries/{entry_id}/reveal` |
| 2152 | POST `/vault/export` |

### Email (IMAP/SMTP/Outlook)
| Line | Endpoint |
|---|---|
| 2192 | GET `/email` |
| 2208 | POST `/email` |
| 2231 | POST `/email/microsoft` (msal loopback) |
| 2247 | POST `/email/test` |
| 2261 | POST `/email/test-send` |
| 2288 | DELETE `/email` (204) |

### Keys, sources, backups
| Line | Endpoint |
|---|---|
| 2306 | GET `/keys` |
| 2540 | PUT `/keys/{name}` |
| 2557 | DELETE `/keys/{name}` (204) |
| 2342 | GET `/sources` |
| 2385 | GET `/sources/health` |
| 2397 | POST `/sources/check` |
| 2405 | POST `/sources/find` |
| 2419 | POST `/sources/add` |
| 2524 | GET `/backup` |
| 2530 | POST `/backup` |

## assist.py — prefix `/api/assist` (LinKIt Fill extension, header `X-Linkit-Token`)
| Line | Endpoint |
|---|---|
| 123 | GET `/token` |
| 132 | GET `/hosts` |
| 201 | POST `/match` |
| 283 | POST `/plan` |
| 349 | POST `/typed` |
| 380 | GET `/cv/{job_id}` |
| 394 | POST `/gigs` |
| 413 | POST `/done` |
| 499 | POST `/email` |

## devices.py — prefix `/api/phone`
| Line | Endpoint |
|---|---|
| 147 | GET `` (list devices) |
| 173 | PUT `/remote` |
| 192 | POST `/pair` |
| 210 | POST `/claim` |
| 227 | DELETE `/devices/{device_id}` (204) |

## push.py — prefix `/api/phone/push` (web push, content-free payload `{"count": n}`)
| Line | Endpoint |
|---|---|
| 146 | GET `` (VAPID public key) |
| 164 | PUT `` (204, subscribe) |
| 175 | DELETE `` (204, unsubscribe) |

## suggest.py — prefix `/api` (offline datasets only, no AI)
| Line | Endpoint |
|---|---|
| 37 | GET `/suggest/name-other` |
| 72 | GET `/countries` |
| 77 | GET `/suggest/places` |
| 82 | GET `/suggest/titles` |
| 96 | GET `/suggest/companies` |
| 107 | GET `/suggest/skills` |
| 132 | GET `/fx` |