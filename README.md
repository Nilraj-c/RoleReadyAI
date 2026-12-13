# RoleReady AI

RoleReady AI is a Streamlit interview-practice app for students. It reads a text-based PDF resume,
prepares role-specific questions, supports structured text practice and live video interviews, and
shows a scorecard and saved practice history.

## Run

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
streamlit run app.py
```

Set `GROQ_API_KEY` in `.env` for personalized questions and feedback. Live video interviews also
require `BEYOND_PRESENCE_API_KEY`; the app creates a temporary interviewer room, embeds its live
camera/microphone call, then retrieves the completed conversation for the scorecard. If a video
room cannot be created or completed, the app shows the reason and keeps text practice available.
The dashboard shows saved interview counts, scores, and recent sessions for signed-in accounts.

## Test

```powershell
python -m unittest discover -s tests -v
```
