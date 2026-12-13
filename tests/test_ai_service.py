import json
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from ai_service import (
    _groq_client,
    extract_resume_profile,
    generate_questions,
    score_answer,
)


def _mock_groq_json(payload) -> MagicMock:
    client = MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
    )
    return client


class AiFallbackTests(unittest.TestCase):
    @patch("ai_service.GROQ_API_KEY", "test-api-key")
    def test_groq_client_uses_compatible_endpoint(self):
        client = _groq_client()
        self.assertIsNotNone(client)
        try:
            self.assertEqual(
                str(client.base_url).rstrip("/"),
                "https://api.groq.com/openai/v1",
            )
        finally:
            client.close()

    @patch("ai_service._groq_client", return_value=None)
    def test_resume_profile_fallback(self, _client):
        profile = extract_resume_profile(
            "Python, SQL and Git project experience", "Data Analyst"
        )
        self.assertIn("Python", profile["skills"])
        self.assertIn("project", profile)

    @patch("ai_service._groq_client", return_value=None)
    def test_generate_exactly_five_questions(self, _client):
        questions = generate_questions("Python resume", "Backend Developer")
        self.assertEqual(len(questions), 5)

    @patch("ai_service._groq_client", return_value=None)
    def test_score_answer_range(self, _client):
        result = score_answer("Why Python?", "I used Python to build an example.", "Developer")
        self.assertGreaterEqual(result["score"], 0)
        self.assertLessEqual(result["score"], 100)
        self.assertIn("feedback", result)

    def test_extract_resume_profile_normalizes_malformed_llm_types(self):
        client = _mock_groq_json(
            {
                "summary": 123,
                "skills": "Python, SQL",
                "missing_skills": "Docker, AWS",
                "project": "not-a-dict",
            }
        )
        with patch("ai_service._groq_client", return_value=client):
            profile = extract_resume_profile("Python and SQL resume", "Backend Developer")

        self.assertIsInstance(profile["summary"], str)
        self.assertIsInstance(profile["skills"], list)
        self.assertIsInstance(profile["missing_skills"], list)
        self.assertIn("Docker", profile["missing_skills"])
        self.assertIsInstance(profile["project"], dict)
        self.assertIn("title", profile["project"])
        self.assertIn("reason", profile["project"])

    def test_generate_questions_rejects_non_string_llm_items(self):
        client = _mock_groq_json(
            {
                "questions": [{"q": "1"}, {"q": "2"}, {"q": "3"}, {"q": "4"}, {"q": "5"}],
            }
        )
        with patch("ai_service._groq_client", return_value=client):
            questions = generate_questions("Python resume", "Backend Developer")

        self.assertEqual(len(questions), 5)
        self.assertTrue(all(isinstance(q, str) and q.strip() for q in questions))

    def test_score_answer_guarantees_required_fields_on_partial_llm_json(self):
        client = _mock_groq_json({"score": 140})
        with patch("ai_service._groq_client", return_value=client):
            result = score_answer("Why Python?", "Because it is concise.", "Developer")

        self.assertEqual(result["score"], 100)
        self.assertIsInstance(result["feedback"], str)
        self.assertTrue(result["feedback"])
        self.assertIsInstance(result["improvement"], str)
        self.assertTrue(result["improvement"])


if __name__ == "__main__":
    unittest.main()
