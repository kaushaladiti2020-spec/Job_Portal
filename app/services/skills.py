import json
import re
from functools import lru_cache
from pathlib import Path

SKILLS_PATH = Path(__file__).resolve().parents[2] / "data" / "skills.json"


@lru_cache(maxsize=1)
def static_skill_catalog():
    return json.loads(SKILLS_PATH.read_text(encoding="utf-8"))


def skill_catalog():
    """Use the database vocabulary after seeding; fall back to the bundled catalog."""
    try:
        from flask import has_app_context
        if has_app_context():
            from ..models import Skill
            rows = Skill.query.order_by(Skill.name).all()
            if rows:
                return {row.name: [part.strip() for part in row.synonyms.split(",") if part.strip()]
                        for row in rows}
    except (ImportError, RuntimeError):
        pass
    return static_skill_catalog()


def _pattern(term):
    escaped = re.escape(term.strip()).replace(r"\ ", r"\s+")
    return re.compile(r"(?<![\w])" + escaped + r"(?![\w])", re.IGNORECASE)


def extract_skills(text):
    found = []
    for name, synonyms in skill_catalog().items():
        variants = [name, *synonyms]
        if any(_pattern(variant).search(text) for variant in variants):
            found.append(name)
    return found
