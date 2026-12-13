import hashlib
import os
from collections.abc import Mapping

import requests

from config import GROQ_API_KEY, GROQ_BASE_URL, GROQ_MODEL


API_BASE = "https://api.bey.dev/v1"
DEFAULT_AVATAR_ID = "70b1b917-ed16-4531-bb6c-b0bdb79449b4"
_groq_api_configuration_ids: dict[str, str] = {}


class BeyondPresenceError(Exception):
    pass


def _setting(name: str) -> str:
    try:
        import streamlit as st

        value = st.secrets.get(name)
        if value:
            return str(value)
    except Exception:
        pass
    return os.getenv(name, "")


def _request(method: str, path: str, api_key: str, **kwargs) -> dict | list:
    try:
        response = requests.request(
            method,
            f"{API_BASE}{path}",
            headers={"x-api-key": api_key, "Content-Type": "application/json"},
            timeout=30,
            **kwargs,
        )
    except requests.Timeout as exc:
        raise BeyondPresenceError(
            "The video interviewer timed out while connecting. Check your connection and retry."
        ) from exc
    except requests.RequestException as exc:
        raise BeyondPresenceError(
            "The video interviewer could not be reached. Check your connection and retry."
        ) from exc

    if response.status_code == 401:
        raise BeyondPresenceError("The video interview credentials were rejected. Check your settings.")
    if response.status_code == 402:
        raise BeyondPresenceError(
            "The video interview plan limit has been reached. No paid overage was started; "
            "switch to text practice or try again next billing period."
        )
    if response.status_code == 429:
        raise BeyondPresenceError(
            "The video interview service has reached its concurrent-session limit. End another call or retry later."
        )
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", "")
        except (ValueError, AttributeError):
            detail = ""
        if isinstance(detail, Mapping):
            detail = detail.get("message", "")
        if isinstance(detail, str):
            detail = detail.replace(api_key, "[redacted]") if api_key else detail
        else:
            detail = ""
        raise BeyondPresenceError(
            f"Video interview setup failed ({response.status_code})"
            + (f": {detail}" if detail else ".")
        )
    if response.status_code == 204:
        return {}
    try:
        result = response.json()
    except ValueError as exc:
        raise BeyondPresenceError("The video interview service returned an unexpected response.") from exc
    if not isinstance(result, (dict, list)):
        raise BeyondPresenceError("The video interview service returned an unexpected response.")
    return result


def _get_groq_api_configuration_id(api_key: str, groq_key: str) -> str:
    configured_id = _setting("BEYOND_PRESENCE_GROQ_API_ID")
    if configured_id:
        return configured_id

    fingerprint = hashlib.sha256(f"{api_key}:{groq_key}".encode()).hexdigest()
    if fingerprint in _groq_api_configuration_ids:
        return _groq_api_configuration_ids[fingerprint]

    configuration = _request(
        "POST",
        "/external-apis",
        api_key,
        json={
            "type": "openai_compatible_llm",
            "name": "RoleReady AI interviewer",
            "url": GROQ_BASE_URL,
            "api_key": groq_key,
        },
    )
    configuration_id = configuration.get("id") if isinstance(configuration, dict) else None
    if not configuration_id:
        raise BeyondPresenceError("The video interview service did not confirm its AI configuration.")
    _groq_api_configuration_ids[fingerprint] = str(configuration_id)
    return str(configuration_id)


def _interviewer_prompt(profile: dict, config: dict, questions: list[str]) -> str:
    question_list = "\n".join(
        f"{index}. {question}" for index, question in enumerate(questions, start=1)
    )
    skills = ", ".join(str(skill) for skill in profile.get("skills", []))
    name = profile.get("name", "Candidate")
    return f"""You are Sadie, a professional, warm, realistic video interviewer.
Candidate name: {name}
Target role: {config["role"]}
Experience level: {config["experience"]}
Interview type: {config["type"]}
Difficulty: {config["difficulty"]}
Resume skills: {skills or "No extracted skills were supplied"}

Use this personalized question plan as the interview backbone. Ask one question at a time:
{question_list}

Conversation rules:
- Start by greeting the candidate and asking the first planned question.
- Sound like a real interviewer. Keep turns concise and avoid generic customer-service phrases.
- Listen to the full answer before responding. Refer to a specific detail the candidate shared.
- Ask a relevant follow-up when useful, then continue through the planned questions without repeating them.
- Do not give scores, model answers, coaching, or a final evaluation during the call.
- End politely after the final question or when the candidate asks to stop.
- Keep this practice interview focused and within the three-minute session limit."""


