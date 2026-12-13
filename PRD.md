
# RoleReady AI — 
 
 **Category:** AI Mock Interview & Resume Feedback Platform  
**Stack:** Python, Streamlit, SQLite, pypdf, Groq (OpenAI-compatible API), Beyond Presence API

---

## 1. Overview

### Problem Statement
Job seekers preparing for technical and behavioral interviews often struggle to bridge the gap between what is written on their resume and what interviewers actually ask. Traditional preparation lacks:
- Personalized questions grounded in the candidate's own resume and target role.
- Immediate, structured feedback explaining *why* an answer was weak and *how* to improve it.
- Visibility into role-specific skill gaps before the real interview.

### Product Goal
RoleReady AI is a web application that parses a candidate's PDF resume, generates tailored interview questions for a chosen role, conducts either a structured **text interview** or a **live AI video interview** with **Sadie** (the AI interviewer), and delivers a detailed **scorecard** with per-question feedback, skill gaps, and progress tracking.

---

## 2. Target Users

- **Registered Candidates:** Create an account, practice across roles and modes, and track historical scores and recent sessions on their personal dashboard.
- **Guest / Demo Visitors:** Launch a full practice flow in one click via **Try Demo** without registration; demo sessions run in isolated in-memory state and are never persisted to the database.

---

## 3. End-to-End User Flow

1. **Landing Page:** Product overview, sample scorecard preview, feature breakdown, FAQ, and entry points (**Log in**, **Create account**, **Try Demo**).
2. **Authentication / Demo Entry:** Register with email and password, log in, or enter via one-click demo mode.
3. **Dashboard:** View completed interview count, average score, latest score, and recent sessions; enter candidate name and target role.
4. **Resume Upload & Analysis:** Upload a text-based PDF resume, preview extracted text, and run AI profile analysis.
5. **Interview Setup:** Choose **Experience level** (`Entry level`, `Junior`, `Mid-level`, `Senior`), **Difficulty** (`Easy`, `Medium`, `Hard`), and **Interview focus** (`Mixed`, `Technical`, `Behavioral`), then launch **Text interview** or **AI video interview**.
6. **Interview Session:**
   - **Text Mode:** 5-minute countdown timer, 5 tailored questions asked sequentially in a chat interface, `"Sadie is typing..."` transition between turns, highlighted `NEW QUESTION` indicator, and instant per-answer scoring (`0–100`) and feedback.
   - **Video Mode:** Live Beyond Presence avatar room with camera/microphone support, 3-minute session limit synchronized to the actual conversation start timestamp, option to switch to text mode, and one-click **Finish interview and view feedback**.
7. **Scorecard:** Displays overall score (`0–100`), resume skills to strengthen, and expandable per-question answer, feedback, and improvement notes.

---

## 4. Functional Requirements

| ID | Feature | Requirement & Acceptance Criteria |
|---|---|---|
| **F1** | **Landing & Navigation** | Clear value proposition, anchor navigation (`How It Works`, `Features`, `Your Results`, `FAQ`), and working entry actions (**Log in**, **Create account**, **Try Demo**). |
| **F2** | **User Registration** | Validate non-empty name, email format, and password ($\ge 8$ characters with confirmation). Reject duplicate emails (case-insensitive) and store salted password hashes. |
| **F3** | **Authentication & Session Isolation** | Verify credentials against stored hashes. Logging out or starting a demo clears all prior session state (role, resume, answers, active video agents). |
| **F4** | **One-Click Demo Mode** | Allow instant access without an account while preventing any read/write access to registered users' database records. |
| **F5** | **PDF Resume Parsing** | Extract text from text-based PDFs (capped at 20,000 characters via `pypdf`). Reject corrupted or image-only scanned PDFs with clear error guidance. |
| **F6** | **Resume Profile Extraction** | Analyze extracted resume text against the target role to produce a concise summary, detected skills, missing skills, and a recommended portfolio project. |
| **F7** | **Text Interview Experience** | Generate 5 tailored questions, show `"Sadie is typing..."` before each follow-up question, visually distinguish the current `NEW QUESTION`, score answers (`0–100`), and allow early completion after at least 1 answer. |
| **F8** | **Live Video Interview** | Verify remaining video quota ($\ge 180\text{s}$), provision a temporary Beyond Presence interviewer agent, sync the session timer to the live conversation start, support fallback to text mode, and clean up the temporary agent immediately upon finishing. |
| **F9** | **Resilient AI Fallbacks** | Gracefully fall back to deterministic local heuristics (keyword extraction, default role-aware question set, heuristic answer scoring) if the LLM API is unconfigured, unreachable, or returns malformed JSON. |
| **F10** | **Scorecard & Persistence** | Render overall score, missing resume skills, and per-answer breakdown; persist completed sessions to SQLite for signed-in users. |
| **F11** | **Practice Dashboard** | Display completed session count, average score, latest score, and the 5 most recent sessions scoped strictly to the signed-in user. |

