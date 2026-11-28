"""JSON API used by the single-page front end."""
import hmac
import random
import re
import secrets
import time
from collections import defaultdict
from datetime import timedelta, date
from functools import wraps

from flask import Blueprint, current_app, jsonify, request, session
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash

from . import srs
from .extensions import db
from .models import (Bookmark, CardState, QuizAttempt, Review, Term, User, utcnow)
from .search import norm, search as run_search
from .seed import CATEGORIES

bp = Blueprint("api", __name__, url_prefix="/api")

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")
CAT_NAMES = {c[0]: c[1] for c in CATEGORIES}
CAT_COLORS = {c[0]: c[3] for c in CATEGORIES}
_DUMMY_HASH = generate_password_hash("not-a-real-password")
_failed = defaultdict(list)  # (ip, username) -> timestamps of failed logins (per process)


# ----------------------------------------------------------------- helpers
def split(value):
    return [x.strip() for x in (value or "").split(";") if x.strip()]


def build_index(app):
    """Cache all terms in memory (the dataset is small and read-only)."""
    terms = Term.query.order_by(Term.term).all()
    by_name = {t.term.lower(): t.id for t in terms}
    index = []
    for t in terms:
        syns = split(t.synonyms)
        rel = split(t.related)
        index.append({
            "id": t.id, "term": t.term, "category": t.category,
            "category_name": CAT_NAMES.get(t.category, t.category),
            "color": CAT_COLORS.get(t.category, "mint"),
            "definition": t.definition, "synonyms": syns,
            "related": [{"name": r, "id": by_name.get(r.lower())} for r in rel],
            "example": t.example, "pronunciation": t.pronunciation,
            "_term": t.term.lower(), "_syns": [s.lower() for s in syns],
            "_def": t.definition.lower(), "_rel": " ".join(rel).lower(),
        })
    app.extensions["term_index"] = index
    app.extensions["term_by_id"] = {t["id"]: t for t in index}


def idx():
    return current_app.extensions["term_index"]


def by_id():
    return current_app.extensions["term_by_id"]


def public(t, bookmarked=None):
    out = {k: v for k, v in t.items() if not k.startswith("_")}
    if bookmarked is not None:
        out["bookmarked"] = t["id"] in bookmarked
    return out


def summary(t, bookmarked=None, kind=""):
    d = t["definition"]
    out = {"id": t["id"], "term": t["term"], "category": t["category"],
           "category_name": t["category_name"], "color": t["color"],
           "short": d if len(d) <= 150 else d[:147].rsplit(" ", 1)[0] + "…",
           "pronunciation": t["pronunciation"], "match": kind}
    if bookmarked is not None:
        out["bookmarked"] = t["id"] in bookmarked
    return out


def err(message, code=400):
    return jsonify(error=message), code


def current_user():
    uid = session.get("uid")
    return db.session.get(User, uid) if uid else None


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        user = current_user()
        if user is None:
            return err("Please log in to use this feature.", 401)
        return fn(user, *a, **kw)
    return wrapper


def bookmark_ids(user):
    if user is None:
        return set()
    return {b.term_id for b in Bookmark.query.filter_by(user_id=user.id)}


def new_csrf():
    session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


@bp.before_request
def csrf_protect():
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        token = session.get("csrf")
        sent = request.headers.get("X-CSRF-Token", "")
        if not token or not hmac.compare_digest(token, sent):
            return err("Invalid or missing CSRF token. Reload the page and try again.", 403)


@bp.get("/csrf")
def csrf():
    return jsonify(csrf=session.get("csrf") or new_csrf())


# ------------------------------------------------------------------- auth
def _start_session(user):
    session.clear()
    session["uid"] = user.id
    session.permanent = True
    return new_csrf()


@bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    if not USERNAME_RE.match(username):
        return err("Username must be 3-30 characters: letters, numbers, dot, dash or underscore.")
    if not 8 <= len(password) <= 128:
        return err("Password must be between 8 and 128 characters.")
    if User.query.filter(func.lower(User.username) == username.lower()).first():
        return err("That username is already taken.", 409)
    user = User(username=username, password_hash=generate_password_hash(password))
    db.session.add(user)
    db.session.commit()
    token = _start_session(user)
    return jsonify(user={"username": user.username}, csrf=token), 201


@bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    key = (request.remote_addr, username.lower())
    now = time.time()
    _failed[key] = [t for t in _failed[key] if now - t < 300]
    if len(_failed[key]) >= 8:
        return err("Too many failed attempts. Please wait a few minutes.", 429)
    user = User.query.filter(func.lower(User.username) == username.lower()).first()
    ok = check_password_hash(user.password_hash if user else _DUMMY_HASH, password)
    if not user or not ok:
        _failed[key].append(now)
        return err("Incorrect username or password.", 401)
    _failed.pop(key, None)
    token = _start_session(user)
    return jsonify(user={"username": user.username}, csrf=token)


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify(ok=True, csrf=new_csrf())


@bp.get("/me")
def me():
    user = current_user()
    return jsonify(user={"username": user.username} if user else None)


# ------------------------------------------------------------- dictionary
@bp.get("/categories")
def categories():
    counts = defaultdict(int)
    for t in idx():
        counts[t["category"]] += 1
    return jsonify(categories=[{"slug": s, "name": n, "color": c, "count": counts[s]}
                               for s, n, _f, c in CATEGORIES], total=len(idx()))


@bp.get("/terms")
def terms():
    q = request.args.get("q", "")[:80]
    category = request.args.get("category") or None
    if category and category not in CAT_NAMES:
        return err("Unknown category.", 404)
    try:
        page = max(1, int(request.args.get("page", 1)))
        per = min(60, max(1, int(request.args.get("per", 24))))
    except ValueError:
        return err("page and per must be numbers.")
    hits = run_search(idx(), q, category)
    bm = bookmark_ids(current_user())
    start = (page - 1) * per
    fuzzy_only = bool(hits) and all(k == "fuzzy" for _t, k in hits)
    return jsonify(
        total=len(hits), page=page, per=per, query=q,
        did_you_mean=hits[0][0]["term"] if fuzzy_only else None,
        results=[summary(t, bm, k) for t, k in hits[start:start + per]],
    )


@bp.get("/terms/<int:term_id>")
def term_detail(term_id):
    t = by_id().get(term_id)
    if not t:
        return err("Term not found.", 404)
    return jsonify(term=public(t, bookmark_ids(current_user())))


@bp.get("/random")
def random_term():
    t = random.choice(idx())
    return jsonify(term=public(t, bookmark_ids(current_user())))


# -------------------------------------------------------------- bookmarks
@bp.get("/bookmarks")
@login_required
def bookmarks(user):
    ids = [b.term_id for b in Bookmark.query.filter_by(user_id=user.id).order_by(Bookmark.created_at.desc())]
    return jsonify(bookmarks=[public(by_id()[i], {i}) for i in ids if i in by_id()])


@bp.post("/bookmarks/<int:term_id>")
@login_required
def toggle_bookmark(user, term_id):
    if term_id not in by_id():
        return err("Term not found.", 404)
    existing = Bookmark.query.filter_by(user_id=user.id, term_id=term_id).first()
    if existing:
        db.session.delete(existing)
        state = False
    else:
        db.session.add(Bookmark(user_id=user.id, term_id=term_id))
        state = True
    db.session.commit()
    return jsonify(bookmarked=state)


# -------------------------------------------------------------- flashcards
def _start_of_today():
    n = utcnow()
    return n.replace(hour=0, minute=0, second=0, microsecond=0)


def _card_payload(t, state, now, bm):
    e, i, r, l = (state.ease, state.interval_days, state.reps, state.lapses) if state else (srs.DEFAULT_EASE, 0, 0, 0)
    out = public(t, bm)
    out["is_new"] = state is None
    out["preview"] = srs.previews(e, i, r, l, now)
    return out


