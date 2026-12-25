# TalentTrack

Small ATS for Demo Talent srl — jobs, CV parse (mocked), hybrid ranking with explanations, kanban pipeline, interview self-booking, GDPR export/erase.

AI suggests ranks. Humans move stages. Nothing auto-rejects.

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
make check     # ruff, tests, bandit, pip-audit, frontend lint and build
```

CI runs the same checks on every push and pull request, plus a secret scan with gitleaks. To run the linters before each commit: `pip install pre-commit && pre-commit install`.

## About the code

This project was made with AI assistance. All fixing and code review was done by me ([BlackMirza01](https://github.com/BlackMirza01)).
