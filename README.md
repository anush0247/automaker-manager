# Automaker Manager

Plant and production-line operations for an automotive manufacturer, built on
**Django 3.2 LTS** with server-rendered generic views and Django's built-in auth.

## Stack (pinned)

| Package             | Version                                |
| ------------------- | -------------------------------------- |
| Python              | 3.10 (Django 3.2 supports 3.6 – 3.10) |
| Django              | 3.2.25                                 |
| django-crispy-forms | 1.14.0 (Bootstrap 4 pack)              |
| django-filter       | 22.1                                   |
| python-dotenv       | 0.21.1                                 |

## Quick start

```bash
uv venv --python 3.10 .venv          # or: python3.10 -m venv .venv
uv pip install --python .venv/bin/python -r requirements.txt
cp .env.example .env
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo  # optional demo data
.venv/bin/python manage.py runserver
```

Open http://127.0.0.1:8000. Demo users (password `automaker123`):
`admin` (superuser), `pmanager`, `engineer`, `supervisor`, `operator`.

## Domain

- **plants**: `Plant`, then `Shop` (stamping / body / paint / assembly...), plus `Shift`
- **production**: `VehicleModel`, `ProductionLine` (in a shop), then `Station`;
  `ProductionOrder`; `ProductionLog` (output per line/shift/date, with FPY,
  availability and attainment); `DowntimeEvent`
- **accounts**: `Profile` (one-to-one with `auth.User`: role, plant, employee id)

## Users & permissions

Only Django built-ins are used: `auth.User`, Groups, model permissions,
`LoginRequiredMixin` / `PermissionRequiredMixin`, and the `django.contrib.auth.urls`
views (login, logout, password change/reset).

Each profile role maps to a Group that is synced after every `migrate`
(see `accounts/roles.py`):

| Role          | Can do                                                        |
| ------------- | ------------------------------------------------------------- |
| Operator      | view everything, record shift output, report/resolve downtime |
| Supervisor    | + change line status, edit orders, delete logs/downtime       |
| Engineer      | + create/edit lines, stations, vehicle models, orders         |
| Plant Manager | all plants/production permissions + people directory          |

Changing a user's role (in the admin, under the user's Profile) moves them to the
matching group. Self sign-up is on when `DEBUG` is on, and new users start as
Operators. Set `DJANGO_ALLOW_SIGNUP=0` to disable it.

## Tests

```bash
.venv/bin/python manage.py test
```

## License

Released under the [MIT License](LICENSE).
