# CourseCompass

Professor rating site for KBTU students — PjM 101, Group 5.
**Live site:** https://coursecompass-nedn.onrender.com · admin: https://coursecompass-nedn.onrender.com/admin/

Free hosting (Render + Neon, see [DEPLOY.md](DEPLOY.md)): after 15 minutes without visitors the first page takes about a minute to load.

**Stack:** React (Vite) · Django REST Framework · PostgreSQL

```
backend/    Django + DRF API
frontend/   React app (Vite)
```

## Run the backend

```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate     macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then put your Postgres password in .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

- API: http://127.0.0.1:8000/api/
- Admin (moderate reviews and reports, link professors to their accounts): http://127.0.0.1:8000/admin/
- Tests: `python manage.py test`
- Load the data: `python manage.py seed_demo` — 11 KBTU schools and 205 teachers from [kbtu.edu.kz/ru/shkoly](https://kbtu.edu.kz/ru/shkoly) (names in English, as on the site's English pages), 360 courses from the KBTU curricula 2025–2026 and the SITE elective catalog 2026–2027 (`backend/reviews/data/kbtu_courses.json`, each with the schools that study it) and demo accounts while `DEBUG=True` (it prints the logins; on the public site they are never created). It creates no reviews: ratings of real teachers must come from real students. It also removes the fictional professors, sample reviews and made-up courses of earlier versions (a made-up course that already has reviews is kept and reported). Safe to run again.

No Postgres installed? `docker compose up -d` in the project root starts one with the settings from `.env.example`.

## Run the frontend

```bash
cd frontend
npm install
cp .env.example .env          # VITE_API_URL=http://127.0.0.1:8000/api
npm run dev                   # http://localhost:5173
```

## Deploy

Free hosting on Render (site) and Neon (PostgreSQL): see [DEPLOY.md](DEPLOY.md). `render.yaml` and `build.sh` describe the service.

## Features (TSIS 1+2 Features List)

| Priority | Feature | Where |
|---|---|---|
| Must | Sign-up and login only with `@kbtu.kz`, verification link | Sign up / Log in pages |
| Must | Search professors (name, school) and courses (code, title, school) | Search page, *Professors* / *Courses* tabs |
| Must | Professor and course pages: overall score, 1–5 distribution, average of each criterion, reviews | `/professors/<id>`, `/courses/<id>` |
| Must | Rating form: overall + clarity, workload, difficulty, grading fairness, usefulness (1–5) | Professor page |
| Must | Anonymous comment up to 500 characters | Professor page |
| Must | One review per student, professor and course in each semester | API + database constraint |
| Must | Report button and moderation queue | *Report* under each review; admin → Reports and Reviews |
| Should | Banned-word filter: such comments always wait for a moderator | `backend/reviews/data/banned_words.txt` |
| Should | Filter and sort by school, semester, rating | Search page, review lists |
| Should | “Took it in Fall 2026” badge | Every review |
| Could | Professor’s reply (one per review) | Admin → Professors → *Account*, then *Reply as the professor* |
| Could | Helpful votes; most helpful reviews first | *Helpful* under each review |

## API

| Method | URL | Who | What |
|---|---|---|---|
| POST | `/api/auth/register/` | anyone | Sign up with an `@kbtu.kz` email (`email`, `password`); sends a verification link |
| GET | `/api/auth/verify/?token=` | anyone | Confirms the email and activates the account |
| POST | `/api/auth/resend-verification/` | anyone | A new confirmation link for an unconfirmed account (`email`); once a minute; the same answer whether or not the account exists |
| POST | `/api/auth/login/` | anyone | Log in with an `@kbtu.kz` email; returns `token`, send it as `Authorization: Token <token>` |
| POST | `/api/auth/logout/` | logged in | Deletes the token |
| GET | `/api/auth/me/` | logged in | Current user (`id`, `email`, `is_staff`, `professor` — set when the account belongs to a professor) |
| GET | `/api/professors/?search=&faculty=&semester=&ordering=` | anyone | Professors with average rating, 20 per page; `ordering` = `name` (default), `rating` or `reviews`; `semester` counts only reviews of that semester |
| GET | `/api/professors/faculties/` | anyone | Schools for the filter: `[{"code": "SITE", "name": "School of Information Technology and Engineering"}, …]` |
| GET | `/api/professors/<id>/` | anyone | One professor: `rating_distribution`, `criteria_averages` |
| GET | `/api/professors/<id>/reviews/?semester=&ordering=` | anyone | Approved reviews, 20 per page; `ordering` = `helpful` (default) or `newest` |
| GET | `/api/courses/?search=&school=&semester=&ordering=` | anyone | All courses with average rating (one list, no pages); `school` = school code (`SITE`, `BS`, …); `ordering` = `code` (default), `rating` or `reviews` |
| GET | `/api/courses/<id>/` | anyone | One course: `school_names`, `rating_distribution`, `criteria_averages`, `professors` rated for it |
| GET | `/api/courses/<id>/reviews/?semester=&ordering=` | anyone | Approved reviews of the course, each with its professor |
| GET | `/api/semesters/` | anyone | Semesters a review can name, newest first (`"Fall 2026"`, …, four years back) |
| GET | `/api/site-info/` | anyone | Moderation rules: `reviews_require_approval`, `reports_to_hide` |
| POST | `/api/reviews/` | logged in | Submit a review: `professor`, `course`, `semester`, `rating`, `clarity`, `workload`, `difficulty`, `grading_fairness`, `usefulness` (all 1–5), `comment` |
| POST | `/api/reviews/<id>/report/` | logged in | Report a published review: `reason` (`offensive`, `personal`, `false`, `spam`, `other`), `comment` |
| POST / DELETE | `/api/reviews/<id>/helpful/` | logged in | Vote a review helpful / take the vote back |
| POST | `/api/reviews/<id>/reply/` | the professor | One public reply (`text`) to a review about them |

**Moderation.** By default every review waits for a moderator: `/admin/` → Reviews, filter *Pending*, select, run *Approve selected reviews* (or *Reject*). With `REVIEWS_REQUIRE_APPROVAL=False` reviews are published at once, except comments with banned words (filter *Caught by the word filter*). Reports go to `/admin/` → Reports: *Keep the reviews* or *Remove the reported reviews*. After `REVIEW_REPORTS_TO_HIDE` (3) open reports a review is hidden until a moderator decides. To let a professor reply, open them in `/admin/` → Professors and choose their KBTU account in *Account* — only after checking who they are.

**Response fields.** Professor: `id`, `full_name`, `faculty` (school code), `faculty_name`, `average_rating`, `review_count`. Course: `id`, `code`, `title`, `schools` (school codes), `average_rating`, `review_count`. Review: `id`, `professor`, `course`, `semester`, `rating`, `criteria`, `comment`, `created_at`, `reply`, `helpful_count`, and for the person asking: `is_mine`, `reported_by_me`, `voted_helpful`. The author is never returned; reviews are anonymous. Averages count approved reviews only.

**Email verification in development.** `.env.example` uses Django's console email backend: the verification link is printed in the backend terminal instead of being emailed (mock verification for the demo). For real emails, set `EMAIL_BACKEND` to SMTP and fill the `EMAIL_*` values (`.env.example` has the Gmail and Brevo settings). If the mail server refuses or does not answer within `EMAIL_TIMEOUT` seconds, sign-up returns 503 and keeps no account, so the student can simply try again. An unconfirmed student can ask for a new link from the Log in and Sign up pages.

## Data model

Seven tables: `users`, `professors`, `courses`, `reviews`, `reports`, `review_replies`, `review_votes` — see `docs/CourseCompass_ER_diagram.png`.
Only `@kbtu.kz` emails can register and log in. The rule is checked in three places: the React forms, the API (register and login) and the `User` model itself, so even `createsuperuser` and the admin refuse other domains. Look-alike domains such as `kbtu.kz.com` or `mail.kbtu.kz` are refused too.
One review per user, professor, course and semester. One report and one helpful vote per user and review; one reply per review.
Schools and teachers live in `backend/reviews/data/kbtu_teaching_staff.json`, copied from the «Преподавательский состав» pages of each school on kbtu.edu.kz (collected 2026-12-05). Only people with a teaching title are included; a teacher listed by two schools is kept in the first one. Names are in English, taken from the English version of each page (surname first); `name_ru` keeps the Russian spelling, and `seed_demo` uses it to rename professors saved by earlier versions, so their reviews stay. To update the list, edit the file and run `seed_demo` again.
The database itself also rejects scores outside 1–5 and duplicates (`CHECK` and `UNIQUE` constraints).
