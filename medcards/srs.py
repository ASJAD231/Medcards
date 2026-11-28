"""Simplified spaced-repetition scheduler (SM-2 inspired, NOT Anki-compatible).

Ratings: 1 Again, 2 Hard, 3 Good, 4 Easy.

State per card: ease (starts 2.5, never below 1.3), interval in days, reps
(successful reviews in a row) and lapses (times the card was forgotten).

Rules
-----
Again : lapses+1, reps=0, ease-0.20, card returns in 10 minutes.
Hard  : ease-0.15; interval = max(1, round(interval*1.2)) (1 day for a new card).
Good  : new card -> 1 day, second success -> 3 days, afterwards interval*ease.
Easy  : ease+0.15; new card -> 4 days, afterwards interval*ease*1.3.
Good/Easy always increase the interval by at least one day. Maximum interval is 365 days.
"""
from datetime import timedelta

MIN_EASE = 1.3
MAX_INTERVAL = 365
LEARN_STEP_MINUTES = 10
DEFAULT_EASE = 2.5


def schedule(ease, interval, reps, lapses, rating, now):
    """Return (ease, interval_days, reps, lapses, due_at) after a review."""
    if rating not in (1, 2, 3, 4):
        raise ValueError("rating must be 1, 2, 3 or 4")
    if rating == 1:
        ease = max(MIN_EASE, ease - 0.20)
        return ease, 0.0, 0, lapses + 1, now + timedelta(minutes=LEARN_STEP_MINUTES)

    if rating == 2:
        ease = max(MIN_EASE, ease - 0.15)
        new_interval = 1 if reps == 0 else max(1, round(interval * 1.2))
    elif rating == 3:
        if reps == 0:
            new_interval = 1
        elif reps == 1:
            new_interval = 3
        else:
            new_interval = round(interval * ease)
        if reps > 0:
            new_interval = max(new_interval, round(interval) + 1)
    else:  # Easy
        ease = ease + 0.15
        new_interval = 4 if reps == 0 else round(interval * ease * 1.3)
        if reps > 0:
            new_interval = max(new_interval, round(interval) + 1)

    new_interval = int(min(MAX_INTERVAL, max(1, new_interval)))
    return ease, float(new_interval), reps + 1, lapses, now + timedelta(days=new_interval)


def label(interval_days, rating):
    """Human-friendly text shown under a rating button (e.g. '3 days')."""
    if rating == 1:
        return f"{LEARN_STEP_MINUTES} min"
    d = int(interval_days)
    if d < 30:
        return f"{d} day" + ("" if d == 1 else "s")
    if d < 365:
        m = round(d / 30)
        return f"{m} month" + ("" if m == 1 else "s")
    return "1 year"


def previews(ease, interval, reps, lapses, now):
    """Return {rating: label} for the four buttons."""
    out = {}
    for r in (1, 2, 3, 4):
        _e, i, _reps, _l, _due = schedule(ease, interval, reps, lapses, r, now)
        out[r] = label(i, r)
    return out
