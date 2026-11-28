"""Database models for MedCards (SQLite via Flask-SQLAlchemy)."""
from datetime import datetime, timezone

from .extensions import db


def utcnow():
    """Naive UTC timestamp (SQLite stores naive datetimes)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Term(db.Model):
    __tablename__ = "terms"
    id = db.Column(db.Integer, primary_key=True)
    term = db.Column(db.String(120), unique=True, nullable=False)
    category = db.Column(db.String(40), index=True, nullable=False)
    definition = db.Column(db.Text, nullable=False)
    synonyms = db.Column(db.Text, default="")      # ';'-separated
    related = db.Column(db.Text, default="")       # ';'-separated
    example = db.Column(db.Text, default="")
    pronunciation = db.Column(db.String(120), default="")


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(30), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class CardState(db.Model):
    """Spaced-repetition state of one card (term) for one user."""
    __tablename__ = "card_states"
    __table_args__ = (db.UniqueConstraint("user_id", "term_id"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True, nullable=False)
    term_id = db.Column(db.Integer, db.ForeignKey("terms.id"), nullable=False)
    ease = db.Column(db.Float, default=2.5, nullable=False)
    interval_days = db.Column(db.Float, default=0, nullable=False)
    reps = db.Column(db.Integer, default=0, nullable=False)
    lapses = db.Column(db.Integer, default=0, nullable=False)
    due_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    last_reviewed = db.Column(db.DateTime)


class Review(db.Model):
    __tablename__ = "reviews"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True, nullable=False)
    term_id = db.Column(db.Integer, db.ForeignKey("terms.id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False)  # 1 Again, 2 Hard, 3 Good, 4 Easy
    reviewed_at = db.Column(db.DateTime, default=utcnow, index=True, nullable=False)


class QuizAttempt(db.Model):
    __tablename__ = "quiz_attempts"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True, nullable=False)
    category = db.Column(db.String(40), default="all", nullable=False)
    score = db.Column(db.Integer, nullable=False)
    total = db.Column(db.Integer, nullable=False)
    taken_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class Bookmark(db.Model):
    __tablename__ = "bookmarks"
    __table_args__ = (db.UniqueConstraint("user_id", "term_id"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True, nullable=False)
    term_id = db.Column(db.Integer, db.ForeignKey("terms.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
