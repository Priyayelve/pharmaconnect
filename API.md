# PharmaConnect API reference

[Start the local preview](README.md#run-locally) and use `http://127.0.0.1:5050` as the base URL. All examples use fictional records. Never submit patient information. The preview does not require administrator credentials.

## Resources

Append the record key to the collection path for a single item. Keys in the examples below exist in a fresh preview.

| Collection | Example item | Create body |
| --- | --- | --- |
| `/api/members` | `/api/members/M1002` | `{"member_id":"M9001","name":"Demo Member","plan":"Basic Pharmacy Plan","date_of_birth":"1990-01-01"}` |
| `/api/medications` | `/api/medications/1` | `{"member_id":"M1002","name":"Example","strength":"5 mg","status":"Active"}` |
| `/api/claims` | `/api/claims/C5003` | `{"claim_id":"C9001","member_id":"M1002","medication":"Example","date":"2025-01-01","status":"Paid","copay":8.50}` |
| `/api/prior_authorizations` | `/api/prior_authorizations/PA7001` | `{"pa_id":"PA9001","member_id":"M1002","medication":"Example","status":"Pending"}` |

| Request | Response |
| --- | --- |
| GET collection | 200, JSON array and `X-Total-Count` before pagination |
| GET item | 200, JSON object |
| POST collection | 201, created object with its key |
| PUT item | 200, updated object |
| DELETE item | 204, empty body |

Use `Content-Type: application/json` for POST and PUT on resources. Supply exactly the fields shown for POST. SQLite generates medication IDs. PUT requires every editable field and excludes the resource key. For linked resources keep `member_id` in the PUT body. Member responses include arrays named `medications`, `claims` and `prior_authorizations`. Omit those arrays when writing. Deleting a member permanently removes all linked records in the active database.

## Search and validation

- `q` matches a literal substring across the resource's own fields, up to 100 characters. Use `plan` for members or `status` for other collections. Filters match exactly.
- `page` accepts 1–1,000,000 and `per_page` accepts 1–100. Defaults are page 1 and 10 rows. For compatibility, members return all matches when both parameters are absent. Results are sorted by primary key.
- Text fields require 1–100 printable characters after trimming. User-supplied IDs start with a letter or digit and allow ASCII letters, digits, hyphens and underscores up to 40 characters. Writes normalize IDs to uppercase. Use the returned key in paths.
- Dates use YYYY-MM-DD. Birth dates cannot be in the future. Copays accept nonnegative amounts up to 9,999,999.99 with at most two decimal places.
- Plans are `Basic Pharmacy Plan`, `Standard Pharmacy Plan` or `Premium Pharmacy Plan`. Medication statuses are `Active`, `Inactive` or `Discontinued`. Claims accept `Paid` or `Rejected`. Authorizations accept `Pending`, `Approved` or `Denied`.

For example, `GET /api/claims?status=Rejected&page=1&per_page=10` returns this array in the fresh preview.

```json
[
  {
    "claim_id": "C5003",
    "member_id": "M1002",
    "medication": "Atorvastatin",
    "date": "2026-12-03",
    "status": "Rejected",
    "copay": 0.0
  }
]
```

## Session and CSRF flow

Public sessions can only read. Keep the same cookie jar throughout each session. GET `/api/csrf` returns a JSON object with a `token` string. Include it as the `X-CSRF-Token` header on every state-changing request. Sessions expire after 30 minutes.

| Session action | Effect |
| --- | --- |
| POST `/sandbox` | Starts an isolated seeded database and rotates the token |
| POST `/login` | Accepts a form-encoded `password` when admin access is configured. Success rotates the token and enables shared edits |
| POST `/logout` | Ends the session and discards the active sandbox |

These session routes return a 302 redirect to the dashboard on success and HTML on error. Fetch a fresh token after each session change. Administrator access is disabled in the manual preview.

### Reproducible sandbox example

With the preview running, run this in a second terminal. The example uses only the Python standard library, holds cookies in memory and discards the sandbox on exit.

```python
import json
from http.cookiejar import CookieJar
from urllib.request import build_opener, HTTPCookieProcessor, Request

client = build_opener(HTTPCookieProcessor(CookieJar()))
base = "http://127.0.0.1:5050"

def send(method, path, payload=None):
    headers = {}
    body = None
    if method != "GET":
        with client.open(base + "/api/csrf") as response:
            headers["X-CSRF-Token"] = json.load(response)["token"]
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode()
    req = Request(base + path, data=body, headers=headers, method=method)
    with client.open(req) as response:
        if response.headers.get_content_type() == "application/json":
            return json.load(response)

send("POST", "/sandbox")
try:
    fields = dict(member_id="M1002", name="Example", strength="5 mg", status="Active")
    created = send("POST", "/api/medications", fields)
    path = "/api/medications/" + str(created["id"])
    print(send("GET", path))
    fields["status"] = "Inactive"
    print(send("PUT", path, fields))
    send("DELETE", path)
finally:
    send("POST", "/logout")
```

## Errors

Resource errors return JSON such as `{"error":"Record not found."}`.

| Status | Meaning |
| --- | --- |
| 400 | Invalid fields, malformed JSON or invalid pagination |
| 401 | Administrator sign-in failed |
| 403 | Missing write access or invalid CSRF token |
| 404 | Unknown resource or missing record |
| 405 | Unsupported method for this path |
| 409 | Duplicate key or missing parent member |
| 410 | Sandbox file unavailable. Start a new session |
| 413 | Request exceeds the 32 KiB body limit |
| 415 | Resource write requires JSON |
| 429 | Sandbox capacity reached |
| 503 | Database unavailable |
