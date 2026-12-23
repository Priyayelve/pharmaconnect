# PharmaConnect

[Live demo](https://priyayelve.pythonanywhere.com/) · [API guide](API.md) · [Run locally](#run-locally)

PharmaConnect is a pharmacy benefits portfolio application. Follow a fictional member from a medication record through a rejected claim and a pending prior authorization. Explore the dashboard without signing in, or select **Try sandbox** to change records in a private session. The hosted demo may run an earlier revision until this branch is deployed.

**All records are fictional. Never enter real patient information.** This is a software demonstration for synthetic data only.

## Features

- Dashboard totals for members, medications, claims and prior authorizations. Select a chart label to see the corresponding claim or authorization records.
- Search across fields, filter by plan or status and page through matching records.
- Open a member ID to review medications, claim history, copays and prior authorizations together.
- Add, edit and delete records in a sandbox or as the administrator. Deleting a member also deletes linked records. The edit screen includes a separate deletion confirmation.
- Compare the public and sandbox views in two separate browser profiles. Tabs in one profile share a session.

## Architecture

Python 3.13, Flask, Werkzeug, Jinja, SQLite, HTML and responsive CSS. Charts use native progress elements with visible counts and percentages. No frontend build step or external database is required.

| File | Responsibility |
| --- | --- |
| `app.py` | Exposes the Flask instance as `app:app` for WSGI and Gunicorn |
| `preview.py` | Loopback-only manual preview with a disposable database and admin access disabled |
| `portal.py` | Application factory, session and CSRF checks, HTML and JSON routes, dashboard aggregates |
| `records.py` | Resource definitions, validation, parameterized CRUD and list queries |
| `database.py` | SQLite connections, foreign keys, migrations, fictional seed records and nested member responses |
| `templates/` and `static/style.css` | Shared navigation, charts, tables and forms |
| `test_portal.py` | Flask integration tests with temporary SQLite files |

The shared database defaults to `pharmaconnect.db` beside the code. Set `PHARMA_DATABASE` to override its path. Initialization adds missing tables and indexes inside a transaction. Only a new database receives fictional seed records. Existing tables stay intact even when empty. The original `data.py` fixture remains for reference. Runtime queries use SQLite.

Public connections use SQLite query-only mode. A sandbox starts from the fictional seed data in its own randomly named file under `instance/sandboxes/`. Discarding it removes the file. Sessions expire after 30 minutes. New sandbox requests clean up files inactive for over 31 minutes. Expired files may remain until the next request to start a sandbox. Creation checks for 100 active files and each sandbox connection limits growth to 256 SQLite pages.

## Run locally

From the repository root on macOS or Linux, use a fresh Python 3.13 environment.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python preview.py
```

Open [the local preview](http://127.0.0.1:5050/) manually. No credentials are needed. The preview uses a fresh temporary SQLite database, disables administrator login and keeps its cookie separate from the regular app. Press **Control+C** to stop it and discard preview records. For a persistent development database, run `python app.py` instead on port 5000.

### Manual walkthrough

1. Check the dashboard for three members, four medications, three claims and two authorizations in a fresh preview.
2. Select **Rejected** to find claim C5003. Open M1002 to see its linked records.
3. Select **Try sandbox**, edit a claim status and verify that the chart changes. Select **Discard sandbox** and check that the original totals return.
4. Narrow the browser window. Check navigation, search controls and horizontal scrolling inside tables.

### Backend tests

Run `python -m unittest -v` from the project root. The suite covers CRUD, authentication, authorization, CSRF, sandbox isolation, filters, pagination, migrations, validation and preview setup. Tests use the application factory with separate temporary directories and never load the shared database.

### Optional administrator access

Administrator changes affect the shared demo. Login is disabled until a password hash is configured. For a local shell, generate a signing key and enter a strong, unique password at the hidden prompt.

```bash
export PHARMA_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export PHARMA_ADMIN_HASH="$(python -c 'import getpass; from werkzeug.security import generate_password_hash; p=getpass.getpass("Admin password (16+ characters) "); assert len(p)>=16; print(generate_password_hash(p))')"
python app.py
```

Use **Admin login**. Keep both environment values private. Without a configured signing key, a process generates a temporary key and sessions will break on restart or across workers. Cookies are signed, HttpOnly and SameSite=Lax. Set `PHARMA_HTTPS=1` for Secure cookies when serving over HTTPS. Administrator sessions are checked against expiry records in SQLite. Logout revokes the session and changing the password hash invalidates previous admin sessions. Rotate the signing key to invalidate all outstanding cookies.

## JSON API

See the [API reference](API.md) for a complete sandbox session, payloads, responses and error handling.

Each resource supports `GET` and `POST` at the collection URL, plus `GET`, `PUT` and `DELETE` at the collection URL followed by `/<id>`. Reads are public. The active session determines which database is visible.

| Collection | Key | Other required fields |
| --- | --- | --- |
| `/api/members` | `member_id` | `name`, `plan`, `date_of_birth` |
| `/api/medications` | `id` (generated) | `member_id`, `name`, `strength`, `status` |
| `/api/claims` | `claim_id` | `member_id`, `medication`, `date`, `status`, `copay` |
| `/api/prior_authorizations` | `pa_id` | `member_id`, `medication`, `status` |

Send JSON for creates and updates. Include the key on create unless generated. PUT replaces all editable fields and omits the key and nested arrays. Member responses include medications, claims and prior authorizations. IDs are immutable. Use ISO dates (`YYYY-MM-DD`), nonnegative copays with up to two decimals and an existing member ID for linked records.

- Plans are Basic Pharmacy Plan, Standard Pharmacy Plan and Premium Pharmacy Plan.
- Medication statuses are Active, Inactive and Discontinued.
- Claims are Paid or Rejected. Authorizations are Pending, Approved or Denied.

Collections return arrays with an `X-Total-Count` header. Use `q` for a literal substring, `plan` for members or `status` for other resources. Pagination starts at `page=1` with `per_page=10` (maximum 100). For compatibility, members return all matches unless a pagination parameter is supplied.

```bash
curl 'http://127.0.0.1:5050/api/members/M1002'
curl 'http://127.0.0.1:5050/api/claims?status=Rejected&page=1&per_page=10'
```

For writes, preserve the session cookie, fetch `GET /api/csrf` and send its `token` as `X-CSRF-Token`. Start a private session with `POST /sandbox` or submit the `password` form field to `POST /login`. Fetch a fresh token after either transition. End with `POST /logout`. These session endpoints redirect to the dashboard.

Successful reads and updates return 200, creates 201 and deletes 204. API errors include an `error` message. Common codes include 400 for validation, 403 for missing access or CSRF token, 404 for missing records, 409 for duplicate keys or missing parent members, 410 for a missing sandbox, and 415 for unsupported content types.

## PythonAnywhere deployment

See the [deployment and rollback guide](DEPLOYMENT.md) for the WSGI entry point, environment variables, backup, migration and recovery procedures. The hosted demo should use a stable signing key, HTTPS and an explicit private database path. Leave administrator login disabled for a public sandbox-only demo.

### Scope and limitations

This small demo uses SQLite and a single optional administrator. It has no clinical integrations, audit trail or distributed rate limiter. Restrict admin access and configure request throttling before exposing login to public traffic. Sandbox file counts are a best-effort capacity check across concurrent workers. Monitor disk usage. Keep real health data out of all environments.
