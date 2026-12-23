import hashlib
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from datetime import timedelta
from pathlib import Path

from flask import (Flask, abort, g, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.exceptions import BadRequest, Conflict, HTTPException, ServiceUnavailable
from werkzeug.security import check_password_hash

from database import DATABASE_PATH, get_connection, initialize_database
from records import CHOICES, FIELDS, change, detail, listing


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=os.getenv("PHARMA_DATABASE", DATABASE_PATH),
        SANDBOX_DIR=Path(app.instance_path) / "sandboxes",
        SECRET_KEY=os.getenv("PHARMA_SECRET_KEY") or secrets.token_hex(32),
        ADMIN_HASH=os.getenv("PHARMA_ADMIN_HASH"),
        SESSION_COOKIE_NAME="pharma_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("PHARMA_HTTPS") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        SESSION_REFRESH_EACH_REQUEST=False,
        MAX_CONTENT_LENGTH=32768,
        SANDBOX_LIMIT=100,
    )
    app.config.update(config or {})
    initialize_database(app.config["DATABASE"])
    directory = Path(app.config["SANDBOX_DIR"])
    app.jinja_env.globals.update(fields=FIELDS, choices=CHOICES)

    def admin_fingerprint(token):
        # Bind the session to the configured password hash without exposing it in cookies.
        return hashlib.sha256(f"{token}:{app.config['ADMIN_HASH']}".encode()).hexdigest()

    def revoke_admin():
        if g.get("admin"):
            with g.db:
                g.db.execute("DELETE FROM admin_sessions WHERE fingerprint=?", (g.admin,))

    @app.before_request
    def prepare():
        if request.endpoint == "static" and request.method in ("GET", "HEAD", "OPTIONS"):
            return
        table = (request.view_args or {}).get("table")
        if table and table not in FIELDS:
            abort(404)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            token = request.headers.get("X-CSRF-Token") or request.form.get("_csrf", "")
            if not token or not secrets.compare_digest(token.encode(), session.get("csrf", "").encode()):
                abort(403, "Invalid session token. Refresh and try again.")
        if "csrf" not in session:
            session.permanent = True
            session["csrf"] = secrets.token_urlsafe()
        path = app.config["DATABASE"]
        if "sandbox" in session:
            path = directory / session["sandbox"]
            if not path.is_file():
                session.clear()
                abort(410, "Sandbox expired. Return to the dashboard.")
        g.db = get_connection(path)
        if "sandbox" in session:
            g.db.execute("PRAGMA max_page_count=256")
        elif session.get("admin") and app.config["ADMIN_HASH"]:
            fingerprint = admin_fingerprint(session["admin"])
            if g.db.execute(
                "SELECT 1 FROM admin_sessions WHERE fingerprint=? AND expires>?",
                (fingerprint, time.time()),
            ).fetchone():
                g.admin = fingerprint
        if not writable():
            g.db.execute("PRAGMA query_only=ON")

    @app.teardown_request
    def close_db(error):
        if "db" in g:
            g.db.close()

    @app.after_request
    def protect(response):
        response.headers.update({
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        })
        return response

    def writable():
        return "sandbox" in session or bool(g.get("admin"))

    def require_write():
        if not writable():
            abort(403, "Start a sandbox or sign in to make changes.")

    @app.context_processor
    def mode():
        return dict(writable=writable())

    @app.errorhandler(HTTPException)
    def problem(error):
        response = error.get_response()
        if (request.endpoint == "form" and request.method == "POST"
                and not request.is_json and isinstance(error, (BadRequest, Conflict))):
            table = request.view_args["table"]
            key = request.view_args.get("key")
            row = request.form.to_dict()
            if key is not None:
                row[FIELDS[table][0]] = key
            response.data = render_template(
                "form.html", table=table, row=row, editing=key is not None, error=error.description
            )
        elif request.path.startswith("/api/"):
            response.data = app.json.dumps({"error": error.description})
            response.content_type = "application/json"
        else:
            response.data = render_template("error.html", error=error)
        return response

    @app.errorhandler(sqlite3.Error)
    def database_error(error):
        if isinstance(error, sqlite3.IntegrityError):
            return problem(Conflict("Duplicate ID or unknown member. Check the record and retry."))
        app.logger.exception("Database unavailable")
        return problem(ServiceUnavailable("Database unavailable. Try again later."))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            password_hash = app.config["ADMIN_HASH"]
            if not password_hash or not check_password_hash(password_hash, request.form.get("password", "")):
                abort(401, "Sign-in failed.")
            token = secrets.token_urlsafe()
            now = time.time()
            with closing(get_connection(app.config["DATABASE"])) as db, db:
                db.execute("DELETE FROM admin_sessions WHERE expires<=?", (now,))
                if g.get("admin"):
                    db.execute("DELETE FROM admin_sessions WHERE fingerprint=?", (g.admin,))
                db.execute(
                    "INSERT INTO admin_sessions VALUES (?, ?)",
                    (admin_fingerprint(token), now + app.permanent_session_lifetime.total_seconds()),
                )
            session.clear()
            session.permanent = True
            session.update(admin=token, csrf=secrets.token_urlsafe())
            return redirect("/")
        return render_template("login.html")

    @app.post("/sandbox")
    def sandbox():
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        cutoff = time.time() - app.permanent_session_lifetime.total_seconds() - 60
        active = 0
        for old in directory.glob("?" * 48 + ".db"):
            if not re.fullmatch(r"[0-9a-f]{48}\.db", old.name) or old.is_symlink():
                continue
            try:
                if old.stat().st_mtime < cutoff:
                    old.unlink()
                else:
                    active += 1
            except FileNotFoundError:
                pass
        if active >= app.config["SANDBOX_LIMIT"]:
            abort(429, "All sandbox slots are in use. Try again later.")
        name = secrets.token_hex(24) + ".db"
        initialize_database(directory / name)
        revoke_admin()
        session.clear()
        session.permanent = True
        session.update(sandbox=name, csrf=secrets.token_urlsafe())
        return redirect("/")

    @app.post("/logout")
    def logout():
        revoke_admin()
        if "sandbox" in session:
            g.db.close()
            (directory / session["sandbox"]).unlink(missing_ok=True)
        session.clear()
        return redirect("/")

    @app.get("/")
    def home():
        totals = {t: g.db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in FIELDS}
        charts = {}
        for table in ("claims", "prior_authorizations"):
            counts = dict(g.db.execute(f"SELECT status,count(*) FROM {table} GROUP BY status"))
            charts[table] = dict.fromkeys(CHOICES[table], 0)
            charts[table].update(counts)
        recent = g.db.execute("SELECT * FROM claims ORDER BY date DESC, claim_id DESC LIMIT 5")
        return render_template("index.html", totals=totals, charts=charts, recent=recent)

    @app.get("/<table>")
    def browse(table):
        return render_template("list.html", table=table, **listing(g.db, table))

    @app.get("/member/<key>")
    def member_details(key):
        return render_template("member.html", table="members", member=detail(g.db, "members", key))

    @app.route("/member/<key>/edit", defaults={"table": "members"}, methods=["GET", "POST"])
    @app.route("/<table>/<key>/edit", methods=["GET", "POST"])
    @app.route("/<table>/add", methods=["GET", "POST"])
    def form(table, key=None):
        require_write()
        if request.method == "POST":
            row = change(g.db, table, key)
            if table == "members":
                return redirect(url_for("member_details", key=row["member_id"]))
            return redirect(url_for("browse", table=table))
        row = detail(g.db, table, key) if key else {}
        return render_template("form.html", table=table, row=row, editing=key is not None)

    @app.post("/member/<key>/delete", defaults={"table": "members"})
    @app.post("/<table>/<key>/delete")
    def remove(table, key):
        require_write()
        change(g.db, table, key, delete=True)
        return redirect(url_for("browse", table=table))

    @app.get("/api/csrf")
    def csrf():
        return jsonify(token=session["csrf"])

    @app.route("/api/<table>", methods=["GET", "POST"])
    @app.route("/api/<table>/<key>", methods=["GET", "PUT", "DELETE"])
    def api(table, key=None):
        if request.method in ("GET", "HEAD"):
            if key is not None:
                return jsonify(detail(g.db, table, key))
            result = listing(g.db, table, api=True)
            return jsonify(result["rows"]), 200, {"X-Total-Count": str(result["total"])}
        require_write()
        if request.method == "DELETE":
            change(g.db, table, key, delete=True)
            return "", 204
        if not request.is_json:
            abort(415)
        return jsonify(change(g.db, table, key)), 201 if key is None else 200

    return app