@bp.get("/cards/queue")
@login_required
def cards_queue(user):
    category = request.args.get("category") or None
    if category and category not in CAT_NAMES:
        return err("Unknown category.", 404)
    only_bm = request.args.get("bookmarked") == "1"
    now = utcnow()
    bm = bookmark_ids(user)
    pool = [t for t in idx() if (not category or t["category"] == category) and (not only_bm or t["id"] in bm)]
    states = {s.term_id: s for s in CardState.query.filter_by(user_id=user.id)}
    due = sorted((t for t in pool if t["id"] in states and states[t["id"]].due_at <= now),
                 key=lambda t: states[t["id"]].due_at)
    new_today = CardState.query.filter(CardState.user_id == user.id,
                                       CardState.created_at >= _start_of_today()).count()
    allowance = max(0, current_app.config["NEW_CARDS_PER_DAY"] - new_today)
    unseen = [t for t in pool if t["id"] not in states]
    random.shuffle(unseen)
    new = unseen[:allowance]
    cards = [_card_payload(t, states.get(t["id"]), now, bm) for t in due[:100] + new]
    return jsonify(cards=cards, due=len(due), new=len(new), new_unseen=len(unseen),
                   new_limit=current_app.config["NEW_CARDS_PER_DAY"])


@bp.post("/cards/<int:term_id>/review")
@login_required
def review_card(user, term_id):
    if term_id not in by_id():
        return err("Card not found.", 404)
    data = request.get_json(silent=True) or {}
    rating = data.get("rating")
    if not isinstance(rating, int) or isinstance(rating, bool) or rating not in (1, 2, 3, 4):
        return err("rating must be 1 (Again), 2 (Hard), 3 (Good) or 4 (Easy).")
    now = utcnow()
    state = CardState.query.filter_by(user_id=user.id, term_id=term_id).first()
    if state is None:
        state = CardState(user_id=user.id, term_id=term_id, ease=srs.DEFAULT_EASE,
                          interval_days=0, reps=0, lapses=0, due_at=now, created_at=now)
        db.session.add(state)
    ease, interval, reps, lapses, due = srs.schedule(state.ease, state.interval_days, state.reps,
                                                      state.lapses, rating, now)
    state.ease, state.interval_days, state.reps, state.lapses, state.due_at = ease, interval, reps, lapses, due
    state.last_reviewed = now
    db.session.add(Review(user_id=user.id, term_id=term_id, rating=rating, reviewed_at=now))
    db.session.commit()
    return jsonify(next=srs.label(interval, rating), interval_days=interval,
                   due_at=due.isoformat() + "Z", ease=round(ease, 2), reps=reps, lapses=lapses)


# -------------------------------------------------------------------- quiz
def _mask(text, t):
    """Hide the term (and long synonyms) inside its own definition."""
    names = sorted([t["term"]] + [s for s in t["synonyms"] if len(s) >= 4], key=len, reverse=True)
    for n in names:
        text = re.sub(re.escape(n), "_____", text, flags=re.I)
    return text


@bp.get("/quiz/new")
def quiz_new():
    category = request.args.get("category") or None
    if category and category not in CAT_NAMES:
        return err("Unknown category.", 404)
    try:
        n = min(30, max(3, int(request.args.get("n", 10))))
    except ValueError:
        return err("n must be a number.")
    pool = [t for t in idx() if not category or t["category"] == category]
    chosen = random.sample(pool, min(n, len(pool)))
    questions, secret = [], []
    for i, t in enumerate(chosen):
        same = [x for x in idx() if x["category"] == t["category"] and x["id"] != t["id"]]
        kind = "def2term" if random.random() < 0.65 else "term2def"
        stem = _mask(t["definition"], t)
        if kind == "def2term":  # never offer a wrong option whose name is written in the stem
            fair = [x for x in same if x["term"].lower() not in stem.lower()]
            same = fair if len(fair) >= 3 else same
        options = random.sample(same, 3) + [t]
        random.shuffle(options)
        if kind == "def2term":
            q = {"prompt": "Which term matches this definition?", "stem": stem,
                 "options": [{"id": o["id"], "text": o["term"]} for o in options]}
        else:
            q = {"prompt": "Which definition best describes this term?", "stem": t["term"],
                 "options": [{"id": o["id"], "text": _mask(o["definition"], o)} for o in options]}
        q.update(index=i, kind=kind, category=t["category_name"])
        questions.append(q)
        secret.append(t["id"])
    session["quiz"] = {"category": category or "all", "answers_for": secret, "given": {}}
    return jsonify(questions=questions, total=len(questions))


