# RoleReady AI: Product Requirements Document

**Type:** Final year project
**Date:** 12 December 2026
**Status:** Draft, not yet checked against the code

## 1. Problem
Students get little interview practice and rarely learn why an answer was weak or what their resume is missing.

## 2. Goal
A Python web app that interviews a student based on their resume and target role, then gives useful feedback.

## 3. Users
- **Student:** creates an account, practises and reads the scorecard.
- **Visitor (HR or examiner):** tries the whole project in one click, without an account.

## 4. User flow
1. Landing page
2. Create account, Log in, or Try Demo
3. Dashboard: enter name and role
4. Upload resume (PDF)
5. AI reads the resume
6. Choose video or text interview
7. 5-minute interview with Sadie
8. Scorecard

## 5. Features

| ID | Feature | It is done when |
|---|---|---|
| F1 | Landing page | Create Account, Log in, Try Demo and Go to dashboard buttons open the right page |
| F2 | Create account | A new user can register, and a repeated email is rejected |
| F3 | Login | Only the correct email and password get in |
| F4 | Try Demo | One click from the landing or login page opens the project |
| F5 | Resume upload | Text is read from a text-based PDF, with a clear error otherwise |
| F6 | Text interview | Sadie asks one question at a time and shows "Sadie is typing..." for 1 to 2 seconds |
| F7 | Video interview | Sadie appears as the Beyond Presence Yurura avatar |
| F8 | Scorecard | Shows a score, feedback on every answer, missing resume skills and one project to build next |

## 6. Design
- Blue and white, with the same fonts and style on every page
- A clean top bar with account options, and no sidebar
- Professional icons and a real-looking avatar for Sadie
- The name "RoleReady AI" on every screen

## 7. Technology

| Part | Tool |
|---|---|
| Language | Python |
| Interface | Streamlit |
| LLM | Groq API |
| Video avatar | Beyond Presence API |
| Resume reading | A PDF text library such as pypdf |
| Accounts | A database such as SQLite |

## 8. Data and security
- Passwords are stored only as salted hashes.
- API keys stay in `.env` and are never uploaded to GitHub.
- Users are told that resume data is sent to Groq, and to Beyond Presence for video.
- Demo users cannot see any real user's data.

## 9. Risks

| Risk | Plan |
|---|---|
| Free video plan may stop a session before 5 minutes | Test early; shorten the video round or upgrade |
| Demo visitors use up video minutes | Offer the text interview as a fallback |
| Groq request limit is reached | Wait, retry and show a friendly message |
| Scanned resume has no readable text | Ask for a text-based PDF |

## 10. Not included
- Real hiring decisions
- Judging face, voice or body language
- Password reset and email verification
- A mobile app

## 11. Future improvements
- Downloadable scorecard
- Difficulty levels
- Sample answers
- Score history

## 12. Success checklist
- [ ] A new user can register, log in and finish an interview
- [ ] Try Demo works in one click
- [ ] Both text and video modes produce a scorecard
- [ ] Every page has the same design
- [ ] I can explain every file and feature