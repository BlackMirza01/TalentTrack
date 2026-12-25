# TalentTrack

Small ATS for Demo Talent srl — jobs, CV parse (mocked), hybrid ranking with explanations, kanban pipeline, interview self-booking, GDPR export/erase.

AI suggests ranks. Humans move stages. Nothing auto-rejects.

## What was fixed and improved

After the first version, the project went through a round of review, fixes and testing. The commit history shows each step.

**Privacy**

- Consent is recorded only when a candidate gives it, not when a recruiter uploads a CV.
- A public application can no longer overwrite an existing candidate profile.
- Erasing a candidate also deletes their stored CV files and AI log text.

**Security**

- The app refuses to start without a strong secret key. Keys and demo passwords come from `.env` instead of the source code.
- Login attempts are limited to 5 failures per 15 minutes for each address and email.
- CV uploads are limited by type and size, and public applications are rate limited.
- Email headers can no longer be injected through form fields.

**Correctness**

- Two people booking the same interview slot at once now get a clear "already booked" response instead of a server error.

**Setup and packages**

- The demo password in `.env` is now used, and `run.sh` works on Windows (Git Bash).
- React Router and Vite were updated to clear known vulnerabilities. One Pillow advisory (CVE-2026-137940) has no fixed release yet; this app does not use the affected `ImageMath` feature.

**Testing**

- 24 automated backend tests pass, including new ones for these fixes.
- The app was started from a clean copy, then checked for page loading, login, rejected wrong passwords and API responses.
- GitHub Actions runs linting, tests, dependency audits and a secret scan on every push.

## Run

```bash
./run.sh
```

- API: http://127.0.0.1:8104  
- UI: http://127.0.0.1:5204  
- Demo users: `recruiter@talent.local`, `hm@talent.local`, `admin@talent.local` (password: `TALENT_DEMO_PASSWORD` in the `.env` that `run.sh` creates on first start)

Demo data (~8 jobs, ~40 candidates) loads on startup only when `TALENT_SEED_DEMO_DATA=true`, which `run.sh` sets for you. Emails land in `outbox/`.

## Privacy and safety notes

- Consent is recorded when a candidate submits the public form. A recruiter uploading a CV does not mark consent.
- A public submission for an email that already exists only fills blank fields; it never replaces a profile.
- Erasing a candidate wipes the profile, notes, scorecards, AI log text and every stored CV file.
- Uploads accept PDF, DOCX and TXT up to 5 MB. The public form and login are rate limited.

## Tests

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # set TALENT_SECRET_KEY
PYTHONPATH=backend pytest -q
```

## Stack

SQLite + FastAPI + SQLAlchemy 2. React/Vite frontend. Matching is skill overlap + experience + bag-of-words cosine (no vector DB).

## Development

```bash
make install   # Python dev tools and frontend dependencies
make check     # ruff, tests, bandit, pip-audit, frontend build
```

CI runs the same checks on every push and pull request, plus a secret scan with gitleaks. To run the linters before each commit: `pip install pre-commit && pre-commit install`.

## About the code

This project was made with AI assistance. All fixing and code review was done by me ([BlackMirza01](https://github.com/BlackMirza01)).
