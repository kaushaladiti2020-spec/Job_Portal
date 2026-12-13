# Project Explained

This guide is expanded as each project phase is implemented. The application has Flask blueprints, SQLAlchemy models for all planned records, Flask-Login sessions, and Flask-WTF CSRF protection. Phase 2 adds private resume upload, text extraction, analysis, skill correction, and job description matching. Phase 3 ranks eligible sample jobs and lets users save a shortlist. Phase 4 adds role-based interview practice and saved feedback. Phase 5 adds a data-backed dashboard and admin-only content tools. Data processing is in `app/services/`, separate from routes.

## Phase 1 architecture

The browser submits forms to Flask routes. Authentication routes validate input and call SQLAlchemy models through the shared database extension. Passwords are stored as Werkzeug hashes. The login manager loads a user from the session, and protected routes require that user to be authenticated. Templates render HTML with Jinja2; the stylesheet is served locally.

## Database ER diagram

```mermaid
erDiagram
  USERS ||--o| PROFILES : has
  USERS ||--o{ RESUMES : uploads
  RESUMES ||--o{ ANALYSIS_RESULTS : receives
  USERS ||--o{ USER_SKILLS : has
  SKILLS ||--o{ USER_SKILLS : describes
  JOBS ||--o{ JOB_SKILLS : needs
  SKILLS ||--o{ JOB_SKILLS : describes
  USERS ||--o{ SAVED_JOBS : saves
  JOBS ||--o{ SAVED_JOBS : saved_as
  USERS ||--o{ PRACTICE_ATTEMPTS : makes
  QUESTIONS ||--o{ PRACTICE_ATTEMPTS : answers
```

## DFD Level 0: system context

This view treats the complete Flask application as one process. Job seekers provide profile details, resumes, job descriptions, and practice answers. An administrator maintains the local content catalog.

```mermaid
flowchart LR
  User[Job seeker] -->|Profile, resume, job description, answer| System((SMART JOB SEEKERS))
  System -->|Resume report, role matches, practice feedback| User
  Admin[Administrator] -->|Job, question, skill changes| System
  System -->|Catalog counts and update results| Admin
```

## DFD Level 1: main processes

The system contains five processes. The database stores account and feature records. Resume files are stored separately in a private folder outside the web directory.

```mermaid
flowchart LR
  User[Job seeker] --> P1((1. Account and profile))
  User --> P2((2. Resume analysis))
  User --> P3((3. Job matching))
  User --> P4((4. Interview practice))
  Admin[Administrator] --> P5((5. Content management))
  P1 <--> D1[(Users and profiles)]
  P2 <--> D2[(Resumes and analysis results)]
  P2 <--> D3[(Skill catalog and user skills)]
  P2 --> F1[(Private resume files)]
  P3 <--> D1
  P3 <--> D2
  P3 <--> D3
  P3 <--> D4[(Jobs and job skills)]
  P3 <--> D5[(Saved jobs)]
  P4 <--> D1
  P4 <--> D6[(Questions and practice attempts)]
  P5 <--> D3
  P5 <--> D4
  P5 <--> D6
```

## DFD Level 2: resume analysis detail

This expands process 2 from Level 1. The user must review detected skills before the application saves the resume and result records.

```mermaid
flowchart TD
  U[Signed-in job seeker] -->|PDF or DOCX| V((2.1 Check extension, size, and contents))
  V -->|Invalid file| E[Show friendly upload error]
  V -->|Valid file| S((2.2 Store with random name outside static))
  S --> X((2.3 Extract selectable text))
  X -->|No text| O[Explain scanned-image limitation]
  X -->|Text| A((2.4 Detect details, skills, sections, and score))
  K[(Skill catalog)] --> A
  A --> R[Show score, suggestions, and editable skill list]
  R -->|Corrected skill choices| C((2.5 Save resume, report, and confirmed skills))
  C --> D[(Resume, result, and user-skill records)]
  C --> Q[Show saved report]
```

The same saved resume can later be compared with a pasted job description. That separate flow preprocesses both texts, calculates TF-IDF cosine similarity, and compares detected skill names.

Level 2 (Phase 1 account flow): A visitor submits registration details; the app validates email and password, hashes the password, creates user/profile records, and starts a login session. On later requests, Flask-Login resolves the session user. The signed-in user submits profile edits, which are validated and saved to that user's profile row.

