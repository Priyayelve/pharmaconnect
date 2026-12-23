"""Shared schema, validation and queries for HTML and JSON requests."""
import re
from datetime import date

from flask import abort, request

from database import build_member

# First field is the immutable primary key. Only these identifiers enter SQL.
FIELDS = {
    "members": ("member_id", "name", "plan", "date_of_birth"),
    "medications": ("id", "member_id", "name", "strength", "status"),
    "claims": ("claim_id", "member_id", "medication", "date", "status", "copay"),
    "prior_authorizations": ("pa_id", "member_id", "medication", "status"),
}
CHOICES = {
    "members": ("Basic Pharmacy Plan", "Standard Pharmacy Plan", "Premium Pharmacy Plan"),
    "medications": ("Active", "Inactive", "Discontinued"),
    "claims": ("Paid", "Rejected"),
    "prior_authorizations": ("Pending", "Approved", "Denied"),
}


def validate(table, data, editing):
    keys = FIELDS[table]
    if editing or table == "medications":
        keys = keys[1:]
    if not isinstance(data, dict) or set(data) != set(keys):
        abort(400, "Expected fields are " + ", ".join(keys))
    values = {}
    for key in keys:
        value = data[key]
        if key == "copay" and type(value) in (int, float):
            value = str(value)
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100 or not value.isprintable():
            abort(400, f"Enter 1–100 printable characters for {key}.")
        value = value.strip()
        if key.endswith("_id"):
            if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,39}", value):
                abort(400, "Use letters, numbers, underscores or hyphens for IDs.")
            value = value.upper()
        if key in ("status", "plan") and value not in CHOICES[table]:
            abort(400, f"Invalid {key}.")
        if key in ("date", "date_of_birth"):
            try:
                parsed = date.fromisoformat(value)
            except ValueError:
                abort(400, "Enter a valid date.")
            if parsed.isoformat() != value or (key == "date_of_birth" and parsed > date.today()):
                abort(400, "Use YYYY-MM-DD and a birth date no later than today.")
        if key == "copay" and not re.fullmatch(r"[0-9]{1,7}(\.[0-9]{1,2})?", value):
            abort(400, "Enter a nonnegative copay with up to seven digits and two decimals.")
        values[key] = value
    return values


def detail(db, table, key):
    pk = FIELDS[table][0]
    row = db.execute(f"SELECT * FROM {table} WHERE {pk}=?", (key,)).fetchone()
    if not row:
        abort(404, "Record not found.")
    return build_member(db, row) if table == "members" else dict(row)


def change(db, table, key=None, delete=False):
    pk = FIELDS[table][0]
    with db:
        if delete:
            result = db.execute(f"DELETE FROM {table} WHERE {pk}=?", (key,))
        else:
            data = request.get_json() if request.is_json else request.form.to_dict()
            if not request.is_json:
                data.pop("_csrf", None)
            values = validate(table, data, key is not None)
            if key is None:
                columns = ", ".join(values)
                marks = ", ".join("?" for _ in values)
                result = db.execute(
                    f"INSERT INTO {table} ({columns}) VALUES ({marks})", tuple(values.values())
                )
                key = values.get(pk, result.lastrowid)
            else:
                updates = ", ".join(f"{field}=?" for field in values)
                result = db.execute(
                    f"UPDATE {table} SET {updates} WHERE {pk}=?", (*values.values(), key)
                )
        if not result.rowcount:
            abort(404, "Record not found.")
        if not delete:
            return detail(db, table, key)


def listing(db, table, api=False):
    fields = FIELDS[table]
    facet = "plan" if table == "members" else "status"
    selected = request.args.get(facet, "")
    query = request.args.get("q", "").strip()
    try:
        page = int(request.args.get("page", 1))
        size = int(request.args.get("per_page", 10))
    except ValueError:
        abort(400, "Invalid pagination.")
    if not 1 <= page <= 1000000 or not 1 <= size <= 100 or len(query) > 100:
        abort(400, "Invalid search or page range.")
    conditions, params = [], []
    if selected:
        conditions.append(f"{facet}=?")
        params.append(selected)
    if query:
        conditions.append("(" + " OR ".join(f"instr(lower({f}),lower(?))" for f in fields) + ")")
        params.extend([query] * len(fields))
    source = f"FROM {table}"
    if conditions:
        source += " WHERE " + " AND ".join(conditions)
    total = db.execute("SELECT count(*) " + source, params).fetchone()[0]
    sql = f"SELECT * {source} ORDER BY {fields[0]}"
    # Preserve the original unpaged member API.
    if not (api and table == "members" and not {"page", "per_page"} & request.args.keys()):
        sql += " LIMIT ? OFFSET ?"
        params.extend([size, (page - 1) * size])
    rows = [dict(row) for row in db.execute(sql, params)]
    if api and table == "members":
        rows = [build_member(db, row) for row in rows]
    return dict(rows=rows, total=total, page=page, size=size, facet=facet, selected=selected, q=query)
