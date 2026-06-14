# Sync Neon Database To Local

This project uses PostgreSQL only through `DATABASE_URL`.

## Current Local State

- Local `.env` points to `localhost:5434/al_badr_ims`.
- Vercel production has a `DATABASE_URL`, but the CLI pull in this workspace returns it as an empty/masked value.
- To sync the real Neon database locally, you need the Neon connection string from Neon or Vercel dashboard.

The Neon URL usually looks like:

```text
postgresql://USER:PASSWORD@HOST.neon.tech/DBNAME?sslmode=require
```

Do not commit this value.

## Option A: Run Local Project Directly On Neon

Use this when you want the local website to read/write the same production Neon database.

1. Open `.env`.
2. Replace `DATABASE_URL` with the Neon connection string:

```text
DATABASE_URL="postgresql://USER:PASSWORD@HOST.neon.tech/DBNAME?sslmode=require"
```

3. Keep local development security settings:

```text
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=http://localhost:8000,http://127.0.0.1:8000
SECURE_SSL_REDIRECT=False
SESSION_COOKIE_SECURE=False
CSRF_COOKIE_SECURE=False
SECURE_HSTS_SECONDS=0
SECURE_HSTS_INCLUDE_SUBDOMAINS=False
SECURE_HSTS_PRELOAD=False
```

4. Apply migrations:

```powershell
python manage.py migrate --noinput
```

5. Run locally:

```powershell
python manage.py runserver 127.0.0.1:8000
```

## Option B: Copy Neon Data Into Local PostgreSQL

Use this when you want a separate local copy of production data.

### Requirements

Install PostgreSQL client tools so these commands exist in PowerShell:

```powershell
pg_dump --version
psql --version
```

### Dump Neon

Set the Neon URL only for the current PowerShell session:

```powershell
$env:NEON_DATABASE_URL="postgresql://USER:PASSWORD@HOST.neon.tech/DBNAME?sslmode=require"
pg_dump $env:NEON_DATABASE_URL --format=plain --no-owner --no-acl --file C:\tmp\al_badr_neon_dump.sql
```

### Restore To Local DB

Make sure local `.env` points to the local PostgreSQL database, for example:

```text
DATABASE_URL="postgresql://postgres:PASSWORD@localhost:5434/al_badr_ims?sslmode=disable"
```

Then restore:

```powershell
psql "postgresql://postgres:PASSWORD@localhost:5434/al_badr_ims?sslmode=disable" -f C:\tmp\al_badr_neon_dump.sql
python manage.py migrate --noinput
```

If the local database already has old data and you want a clean restore, create a fresh database first, then restore into it.

## Vercel Production Check

After deploying code with new migrations:

```powershell
npx vercel logs https://al-badr-ims.vercel.app --since 30m --status-code 500 --expand
```

No logs means no recent server errors.

## Important Notes

- Never commit `.env`.
- Never paste `DATABASE_URL` into chat or docs unless you intentionally want to share it.
- If you run local directly on Neon, every local edit affects production data.
- For safer testing, use Option B with a local copy.