---

## 5. Non-Functional Requirements

### Security & Privacy
- **Password Hashing:** Salted `PBKDF2-HMAC-SHA256` (16-byte random salt, 200,000 iterations) with constant-time digest comparison (`secrets.compare_digest`).
- **Database Safety:** Parameterized SQL queries across all SQLite operations to prevent SQL injection.
- **Output Safety:** HTML escaping (`html.escape`) on dynamic user and AI strings injected into custom HTML blocks.
- **Secret Hygiene:** API keys (`GROQ_API_KEY`, `BEYOND_PRESENCE_API_KEY`) loaded from `.env` or `st.secrets`, excluded from version control via `.gitignore`, and redacted from external API error details.
- **Ephemeral Resume Handling:** Uploaded resume text remains in active session memory only and is not stored in the database.

### Reliability & UX
- **Unified Design:** Consistent blue-and-white interface with custom CSS (`styles.css`), no sidebar clutter, and responsive layout.
- **Graceful Error Handling:** Video provider errors (`401`, `402` quota, `429` concurrency, timeouts, insufficient minutes) display clear guidance while keeping text mode available.
- **Resource Cleanup:** Temporary Beyond Presence agents are deleted on interview completion, mode switch, logout, and demo reset.

---

## 6. Technical Architecture

| Layer | Module(s) | Responsibility |
|---|---|---|
| **UI & State Routing** | `app.py`, `styles.css` | Streamlit multi-page state router, live `@st.fragment` timers, forms, and scorecard rendering. |
| **Configuration** | `config.py`, `.env.example` | Environment variable loading (`GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_BASE_URL`, `BEYOND_PRESENCE_API_KEY`). |
| **Resume Processing** | `pdf_reader.py` | Text-based PDF validation and extraction via `pypdf`. |
| **AI Services** | `ai_service.py` | Groq LLM calls (`response_format={"type": "json_object"}`), schema normalization, and local fallbacks. |
| **Video Interview** | `beyond_presence.py` | Beyond Presence REST client (`/usage`, `/external-apis`, `/agents`, `/conversations`, `/messages`, `DELETE /agents/{id}`). |
| **Persistence** | `database.py` | SQLite initialization (`users`, `interviews`), authentication, and user-scoped statistics. |
| **Automated Tests** | `tests/` | Unit and Streamlit `AppTest` coverage for database, AI normalization, Beyond Presence client, and UI state transitions. |

### Database Schema (`roleready.db`)
- **`users`**: `id` (PK), `name`, `email` (`UNIQUE`), `password_hash`, `created_at`
- **`interviews`**: `id` (PK), `user_id` (FK → `users.id`), `target_role`, `interview_mode`, `overall_score`, `answers_json`, `created_at`

---

## 7. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| **Video provider quota or concurrency limits** | Check `/usage` before launching (`>= 180s`), enforce a 3-minute session cap, delete agents immediately on finish/exit, and keep text mode available. |
| **LLM rate limits, downtime, or malformed JSON** | Validate and normalize parsed JSON fields with type-safe defaults and deterministic local fallbacks. |
| **Scanned image-only PDF resumes** | Detect empty extracted text and return an actionable `ResumePDFError` prompting for a text-based PDF. |
| **Multi-turn voice transcripts** | Merge consecutive user utterances per interviewer turn before scoring so partial spoken responses are not lost. |

---

## 8. Out of Scope

- Automated hiring decisions or candidate ranking
- Facial expression, posture, or voice-emotion scoring
- OCR for scanned/image-based PDFs
- Email verification or password-reset flows

---

## 9. Roadmap / Future Enhancements

- Apply `experience`, `difficulty`, and `interview_type` parameters directly to text-mode question generation and scoring prompts
- Render the AI-recommended next portfolio project directly on the scorecard
- Visualize historical score trends on the dashboard
- Exportable / downloadable interview scorecard (PDF or Markdown)
- Sample high-scoring answers for each question
