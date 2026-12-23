# PythonAnywhere release and recovery guide

Deploy only an approved revision. This guide assumes a low-traffic portfolio demo containing fictional records. Use [PythonAnywhere's Flask configuration](https://help.pythonanywhere.com/pages/Flask/) with a Python 3.13 web app and matching virtual environment. Confirm the account offers 3.13 before changing the existing setup. [PythonAnywhere's database guidance](https://help.pythonanywhere.com/pages/KindsOfDatabases) cautions against production SQLite workloads. Prefer a single worker for this demo and monitor storage and lock errors.

## Configuration

Set these variables privately in the WSGI environment **before** importing the app. Console exports alone do not configure web workers. Keep values outside Git, the static directory, logs and screenshots. Do not load the disposable preview on the host.

| Variable | Release setting |
| --- | --- |
| `PHARMA_SECRET_KEY` | Required for stable sessions. Generate once with `secrets.token_urlsafe(48)`, store privately and reuse across workers. Without it a process generates its own temporary key. |
| `PHARMA_HTTPS` | Set to `1` and enable forced HTTPS on the host. This flag enables Secure cookies. |
| `PHARMA_DATABASE` | Set the absolute path of the existing private SQLite file. If omitted, the app uses `pharmaconnect.db` beside the source. A missing file creates a new demo, so verify the path first. |
| `PHARMA_ADMIN_HASH` | Optional. Leave unset for the public demo. To enable shared edits, store a Werkzeug password hash generated using the [hidden prompt](README.md#optional-administrator-access). Never store a plaintext password. Restrict login and add throttling before enabling it publicly. |

Keep the project root on the WSGI Python path. Preserve the entry point below. Only expose `static/` at `/static/`. The worker needs write permission for the database directory and private `instance/sandboxes/` directory.

```python
from app import app as application
```

## Backup and migration

1. Record the previous revision, virtual environment, WSGI settings, static mapping and database location. Keep the previous source tree available. Pause writes and stop old workers before changing the database. Keep the old release inaccessible during maintenance.
2. In a private console, activate the new Python 3.13 virtual environment, enter the approved source directory and set the same absolute `PHARMA_DATABASE` path as WSGI. Run `python -m pip install -r requirements.txt`, then `python -m unittest -v`.
3. Take a consistent snapshot of the existing database. The following commands assume an upgrade. For a first installation, skip backup and allow initialization to create a new database at the intended private path.

```bash
umask 077
export BACKUP_DIR="$(mktemp -d "$HOME/pharmaconnect-backup.XXXXXXXX")"
python - <<'PY'
import os, sqlite3
from pathlib import Path
from contextlib import closing
source = Path(os.environ["PHARMA_DATABASE"]).resolve(strict=True)
backup = Path(os.environ["BACKUP_DIR"]) / "before.db"
with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db, \
     closing(sqlite3.connect(backup)) as copy:
    db.backup(copy)
    assert copy.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert not copy.execute("PRAGMA foreign_key_check").fetchall()
print("Verified snapshot", backup)
PY
```

4. Record the backup location. Stop if any check fails. Run the following preflight from the approved project directory. It compares the four business tables against the snapshot without printing individual records.

```bash
python - <<'PY'
import os
from pathlib import Path
from contextlib import closing
from database import initialize_database, get_connection
from records import FIELDS
path = Path(os.environ["PHARMA_DATABASE"]).resolve(strict=True)
snapshot = (Path(os.environ["BACKUP_DIR"]) / "before.db").resolve(strict=True)
initialize_database(path)
with closing(get_connection(path)) as db, closing(get_connection(snapshot)) as old:
    for table, fields in FIELDS.items():
        sql = f"SELECT * FROM {table} ORDER BY {fields[0]}"
        rows = db.execute(sql).fetchall()
        assert rows == old.execute(sql).fetchall(), table
        print(table, len(rows))
    assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert not db.execute("PRAGMA foreign_key_check").fetchall()
PY
```

Initialization also runs at WSGI import. It takes a SQLite write lock, creates missing tables, adds member lookup indexes, records migration version 1 and creates an admin session registry. Existing business records are preserved. Seeding occurs only when the members table is new and the initial migration has not run.

5. Switch the WSGI path, virtual environment and static mapping together. Reload the approved release. Confirm the dashboard and `/api/members` load, totals match the snapshot, public users cannot access `/members/add`, and sandbox edits disappear after discard. Review the error log before restoring traffic.

## Rollback

1. On startup errors, unexpected totals or a failed access check, pause traffic and stop workers. Back up the current database to a **different** private location using the same snapshot procedure. Retain the original pre-release snapshot. Never overwrite an active SQLite file or separate it from its journal files.
2. Restore the previous revision, virtual environment, WSGI settings and static mapping. The added indexes and tables are backward-compatible with the previous schema. Prefer retaining the current database when it is healthy to preserve newer edits.
3. If recovery requires the snapshot, confirm any post-backup changes can be lost or reconcile them first. Copy the verified standalone `before.db` to a fresh private directory as `pharmaconnect.db`. Point the rolled-back app to that copy. The original release uses the file beside `database.py` and ignores `PHARMA_DATABASE`, so use a fresh release directory for that version. Keep the original snapshot untouched.
4. Rotate the signing key before re-enabling signed sessions after a restore. Verify database integrity, totals, routes and access controls privately. The original application allows unauthenticated changes and may reseed an empty database. Keep that release offline or behind access controls until those protections are restored.