def create_video_agent(profile: dict, config: dict, questions: list[str]) -> dict:
    api_key = _setting("BEYOND_PRESENCE_API_KEY")
    if not api_key:
        raise BeyondPresenceError(
            "Video interviews are not configured yet. Add the video interview credentials to your local settings."
        )
    groq_key = _setting("GROQ_API_KEY") or GROQ_API_KEY
    if not groq_key:
        raise BeyondPresenceError(
            "The video interviewer needs an AI service key. Add it to your local settings and retry."
        )
    if not questions:
        raise BeyondPresenceError("There are no interview questions to start a video session.")

    usage = _request("GET", "/usage", api_key)
    remaining = usage.get("remaining_seconds") if isinstance(usage, dict) else None
    if isinstance(remaining, (int, float)) and remaining < 180:
        raise BeyondPresenceError(
            "There are fewer than three video-interview minutes remaining this period. "
            "Switch to text practice to avoid starting a session that could incur an overage."
        )

    api_id = _get_groq_api_configuration_id(api_key, groq_key)
    agent = _request(
        "POST",
        "/agents",
        api_key,
        json={
            "name": "Sadie - RoleReady Interviewer",
            "avatar_id": DEFAULT_AVATAR_ID,
            "system_prompt": _interviewer_prompt(profile, config, questions),
            "language": "en-US",
            "greeting": (
                f"Hello {profile.get('name', 'Candidate')}, I'm Sadie. Welcome to your "
                f"{config['role']} interview. Let's get started: {questions[0]}"
            ),
            "max_session_length_minutes": 3,
            "llm": {
                "type": "openai_compatible",
                "api_id": api_id,
                "model": GROQ_MODEL,
                "temperature": 0.35,
            },
        },
    )
    agent_id = agent.get("id") if isinstance(agent, dict) else None
    if not agent_id:
        raise BeyondPresenceError("The video interview service did not return a session ID.")
    return {
        "id": str(agent_id),
        "url": f"https://bey.chat/{agent_id}",
        "remaining_seconds": remaining,
        "model": GROQ_MODEL,
    }


def _find_agent_conversation(agent_id: str, api_key: str) -> dict | None:
    conversations = _request("GET", "/conversations", api_key, params={"limit": 50})
    conversation_list = conversations.get("data", []) if isinstance(conversations, dict) else []
    return next(
        (item for item in conversation_list if item.get("agent_id") == agent_id),
        None,
    )


def _conversation_status_type(conversation: dict):
    status = conversation.get("status")
    return status.get("type") if isinstance(status, Mapping) else status


def get_agent_conversation_state(agent_id: str) -> dict | None:
    api_key = _setting("BEYOND_PRESENCE_API_KEY")
    if not api_key:
        return None
    conversation = _find_agent_conversation(agent_id, api_key)
    if not conversation:
        return None
    return {
        "id": conversation.get("id"),
        "status_type": _conversation_status_type(conversation),
        "started_at": conversation.get("started_at") or conversation.get("created_at"),
    }


def get_agent_transcript(agent_id: str, require_completed: bool = True) -> list[dict]:
    api_key = _setting("BEYOND_PRESENCE_API_KEY")
    if not api_key:
        raise BeyondPresenceError("Video interview credentials are missing. Check your local settings.")

    conversation = _find_agent_conversation(agent_id, api_key)
    if not conversation:
        if not require_completed:
            return []
        raise BeyondPresenceError(
            "No completed call was found yet. End the call in the video player, wait briefly, and retry."
        )
    if require_completed and _conversation_status_type(conversation) != "completed":
        raise BeyondPresenceError(
            "The call is not complete yet. End it in the video player, wait briefly, and retry."
        )

    messages = _request(
        "GET",
        f"/conversations/{conversation['id']}/messages",
        api_key,
    )
    if not isinstance(messages, list):
        raise BeyondPresenceError("The video interview service returned an unexpected transcript.")
    return messages


def delete_video_agent(agent_id: str) -> None:
    api_key = _setting("BEYOND_PRESENCE_API_KEY")
    if not api_key:
        raise BeyondPresenceError("Video interview credentials are missing. Check your local settings.")
    _request("DELETE", f"/agents/{agent_id}", api_key)


def transcript_question_answers(messages: list[dict]) -> list[dict[str, str]]:
    pairs = []
    latest_question = None
    for message in messages:
        text = (message.get("message") or "").strip()
        if not text:
            continue
        if message.get("sender") == "ai":
            latest_question = text
        elif message.get("sender") == "user":
            if latest_question:
                pairs.append({"question": latest_question, "answer": text})
                latest_question = None
            elif pairs:
                pairs[-1]["answer"] = f"{pairs[-1]['answer']} {text}"
    return pairs
