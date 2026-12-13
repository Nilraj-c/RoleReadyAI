import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import beyond_presence
import database


class AppStateTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "test.db"
        patcher = patch.object(database, "DB_PATH", self.db_path)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tempdir.cleanup)
        database.init_db()

    def _new_app(self) -> AppTest:
        app_path = Path(__file__).resolve().parent.parent / "app.py"
        return AppTest.from_file(str(app_path), default_timeout=15)

    def test_init_state_includes_interview_config(self):
        at = self._new_app()
        at.run()
        self.assertFalse(at.exception)
        self.assertIn("interview_config", at.session_state)

    def test_logout_clears_previous_user_interview_state(self):
        at = self._new_app()
        at.run()
        at.session_state["user"] = {"id": 1, "name": "Alice", "email": "alice@example.com"}
        at.session_state["name"] = "Alice"
        at.session_state["role"] = "Backend Engineer"
        at.session_state["resume_text"] = "Secret resume text"
        at.session_state["resume_profile"] = {"summary": "Secret", "missing_skills": ["Docker"]}
        at.session_state["questions"] = ["Q1"]
        at.session_state["answers"] = [{"question": "Q1", "answer": "A1", "score": 80, "feedback": "Good", "improvement": "More"}]
        at.session_state["saved_interview_id"] = 42
        at.session_state["page"] = "dashboard"
        at.run()

        at.button(key="logout-dashboard").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["page"], "landing")
        self.assertIsNone(at.session_state["user"])
        self.assertEqual(at.session_state["role"], "")
        self.assertEqual(at.session_state["resume_text"], "")
        self.assertIsNone(at.session_state["resume_profile"])
        self.assertEqual(at.session_state["questions"], [])
        self.assertEqual(at.session_state["answers"], [])
        self.assertIsNone(at.session_state["saved_interview_id"])

    def test_start_demo_clears_prior_session_data(self):
        at = self._new_app()
        at.run()
        at.session_state["role"] = "Data Scientist"
        at.session_state["resume_text"] = "Prior user resume"
        at.session_state["answers"] = [{"question": "Q1", "answer": "A1", "score": 90, "feedback": "Ok", "improvement": "None"}]
        at.button(key="landing-demo").click().run()

        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["page"], "dashboard")
        self.assertTrue(at.session_state["is_demo"])
        self.assertEqual(at.session_state["role"], "")
        self.assertEqual(at.session_state["resume_text"], "")
        self.assertEqual(at.session_state["answers"], [])

    def test_dashboard_handles_empty_name_without_crashing(self):
        at = self._new_app()
        at.run()
        at.session_state["user"] = {"id": 1, "name": "Demo Visitor", "email": "demo"}
        at.session_state["is_demo"] = True
        at.session_state["name"] = "   "
        at.session_state["page"] = "dashboard"
        at.run()

        self.assertFalse(at.exception)

    def test_scorecard_does_not_double_escape_markdown_entities(self):
        at = self._new_app()
        at.run()
        at.session_state["user"] = {"id": 1, "name": "Demo Visitor", "email": "demo"}
        at.session_state["is_demo"] = True
        at.session_state["name"] = "Demo Visitor"
        at.session_state["role"] = "Developer"
        at.session_state["interview_mode"] = "text"
        at.session_state["answers"] = [
            {
                "question": "Why Python?",
                "answer": "I'm building APIs & tools.",
                "score": 85,
                "feedback": "It's clear & concise.",
                "improvement": "Add metrics.",
            }
        ]
        at.session_state["page"] = "scorecard"
        at.run()

        self.assertFalse(at.exception)
        rendered = "\n".join(md.value for md in at.markdown)
        self.assertNotIn("&#x27;", rendered)
        self.assertNotIn("&amp;", rendered)
        self.assertIn("I'm building APIs & tools.", rendered)

    def test_upload_page_does_not_show_groq_privacy_note(self):
        at = self._new_app()
        at.run()
        at.session_state["user"] = {"id": 1, "name": "Demo Visitor", "email": "demo"}
        at.session_state["is_demo"] = True
        at.session_state["name"] = "Demo Visitor"
        at.session_state["role"] = "Developer"
        at.session_state["page"] = "upload"
        at.run()

        self.assertFalse(at.exception)
        rendered = "\n".join(md.value for md in at.markdown)
        self.assertNotIn(
            "When you analyse your resume, its text is sent to Groq for profile analysis and interview questions.",
            rendered,
        )

    def test_text_interview_marks_current_question_as_new_and_shows_typing(self):
        at = self._new_app()
        at.run()
        at.session_state["user"] = {"id": 1, "name": "Demo Visitor", "email": "demo"}
        at.session_state["is_demo"] = True
        at.session_state["name"] = "Demo Visitor"
        at.session_state["role"] = "Developer"
        at.session_state["interview_mode"] = "text"
        at.session_state["interview_config"] = {"role": "Developer", "duration": 5}
        at.session_state["questions"] = ["First question?", "Second question?"]
        at.session_state["question_index"] = 1
        at.session_state["answers"] = [
            {
                "question": "First question?",
                "answer": "First answer.",
                "score": 80,
                "feedback": "Clear.",
                "improvement": "Add metrics.",
            }
        ]
        at.session_state["sadie_typing"] = True
        at.session_state["page"] = "interview"
        with (
            patch("time.sleep", return_value=None) as sleep_mock,
            patch("streamlit.rerun") as rerun_mock,
        ):
            at.run()

        self.assertFalse(at.exception)
        sleep_mock.assert_any_call(1.2)
        rerun_mock.assert_called_once()
        rendered = "\n".join(md.value for md in at.markdown)
        self.assertIn("Sadie is typing...", rendered)
        self.assertNotIn("Second question?", rendered)

        at.run()
        rendered_after = "\n".join(md.value for md in at.markdown)
        self.assertIn("NEW QUESTION", rendered_after)
        self.assertIn("sadie-bubble-current", rendered_after)
        self.assertIn("Second question?", rendered_after)

    def test_video_clock_waits_for_call_start_and_matches_conversation_started_at(self):
        at = self._new_app()
        at.run()
        at.session_state["user"] = {"id": 1, "name": "Demo Visitor", "email": "demo"}
        at.session_state["is_demo"] = True
        at.session_state["name"] = "Demo Visitor"
        at.session_state["role"] = "Developer"
        at.session_state["interview_mode"] = "video"
        at.session_state["interview_config"] = {
            "role": "Developer",
            "difficulty": "Medium",
            "type": "Mixed",
            "duration": 3,
        }
        at.session_state["questions"] = ["Q1"]
        at.session_state["video_agent"] = {"id": "agent-1", "url": "https://bey.chat/agent-1"}
        at.session_state["page"] = "video_interview"

        with patch.object(beyond_presence, "get_agent_conversation_state", return_value=None):
            at.run()

        self.assertFalse(at.exception)
        rendered_waiting = "\n".join(md.value for md in at.markdown)
        self.assertIn("Waiting for call to start", rendered_waiting)
        self.assertIn("03:00", rendered_waiting)

        started_iso = (datetime.now(timezone.utc) - timedelta(seconds=65)).isoformat()
        at.session_state["video_last_poll_monotonic"] = None
        with patch.object(
            beyond_presence,
            "get_agent_conversation_state",
            return_value={"id": "conv-1", "status_type": "live", "started_at": started_iso},
        ):
            at.run()

        rendered_active = "\n".join(md.value for md in at.markdown)
        self.assertIn("01:05", rendered_active)
        self.assertIn("01:55", rendered_active)

    def test_finish_video_interview_deletes_agent_and_goes_to_scorecard_without_returning(self):
        at = self._new_app()
        at.run()
        at.session_state["user"] = {"id": 1, "name": "Demo Visitor", "email": "demo"}
        at.session_state["is_demo"] = True
        at.session_state["name"] = "Demo Visitor"
        at.session_state["role"] = "Developer"
        at.session_state["interview_mode"] = "video"
        at.session_state["interview_config"] = {
            "role": "Developer",
            "difficulty": "Medium",
            "type": "Mixed",
            "duration": 3,
        }
        at.session_state["questions"] = ["Q1"]
        at.session_state["video_agent"] = {"id": "agent-1", "url": "https://bey.chat/agent-1"}
        at.session_state["page"] = "video_interview"

        with patch.object(beyond_presence, "get_agent_conversation_state", return_value=None):
            at.run()

        with (
            patch.object(beyond_presence, "get_agent_transcript", return_value=[]),
            patch.object(beyond_presence, "delete_video_agent") as delete_mock,
        ):
            at.button(key="finish-video-interview").click().run()

        self.assertFalse(at.exception)
        delete_mock.assert_called_once_with("agent-1")
        self.assertIsNone(at.session_state["video_agent"])
        self.assertEqual(at.session_state["page"], "scorecard")


if __name__ == "__main__":
    unittest.main()
