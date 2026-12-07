"""Opt-in migration from the original SQLite DB to DATABASE_URL PostgreSQL.

Run only when authorised to move the donor personal data. Imported donors are
private by default (public_listing=False), regardless of any legacy content.
"""
import os
import sqlite3
import sys

from sqlalchemy import select

from database import Donor, get_session, initialize_database


def main():
    source = os.environ.get("BLOOD_DONOR_SQLITE_PATH", "").strip()
    if not source:
        raise SystemExit("Set BLOOD_DONOR_SQLITE_PATH to your original blood_donor.db file.")
    if not os.environ.get("DATABASE_URL", "").strip():
        raise SystemExit("Set DATABASE_URL to the destination PostgreSQL connection string.")
    if not os.path.isfile(source):
        raise SystemExit(f"SQLite source file not found: {source}")

    initialize_database()
    source_db = sqlite3.connect(source)
    source_db.row_factory = sqlite3.Row
    session = get_session()
    imported = skipped = 0
    try:
        rows = source_db.execute("SELECT donor_id, full_name, age, gender, blood_group, mobile, email, city, state, address, last_donation_date, availability, created_at FROM donors ORDER BY donor_id").fetchall()
        existing_mobiles = {value[0] for value in session.execute(select(Donor.mobile)).all()}
        for row in rows:
            if row["mobile"] in existing_mobiles:
                skipped += 1
                continue
            session.add(Donor(
                full_name=row["full_name"], age=row["age"], gender=row["gender"],
                blood_group=row["blood_group"], mobile=row["mobile"], email=row["email"] or "",
                city=row["city"], state=row["state"], address=row["address"] or "",
                last_donation_date=row["last_donation_date"] or "",
                availability=row["availability"] or "Available",
                created_at=row["created_at"] or "",
                public_listing=False,
            ))
            existing_mobiles.add(row["mobile"])
            imported += 1
        session.commit()
        print(f"Migration complete. Imported: {imported}; skipped duplicate mobile numbers: {skipped}.")
        print("All migrated records are private by default. Obtain fresh consent before enabling public listings.")
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        source_db.close()


if __name__ == "__main__":
    main()
