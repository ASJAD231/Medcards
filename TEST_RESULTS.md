# TEST_RESULTS

All results below come from commands actually executed in the build environment (Python 3.12.3, Flask 3.1.3, Flask-SQLAlchemy 3.1.1, SQLAlchemy 2.1.9, gunicorn 27.0.1, Node 22 + jsdom). Nothing here was tested on a real phone or in Chrome/Firefox/Safari, and the app has **not** been deployed to Render.

## 1. Backend tests – `python -m pytest -v` → 27 passed
Covers: `/`, static files, `/health`, 404s, database content (≥300 terms, 10 specialties, unique terms, idempotent seeding, no dosage-style text), categories, search (exact, abbreviation, synonym, prefix, typos, category filter, paging), term detail, CSRF enforcement, registration/login/logout validation, password hashing, login throttling, auth protection, SRS rules (Again/Hard/Good/Easy, ease floor, 365-day cap), daily queue and new-card limit, review scheduling, separate progress per user, bookmarks (persist across login), quiz (scoring, feedback, first answer counts, masking, guests not saved, cannot finish twice), stats, streak logic.

```
tests/test_app.py::test_index_and_static PASSED                          [  3%]
tests/test_app.py::test_health PASSED                                    [  7%]
tests/test_app.py::test_404 PASSED                                       [ 11%]
tests/test_app.py::test_database_content PASSED                          [ 14%]
tests/test_app.py::test_seed_is_idempotent PASSED                        [ 18%]
tests/test_app.py::test_no_dosage_language_in_content PASSED             [ 22%]
tests/test_app.py::test_categories PASSED                                [ 25%]
tests/test_app.py::test_search_exact_synonym_prefix PASSED               [ 29%]
tests/test_app.py::test_search_misspelling PASSED                        [ 33%]
tests/test_app.py::test_search_category_and_paging PASSED                [ 37%]
tests/test_app.py::test_term_detail_and_related_links PASSED             [ 40%]
tests/test_app.py::test_csrf_required PASSED                             [ 44%]
tests/test_app.py::test_register_login_logout PASSED                     [ 48%]
tests/test_app.py::test_password_is_hashed PASSED                        [ 51%]
tests/test_app.py::test_login_throttle PASSED                            [ 55%]
tests/test_app.py::test_protected_routes_require_login PASSED            [ 59%]
tests/test_app.py::test_srs_rules PASSED                                 [ 62%]
tests/test_app.py::test_queue_new_cards_limit PASSED                     [ 66%]
tests/test_app.py::test_review_flow_and_scheduling PASSED                [ 70%]
tests/test_app.py::test_users_have_separate_progress PASSED              [ 74%]
tests/test_app.py::test_bookmarks PASSED                                 [ 77%]
tests/test_app.py::test_quiz_scoring_and_feedback PASSED                 [ 81%]
tests/test_app.py::test_quiz_cannot_finish_twice PASSED                  [ 85%]
tests/test_app.py::test_quiz_masks_term_and_validates PASSED             [ 88%]
tests/test_app.py::test_quiz_guest_not_saved PASSED                      [ 92%]
tests/test_app.py::test_stats_and_streak PASSED                          [ 96%]
tests/test_app.py::test_compute_streak PASSED                            [100%]
============================== 27 passed in 4.68s ==============================
```

## 2. Production start command (`gunicorn wsgi:app --workers 1 --threads 4 --timeout 60 --bind 0.0.0.0:8123`, fresh database, curl)
```
GET /health            -> {"status":"ok","terms":331}  [200]
GET /                  -> 200 (security headers present: CSP, X-Frame-Options)
POST /api/register     -> 201, session cookie + CSRF token issued
GET /api/terms?q=anurysm -> top result "Aneurysm", did_you_mean "Aneurysm"
GET /api/cards/queue   -> due 0, new 20
POST /api/cards/<id>/review {"rating":3} -> next "1 day", reps 1
GET /api/stats         -> total_cards 331, cards_learned 1, due_now 0, streak 1, accuracy 100.0
```

## 3. UI tests with jsdom (executes the real front-end JavaScript; not a real browser)
**Standalone demo file** (`tests/ui/standalone_ui_test.js`) – 18/18 PASS: home hero + 10 specialty tiles, card flip, dictionary list, misspelling search, abbreviation search, bookmark toggle, term page, bookmarks page, flashcard counters, reveal + four rating buttons with intervals, rating advances card, Again requeues card, quiz options, instant feedback on 10 answers, results score, dashboard tiles, dashboard chart and category bars, no uncaught JS errors.
Issues found by testing and fixed before packaging: (a) a variable shadowing the search function in the demo's offline API; (b) quiz questions could include a wrong option whose name was written inside the question text (the quiz test then failed intermittently) – such options are now excluded; the quiz tests were re-run 25 times with 0 failures.

**Real Flask app** (`tests/ui/flask_ui_test.js`, gunicorn on port 8124) – 13/13 PASS: home from Flask, login gate for guests, short-password rejection, registration → dashboard, 20 new cards, review saved, bookmark from flashcard, bookmark persisted, 10-question quiz saved, dashboard values, logout, case-insensitive login restoring progress, no JS errors.

## 4. Not tested / limitations
- Visual appearance, animations and responsive layout in real browsers and on phones.
- Behaviour on Render itself (free-tier sleep/ephemeral disk), multi-worker operation.
- Content accuracy: not clinically reviewed.
