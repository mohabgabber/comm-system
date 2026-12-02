# Comm System

A team request desk for getting work out of chat threads and into a shared inbox. Submit a request or propose an addition, assign someone from the team, and keep decisions and updates in one place.

## What you can do

- Track requests and additions through Open, In progress, and Resolved.
- Search by title, description, or request ID and filter by team, type, or status.
- View your assigned work and submitted requests.
- Discuss work on the activity timeline and see changes to assignments and status.
- Manage teams and memberships in Django Admin.

Requests and updates are visible to members of the relevant team. The requester, assignee, and team coordinators can edit a request. Other members can read and post updates. An administrator provisions accounts and team memberships.

## Run locally

Use Python 3.12 or later. In PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
$env:COMM_DEBUG = '1'
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py seed_demo
.venv\Scripts\python manage.py runserver 127.0.0.1:8000
```

Open [Comm System](http://127.0.0.1:8000). Use **demo-jordan** and the generated password printed by the demo command. Try the **Assigned to me** view, open a request, and post an update. For an empty workspace, create a superuser, then add users, teams, and team memberships at `/admin/`.

```sh
docker compose up --build -d
docker compose exec web python manage.py seed_demo
```

Compose runs a local preview on loopback and stores its database in a named volume. The demo command requires debug mode.

## Deployment

Set `COMM_SECRET_KEY` with a fresh generated value, turn off `COMM_DEBUG`, and set the exact hosts in `COMM_ALLOWED_HOSTS`. Use HTTPS for a shared deployment. Set `COMM_TRUST_PROXY=1` only behind a trusted reverse proxy that overwrites the forwarded protocol header. The sample environment file lists the variable names.

SQLite is the default for a local workspace. Set `COMM_DB_NAME` and the associated `COMM_DB_*` variables to use PostgreSQL. Run migrations and collect static files as part of deployment, then serve `comm_system.wsgi:application` with Gunicorn. Serve authentication endpoints behind a proxy with rate limits appropriate for your organization.

## Verify

```powershell
$env:COMM_DEBUG = '1'
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

The tests cover team visibility, assignment boundaries, update permissions, CSRF, and request revision conflicts.
