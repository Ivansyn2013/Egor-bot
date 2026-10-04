# Production deploy (master compose)

## Start
From `Egor-bot` on the server:

```bash
cp .env.example .env   # first time only — fill secrets, paths, mail
docker compose -f docker-compose.master.yaml --env-file .env up -d --build
```

## Services started
- `nginx` — HTTPS reverse proxy (frontend + API + admin + media)
- `certbot` — certificate renewal
- `db` — MySQL
- `redis` — Celery broker
- `admin_bot` — Django + DRF (`bot_admin`)
- `celery` — mail/registration worker queue
- `frontend` — React SPA

**Telegram bot is not started** in this compose.

## Required `.env` paths
| Variable | Points to |
|----------|-----------|
| `ADMIN_APP_PATH` | `bot_admin` repo root (has `Dockerfile`) |
| `FRONTEND_APP_PATH` | `Egor_frontend/foodmap_front` (has `Dockerfile`) |
| `MEDIA_HOST_PATH` | host media directory |

All other env vars for Django, MySQL, Redis, Celery, mail, CORS live in the same `.env`.

## Admin users
Create staff/superusers manually (no public admin registration):

```bash
docker exec -it admin_bot python manage.py createsuperuser --settings=bot_admin.develop_settings
```

## Notes
- `DEBUG=False` is forced for `admin_bot` and `celery` in compose.
- Nginx blocks probes for `.env`, `.git`, compose/Dockerfile, etc.
- First DB boot runs `Deploy/mysql-init/00-create-databases.sh` and imports `Deploy/db_dump/*.sql`.

## Redis / Celery (registration emails)

Registration queues `send_registration_password_email` on Redis. If the worker
is down, mail will not leave the queue (API may fall back to sync send when
`MAIL_SYNC_FALLBACK=True`).

### Start / restart only mail stack
```bash
cd /path/to/Egor-bot
docker compose -f docker-compose.master.yaml --env-file .env up -d redis celery
docker compose -f docker-compose.master.yaml --env-file .env ps redis celery
docker compose -f docker-compose.master.yaml --env-file .env logs -f celery
```

### Full rebuild after bot_admin changes
```bash
docker compose -f docker-compose.master.yaml --env-file .env up -d --build admin_bot celery redis
```

### Health check from admin_bot container
```bash
docker exec -it admin_bot python manage.py check_mail_stack --settings=bot_admin.develop_settings
# optional real SMTP probe:
docker exec -it admin_bot python manage.py check_mail_stack --settings=bot_admin.develop_settings --send-to=you@example.com
```

Expected:
- Redis ping: True
- Celery workers: responds from `celery_worker`
- SMTP send OK (if `--send-to` used)

### Common failures
| Symptom | Fix |
|---------|-----|
| Redis ping failed | `docker compose ... up -d redis` |
| Celery workers: none | `docker compose ... up -d --build celery` and check logs |
| SMTP failed | fill `MAIL_LOGIN` / `MAIL_PASS` in `.env`, recreate containers |
| Old code in worker | rebuild: `--build admin_bot celery` |
