"""Core checks for validators, compatibility reference and SQLAlchemy persistence."""
import os
import tempfile
import unittest
from pathlib import Path

from validators import validate_age, validate_blood_group, validate_mobile, validate_date
from blood_compatibility import get_compatible_donor_groups


class CoreLogicTests(unittest.TestCase):
    def test_original_validation_rules(self):
        self.assertEqual(validate_age("22"), (True, 22))
        self.assertFalse(validate_age("17")[0])
        self.assertEqual(validate_blood_group("o-"), (True, "O-"))
        self.assertEqual(validate_mobile("+91 9876543210"), (True, "9876543210"))
        self.assertFalse(validate_mobile("12345")[0])
        self.assertFalse(validate_date("2999-01-01")[0])

    def test_compatibility_reference(self):
        self.assertIn("O-", get_compatible_donor_groups("AB+"))
        self.assertEqual(get_compatible_donor_groups("O-"), ["O-"])

    def test_database_create_migrate_and_statistics(self):
        with tempfile.TemporaryDirectory() as temp:
            os.environ["DATABASE_URL"] = f"sqlite:///{Path(temp) / 'test.db'}"
            import importlib
            import database
            importlib.reload(database)
            database.initialize_database()
            db = database.get_session()
            try:
                db.add(database.Donor(
                    full_name="Fictional Test Donor", age=25, gender="Other", blood_group="O-",
                    mobile="9876543210", email="", city="Bhopal", state="Madhya Pradesh",
                    address="", last_donation_date="", availability="Available", public_listing=True,
                ))
                db.commit()
                stats = database.get_statistics(db)
                self.assertEqual(stats["total"], 1)
                self.assertEqual(stats["public"], 1)
                self.assertEqual(stats["by_group"], [("O-", 1)])
            finally:
                db.close()
            os.environ.pop("DATABASE_URL", None)


if __name__ == "__main__":
    unittest.main()
