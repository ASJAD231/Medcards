# MedCards – English Medical Dictionary & Spaced-Repetition Flashcards

CS101 project. A Flask + SQLite web app for medical students: a searchable dictionary of **331 terms in 10 specialties**, Anki-inspired flashcards with spaced repetition, multiple-choice quizzes, a progress dashboard, bookmarks and user accounts. English only, no AI services, no paid APIs.

> **Educational use only.** Not medical advice. Definitions were written for this project as short student summaries and have **not been clinically reviewed**, and no citations are claimed. Verify against your textbooks. The content contains no dosages or treatment recommendations.

## Two deliverables – please do not confuse them
| | What it is | Python backend? | Public URL? |
|---|---|---|---|
| **Flask application** (this project) | The real project: Flask API, SQLite, accounts, sessions | Yes | Only after you deploy it (see `DEPLOYMENT.md`) |
| `dist/medcards_standalone_demo.html` | One offline file showing the same interface. Data is saved in your browser (localStorage), single local profile, no accounts | **No** | No – it is a local demo only |

## Features
- **Dictionary**: ranked search (exact, synonym/abbreviation such as `HCT`, prefix, partial, definition text) with typo tolerance (`anurysm` → Aneurysm), filter by specialty, term pages with definition, pronunciation (where included), synonyms, related terms (linked) and example sentence.
- **Flashcards**: front/back flip, *Show answer*, **Again / Hard / Good / Easy** with the next interval shown on each button, daily queue, due and new counters, 20 new cards/day, keyboard shortcuts (Space, 1–4), study bookmarked cards only.
- **Quiz**: 5–20 randomised questions (term↔definition), 4 options from the same specialty, the term is masked inside definitions, instant feedback with explanation, score saved for logged-in users.
- **Dashboard**: total cards, learned, due, streak, accuracy (flashcards + quizzes), 14-day chart, progress per specialty.
- **Bookmarks**, **registration/login** (hashed passwords, per-user progress).

## Spaced-repetition algorithm (documented, simplified – *not* Anki-compatible)
SM-2-inspired, see `medcards/srs.py`. Ease starts at 2.5 (min 1.3). **Again**: back in 10 min, ease −0.20, lapse +1. **Hard**: ×1.2 (1 day if new), ease −0.15. **Good**: 1 day → 3 days → interval×ease. **Easy**: 4 days → interval×ease×1.3, ease +0.15. Max 365 days. "Learned" = interval ≥ 1 day.

## Run locally (Python 3.12)
```bash
python3.12 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export SECRET_KEY="$(python -c 'import secrets;print(secrets.token_hex(32))')"
gunicorn wsgi:app --workers 1 --threads 4 --bind 127.0.0.1:8000     # production-style
# or for development: flask --app wsgi run --debug
```
Open http://127.0.0.1:8000. The SQLite file is created in `instance/medcards.db` and the terms are loaded automatically on start. Over plain HTTP the session cookie is not marked `Secure`; on Render it is (`RENDER` env var is detected, or set `COOKIE_SECURE=1`).

## Tests
```bash
pip install -r requirements-dev.txt && python -m pytest -v          # 27 backend tests
cd tests/ui && npm install jsdom                                    # optional UI tests (jsdom, not a real browser)
python ../../tools/build_standalone.py && node standalone_ui_test.js
# with the server running on 127.0.0.1:8124:  node flask_ui_test.js
```
Results: `TEST_RESULTS.md`.

## Structure
```
medcards/            Flask package: __init__ (factory, /health), api.py, models.py, srs.py, search.py, seed.py
medcards/data/*.txt  The term database, one file per specialty (pipe-delimited)
medcards/static, templates   Vanilla JS single-page front end (hash routing), pastel CSS
tools/               build_standalone.py + offline_api.js (demo only)
tests/               pytest + jsdom UI tests
wsgi.py Procfile render.yaml requirements.txt .python-version
```
Add or edit terms by changing the `.txt` files (`term|definition|synonyms;|related;|example|pronunciation`); they are synced to the database on every start.

## Security notes
Passwords hashed with Werkzeug (scrypt); CSRF token required on every state-changing request; HttpOnly + SameSite=Lax cookies; strict Content-Security-Policy; all dynamic text is HTML-escaped; failed-login throttling (kept in process memory, so per worker).

## Known limitations
- Content is AI-written, unreviewed by clinicians; some pronunciations are informal respellings and many terms have none.
- Streaks and "today" use UTC days.
- SQLite on Render's free plan is **ephemeral**: accounts and progress reset on each redeploy/restart (see `DEPLOYMENT.md`).
- Not tested in real browsers/devices (only jsdom); responsive layout is CSS-based and unverified visually.
- No password reset or email.
