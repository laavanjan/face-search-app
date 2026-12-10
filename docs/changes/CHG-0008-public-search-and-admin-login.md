# CHG-0008: Public "find yourself" search and admin username/password sign-in

| | |
|---|---|
| Date | 2026-12-10 |
| Requested by | @laavanjan |
| Approved by (System Owner) | @laavanjan |
| Class | material |
| Release | v0.2.1 |
| Triggers | deployment, config |

## What changes
- **Admin sign-in:** `POST /auth/login` (username + password, scrypt hash in `ADMIN_PASSWORD_HASH`) issues a 12-hour in-memory session with the `owner` role; `POST /auth/logout` ends it. Failed logins share the existing lockout (`ratelimit` bucket `auth`). The old API keys still work, and `API_KEYS` can be left empty.
- **Public search:** `POST /public/search` and signed `GET /public/photos/{id}` need no account and are off unless `PUBLIC_SEARCH_ENABLED=true`. The visitor confirms the photo is of themselves; the photo must contain exactly one face; similarity bar is `PUBLIC_SEARCH_THRESHOLD` (0.5); at most 8 searches per 10 minutes and 40 per day per client (first `X-Forwarded-For` entry when `TRUST_PROXY_HEADERS=true`); only approved, undisputed photos are returned; result links expire after 15 minutes; the query photo is analysed in memory and never stored; the audit log keeps counts, not photo ids.
- **UI:** `/` is the public search; admin pages are `/upload`, `/gallery`, `/admin`. The authenticated `/search` page was removed (the API routes remain).
- `infra/deploy/set-admin-password.sh` sets the admin password on the host and the single-admin review settings (`REQUIRE_INDEX_REVIEW=false`, `REQUIRE_SEARCH_REVIEW=false`, `ALLOW_SELF_REVIEW=true`). Those are in the governance snapshot, so indexing and search pause until the admin approves the configuration once.
- Files: `apps/backend/app/{config,security,middleware,main}.py`, `routes/{auth,public}.py`, `services/{passwords,sessions,ratelimit,privacy}.py`, frontend `app/page.tsx`, `app/upload`, `app/signin`, `lib/api.ts`, tests `test_public_access.py`.

## Re-evaluation
- Model / threshold: model unchanged; public threshold is higher than the admin minimum.
- Data: no new data stored. Visitors' photos are not retained.
- Deployment: smoke test `GET /health` → `config_approved: true`, then a public search from a second device.
- Privacy: anyone with the address can learn whether a person appears in the library and see those photos. This is the purpose of the feature; it is limited to photos the admin attested are consented, rate limited, and every photo can be reported or removed at `/appeal`. Anyone can still search with someone else's photo; the self-confirmation and one-face rule reduce, but cannot prevent, that.

## Re-indexing impact
None.

## Risk
New: public membership inference and look-ups of other people. Mitigations above. Review `governance/risk-assessment.yaml` and the oversight register before opening the site to people outside the photo group.

## Rollout and rollback
Run `set-admin-password.sh` on the host, sign in, approve the configuration. Roll back by setting `PUBLIC_SEARCH_ENABLED=false` (public endpoints return 404) and restarting the backend.

## Approval
`POST /admin/config/approve {"change_id": "CHG-0008", ...}` from the Admin page after the settings script runs.
