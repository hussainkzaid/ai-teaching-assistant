# Migrations

Owner: Role 4 - Database / Data

Alembic migrations live here. `alembic.ini` is in the repo root, so run every command from the repo root.

## First time

```bash
pip install sqlalchemy alembic psycopg2-binary python-dotenv
docker compose up -d postgres      # or any local PostgreSQL
cp .env.example .env               # make sure DATABASE_URL points at it
alembic upgrade head               # creates all tables
python scripts/seed_data.py        # demo course, 4 users, one draft quiz
```

## After changing `models.py`

```bash
alembic revision --autogenerate -m "short description"
# open the new file in versions/ and read it before committing
alembic upgrade head
```

## Useful

```bash
alembic current        # which revision the database is on
alembic history        # all revisions
alembic downgrade -1   # undo the last migration
```

## Rules

- Never edit a migration that is already on `main`. Add a new one.
- One person (Role 4) merges migrations, so two branches don't create conflicting heads.
