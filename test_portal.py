import secrets
import tempfile
import unittest
from pathlib import Path

from werkzeug.security import generate_password_hash

from database import get_connection, initialize_database
from portal import create_app


class PortalTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.db"
        self.app = create_app(dict(
            TESTING=True, DATABASE=self.path, ADMIN_HASH=None,
            SANDBOX_DIR=self.path.parent / "sandboxes", SECRET_KEY=secrets.token_hex(),
        ))
        self.client = self.app.test_client()

    def headers(self):
        return {"X-CSRF-Token": self.client.get("/api/csrf").json["token"]}

    def sandbox(self):
        result = self.client.post("/sandbox", headers=self.headers())
        self.assertEqual(result.status_code, 302)
        return self.headers()

    def test_public(self):
        for path in ("/", "/members", "/member/M1002", "/claims", "/medications",
                     "/prior_authorizations", "/login", "/static/style.css"):
            with self.client.get(path) as response:
                self.assertEqual(response.status_code, 200)
        self.assertIn(b"Never enter real patient information", self.client.get("/").data)
        self.assertEqual(self.client.get("/members/add").status_code, 403)
        for path, method in (("/api/claims", "POST"), ("/api/members/M1001", "DELETE"),
                             ("/api/medications/1", "PUT"), ("/member/M1001/delete", "POST")):
            result = self.client.open(path, method=method, headers=self.headers())
            self.assertEqual(result.status_code, 403)
        self.assertEqual(self.client.get("/api/migrations").status_code, 404)
        self.assertEqual(self.client.get("/api/members/missing").status_code, 404)
        self.assertEqual(self.client.get("/member/M1001/delete").status_code, 405)

    def test_login_logout_and_csrf(self):
        password = secrets.token_urlsafe()
        data = dict(password=password)
        old = self.headers()
        self.assertEqual(self.client.post("/login", data=data).status_code, 403)
        self.assertEqual(self.client.post("/login", data=data, headers=old).status_code, 401)
        self.app.config["ADMIN_HASH"] = generate_password_hash(password)
        self.assertEqual(self.client.post("/login", data={}, headers=old).status_code, 401)
        self.assertEqual(self.client.post("/login", data=data, headers=old).status_code, 302)
        url = "/api/claims/C5001"
        self.assertEqual(self.client.delete(url, headers=old).status_code, 403)
        self.assertEqual(self.client.delete(url, headers=self.headers()).status_code, 204)
        self.assertEqual(self.app.test_client().get(url).status_code, 404)
        self.assertEqual(self.client.post("/logout", headers=self.headers()).status_code, 302)
        self.assertEqual(self.client.get("/members/add").status_code, 403)

    def test_isolation_and_cascade(self):
        headers = self.sandbox()
        self.assertEqual(self.client.delete("/api/members/M1002", headers=headers).status_code, 204)
        self.assertEqual(len(self.client.get("/api/claims").json), 1)
        other = self.app.test_client()
        self.assertEqual(len(other.get("/api/claims").json), 3)
        other.post("/sandbox", data={"_csrf": other.get("/api/csrf").json["token"]})
        self.assertEqual(len(other.get("/api/claims").json), 3)
        self.assertIn(b'(100%)', self.client.get("/").data)
        self.client.post("/logout", headers=headers)
        self.assertEqual(len(self.client.get("/api/claims").json), 3)

    def test_api_crud(self):
        headers = self.sandbox()
        for table, pk, data, update in [
            ("members", "member_id", dict(member_id="M9", name="Example", date_of_birth="1990-04-20",
                                         plan="Basic Pharmacy Plan"), dict(name="Updated")),
            ("claims", "claim_id", dict(claim_id="C9", member_id="M1001", medication="Example",
                                       date="2025-01-02", status="Paid", copay=0), dict(status="Rejected")),
            ("medications", "id", dict(member_id="M1001", name="Example", strength="1 mg",
                                       status="Active"), dict(status="Inactive")),
            ("prior_authorizations", "pa_id", dict(pa_id="PA9", member_id="M1001",
                                                  medication="Example", status="Pending"), dict(status="Denied")),
        ]:
            with self.subTest(table=table):
                url = "/api/" + table
                created = self.client.post(url, json=data, headers=headers)
                self.assertEqual(created.status_code, 201)
                item = f"{url}/{created.json[pk]}"
                self.assertEqual(self.client.get(item).json, created.json)
                data.pop(pk, None)
                data.update(update)
                result = self.client.put(item, json=data, headers=headers)
                self.assertEqual(result.status_code, 200)
                self.assertLessEqual(update.items(), self.client.get(item).json.items())
                self.assertEqual(self.client.delete(item, headers=headers).status_code, 204)
                self.assertEqual(self.client.get(item).status_code, 404)

    def test_forms(self):
        headers = self.sandbox()
        for table, key in [("members", "M1001"), ("claims", "C5001"),
                           ("medications", "1"), ("prior_authorizations", "PA7001")]:
            self.assertEqual(self.client.get(f"/{table}/add").status_code, 200)
            path = "member" if table == "members" else table
            self.assertEqual(self.client.get(f"/{path}/{key}/edit").status_code, 200)
        data = dict(member_id="m8", name="Demo", date_of_birth="1990-01-01", plan="Basic Pharmacy Plan")
        data["_csrf"] = headers["X-CSRF-Token"]
        self.assertEqual(self.client.post("/members/add", data=data).location, "/member/M8")
        self.assertEqual(self.client.post("/members/add", data=data).status_code, 409)
        data.pop("member_id")
        data["name"] = "Changed"
        result = self.client.post("/member/M8/edit", data=data, follow_redirects=True)
        self.assertIn(b"Changed", result.data)
        self.assertEqual(self.client.post("/member/M8/delete", headers=headers).status_code, 302)
        self.assertEqual(self.client.get("/member/M8").status_code, 404)

    def test_validation(self):
        headers = self.sandbox()
        url = "/api/claims/C5001"
        original = self.client.get(url).json
        data = original.copy()
        del data["claim_id"]
        for patch in [dict(copay=-1), dict(copay="nan"), dict(status="Unknown"),
                      dict(date="2025-02-30"), dict(medication=" "), dict(extra="x")]:
            result = self.client.put(url, json={**data, **patch}, headers=headers)
            self.assertEqual(result.status_code, 400)
        data["member_id"] = "MISSING"
        self.assertEqual(self.client.put(url, json=data, headers=headers).status_code, 409)
        self.assertEqual(self.client.get(url).json, original)
        self.assertEqual(self.client.post("/api/members", json=[], headers=headers).status_code, 400)

    def test_search_and_pagination(self):
        result = self.client.get("/api/claims?status=Paid&per_page=1&page=2")
        self.assertEqual(result.headers["X-Total-Count"], "2")
        self.assertEqual(result.json[0]["claim_id"], "C5002")
        members = self.client.get("/api/members?q=lee&plan=Premium+Pharmacy+Plan").json
        self.assertEqual(len(members[0]["medications"]), 2)
        self.assertEqual(self.client.get("/api/members?q=' OR 1=1 --").json, [])
        for params in ("page=0", "page=x", "per_page=101"):
            self.assertEqual(self.client.get("/api/claims?" + params).status_code, 400)

    def test_migration(self):
        db = get_connection(self.path)
        self.addCleanup(db.close)
        with db:
            db.execute("DROP TABLE migrations")
            db.execute("UPDATE members SET name='Example' WHERE member_id='M1001'")
        initialize_database(self.path)
        self.assertEqual(self.client.get("/api/members/M1001").json["name"], "Example")
        with db:
            db.execute("DELETE FROM members")
        initialize_database(self.path)
        self.assertEqual(self.client.get("/api/members").json, [])

    def test_sandbox_limits_and_missing_file(self):
        self.app.config["SANDBOX_LIMIT"] = 1
        headers = self.sandbox()
        self.assertEqual(self.client.post("/sandbox", headers=headers).status_code, 429)
        path = next(self.app.config["SANDBOX_DIR"].glob("*.db"))
        path.unlink()
        result = self.client.delete("/api/members/M1001", headers=headers)
        self.assertEqual(result.status_code, 410)
        self.assertEqual(self.client.get("/api/members/M1001").status_code, 200)

    def test_cookie_and_headers(self):
        self.app.config["SESSION_COOKIE_SECURE"] = True
        response = self.client.get("/", base_url="https://localhost")
        for option in ("HttpOnly", "SameSite=Lax", "Secure"):
            self.assertIn(option, response.headers["Set-Cookie"])
        self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_public_layout_markup(self):
        for path in ("/", "/members", "/member/M1002", "/claims", "/medications",
                     "/prior_authorizations", "/login"):
            with self.subTest(path=path):
                html = self.client.get(path).text
                self.assertIn('width=device-width', html)
                self.assertIn('href="/static/style.css"', html)
                self.assertIn('aria-label="Main"', html)
                self.assertIn('Never enter real patient information', html)
                if path != "/login":
                    self.assertIn('class="scroll" tabindex="0"', html)
                self.assertNotIn('src="https://', html)

    def test_form_retry_keeps_values_and_mode(self):
        headers = self.sandbox()
        data = dict(member_id="M1001", name="Example", plan="Basic Pharmacy Plan",
                    date_of_birth="2001-01-01")
        duplicate = self.client.post("/members/add", data=data, headers=headers)
        self.assertEqual(duplicate.status_code, 409)
        self.assertIn('value="Example"', duplicate.text)
        self.assertIn('name="member_id"', duplicate.text)
        self.assertNotIn("Confirm deletion", duplicate.text)
        data.pop("member_id")
        data.update(date_of_birth="2999-01-01", name="<Example>")
        invalid = self.client.post("/member/M1001/edit", data=data, headers=headers)
        self.assertEqual(invalid.status_code, 400)
        self.assertIn('role="alert"', invalid.text)
        self.assertIn('&lt;Example&gt;', invalid.text)
        self.assertIn('/member/M1001/delete', invalid.text)

    def test_preview_is_disposable(self):
        from preview import preview_app
        with tempfile.TemporaryDirectory() as folder:
            app = preview_app(folder)
            self.assertEqual(app.config["DATABASE"], Path(folder) / "preview.db")
            self.assertIsNone(app.config["ADMIN_HASH"])
            client = app.test_client()
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(len(client.get("/api/members").json), 3)
            token = client.get("/api/csrf").json["token"]
            self.assertEqual(client.post("/sandbox", data={"_csrf": token}).status_code, 302)
            self.assertEqual(len(list((Path(folder) / "sandboxes").glob("*.db"))), 1)
        self.assertFalse(Path(folder).exists())

    def test_admin_session_revocation(self):
        password = secrets.token_urlsafe()
        self.app.config["ADMIN_HASH"] = generate_password_hash(password)
        self.client.post("/login", data={"password": password}, headers=self.headers())
        cookie_name = self.app.config["SESSION_COOKIE_NAME"]
        replay = self.app.test_client()
        replay.set_cookie(cookie_name, self.client.get_cookie(cookie_name).value)
        self.assertEqual(replay.get("/members/add").status_code, 200)
        self.client.post("/logout", headers=self.headers())
        self.assertEqual(replay.get("/members/add").status_code, 403)
        self.client.post("/login", data={"password": password}, headers=self.headers())
        self.app.config["ADMIN_HASH"] = generate_password_hash(secrets.token_urlsafe())
        self.assertEqual(self.client.get("/members/add").status_code, 403)

    def test_empty_legacy_database_stays_empty(self):
        db = get_connection(self.path)
        self.addCleanup(db.close)
        with db:
            db.execute("DELETE FROM members")
            db.execute("DROP TABLE migrations")
            db.execute("DROP TABLE admin_sessions")
        initialize_database(self.path)
        self.assertEqual(self.client.get("/api/members").json, [])
        self.assertEqual(db.execute("SELECT count(*) FROM admin_sessions").fetchone()[0], 0)
