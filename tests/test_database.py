import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "test.db"
        patcher = patch.object(database, "DB_PATH", self.db_path)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tempdir.cleanup)
        database.init_db()

    def test_register_login_and_duplicate_email(self):
        user = database.create_user("Ada Student", "Ada@Example.com", "secure-pass")
        self.assertIsNotNone(user)
        self.assertEqual(user["email"], "ada@example.com")
        self.assertIsNone(database.create_user("Other", "ada@example.com", "another-pass"))
        self.assertIsNotNone(database.authenticate_user("ADA@example.com", "secure-pass"))
        self.assertIsNone(database.authenticate_user("ada@example.com", "wrong-pass"))

    def test_password_is_salted_and_verified(self):
        first = database.hash_password("password")
        second = database.hash_password("password")
        self.assertNotEqual(first, second)
        self.assertTrue(database.verify_password("password", first))
        self.assertFalse(database.verify_password("Password", first))

    def test_completed_interview_updates_only_its_users_dashboard(self):
        ada = database.create_user("Ada Student", "ada@example.com", "secure-pass")
        grace = database.create_user("Grace Student", "grace@example.com", "secure-pass")
        interview_id = database.save_interview(
            ada["id"],
            "Data Analyst",
            "text",
            [
                {"question": "Describe a project.", "answer": "Built a useful tool.", "score": 80},
                {"question": "What changed?", "answer": "Saved time.", "score": 60},
            ],
        )

        ada_stats = database.get_interview_stats(ada["id"])
        grace_stats = database.get_interview_stats(grace["id"])

        self.assertGreater(interview_id, 0)
        self.assertEqual(ada_stats["total"], 1)
        self.assertEqual(ada_stats["average"], 70)
        self.assertEqual(ada_stats["history"][0]["target_role"], "Data Analyst")
        self.assertEqual(grace_stats["total"], 0)
        self.assertEqual(grace_stats["history"], [])


if __name__ == "__main__":
    unittest.main()
