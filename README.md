# SMART JOB SEEKERS

SMART JOB SEEKERS is a local Flask application for resume feedback, interview practice, and job recommendations. All six planned phases are complete: Phase 1 provides the app foundation, account management, profile editing, and database models; Phase 2 adds private resume upload, analysis, editable skills, and job description matching; Phase 3 adds ranked sample jobs, eligibility filters, search, details, and saved jobs; Phase 4 adds an eight-role interview question bank, practice feedback, and answer history; Phase 5 adds a live progress dashboard and administrator content management; and Phase 6 completes accessibility and UI polish, final verification, and project documentation.

## Windows setup

1. Install Python 3.11 or newer and MySQL 8.0 or newer.
2. Open PowerShell in this project folder and create a virtual environment:

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install packages:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. Create the database. In MySQL Workbench or the MySQL command line, run `schema.sql`.
5. Copy `.env.example` to `.env`. Set a long random `SECRET_KEY`, the MySQL username/password in `DATABASE_URL`, and the admin email/password. URL-encode special characters in the database password. For optional AI features, set `OPENAI_API_URL`, add your key as `OPENAI_API_KEY`, use `OPENAI_MODEL=openai/gpt-6-luna` for generation and explanations, and `OPENAI_GRADING_MODEL=openai/gpt-6.1-terra` for interview answer grading.
6. Create tables, seed the sample jobs and interview question bank, and create the configured admin account:

   ```powershell
   python seed.py
   ```

7. Start the local server:

   ```powershell
   python run.py
   ```

8. Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Register an account or sign in with the admin account configured in `.env`.

The app uses MySQL when `DATABASE_URL` is set. Without a `.env`, it uses a local SQLite database to make development and tests convenient. Do not use the default development secret for a deployed app.

## Run tests

```powershell
pytest -q
```

Tests use in-memory SQLite and do not require MySQL. They cover authentication and access control, resume validation/extraction/scoring, job matching and saved-job privacy, interview question coverage, skill-aware ordering, answer scoring, history and ownership, dashboard charts/progress, and administrator CRUD and access control.

## Features built so far

- Registration, sign-in, sign-out, and profile editing
- Hashed passwords, Flask-Login sessions, and Flask-WTF CSRF protection
- MySQL through SQLAlchemy and PyMySQL
- Complete initial data model for the requested feature areas
- Responsive local CSS and friendly error pages
- Private PDF/DOCX upload (5 MB max), text extraction, section/contact/skill detection, and a fixed 100-point rubric
- User-reviewed skill selection before resume/report data is saved
- TF-IDF/cosine job description matching with matched and missing skill lists
- 56 clearly marked sample jobs across eight roles, seeded idempotently by `seed.py`
- Recommendations scored as 60% skill overlap and 40% resume/job text similarity, after qualification and experience eligibility filters
- Search by keyword, role, and location; experience filter; job details; and private saved-job lists
- 120 interview questions (15 for each of eight roles), with HR/technical types, difficulty, model answers, and keywords
- Skill-aware question ordering, approximate keyword/cosine feedback, and private practice history
- Dashboard with latest resume score, score history chart, eligible job matches, saved jobs, practice progress, and next steps
- Role-checked admin panel to add, edit, and delete jobs, interview questions, and the skill catalog
- Optional AI resume critique, interview coaching, role-fit explanations, and generated practice questions through the configured OpenAI-compatible endpoint

## Optional AI features

AI is called only when you choose an AI action. Resume requests remove detected email addresses and phone numbers before sending text. Job-fit requests send redacted resume text and the selected job description. Interview coaching sends the answer and question only when you check the opt-in box. AI feedback is kept with a saved resume report only when you select that option; generated questions and generated-question practice are temporary in this app. No API prompts or responses are written to application logs. AI Credits and the selected model provider process the request under their own data policies and may retain it. The app still works with its existing local scoring and matching if AI is not configured or unavailable. Keep `.env` private and never commit API keys.

See [the project explanation and viva guide](docs/PROJECT_EXPLAINED.md) for the architecture, database and data-flow diagrams, scoring examples, limitations, and 20 viva questions with answers. All six planned phases are complete.
