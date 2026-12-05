# Deploying CourseCompass (Render + Neon, free)

One Render web service runs Django and also serves the built React app, so the whole site has one address
(`https://<name>.onrender.com`): pages at `/`, the API at `/api/`, the admin at `/admin/`.
The database is a free PostgreSQL on Neon (Render's free database is deleted after 30 days).

## Free plan limits

- The site falls asleep after 15 minutes without visitors; the next visit wakes it in about a minute.
- Render's free plan blocks outgoing email (SMTP ports 465 and 587). Verification emails are therefore printed
  in the service's **Logs** (`EMAIL_BACKEND` is the console backend), exactly like in local development.
  A moderator can also activate a student in `/admin/` → Users → the student → tick **Active** → Save.
- No shell on the free plan: `build.sh` runs `migrate`, `seed_demo` and `ensure_admin` on every deploy.

## 1. Database (Neon)

1. Sign up at [neon.tech](https://neon.tech) with GitHub. Create a project `coursecompass`, region **AWS Europe Central 1 (Frankfurt)**.
2. Open **Connect**. Turn **Connection pooling off** (use the direct connection) and copy the connection string.
   It looks like `postgresql://user:password@ep-....eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require`.
   Do not post it anywhere: it contains the database password.

## 2. Site (Render)

1. Sign up at [render.com](https://render.com) with GitHub and let Render see the `coursecompass` repository.
2. **New → Blueprint**, pick the repository. Render reads `render.yaml` and asks for three values:
   - `DATABASE_URL`: the Neon connection string;
   - `ADMIN_EMAIL`: your `@kbtu.kz` address, it becomes the first administrator;
   - `ADMIN_PASSWORD`: a strong password, at least 12 characters, not used anywhere else.
3. **Apply**. The first build takes about 3–5 minutes (Python packages, `npm run build`, migrations, 205 teachers).
4. Open `https://<name>.onrender.com`, then `/admin/` and log in with `ADMIN_EMAIL` / `ADMIN_PASSWORD`.

If Render does not offer the free plan through a Blueprint, create the service by hand: **New → Web Service**,
same repository, Runtime **Python**, Region **Frankfurt**, Instance **Free**,
Build Command `./build.sh`,
Start Command `cd backend && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60`,
and add the environment variables listed in `render.yaml` (for `SECRET_KEY` press **Generate**).

## 3. Every next deploy

Merging into `main` deploys automatically. Each deploy builds the React app, applies migrations and updates the
teachers from `backend/reviews/data/kbtu_teaching_staff.json`. Changing `ADMIN_PASSWORD` later does not change the
password of the existing administrator; change it in `/admin/`.

## What runs where

| Setting | Local development | Render |
|---|---|---|
| `DEBUG` | `True` | `False` (HTTPS only, secure cookies, no demo accounts) |
| Database | `POSTGRES_*` in `backend/.env` | `DATABASE_URL` (Neon) |
| React app | `npm run dev` on port 5173 | built by `build.sh`, served by Django |
| Emails | printed in the terminal | printed in Render Logs |
| Demo accounts | created by `seed_demo` | never created; leftovers are switched off |

To try the production setup locally: set `DEBUG=False`, a long `SECRET_KEY`, `DATABASE_URL` and
`SECURE_SSL_REDIRECT=False`, run `./build.sh`, then the start command with `PORT=8001`.
