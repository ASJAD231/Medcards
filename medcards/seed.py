"""Loads the medical term files in medcards/data/ into the database."""
import os

from .extensions import db
from .models import Term

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

# slug, display name, data file, pastel colour key used by the UI
CATEGORIES = [
    ("anatomy", "Anatomy", "anatomy.txt", "mint"),
    ("physiology", "Physiology", "physiology.txt", "sky"),
    ("biochemistry", "Biochemistry", "biochemistry.txt", "butter"),
    ("histology", "Histology", "histology.txt", "rose"),
    ("pathology", "Pathology", "pathology.txt", "peach"),
    ("pharmacology", "Pharmacology", "pharmacology.txt", "lavender"),
    ("microbiology", "Microbiology", "microbiology.txt", "lime"),
    ("immunology", "Immunology", "immunology.txt", "aqua"),
    ("neuroscience", "Neuroscience", "neuroscience.txt", "lilac"),
    ("terminology", "Medical Terminology", "medical_terminology.txt", "blush"),
]


def parse_file(slug, filename):
    """Yield dicts from a pipe-delimited file: term|definition|synonyms|related|example|pronunciation."""
    with open(os.path.join(DATA_DIR, filename), encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("|")
            if len(parts) < 5 or len(parts) > 6:
                raise ValueError(f"{filename}:{n}: expected 5-6 fields, got {len(parts)}")
            parts += [""] * (6 - len(parts))
            term, definition, synonyms, related, example, pron = [p.strip() for p in parts]
            yield dict(term=term, category=slug, definition=definition, synonyms=synonyms,
                       related=related, example=example, pronunciation=pron)


def load_all():
    rows = []
    for slug, _name, filename, _color in CATEGORIES:
        rows.extend(parse_file(slug, filename))
    return rows


def sync_terms():
    """Insert new terms and update changed ones. Safe to run on every start."""
    rows = load_all()
    existing = {t.term: t for t in Term.query.all()}
    changed = False
    for row in rows:
        t = existing.get(row["term"])
        if t is None:
            db.session.add(Term(**row))
            changed = True
        else:
            for key, value in row.items():
                if getattr(t, key) != value:
                    setattr(t, key, value)
                    changed = True
    if changed:
        db.session.commit()
    return len(rows)