Level 2 (Phase 2 resume flow): A signed-in user uploads a PDF/DOCX. The server checks extension, file size, and file signature/container, then stores it under a random name in a private instance folder. The extractor reads selectable text. The services identify contact information, section content, skills, and resume quality signals. A temporary review page lets the user correct skill checkboxes. Only when the user saves that review are the resume, score report, and confirmed skills written to the database. Report queries always filter by the signed-in user. For a job match, the user selects one saved resume, pastes a description, and gets a TF-IDF cosine score plus skills found in both texts and skills appearing only in the description.

Level 2 (Phase 3 recommendation flow): `seed.py` inserts the local sample catalog and its skill links. A signed-in user opens the jobs page; the app reads that user's latest saved resume, confirmed skills, qualification, and experience. It filters jobs that exceed the profile's qualification or experience, applies search controls, calculates each remaining match as 0.60 × skill overlap + 0.40 × TF-IDF cosine similarity, sorts by score, and displays up to ten. A save action creates a saved-job row owned by the signed-in user. The saved list filters by that same user ID.

Level 2 (Phase 4 practice flow): `seed.py` loads questions for eight roles. The user selects a role and the app places questions whose keyword list overlaps the user's confirmed skills higher in the list. The user submits an answer; the scoring service measures the fraction of expected keywords present and TF-IDF cosine similarity to the model answer. It combines them as 60% keyword coverage and 40% text similarity, lists missed keywords, and labels the score approximate. The app saves the attempt with the signed-in user's ID; history and result pages filter by that ID.

Level 2 (Phase 5 dashboard/admin flow): The dashboard queries only the signed-in user's resume analyses, saved jobs, and practice attempts. It draws up to ten score points in an SVG chart and shows the user's current top matches and next steps. Admin pages use a role guard before any content query or update. Forms validate job requirements, question role/type/difficulty, skill uniqueness, and use CSRF tokens. Delete actions are POST-only.

## Optional AI features

AI Credits is called through an OpenAI-compatible chat completions endpoint configured with `OPENAI_API_URL`, `OPENAI_API_KEY`, `OPENAI_MODEL`, and `OPENAI_GRADING_MODEL`. GPT-6 Luna (`openai/gpt-6-luna`) handles resume feedback, job-fit explanations, and question generation. GPT-6.1 Terra (`openai/gpt-6.1-terra`) is reserved for interview answer grading. These model settings are configurable and the API key must remain in `.env`. Calls require an explicit user action. Resume and job-fit prompts redact detected email addresses and phone numbers. Interview coaching is opt-in on the answer form. AI feedback is saved with a resume report only when selected; practice-attempt coaching is saved only when requested, while AI-generated questions and their practice feedback are temporary in this app. The gateway and selected model provider process requests under their own data policies and may retain request content. Local scoring, eligibility filters, and matching remain available if AI is disabled or unavailable.

The optional AI layer provides resume strengths and improvement ideas, qualitative interview coaching, explanations of evidence and gaps for a selected role, and temporary role-specific questions. Its output is guidance and can be inaccurate; it does not change qualifications, job eligibility, or the existing deterministic resume and job-match scores.

## Phase 2 score rubric

The total is capped at 100: contact details 10, required sections 20, recognized skills 25, experience/projects 20, resume length 10, and action verbs/measurable outcomes 15. The report shows each category and gives a targeted suggestion for each category that lost points. This is a transparent checklist score, not an employer score or hiring prediction.

## TF-IDF and cosine similarity

TF-IDF gives higher weight to words that are frequent in one document and less common across the compared text. The app vectorizes the resume and job description, then cosine similarity measures the angle between those vectors (0 means no shared weighted direction; 1 means identical direction). The UI displays this value as a percentage. For example, if a short resume says “Python Flask builds REST API” and a role says “Python Flask REST API developer”, shared and distinctive terms point the vectors in similar directions, producing a higher score than a role description about unrelated skills. Matched and missing skills are computed separately from the local synonym catalog, so they can be understood directly.

### Small worked example

Use two short documents: resume text `python flask api` and job text `python flask sql`. After preprocessing, the code's vectorizer makes single words and two-word phrases. The shared terms are `flask`, `python`, and `python flask`. Terms that occur in only one document, such as `api` and `sql`, receive more IDF weight. With two documents, the scikit-learn smoothed IDF for a shared term is 1, while a term in only one document is about 1.405. After the vectorizer normalizes each vector, their cosine similarity is about **0.432**, or **43.2%**. The texts share some useful words but also contain different terms, so the similarity is between 0 and 100 percent.

