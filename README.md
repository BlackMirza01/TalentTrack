# TalentTrack

Small ATS for Demo Talent srl — jobs, CV parse (mocked), hybrid ranking with explanations, kanban pipeline, interview self-booking, GDPR export/erase.

AI suggests ranks. Humans move stages. Nothing auto-rejects.

## Run

```bash
./run.sh
```

- API: http://127.0.0.1:8104  
- UI: http://127.0.0.1:5204  
- Login: `recruiter@talent.local` / `password123`  
  (also `hm@talent.local`, `admin@talent.local`)

Seed loads ~8 jobs and ~40 candidates. Emails land in `outbox/`.

## Tests

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=backend pytest -q
```

## Stack

SQLite + FastAPI + SQLAlchemy 2. React/Vite frontend. Matching is skill overlap + experience + bag-of-words cosine (no vector DB).

## About the code

This project was made with AI assistance. All fixing and code review was done by me ([BlackMirza01](https://github.com/BlackMirza01)).
