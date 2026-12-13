import html
from datetime import datetime, timezone
import time
from pathlib import Path

import streamlit as st

from ai_service import extract_resume_profile, generate_questions, score_answer
from beyond_presence import (
    BeyondPresenceError,
    create_video_agent,
    delete_video_agent,
    get_agent_conversation_state,
    get_agent_transcript,
    transcript_question_answers,
)
from database import (
    authenticate_user,
    create_user,
    get_interview_stats,
    init_db,
    save_interview,
)
from pdf_reader import ResumePDFError, extract_pdf_text


init_db()

st.set_page_config(
    page_title="RoleReady AI",
    page_icon="R",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CSS_PATH = Path(__file__).resolve().parent / "styles.css"
st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


SESSION_DEFAULTS = {
    "page": "landing",
    "user": None,
    "is_demo": False,
    "name": "",
    "role": "",
    "resume_text": "",
    "resume_profile": None,
    "interview_mode": None,
    "interview_config": None,
    "questions": [],
    "question_index": 0,
    "answers": [],
    "interview_started": None,
    "interview_started_monotonic": None,
    "sadie_typing": False,
    "video_agent": None,
    "video_started_at": None,
    "video_call_started_at": None,
    "video_last_poll_monotonic": None,
    "video_finish_notice": None,
    "saved_interview_id": None,
}


def init_state():
    for key, value in SESSION_DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = list(value) if isinstance(value, list) else value


def reset_session():
    agent = st.session_state.get("video_agent")
    if isinstance(agent, dict) and agent.get("id"):
        try:
            delete_video_agent(agent["id"])
        except BeyondPresenceError:
            pass
    for key, value in SESSION_DEFAULTS.items():
        st.session_state[key] = list(value) if isinstance(value, list) else value


init_state()


def set_page(page: str):
    st.session_state.page = page
    st.rerun()


def topbar():
    if st.session_state.page == "landing":
        brand_col, nav_col, actions_col = st.columns([1.2, 2.4, 1.5], vertical_alignment="center")
        with brand_col:
            st.markdown(
                '<div class="brand"><span class="brand-dot">R</span>RoleReady <span class="brand-ai">AI</span></div>',
                unsafe_allow_html=True,
            )
        with nav_col:
            st.markdown(
                '<nav class="site-nav"><a href="#steps">How It Works</a>'
                '<a href="#features">Features</a><a href="#results">Your Results</a>'
                '<a href="#faq">FAQ</a></nav>',
                unsafe_allow_html=True,
            )
        with actions_col:
            login_col, demo_col, account_col = st.columns([0.75, 1, 1.35], gap="small")
            with login_col:
                if st.button("Log in", key="landing-login"):
                    set_page("login")
            with demo_col:
                if st.button("Try Demo", key="landing-demo"):
                    start_demo()
            with account_col:
                if st.button("Create account", type="primary", key="landing-register"):
                    set_page("register")
    else:
        left, right = st.columns([5, 3], vertical_alignment="center")
        with left:
            st.markdown(
                '<div class="brand"><span class="brand-dot">R</span>RoleReady <span class="brand-ai">AI</span></div>',
                unsafe_allow_html=True,
            )
        with right:
            if st.session_state.user:
                account_col, logout_col = st.columns([2, 1])
                with account_col:
                    st.caption(
                        "Demo visitor" if st.session_state.is_demo else st.session_state.user["name"]
                    )
                with logout_col:
                    if st.button("Log out", key=f"logout-{st.session_state.page}"):
                        reset_session()
                        set_page("landing")
            else:
                account_col, home_col = st.columns([1.2, 0.8])
                with account_col:
                    if st.session_state.page == "register":
                        if st.button("Log in", key="register-login"):
                            set_page("login")
                    elif st.session_state.page == "login":
                        if st.button("Create account", key="login-register"):
                            set_page("register")
                with home_col:
                    if st.button("Home", key=f"home-account-{st.session_state.page}"):
                        set_page("landing")
    dashboard_rule = " dashboard-rule" if st.session_state.page == "dashboard" else ""
    st.markdown(f'<div class="topbar-rule{dashboard_rule}"></div>', unsafe_allow_html=True)


def start_demo():
    reset_session()
    st.session_state.user = {"name": "Demo Visitor", "email": "demo"}
    st.session_state.is_demo = True
    st.session_state.name = "Demo Visitor"
    set_page("dashboard")


def landing_page():
    topbar()
    left, right = st.columns([1.08, 0.92], gap="large", vertical_alignment="center")
    with left:
        st.markdown(
            """
            <section class="hero-copy" id="how-it-works">
              <div class="eyebrow"><span class="eyebrow-dot"></span>AI-powered interview preparation</div>
              <h1>Your Next Interview.<br>Your Best Performance.</h1>
              <p>Stop guessing what interviewers will ask. Practise with an AI interviewer,
                 discover your skill gaps, and get a clear roadmap to become job-ready.</p>
            </section>
            """,
            unsafe_allow_html=True,
        )
        cta_start, cta_how = st.columns([1.45, 1.15], gap="small")
        with cta_start:
            if st.button("Start Your Interview  →", type="primary", key="hero-start"):
                set_page("register" if not st.session_state.user else "dashboard")
        with cta_how:
            st.markdown('<a class="text-link" href="#steps">See How It Works ↓</a>', unsafe_allow_html=True)
        st.markdown(
            '<div class="benefit-row"><span>✓ &nbsp;5-Minute Mock Interviews</span>'
            '<span>✓ &nbsp;Video &amp; Text Modes</span><span>✓ &nbsp;Instant AI Feedback</span></div>',
            unsafe_allow_html=True,
        )
    with right:
        st.markdown(
            """
            <section class="scorecard-preview" id="results">
              <header class="scorecard-top">
                <span class="window-dots"><i></i><i></i><i></i></span>
                <span>Your interview scorecard</span>
                <span class="complete"><i></i>Complete</span>
              </header>
              <div class="scorecard-body">
                <div class="scorecard-label">Practice session</div>
                <div class="scorecard-role">Python Developer <span class="rr-avatar">RR</span></div>
                <div class="score-total"><strong>82</strong><span>/100</span>
                  <div class="score-stamp"><b>82</b><small>SCORE</small></div>
                </div>
                <div class="scorecard-rule"></div>
                <div class="score-row"><span>Communication</span><div><i style="width:78%"></i></div><b>78</b></div>
                <div class="score-row"><span>Technical knowledge</span><div><i style="width:85%"></i></div><b>85</b></div>
                <div class="score-row"><span>Answer relevance</span><div><i style="width:84%"></i></div><b>84</b></div>
                <div class="feedback-preview"><span class="feedback-icon">✳</span><div>
                  <b>AI Feedback</b><small>Answer 3 · Project discussion</small>
                  <p>Good explanation of the project objective. Improve by explaining your technical decisions and measurable outcomes.</p>
                </div></div>
              </div>
            </section>
            <div class="card-caption"><i></i>Your practice, made actionable</div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        """
        <section class="content-section" id="features">
          <div class="eyebrow">Built around your next opportunity</div>
          <h2>Everything you need to practise with purpose.</h2>
          <p class="section-intro">Move from “I hope I’m ready” to knowing what to improve.</p>
          <div class="feature-grid">
            <article class="feature-card"><span class="feature-number">01</span>
              <h3>Questions for your target role</h3>
              <p>Sadie uses your resume and the role you choose to prepare five focused interview questions.</p>
            </article>
            <article class="feature-card"><span class="feature-number">02</span>
              <h3>Practice your way</h3>
              <p>Choose focused text practice or meet Sadie in a live interview room.</p>
            </article>
            <article class="feature-card"><span class="feature-number">03</span>
              <h3>Feedback you can act on</h3>
              <p>Review a score and specific feedback for every answer, plus resume skill gaps and a project idea.</p>
            </article>
          </div>
        </section>
        <section class="content-section how-section" id="steps">
          <div class="eyebrow">How it works</div>
          <h2>A clear four-step practice session.</h2>
          <div class="steps-grid">
            <div class="step-card"><b>Choose a role</b><span>Tell us which job you are preparing for.</span></div>
            <div class="step-card"><b>Share a resume</b><span>Upload a text-based PDF for skill and experience analysis.</span></div>
            <div class="step-card"><b>Meet Sadie</b><span>Practice by text or take part in a live video interview.</span></div>
            <div class="step-card"><b>Use your scorecard</b><span>Take answer feedback and next steps into your next practice.</span></div>
          </div>
        </section>
        <section class="content-section faq-section" id="faq">
          <div class="eyebrow">Frequently asked questions</div>
          <h2>Good to know before you start.</h2>
          <details><summary>Do I need an account to try RoleReady AI?</summary>
            <p>No. Use Try Demo in the top navigation to enter the practice flow without registering.</p>
          </details>
          <details><summary>What kind of resume can I upload?</summary>
            <p>Upload a text-based PDF. Scanned image-only resumes do not contain extractable text and will be rejected with guidance.</p>
          </details>
          <details><summary>Where is my resume processed?</summary>
            <p>Your resume is used to prepare questions and feedback. If you choose a live video interview, your audio and video are processed by the interview service to run the call and create its transcript.</p>
          </details>
          <details><summary>Can I practise without an AI API key?</summary>
            <p>Yes. The app provides built-in question and feedback fallbacks when Groq is not configured.</p>
          </details>
        </section>
        """,
        unsafe_allow_html=True,
    )


def register_page():
    topbar()
    left, right = st.columns([1.1, 0.9], gap="large", vertical_alignment="center")
    with left:
        st.markdown(
            '<section class="account-intro"><div class="eyebrow">Create your free account</div>'
            '<h1>Make your next interview count.</h1>'
            '<p>Set up your account, choose a role, and get focused practice with feedback you can use.</p>'
            '<div class="account-points"><span>✓ &nbsp;No hiring decisions, just practice</span>'
            '<span>✓ &nbsp;Your resume is only processed when you upload it</span></div></section>',
            unsafe_allow_html=True,
        )
        with st.container(border=True):
            st.markdown('<div class="account-form-title">Create your account</div>', unsafe_allow_html=True)
            st.caption("All fields are required. Passwords must be at least 8 characters.")
            with st.form("register_form"):
                name = st.text_input("Full name", placeholder="e.g. Alex Morgan")
                email = st.text_input("Email", placeholder="you@example.com")
                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="At least 8 characters",
                    autocomplete="new-password",
                    help="Use at least 8 characters. Use the eye icon to check your entry.",
                )
                confirm = st.text_input(
                    "Confirm password",
                    type="password",
                    placeholder="Re-enter your password",
                    autocomplete="new-password",
                )
                submitted = st.form_submit_button(
                    "Create account and continue  →",
                    type="primary",
                    use_container_width=True,
                )
        if submitted:
            if len(password) < 8:
                st.error("Use a password with at least 8 characters.")
            elif password != confirm:
                st.error("Passwords do not match.")
            elif not name.strip() or "@" not in email or "." not in email.rsplit("@", 1)[-1]:
                st.error("Enter a name and a valid email address.")
            else:
                user = create_user(name, email, password)
                if not user:
                    st.error("An account already uses that email.")
                else:
                    st.session_state.user = user
                    st.session_state.is_demo = False
                    st.session_state.name = name.strip()
                    set_page("dashboard")
        st.markdown('<div class="account-switch">Already have an account?</div>', unsafe_allow_html=True)
        login_col, demo_col = st.columns(2, gap="small")
        with login_col:
            if st.button("Log in", key="register-login-bottom", use_container_width=True):
                set_page("login")
        with demo_col:
            if st.button("Try Demo", key="register-demo-bottom", use_container_width=True):
                start_demo()
    with right:
        st.markdown(
            '<div class="signup-side"><div class="signup-badge">YOUR PRACTICE, YOUR PACE</div>'
            '<h2>Built to help you improve, not judge you.</h2>'
            '<div class="signup-benefit"><span>01</span><div><b>Private sign-in</b>'
            '<p>Your password is stored as a salted hash.</p></div></div>'
            '<div class="signup-benefit"><span>02</span><div><b>Role-specific practice</b>'
            '<p>Questions use the job title and resume you provide.</p></div></div>'
            '<div class="signup-benefit"><span>03</span><div><b>Clear next steps</b>'
            '<p>See feedback, skill gaps, and one practical project idea.</p></div></div>'
            '<div class="signup-privacy">Resume text is sent to Groq for analysis only after you upload it. '
            'Demo sessions do not expose another user’s data.</div></div>',
            unsafe_allow_html=True,
        )


def login_page():
    topbar()
    left, right = st.columns([1.1, 0.9], gap="large", vertical_alignment="center")
    with left:
        st.markdown(
            '<section class="account-intro"><div class="eyebrow">Welcome back</div>'
            '<h1>Pick up your practice.</h1><p>Log in to start a focused interview session for your next role.</p></section>',
            unsafe_allow_html=True,
        )
        with st.container(border=True):
            st.markdown('<div class="account-form-title">Log in to RoleReady AI</div>', unsafe_allow_html=True)
            with st.form("login_form"):
                email = st.text_input("Email", placeholder="you@example.com")
                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Your password",
                    autocomplete="current-password",
                )
                submitted = st.form_submit_button("Log in  →", type="primary", use_container_width=True)
        if submitted:
            user = authenticate_user(email, password)
            if not user:
                st.error("Email or password is incorrect.")
            else:
                st.session_state.user = user
                st.session_state.is_demo = False
                st.session_state.name = user["name"]
                set_page("dashboard")
        st.markdown('<div class="account-switch">New to RoleReady AI?</div>', unsafe_allow_html=True)
        register_col, demo_col = st.columns(2, gap="small")
        with register_col:
            if st.button("Create account", key="login-register-bottom", use_container_width=True):
                set_page("register")
        with demo_col:
            if st.button("Try Demo", key="login-demo-bottom", use_container_width=True):
                start_demo()
    with right:
        st.markdown(
            '<div class="signup-side"><div class="signup-badge">A BETTER WAY TO PREPARE</div>'
            '<h2>Know what to work on before interview day.</h2>'
            '<div class="signup-benefit"><span>01</span><div><b>Practise with Sadie</b>'
            '<p>Get questions shaped around your target role.</p></div></div>'
            '<div class="signup-benefit"><span>02</span><div><b>Get answer-by-answer feedback</b>'
            '<p>See what worked and how to make the answer stronger.</p></div></div>'
            '<div class="signup-benefit"><span>03</span><div><b>Finish with a plan</b>'
            '<p>Review skill gaps and a project to build next.</p></div></div></div>',
            unsafe_allow_html=True,
        )


def dashboard_page():
    if not st.session_state.user:
        set_page("landing")
        return
    topbar()
    user = st.session_state.user
    first_name = (st.session_state.name.strip().split() or ["there"])[0]
    st.markdown(
        '<section class="dashboard-welcome"><div><div class="eyebrow">YOUR PREPARATION OVERVIEW</div>'
        f'<h1>Good to see you, {html.escape(first_name)}.</h1>'
        '<p>Your interview practice and progress, all in one place.</p></div>'
        '<div class="dashboard-interviewer"><span class="dashboard-avatar">S</span>'
        '<div><small>YOUR AI INTERVIEWER</small><b>Sadie</b><span>Ready when you are</span></div></div></section>',
        unsafe_allow_html=True,
    )

    stats = (
        {"total": 0, "average": None, "history": [], "trend": []}
        if st.session_state.is_demo
        else get_interview_stats(user["id"])
    )
    latest_score = stats["history"][0]["overall_score"] if stats["history"] else None
    with st.container(key="dashboard-stats"):
        metric_columns = st.columns(3)
        with metric_columns[0]:
            st.metric("Interviews completed", stats["total"])
        with metric_columns[1]:
            st.metric(
                "Average score",
                f'{stats["average"]:.0f}/100' if stats["average"] is not None else "—",
            )
        with metric_columns[2]:
            st.metric(
                "Latest score",
                f"{latest_score:.0f}/100" if latest_score is not None else "—",
            )

    form_col, preview_col = st.columns([1.05, 0.95], gap="medium", vertical_alignment="top")
    with form_col:
        with st.container(border=True, key="dashboard-practice-form"):
            st.markdown(
                '<div class="dashboard-form-heading">Start a new interview</div>'
                '<p class="dashboard-card-copy">Choose your target role and we will build a focused practice session.</p>',
                unsafe_allow_html=True,
            )
            name = st.text_input("Your name", value=st.session_state.name)
            role = st.text_input(
                "Target role",
                value=st.session_state.role,
                placeholder="e.g. Data Analyst",
            )
            if st.button("Continue to resume  →", type="primary", key="dashboard-continue"):
                if not name.strip():
                    st.error("Enter your name.")
                elif not role.strip():
                    st.error("Enter a target role.")
                else:
                    st.session_state.name = name.strip()
                    st.session_state.role = role.strip()
                    set_page("upload")
    with preview_col:
        st.markdown(
            '<div class="dashboard-preview"><div class="eyebrow">YOUR NEXT SESSION</div>'
            '<div class="roadmap-step"><span>01</span><div><b>Set your role</b><small>Focus questions on your next opportunity.</small></div></div>'
            '<div class="roadmap-step"><span>02</span><div><b>Add your resume</b><small>Use your projects and skills as interview context.</small></div></div>'
            '<div class="roadmap-step"><span>03</span><div><b>Practice and review</b><small>Get specific feedback on every answer.</small></div></div></div>',
            unsafe_allow_html=True,
        )

    st.markdown('<div class="dashboard-section-title"><h2>Recent practice</h2></div>', unsafe_allow_html=True)
    if not stats["history"]:
        empty_message = (
            "Demo interviews are not saved to an account."
            if st.session_state.is_demo
            else "Your completed interviews and scores will appear here."
        )
        st.markdown(
            '<div class="dashboard-empty"><span class="dashboard-empty-icon">↗</span>'
            '<div><b>No interviews yet</b>'
            f'<p>{html.escape(empty_message)} Start a practice session to see your progress.</p></div></div>',
            unsafe_allow_html=True,
        )
    else:
        for item in stats["history"]:
            st.markdown(
                '<div class="dashboard-history-row">'
                f'<b>{html.escape(item["target_role"])}</b>'
                f'<span>{html.escape(item["created_at"][:10])} · {html.escape(item["interview_mode"].title())}</span>'
                f'<strong>{item["overall_score"]:.0f}<small>/100</small></strong></div>',
                unsafe_allow_html=True,
            )

def upload_page():
    if not st.session_state.user:
        set_page("landing")
        return
    topbar()
    st.markdown(
        '<section class="upload-heading"><div class="eyebrow">Step 2 of 4 · Resume</div>'
        '<h1>Add your resume</h1><p>Upload a text-based PDF so Sadie can tailor your questions to your experience.</p>'
        f'<span class="role-chip">Target role: {html.escape(st.session_state.role)}</span></section>',
        unsafe_allow_html=True,
    )

    with st.container(border=True, key="resume-upload-panel"):
        st.markdown(
            '<div class="upload-panel-title"><span class="upload-symbol">↑</span><div>'
            '<b>Upload your resume PDF</b><small>Drag and drop your file here, or choose it from your device.</small>'
            '</div></div>',
            unsafe_allow_html=True,
        )
        uploaded = st.file_uploader(
            "Add your resume (PDF)",
            type=["pdf"],
            help="Scanned, image-only resumes cannot be read. Export or print the resume as a text PDF.",
            key="resume_pdf_upload",
        )
        st.caption("PDF only · Text-based PDFs required · Your resume is not saved to your account.")

    if uploaded:
        try:
            text = extract_pdf_text(uploaded)
        except ResumePDFError as exc:
            st.error(str(exc))
        else:
            st.success(f"Resume read successfully ({len(text):,} characters).")
            with st.expander("Preview extracted resume"):
                st.text(text[:3000])
            if st.button("Analyse resume", type="primary"):
                with st.spinner("Sadie is reviewing your resume..."):
                    profile = extract_resume_profile(text, st.session_state.role)
                st.session_state.resume_text = text
                st.session_state.resume_profile = profile
                set_page("mode")


def mode_page():
    if not st.session_state.user:
        set_page("landing")
        return
    topbar()
    st.markdown(
        '<section class="page-hero interview-setup-hero"><span class="eyebrow">STEP 3 · INTERVIEW SETUP</span>'
        '<h1>Choose how you want to practice</h1>'
        f'<p>Target role: <b>{html.escape(st.session_state.role)}</b></p></section>',
        unsafe_allow_html=True,
    )
    experience_col, difficulty_col, type_col = st.columns(3)
    with experience_col:
        experience = st.selectbox(
            "Experience level",
            ["Entry level", "Junior", "Mid-level", "Senior"],
        )
    with difficulty_col:
        difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)
    with type_col:
        interview_type = st.selectbox("Interview focus", ["Mixed", "Technical", "Behavioral"])

    text_col, video_col = st.columns(2, gap="medium")
    with text_col:
        st.markdown(
            '<div class="mode-card"><span class="mode-card-icon">Aa</span>'
            '<h2>Text interview</h2><p>Work through role-specific questions at your own pace.</p>'
            '<small>Written answers · Answer-by-answer feedback</small></div>',
            unsafe_allow_html=True,
        )
        if st.button("Start text interview", type="primary", use_container_width=True):
            start_interview("text", experience, difficulty, interview_type)
    with video_col:
        st.markdown(
            '<div class="mode-card mode-card-video"><span class="mode-card-icon">●</span>'
            '<h2>AI video interview</h2><p>Meet Sadie in a live, voice-enabled interview room.</p>'
            '<small>Live avatar · Microphone and camera controls</small></div>',
            unsafe_allow_html=True,
        )
        if st.button("Start video interview", use_container_width=True):
            start_interview("video", experience, difficulty, interview_type)

    profile = st.session_state.resume_profile or {}
    if profile.get("summary"):
        st.markdown(
            '<div class="soft-card interview-profile-summary"><strong>Your interview context</strong>'
            f'<p>{html.escape(str(profile["summary"]))}</p></div>',
            unsafe_allow_html=True,
        )


def start_interview(
    mode: str,
    experience: str,
    difficulty: str,
    interview_type: str,
) -> None:
    with st.spinner("Preparing your interview..."):
        questions = generate_questions(
            st.session_state.resume_text,
            st.session_state.role,
        )
    config = {
        "role": st.session_state.role,
        "experience": experience,
        "difficulty": difficulty,
        "type": interview_type,
        "mode": mode,
        "duration": 3 if mode == "video" else 5,
    }
    video_agent = None
    if mode == "video":
        profile = st.session_state.resume_profile or {}
        interviewer_profile = {
            "name": st.session_state.name,
            "skills": profile.get("skills", []),
        }
        with st.spinner("Opening your video interview room..."):
            try:
                video_agent = create_video_agent(interviewer_profile, config, questions)
            except BeyondPresenceError as exc:
                st.error(str(exc))
                st.info("Your text interview is still available. No video session was started.")
                return

    st.session_state.interview_mode = mode
    st.session_state.interview_config = config
    st.session_state.questions = questions
    st.session_state.question_index = 0
    st.session_state.answers = []
    st.session_state.interview_started = time.time()
    st.session_state.interview_started_monotonic = time.monotonic()
    st.session_state.sadie_typing = False
    st.session_state.video_agent = video_agent
    st.session_state.video_started_at = (
        datetime.now(timezone.utc).isoformat() if video_agent else None
    )
    st.session_state.video_call_started_at = None
    st.session_state.video_last_poll_monotonic = None
    st.session_state.video_finish_notice = None
    st.session_state.saved_interview_id = None
    set_page("video_interview" if mode == "video" else "interview")


def record_answer(question: str, answer: str) -> None:
    if len(answer.strip()) < 5:
        st.error("Give Sadie a more complete answer.")
        return

    with st.spinner("Sadie is reviewing your answer..."):
        result = score_answer(question, answer.strip(), st.session_state.role)
    st.session_state.answers.append(
        {
            "question": question,
            "answer": answer.strip(),
            "score": result["score"],
            "feedback": result["feedback"],
            "improvement": result["improvement"],
        }
    )
    st.session_state.question_index += 1
    if st.session_state.question_index >= len(st.session_state.questions):
        st.session_state.sadie_typing = False
        set_page("scorecard")
    st.session_state.sadie_typing = True
    st.rerun()


def _parse_iso_timestamp(value: str | None) -> float | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.timestamp()
    except ValueError:
        return None


def _sync_video_call_started_at(agent_id: str) -> float | None:
    started_at = st.session_state.video_call_started_at
    if started_at is not None:
        return started_at

    now_mono = time.monotonic()
    last_poll = st.session_state.video_last_poll_monotonic
    if last_poll is None or (now_mono - last_poll) >= 3.0:
        st.session_state.video_last_poll_monotonic = now_mono
        try:
            state = get_agent_conversation_state(agent_id)
        except BeyondPresenceError:
            state = None
        if isinstance(state, dict) and state.get("status_type") not in (None, "to_start"):
            started_at = _parse_iso_timestamp(state.get("started_at")) or time.time()
            st.session_state.video_call_started_at = started_at
    return st.session_state.video_call_started_at


def interview_elapsed_seconds() -> int:
    started = st.session_state.interview_started_monotonic
    if started is None:
        started_wall = st.session_state.interview_started
        elapsed = max(0, time.time() - started_wall) if started_wall else 0
        started = time.monotonic() - elapsed
        st.session_state.interview_started_monotonic = started
    return max(0, int(time.monotonic() - started))


@st.fragment(run_every=1)
def render_interview_clock() -> None:
    config = st.session_state.interview_config
    if not config:
        return
    duration = int(config["duration"]) * 60
    if st.session_state.interview_mode == "video":
        agent = st.session_state.video_agent
        started_epoch = (
            _sync_video_call_started_at(agent["id"])
            if isinstance(agent, dict) and agent.get("id")
            else None
        )
        if started_epoch is None:
            timer = (
                '<div class="timer">Waiting for call to start'
                f'<small>{duration // 60:02d}:{duration % 60:02d} session limit</small></div>'
            )
        else:
            elapsed = max(0, int(time.time() - started_epoch))
            minutes, seconds = divmod(elapsed, 60)
            remaining = max(0, duration - elapsed)
            remaining_minutes, remaining_seconds = divmod(remaining, 60)
            timer = (
                f'<div class="timer">Call live {minutes:02d}:{seconds:02d}'
                f'<small>{remaining_minutes:02d}:{remaining_seconds:02d} until session limit</small></div>'
            )
    else:
        elapsed = interview_elapsed_seconds()
        remaining = max(0, duration - elapsed)
        minutes, seconds = divmod(remaining, 60)
        timer = (
            f'<div class="chat-time-pill"><span>Interview time remaining</span>'
            f'<b>{minutes:02d}:{seconds:02d}</b></div>'
        )
    st.markdown(timer, unsafe_allow_html=True)


def text_interview_page(index: int, questions: list[str]) -> None:
    config = st.session_state.interview_config
    name = html.escape(st.session_state.name)
    role = html.escape(config["role"])
    guest_label = "Guest demo" if st.session_state.is_demo else name
    is_typing = bool(st.session_state.sadie_typing)
    messages = [
        '<div class="chat-row"><span class="chat-sadie-avatar">S</span>'
        '<div class="chat-bubble sadie-bubble sadie-bubble-past"><small>SADIE · AI INTERVIEWER</small>'
        f'<p>Hi {name}, thanks for joining. I’m Sadie, and I’ll guide your {role} interview.</p></div></div>',
    ]
    for number, item in enumerate(st.session_state.answers, start=1):
        messages.extend(
            [
                '<div class="chat-row"><span class="chat-sadie-avatar">S</span>'
                f'<div class="chat-bubble sadie-bubble sadie-bubble-past"><small>SADIE · AI INTERVIEWER · QUESTION {number:02d}</small>'
                f'<p>{html.escape(item["question"])}</p></div></div>',
                '<div class="chat-row candidate-row">'
                f'<div class="chat-bubble candidate-bubble"><small>{name}</small>'
                f'<p>{html.escape(item["answer"])}</p></div>'
                f'<span class="chat-user-avatar">{html.escape(name[:1].upper())}</span></div>',
                '<div class="chat-feedback"><b>Sadie’s feedback · '
                f'{int(item["score"])}/100</b><p>{html.escape(item["feedback"])}</p></div>',
            ]
        )
    question = questions[index]
    if is_typing:
        messages.append(
            '<div class="chat-row"><span class="chat-sadie-avatar">S</span>'
            '<div class="chat-bubble sadie-bubble sadie-bubble-current">'
            '<small>SADIE · AI INTERVIEWER</small>'
            '<div class="chat-typing"><span></span><span></span><span></span> Sadie is typing...</div>'
            '</div></div>'
        )
    else:
        messages.append(
            '<div class="chat-row"><span class="chat-sadie-avatar">S</span>'
            '<div class="chat-bubble sadie-bubble sadie-bubble-current"><small>SADIE · AI INTERVIEWER · '
            f'QUESTION {index + 1:02d} OF {len(questions):02d}<span class="chat-new-badge">NEW QUESTION</span></small>'
            f'<p>{html.escape(question)}</p></div></div>'
        )

    with st.container(key="text-interview-card"):
        st.markdown(
            '<div class="chat-panel-header"><div class="chat-brand">'
            '<span class="chat-brand-icon">✳</span><div><b>AI Interviewer</b>'
            '<small><i></i> SADIE IS ONLINE</small></div></div>'
            f'<div class="chat-guest"><span>♙</span>{guest_label}</div></div>'
            '<div class="chat-header-rule"></div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<p class="chat-intro">Practise a real interview with Sadie. It takes about five minutes.</p>',
            unsafe_allow_html=True,
        )
        render_interview_clock()
        st.markdown(
            '<div class="chat-messages">' + "".join(reversed(messages)) + "</div>",
            unsafe_allow_html=True,
        )
        with st.form(key="chat-composer", border=False):
            answer_col, submit_col = st.columns([1, 0.1], gap="small", vertical_alignment="center")
            with answer_col:
                answer = st.text_area(
                    "Your answer",
                    key=f"interview-answer-{index}",
                    placeholder="Type your answer to Sadie...",
                    height=56,
                    label_visibility="collapsed",
                    disabled=is_typing,
                )
            with submit_col:
                submitted = st.form_submit_button("↑", type="primary", help="Send answer", disabled=is_typing)
        if submitted:
            record_answer(question, answer)
        if st.button("End interview and view feedback", key="end-text-interview", type="tertiary"):
            if not st.session_state.answers:
                st.error("Answer at least one question before ending the interview.")
            else:
                st.session_state.sadie_typing = False
                set_page("scorecard")

    if is_typing:
        time.sleep(1.2)
        st.session_state.sadie_typing = False
        st.rerun()


def video_interview_page() -> None:
    agent = st.session_state.video_agent
    if not agent:
        st.error("There is no active video interview.")
        if st.button("Return to interview setup"):
            set_page("mode")
        return

    topbar()
    header_col, timer_col = st.columns([1.7, 1], vertical_alignment="center")
    with header_col:
        st.markdown(
            '<div class="interview-header"><div><span class="eyebrow">LIVE VIDEO INTERVIEW</span>'
            '<h1>Interview with Sadie</h1></div></div>',
            unsafe_allow_html=True,
        )
    with timer_col:
        render_interview_clock()
    config = st.session_state.interview_config
    st.caption(
        f'{html.escape(st.session_state.name)} · {html.escape(config["role"])} · '
        f'{html.escape(config["difficulty"])} · {html.escape(config["type"])} interview'
    )
    st.markdown(
        '<div class="video-status"><span class="status-dot"></span><span><b>Interviewer ready</b>'
        'Start the call in the video room below. Allow microphone and camera access when prompted.</span></div>',
        unsafe_allow_html=True,
    )
    frame = (
        f'<iframe src="{html.escape(agent["url"], quote=True)}" title="Sadie, AI video interviewer" '
        'width="100%" height="620" frameborder="0" allowfullscreen '
        'allow="camera; microphone; fullscreen" '
        'style="border:0;border-radius:16px;max-width:100%"></iframe>'
    )
    st.iframe(frame, height=640)

    finish_col, text_col = st.columns(2)
    with finish_col:
        if st.button(
            "Finish interview and view feedback",
            type="primary",
            key="finish-video-interview",
            use_container_width=True,
        ):
            finish_video_interview()
    with text_col:
        if st.button("Switch to text interview", use_container_width=True):
            try:
                delete_video_agent(agent["id"])
            except BeyondPresenceError as exc:
                st.warning(f"The video room could not be closed cleanly: {exc}")
            st.session_state.video_agent = None
            st.session_state.video_call_started_at = None
            st.session_state.video_last_poll_monotonic = None
            st.session_state.interview_mode = "text"
            st.session_state.question_index = 0
            st.session_state.answers = []
            st.session_state.sadie_typing = False
            st.session_state.interview_started = time.time()
            st.session_state.interview_started_monotonic = time.monotonic()
            st.session_state.page = "interview"
            st.rerun()
    st.caption(
        f'Your interview plan contains {len(st.session_state.questions)} questions. '
        "End the call inside the video room before selecting Finish."
    )
    st.warning(
        "If the room does not connect, check browser camera and microphone permissions, then retry. "
        "You can switch to text practice without losing your interview plan."
    )


def finish_video_interview() -> None:
    agent = st.session_state.video_agent
    if not agent:
        set_page("mode")
        return

    messages = []
    fetch_error = None
    cleanup_error = None
    try:
        with st.spinner("Finishing your video interview..."):
            messages = get_agent_transcript(agent["id"], require_completed=False)
    except BeyondPresenceError as exc:
        fetch_error = str(exc)
    finally:
        try:
            delete_video_agent(agent["id"])
        except BeyondPresenceError as exc:
            cleanup_error = str(exc)
        st.session_state.video_agent = None
        st.session_state.video_call_started_at = None
        st.session_state.video_last_poll_monotonic = None

    pairs = transcript_question_answers(messages)
    config = st.session_state.interview_config or {"role": st.session_state.role}
    answers = []
    if pairs:
        with st.spinner("Preparing feedback for your video interview..."):
            for pair in pairs:
                result = score_answer(pair["question"], pair["answer"], config["role"])
                answers.append(
                    {
                        **pair,
                        "score": result["score"],
                        "feedback": result["feedback"],
                        "improvement": result["improvement"],
                    }
                )
        st.session_state.questions = [item["question"] for item in pairs]
        st.session_state.question_index = len(pairs)
        st.session_state.video_finish_notice = (
            f"The temporary video room could not be removed cleanly: {cleanup_error}"
            if cleanup_error
            else None
        )
    else:
        st.session_state.video_finish_notice = (
            fetch_error or "No spoken answers were recorded in this video session."
        )

    st.session_state.answers = answers
    st.session_state.saved_interview_id = None
    set_page("scorecard")


def video_finalize_page() -> None:
    finish_video_interview()


def interview_page():
    if not st.session_state.user:
        set_page("landing")
        return
    index = st.session_state.question_index
    questions = st.session_state.questions

    if index >= len(questions):
        set_page("scorecard")
        return

    if st.session_state.interview_mode == "text":
        text_interview_page(index, questions)
        return
    if st.session_state.interview_mode == "video":
        set_page("video_interview")
        return
    st.error("This interview mode is unavailable. Choose a mode to continue.")
    if st.button("Choose interview mode"):
        set_page("mode")


def scorecard_page():
    if not st.session_state.user:
        set_page("landing")
        return
    topbar()
    st.markdown('<div class="eyebrow">Scorecard</div>', unsafe_allow_html=True)
    st.subheader("Your interview review")
    if st.session_state.video_finish_notice:
        st.info(st.session_state.video_finish_notice)

    answers = st.session_state.answers
    if answers:
        overall = round(sum(item["score"] for item in answers) / len(answers))
    else:
        overall = 0
    if (
        answers
        and not st.session_state.is_demo
        and st.session_state.saved_interview_id is None
    ):
        st.session_state.saved_interview_id = save_interview(
            st.session_state.user["id"],
            st.session_state.role,
            st.session_state.interview_mode,
            answers,
        )
        st.success("Your interview has been added to your practice history.")

    left, right = st.columns([0.8, 2.2], gap="large")
    with left:
        st.markdown(
            f'<div class="score-ring" style="--score:{overall}%">'
            f'<div class="score-number">{overall}</div></div>',
            unsafe_allow_html=True,
        )
        st.caption("Overall interview score")
    with right:
        profile = st.session_state.resume_profile or {}
        missing = profile.get("missing_skills", [])
        with st.container(border=True):
            st.markdown('<div class="dashboard-form-heading">Resume skills to strengthen</div>', unsafe_allow_html=True)
            if missing:
                st.write(" • " + "\n • ".join(str(item) for item in missing))
            else:
                st.write("No major gaps detected.")

    st.markdown("### Answer feedback")
    for number, item in enumerate(answers, start=1):
        with st.expander(f"{number}. {item['question']} — {item['score']}/100"):
            st.markdown(f"**Your answer:** {item['answer']}")
            st.markdown(f"**Feedback:** {item['feedback']}")
            st.markdown(f"**Improve next:** {item['improvement']}")

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Practise again", type="primary"):
            set_page("mode")
    with c2:
        if st.button("Back to dashboard"):
            set_page("dashboard")


PAGES = {
    "landing": landing_page,
    "register": register_page,
    "login": login_page,
    "dashboard": dashboard_page,
    "upload": upload_page,
    "mode": mode_page,
    "interview": interview_page,
    "video_interview": video_interview_page,
    "video_finalize": video_finalize_page,
    "scorecard": scorecard_page,
}

PAGES.get(st.session_state.page, landing_page)()
