import sqlite3
from pathlib import Path


DATABASE_PATH = Path(__file__).parent / "pharmaconnect.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS members (
            member_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            plan TEXT NOT NULL,
            date_of_birth TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS medications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id TEXT NOT NULL,
            name TEXT NOT NULL,
            strength TEXT NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY (member_id)
                REFERENCES members(member_id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS claims (
            claim_id TEXT PRIMARY KEY,
            member_id TEXT NOT NULL,
            medication TEXT NOT NULL,
            date TEXT NOT NULL,
            status TEXT NOT NULL,
            copay REAL NOT NULL DEFAULT 0,
            FOREIGN KEY (member_id)
                REFERENCES members(member_id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS prior_authorizations (
            pa_id TEXT PRIMARY KEY,
            member_id TEXT NOT NULL,
            medication TEXT NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY (member_id)
                REFERENCES members(member_id)
                ON DELETE CASCADE
        );
        """
    )

    member_count = cursor.execute(
        "SELECT COUNT(*) FROM members"
    ).fetchone()[0]

    if member_count == 0:
        seed_database(cursor)

    connection.commit()
    connection.close()


def seed_database(cursor):
    members = [
        (
            "M1001",
            "Avery Johnson",
            "Standard Pharmacy Plan",
            "1988-04-12"
        ),
        (
            "M1002",
            "Jordan Lee",
            "Premium Pharmacy Plan",
            "1992-07-08"
        ),
        (
            "M1003",
            "Taylor Smith",
            "Basic Pharmacy Plan",
            "1984-10-19"
        )
    ]

    medications = [
        (
            "M1001",
            "Lisinopril",
            "10 mg",
            "Active"
        ),
        (
            "M1002",
            "Metformin",
            "500 mg",
            "Active"
        ),
        (
            "M1002",
            "Atorvastatin",
            "20 mg",
            "Active"
        ),
        (
            "M1003",
            "Omeprazole",
            "20 mg",
            "Active"
        )
    ]

    claims = [
        (
            "C5001",
            "M1001",
            "Lisinopril",
            "2026-11-20",
            "Paid",
            12.00
        ),
        (
            "C5002",
            "M1002",
            "Metformin",
            "2026-12-01",
            "Paid",
            8.50
        ),
        (
            "C5003",
            "M1002",
            "Atorvastatin",
            "2026-12-03",
            "Rejected",
            0.00
        )
    ]

    prior_authorizations = [
        (
            "PA7001",
            "M1002",
            "Atorvastatin",
            "Pending"
        ),
        (
            "PA7002",
            "M1003",
            "Omeprazole",
            "Approved"
        )
    ]

    cursor.executemany(
        """
        INSERT INTO members (
            member_id,
            name,
            plan,
            date_of_birth
        )
        VALUES (?, ?, ?, ?)
        """,
        members
    )

    cursor.executemany(
        """
        INSERT INTO medications (
            member_id,
            name,
            strength,
            status
        )
        VALUES (?, ?, ?, ?)
        """,
        medications
    )

    cursor.executemany(
        """
        INSERT INTO claims (
            claim_id,
            member_id,
            medication,
            date,
            status,
            copay
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        claims
    )

    cursor.executemany(
        """
        INSERT INTO prior_authorizations (
            pa_id,
            member_id,
            medication,
            status
        )
        VALUES (?, ?, ?, ?)
        """,
        prior_authorizations
    )


def build_member(connection, member_row):
    member_id = member_row["member_id"]

    medication_rows = connection.execute(
        """
        SELECT name, strength, status
        FROM medications
        WHERE member_id = ?
        ORDER BY id
        """,
        (member_id,)
    ).fetchall()

    claim_rows = connection.execute(
        """
        SELECT claim_id, medication, date, status, copay
        FROM claims
        WHERE member_id = ?
        ORDER BY date DESC
        """,
        (member_id,)
    ).fetchall()

    authorization_rows = connection.execute(
        """
        SELECT pa_id, medication, status
        FROM prior_authorizations
        WHERE member_id = ?
        ORDER BY pa_id
        """,
        (member_id,)
    ).fetchall()

    return {
        "member_id": member_row["member_id"],
        "name": member_row["name"],
        "plan": member_row["plan"],
        "date_of_birth": member_row["date_of_birth"],
        "medications": [
            dict(row)
            for row in medication_rows
        ],
        "claims": [
            dict(row)
            for row in claim_rows
        ],
        "prior_authorizations": [
            dict(row)
            for row in authorization_rows
        ]
    }


def get_all_members():
    connection = get_connection()

    member_rows = connection.execute(
        """
        SELECT member_id, name, plan, date_of_birth
        FROM members
        ORDER BY member_id
        """
    ).fetchall()

    members = [
        build_member(connection, row)
        for row in member_rows
    ]

    connection.close()
    return members


def get_member_by_id(member_id):
    connection = get_connection()

    member_row = connection.execute(
        """
        SELECT member_id, name, plan, date_of_birth
        FROM members
        WHERE member_id = ?
        """,
        (member_id,)
    ).fetchone()

    if member_row is None:
        connection.close()
        return None

    member = build_member(connection, member_row)

    connection.close()
    return member


def create_member(
    member_id,
    name,
    plan,
    date_of_birth
):
    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO members (
                member_id,
                name,
                plan,
                date_of_birth
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                member_id,
                name,
                plan,
                date_of_birth
            )
        )

        connection.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def update_member(
    current_member_id,
    new_member_id,
    name,
    plan,
    date_of_birth
):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE members
            SET member_id = ?,
                name = ?,
                plan = ?,
                date_of_birth = ?
            WHERE member_id = ?
            """,
            (
                new_member_id,
                name,
                plan,
                date_of_birth,
                current_member_id
            )
        )

        connection.commit()
        return cursor.rowcount == 1

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def delete_member(member_id):
    connection = get_connection()

    try:
        cursor = connection.execute(
            "DELETE FROM members WHERE member_id = ?",
            (member_id,)
        )
        connection.commit()
        return cursor.rowcount == 1

    finally:
        connection.close()
