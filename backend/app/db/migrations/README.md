# Migrations

Owner: Role 4 - Database / Data

Alembic migrations live here.

```bash
alembic init backend/app/db/migrations
alembic revision --autogenerate -m "init"
alembic upgrade head
```