For the job recommendation formula, suppose 3 of a role's 5 required skills match: skill overlap is `3 / 5 = 0.60`. If its text cosine score is 0.50, the final score is `(0.60 × 0.60 + 0.40 × 0.50) × 100 = 56%`. Qualification and experience checks are applied before this ranking.

## Limitations and future scope

Limitations: text-based PDF/DOCX is supported; scanned-image OCR is not. Skill detection depends on the local synonym list. The score and similarity are guidance, not a hiring decision. Seeded job records are illustrative and are not live vacancies.

Future scope includes OCR for scanned resumes, more language support, regular review of the sample catalog, richer answer feedback, and evaluation with a larger reviewed question bank.

## Phase 3 recommendation example

Suppose a sample job lists 5 skills and the saved resume confirms 3 of them. Skill overlap is 3/5 = 0.60. If resume/job text cosine similarity is 0.50, the final match is `(0.60 × 0.60 + 0.40 × 0.50) × 100 = 56%`. The app first removes jobs whose minimum experience or qualification exceeds the user's profile, then ranks the eligible results. All seeded job cards and detail pages label records as sample data.

## Phase 4 practice estimate

The question bank has 15 records for each requested role. If an answer includes 4 of 5 keywords, keyword coverage is 80%. If its TF-IDF cosine similarity to the model answer is 50%, the practice estimate is `(0.60 × 80 + 0.40 × 50) = 68%`. This is a transparent text-based approximation. It does not judge spoken delivery, correctness beyond the keyword list, or interview readiness.

## 20 likely viva questions and answers

1. **What is SMART JOB SEEKERS?** It is a local web app that helps a job seeker review a resume, compare it with sample jobs, and practice interview questions.
2. **Why did you use Flask?** Flask is a small Python web framework. Its routes and blueprints make it straightforward to explain the app's separate features.
3. **What is a Flask blueprint?** A blueprint groups related routes and templates, such as resume tools or admin pages, so they can be registered with the main app.
4. **What is SQLAlchemy used for?** It maps Python model classes to database tables and lets route code read and update records using Python objects.
5. **How are passwords stored?** Werkzeug turns a password into a one-way salted hash. Login checks the entered password against the stored hash; it does not store the plain password.
6. **What does Flask-Login do?** It keeps track of the signed-in user and provides a decorator that protects pages that require a login.
7. **Why use CSRF protection?** It adds a token to forms so another site cannot silently submit a state-changing request using the user's browser session.
8. **How are PDF and DOCX resumes handled?** The app checks the extension and file contents, then uses pdfplumber or python-docx to extract selectable text.
9. **Why can a scanned PDF fail?** A scanned page is an image without selectable text. This version does not run OCR, so it asks for a text-based file.
10. **How are skills detected?** The app searches resume text for skill names and their alternate spellings in the local skill catalog. Users can correct the list before saving.
11. **How is the resume score calculated?** A fixed 100-point rubric covers contact details, sections, skills, experience/projects, length, action verbs, and measurable results.
12. **What does TF-IDF mean?** It is a way to weight terms by how often they appear in a document and how distinctive they are across the compared texts.
13. **What is cosine similarity?** It compares the angle between two text vectors. A value nearer 1 means the vectors point in more similar directions.
14. **How are job recommendations ranked?** The app filters by profile qualification and experience, then combines 60% skill overlap with 40% TF-IDF cosine similarity.
15. **Why are some jobs marked sample?** They are local demonstration records, not scraped or live vacancies. The label helps users understand what the data represents.
16. **How is an interview answer scored?** It combines keyword coverage at 60% and text similarity to a model answer at 40%, then shows missed keywords.
17. **Why is the practice score approximate?** Text overlap cannot judge spoken delivery or fully determine whether an answer is correct, so it is only feedback for practice.
18. **How does the admin panel protect content?** Every admin route checks the signed-in user's role. Normal users receive a 403 response, and update forms use CSRF tokens.
19. **How does the app protect user records?** Resume reports, saved jobs, practice attempts, and dashboard queries filter by the signed-in user's ID.
20. **What would you improve next?** Add OCR, broaden and review the local skill/question catalogs, and evaluate recommendations and answer feedback using more examples.