@bp.post("/quiz/answer")
def quiz_answer():
    quiz = session.get("quiz")
    data = request.get_json(silent=True) or {}
    if not quiz:
        return err("No active quiz. Start a new quiz first.", 409)
    qi, choice = data.get("question"), data.get("choice")
    if not isinstance(qi, int) or not isinstance(choice, int) or not 0 <= qi < len(quiz["answers_for"]):
        return err("Invalid answer.")
    correct_id = quiz["answers_for"][qi]
    given = quiz["given"]
    if str(qi) not in given:               # only the first answer counts
        given[str(qi)] = choice
        session["quiz"] = quiz
        session.modified = True
    first = given[str(qi)]
    t = by_id()[correct_id]
    return jsonify(correct=(first == correct_id), correct_id=correct_id,
                   explanation={"term": t["term"], "definition": t["definition"], "example": t["example"]})


@bp.post("/quiz/finish")
def quiz_finish():
    quiz = session.pop("quiz", None)
    if not quiz:
        return err("No active quiz.", 409)
    answers = quiz["answers_for"]
    results, score = [], 0
    for i, tid in enumerate(answers):
        ok = quiz["given"].get(str(i)) == tid
        score += ok
        results.append({"term": by_id()[tid]["term"], "id": tid, "correct": ok})
    total = len(answers)
    user = current_user()
    if user and total:
        db.session.add(QuizAttempt(user_id=user.id, category=quiz["category"], score=score, total=total))
        db.session.commit()
    return jsonify(score=score, total=total, percent=round(100 * score / total) if total else 0,
                   saved=bool(user), results=results)


# --------------------------------------------------------------- dashboard
def _dates(model, col, user_id):
    rows = db.session.query(func.date(col)).filter(model.user_id == user_id).distinct().all()
    return {date.fromisoformat(r[0]) for r in rows if r[0]}


def compute_streak(days, today):
    """Consecutive study days ending today (or yesterday if nothing yet today)."""
    cur = today if today in days else today - timedelta(days=1)
    n = 0
    while cur in days:
        n += 1
        cur -= timedelta(days=1)
    return n


@bp.get("/stats")
@login_required
def stats(user):
    now = utcnow()
    today = now.date()
    states = CardState.query.filter_by(user_id=user.id).all()
    learned_ids = {s.term_id for s in states if s.interval_days >= 1}
    due_now = sum(1 for s in states if s.due_at <= now)
    new_today = sum(1 for s in states if s.created_at >= _start_of_today())
    reviews_total = Review.query.filter_by(user_id=user.id).count()
    good = Review.query.filter(Review.user_id == user.id, Review.rating >= 3).count()
    q_score, q_total, q_count = db.session.query(
        func.coalesce(func.sum(QuizAttempt.score), 0), func.coalesce(func.sum(QuizAttempt.total), 0),
        func.count(QuizAttempt.id)).filter(QuizAttempt.user_id == user.id).one()
    pct = lambda a, b: round(100 * a / b, 1) if b else None
    days = _dates(Review, Review.reviewed_at, user.id) | _dates(QuizAttempt, QuizAttempt.taken_at, user.id)
    start = now - timedelta(days=13)
    per_day = defaultdict(int)
    for (ts,) in db.session.query(Review.reviewed_at).filter(Review.user_id == user.id,
                                                              Review.reviewed_at >= start.replace(hour=0, minute=0, second=0)):
        per_day[ts.date()] += 1
    chart = [{"date": (today - timedelta(days=i)).isoformat(),
              "reviews": per_day[today - timedelta(days=i)]} for i in range(13, -1, -1)]
    by_cat = []
    for slug, name, _f, color in CATEGORIES:
        ids = {t["id"] for t in idx() if t["category"] == slug}
        by_cat.append({"slug": slug, "name": name, "color": color, "total": len(ids),
                       "learned": len(ids & learned_ids), "seen": sum(1 for s in states if s.term_id in ids)})
    return jsonify(
        total_cards=len(idx()), cards_learned=len(learned_ids), cards_started=len(states), due_now=due_now,
        new_available=max(0, current_app.config["NEW_CARDS_PER_DAY"] - new_today),
        reviews_today=per_day[today], reviews_total=reviews_total,
        streak=compute_streak(days, today),
        flashcard_accuracy=pct(good, reviews_total), quiz_accuracy=pct(q_score, q_total),
        quizzes_taken=q_count,
        accuracy=pct(good + q_score, reviews_total + q_total),
        bookmarks=Bookmark.query.filter_by(user_id=user.id).count(),
        chart=chart, categories=by_cat)
