import unittest
from unittest.mock import patch

from beyond_presence import (
    BeyondPresenceError,
    create_video_agent,
    get_agent_transcript,
    transcript_question_answers,
)


class BeyondPresenceTests(unittest.TestCase):
    def test_video_agent_uses_managed_avatar_and_configured_plan(self):
        settings = {
            "BEYOND_PRESENCE_API_KEY": "test-provider-key",
            "BEYOND_PRESENCE_GROQ_API_ID": "",
            "GROQ_API_KEY": "test-ai-key",
        }
        with (
            patch("beyond_presence._setting", side_effect=lambda name: settings.get(name, "")),
            patch(
                "beyond_presence._request",
                side_effect=[
                    {"remaining_seconds": 600},
                    {"id": "test-ai-config"},
                    {"id": "test-agent"},
                ],
            ) as request,
        ):
            agent = create_video_agent(
                {"name": "Alex", "skills": ["Python"]},
                {
                    "role": "Data Analyst",
                    "experience": "Entry level",
                    "difficulty": "Medium",
                    "type": "Mixed",
                },
                ["Tell me about a project."],
            )

        self.assertEqual(agent["id"], "test-agent")
        self.assertEqual(agent["url"], "https://bey.chat/test-agent")
        agent_request = request.call_args_list[-1]
        self.assertEqual(agent_request.args[:2], ("POST", "/agents"))
        self.assertEqual(agent_request.kwargs["json"]["avatar_id"], "70b1b917-ed16-4531-bb6c-b0bdb79449b4")
        self.assertIn("Tell me about a project.", agent_request.kwargs["json"]["system_prompt"])

    def test_video_agent_blocks_sessions_without_three_minutes_remaining(self):
        settings = {
            "BEYOND_PRESENCE_API_KEY": "test-provider-key",
            "GROQ_API_KEY": "test-ai-key",
        }
        with (
            patch("beyond_presence._setting", side_effect=lambda name: settings.get(name, "")),
            patch("beyond_presence._request", return_value={"remaining_seconds": 120}) as request,
        ):
            with self.assertRaisesRegex(BeyondPresenceError, "fewer than three"):
                create_video_agent(
                    {"name": "Alex"},
                    {
                        "role": "Developer",
                        "experience": "Entry level",
                        "difficulty": "Medium",
                        "type": "Mixed",
                    },
                    ["Tell me about a project."],
                )

        request.assert_called_once_with("GET", "/usage", "test-provider-key")

    def test_transcript_pairs_interviewer_questions_with_candidate_answers(self):
        messages = [
            {"sender": "ai", "message": "Tell me about a project."},
            {"sender": "user", "message": "I built a reporting tool."},
            {"sender": "ai", "message": "What impact did it have?"},
            {"sender": "user", "message": "It saved time for the team."},
        ]

        self.assertEqual(
            transcript_question_answers(messages),
            [
                {
                    "question": "Tell me about a project.",
                    "answer": "I built a reporting tool.",
                },
                {
                    "question": "What impact did it have?",
                    "answer": "It saved time for the team.",
                },
            ],
        )

    def test_transcript_merges_consecutive_user_utterances(self):
        messages = [
            {"sender": "ai", "message": "Tell me about a project."},
            {"sender": "user", "message": "I built a reporting tool."},
            {"sender": "user", "message": "It reduced manual work by 40%."},
        ]

        self.assertEqual(
            transcript_question_answers(messages),
            [
                {
                    "question": "Tell me about a project.",
                    "answer": "I built a reporting tool. It reduced manual work by 40%.",
                }
            ],
        )

    def test_get_agent_transcript_handles_null_status(self):
        with (
            patch("beyond_presence._setting", return_value="test-provider-key"),
            patch(
                "beyond_presence._request",
                return_value={
                    "data": [{"id": "conv-1", "agent_id": "agent-1", "status": None}]
                },
            ),
        ):
            with self.assertRaisesRegex(BeyondPresenceError, "not complete"):
                get_agent_transcript("agent-1")

    def test_get_agent_conversation_state_returns_started_at(self):
        from beyond_presence import get_agent_conversation_state

        with (
            patch("beyond_presence._setting", return_value="test-provider-key"),
            patch(
                "beyond_presence._request",
                side_effect=[
                    {"data": []},
                    {
                        "data": [
                            {
                                "id": "conv-1",
                                "agent_id": "agent-1",
                                "status": {"type": "live"},
                                "started_at": "2026-12-13T09:00:00Z",
                            }
                        ]
                    },
                ],
            ),
        ):
            self.assertIsNone(get_agent_conversation_state("agent-1"))
            state = get_agent_conversation_state("agent-1")
            self.assertEqual(state["status_type"], "live")
            self.assertEqual(state["started_at"], "2026-12-13T09:00:00Z")

    def test_get_agent_transcript_allows_active_call_when_not_requiring_completed(self):
        with (
            patch("beyond_presence._setting", return_value="test-provider-key"),
            patch(
                "beyond_presence._request",
                side_effect=[
                    {
                        "data": [
                            {
                                "id": "conv-1",
                                "agent_id": "agent-1",
                                "status": {"type": "live"},
                            }
                        ]
                    },
                    [
                        {"sender": "ai", "message": "Tell me about yourself."},
                        {"sender": "user", "message": "I am a Python developer."},
                    ],
                ],
            ),
        ):
            messages = get_agent_transcript("agent-1", require_completed=False)

        self.assertEqual(len(messages), 2)


if __name__ == "__main__":
    unittest.main()
