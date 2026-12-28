# TalentTrack

Small ATS for Demo Talent srl — jobs, CV parse (mocked), hybrid ranking with explanations, kanban pipeline, interview self-booking, GDPR export/erase.

AI suggests ranks. Humans move stages. Nothing auto-rejects.

## Challenges and fixes

After the first version, the project went through a round of review, fixes and testing. The commit history shows each step.

| Problem | Fix |
|---|---|
| Consent was recorded when a recruiter uploaded a CV | It is recorded only when the candidate gives it |
| A public application could overwrite a candidate profile | Existing profiles are protected |
| Erasing a candidate left CV files and AI log text behind | Both are deleted too |
| Keys and demo passwords were in the source code | They come from `.env`, and the app won't start without a strong secret key |
| Login attempts were not limited | 5 failures per 15 minutes are allowed for each address and email |
| CV uploads and public applications were not limited | Uploads are limited by type and size, and applications are rate limited |
| Form fields could inject email headers | Header injection is blocked |
| Booking the same interview slot at once caused a server error | The response now says "already booked" |
| The demo password in `.env` was ignored | It is now used |
| `run.sh` did not work on Windows | It now works in Git Bash |
| Some packages had known vulnerabilities | React Router and Vite were updated. One Pillow advisory (CVE-2026-137940) has no fixed release yet; the app does not use the affected `ImageMath` feature |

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
