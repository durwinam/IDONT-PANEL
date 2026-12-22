# 0.9.2

- MySQL: fixed DB healthcheck (mysql image has no healthcheck.sh; now uses mysqladmin ping).
- MySQL: migration 9c4e7a1d2f60 no longer sets a DEFAULT on JSON column users.mtproto_proxy_ids (error 1101).
- MySQL: UNIQUE(user_id, url) on VARCHAR(8192) is skipped on MySQL/MariaDB (error 1071).
- Migration 9c4e7a1d2f60 is now idempotent, so a partially applied earlier run is repaired on re-run.
- Version bumped to 0.9.2 everywhere (docker-compose image tag included, forcing a fresh image).
