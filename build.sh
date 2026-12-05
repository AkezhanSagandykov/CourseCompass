#!/usr/bin/env bash
# Render runs this on every deploy (see render.yaml). It can also be run locally to test a production build.
set -o errexit

echo "--> Python packages"
pip install -r backend/requirements.txt

echo "--> React app"
cd frontend
npm ci
VITE_API_URL=/api npm run build   # the site and the API share one address on Render
cd ..

echo "--> Django"
cd backend
python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py seed_demo          # schools, teachers, courses; no demo accounts when DEBUG=False
python manage.py ensure_admin       # first administrator from ADMIN_EMAIL / ADMIN_PASSWORD
