import json
import re
from typing import List

from config import GROQ_API_KEY, GROQ_BASE_URL, GROQ_MODEL


def _groq_client():
    if not GROQ_API_KEY:
        return None
    try:
        from openai import OpenAI

        return OpenAI(api_key=GROQ_API_KEY, base_url=GROQ_BASE_URL)
    except Exception:
        return None


def _normalize_str_list(value, fallback: list[str]) -> list[str]:
    if isinstance(value, str):
        items = [part.strip() for part in value.split(",") if part.strip()]
        return items or fallback
    if isinstance(value, list):
        items = [str(item).strip() for item in value if isinstance(item, str) and item.strip()]
        return items or fallback
    return fallback


def extract_resume_profile(resume_text: str, role: str) -> dict:
    skills = re.findall(
        r"\b(Python|Java|JavaScript|SQL|React|Django|Flask|Streamlit|AWS|Azure|Docker|Git|Kubernetes|Machine Learning|Power BI|Tableau|C\+\+|Node\.js)\b",
        resume_text,
        flags=re.IGNORECASE,
    )
    unique_skills = list(dict.fromkeys(skill.title().replace("Sql", "SQL") for skill in skills))
    fallback = {
        "summary": f"Candidate profile prepared for the {role} role.",
        "skills": unique_skills or ["Communication", "Problem solving"],
        "missing_skills": ["Cloud fundamentals", "Testing", "Portfolio projects"],
        "project": {
            "title": f"{role} Portfolio Case Study",
            "reason": "It demonstrates practical, role-specific outcomes and gives you a stronger interview story.",
        },
    }

    prompt = f"""
Analyze this resume for the target role "{role}". Return only valid JSON with:
- summary (one concise sentence)
- skills (array)
- missing_skills (array)
- project (object with title and reason)

Resume:
{resume_text[:12000]}
"""
    client = _groq_client()
    if client:
        try:
            result = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                response_format={"type": "json_object"},
            )
            parsed = json.loads(result.choices[0].message.content)
            if isinstance(parsed, dict):
                raw_summary = parsed.get("summary")
                summary = raw_summary.strip() if isinstance(raw_summary, str) and raw_summary.strip() else fallback["summary"]
                raw_project = parsed.get("project")
                if isinstance(raw_project, dict):
                    project = {
                        "title": str(raw_project.get("title") or fallback["project"]["title"]).strip() or fallback["project"]["title"],
                        "reason": str(raw_project.get("reason") or fallback["project"]["reason"]).strip() or fallback["project"]["reason"],
                    }
                else:
                    project = fallback["project"]
                return {
                    "summary": summary,
                    "skills": _normalize_str_list(parsed.get("skills"), fallback["skills"]),
                    "missing_skills": _normalize_str_list(parsed.get("missing_skills"), fallback["missing_skills"]),
                    "project": project,
                }
        except Exception:
            pass

    return fallback


def generate_questions(resume_text: str, role: str) -> List[str]:
    prompt = f"""
Create exactly 5 realistic interview questions for a student applying for "{role}".
Base them on this resume and ask one role-specific or project-based question.
Return only a JSON object: {{"questions":[...]}}

Resume:
{resume_text[:8000]}
"""
    client = _groq_client()
    if client:
        try:
            result = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.5,
                response_format={"type": "json_object"},
            )
            parsed = json.loads(result.choices[0].message.content)
            raw_questions = parsed.get("questions", []) if isinstance(parsed, dict) else []
            if isinstance(raw_questions, list):
                questions = [q.strip() for q in raw_questions if isinstance(q, str) and q.strip()]
                if len(questions) >= 5:
                    return questions[:5]
        except Exception:
            pass

    return [
        f"Tell me about yourself and why you are interested in the {role} role.",
        "Describe a project from your resume and explain your specific contribution.",
        "What technical challenge did you face in that project, and how did you solve it?",
        f"Which two skills are most important for a {role}, and how do you demonstrate them?",
        "Tell me about a mistake or setback you handled and what you learned.",
    ]


def score_answer(question: str, answer: str, role: str) -> dict:
    word_count = len(answer.split())
    detail_terms = sum(
        1 for term in ("because", "result", "example", "learn", "impact", "team")
        if term in answer.lower()
    )
    fallback_score = min(100, 25 + word_count * 2 + detail_terms * 8)
    if word_count < 20:
        fallback_feedback = "The answer is understandable but too brief."
        fallback_improvement = "Add a specific example, your actions, and the measurable or practical result."
    else:
        fallback_feedback = "The answer gives relevant context and has a clear structure."
        fallback_improvement = "Strengthen it by explaining why the decision mattered and what you learned."

    prompt = f"""
Score this interview answer from 0 to 100 for the role "{role}".
Return only valid JSON with score, feedback, and improvement (both concise strings).
Question: {question}
Answer: {answer}
"""
    client = _groq_client()
    if client:
        try:
            result = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                response_format={"type": "json_object"},
            )
            scored = json.loads(result.choices[0].message.content)
            if isinstance(scored, dict):
                score = max(0, min(100, int(scored.get("score", fallback_score))))
                raw_feedback = scored.get("feedback")
                raw_improvement = scored.get("improvement")
                feedback = raw_feedback.strip() if isinstance(raw_feedback, str) and raw_feedback.strip() else fallback_feedback
                improvement = raw_improvement.strip() if isinstance(raw_improvement, str) and raw_improvement.strip() else fallback_improvement
                return {"score": score, "feedback": feedback, "improvement": improvement}
        except Exception:
            pass

    return {"score": fallback_score, "feedback": fallback_feedback, "improvement": fallback_improvement}


