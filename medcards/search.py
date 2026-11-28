"""Dictionary search: exact, prefix, substring and fuzzy (typo-tolerant) matching."""
import re
from difflib import SequenceMatcher

FUZZY_MIN = 0.72


def norm(text):
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _fuzzy(a, b):
    return SequenceMatcher(None, a, b).ratio()


def score_term(q, t):
    """Return (score, match_kind) for one indexed term. Score 0 means no match."""
    name = t["_term"]
    syns = t["_syns"]
    if q == name:
        return 100, "exact"
    if q in syns:
        return 95, "synonym"
    if name.startswith(q):
        return 85, "prefix"
    if any(s.startswith(q) for s in syns):
        return 75, "synonym"
    if q in name.split() or any(q in s.split() for s in syns):
        return 70, "word"
    if len(q) >= 3 and q in name:
        return 65, "partial"
    if len(q) >= 3 and any(q in s for s in syns):
        return 60, "synonym"
    if len(q) >= 4 and q in t["_def"]:
        return 40, "definition"
    if len(q) >= 4 and q in t["_rel"]:
        return 30, "related"
    if len(q) >= 3:
        best = max([_fuzzy(q, name)] + [_fuzzy(q, s) for s in syns])
        if best >= FUZZY_MIN:
            return round(best * 60), "fuzzy"
    return 0, ""


def search(index, q, category=None):
    """Return list of (term, match_kind) sorted by relevance."""
    q = norm(q)
    pool = [t for t in index if not category or t["category"] == category]
    if not q:
        return [(t, "") for t in sorted(pool, key=lambda x: x["_term"])]
    scored = []
    for t in pool:
        s, kind = score_term(q, t)
        if s:
            scored.append((s, t["_term"], t, kind))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [(t, kind) for _s, _n, t, kind in scored]
