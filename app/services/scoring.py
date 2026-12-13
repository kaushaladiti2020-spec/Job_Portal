import re

from .skills import extract_skills
from .preprocessing import preprocess

EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d ().-]{7,}\d)(?!\w)")
SECTION_PATTERNS = {
    "Education": r"\b(education|academic background|qualifications)\b",
    "Experience": r"\b(experience|employment|work history|professional background)\b",
    "Skills": r"\b(skills|technical skills|core competencies)\b",
    "Projects": r"\b(projects|project experience|personal projects)\b",
}
ACTION_VERBS = {"built", "created", "designed", "developed", "delivered", "improved", "implemented", "increased", "launched", "led", "managed", "reduced", "automated", "analyzed", "achieved"}


def analyze_resume(text):
    lower = text.lower()
    words = preprocess(text).split()
    word_count = len(re.findall(r"\b[\w+#.]+\b", text))
    sections = {name: bool(re.search(pattern, lower)) for name, pattern in SECTION_PATTERNS.items()}
    skills = extract_skills(text)
    action_found = ACTION_VERBS.intersection(word.lower() for word in words)
    metrics = bool(re.search(r"\b\d+(?:\.\d+)?\s*(?:%|percent\b|\+\b|x\b|users\b|customers\b|hours\b|days\b|weeks\b|months\b|years\b|projects\b|records\b|faster\b)", lower))
    experience_mentions = bool(re.search(r"\b\d+(?:\.\d+)?\s*\+?\s*(?:years?|months?)\b", lower))

    breakdown = {
        "Contact details": {"earned": int(bool(EMAIL_RE.search(text))) * 5 + int(bool(PHONE_RE.search(text))) * 5, "possible": 10},
        "Required sections": {"earned": sum(sections.values()) * 5, "possible": 20, "details": sections},
        "Skills": {"earned": min(len(skills), 5) * 5, "possible": 25},
        "Experience and projects": {"earned": int(sections["Experience"] or experience_mentions) * 10 + int(sections["Projects"]) * 10, "possible": 20},
        "Length": {"earned": 10 if 250 <= word_count <= 900 else (5 if 150 <= word_count <= 1200 else 0), "possible": 10, "word_count": word_count},
        "Action verbs and measurable results": {"earned": min(len(action_found), 4) * 2 + (7 if metrics else 0), "possible": 15, "action_verbs": sorted(action_found), "has_measurable_result": metrics},
    }
    tips = []
    if not EMAIL_RE.search(text): tips.append("Add a professional email address to your contact details.")
    if not PHONE_RE.search(text): tips.append("Add a phone number so employers can reach you.")
    for name, present in sections.items():
        if not present: tips.append(f"Add a clearly labelled {name.lower()} section.")
    if len(skills) < 5: tips.append(f"List relevant skills that you can demonstrate; only {len(skills)} recognized skills were found.")
    if not (sections["Experience"] or experience_mentions): tips.append("Describe relevant experience and state its duration, including internships or volunteering.")
    elif not experience_mentions: tips.append("State how long you worked in each relevant role, internship, or volunteer position.")
    if not sections["Projects"]: tips.append("Add one or more projects and explain your role and outcome.")
    if breakdown["Length"]["earned"] < 10: tips.append("Aim for a focused resume of roughly 250 to 900 words.")
    if len(action_found) < 4: tips.append("Start achievement bullets with specific action verbs such as built, improved, or delivered.")
    if not metrics: tips.append("Add measurable results where possible, such as percentages, time saved, or users reached.")
    score = sum(item["earned"] for item in breakdown.values())
    info = {
        "email": EMAIL_RE.findall(text)[:1],
        "phone": PHONE_RE.findall(text)[:1],
        "education": _section_excerpt(text, SECTION_PATTERNS["Education"]),
        "experience": _section_excerpt(text, SECTION_PATTERNS["Experience"]),
        "projects": _section_excerpt(text, SECTION_PATTERNS["Projects"]),
        "skill_names": skills,
        "experience_duration": re.findall(r"\b\d+(?:\.\d+)?\s*\+?\s*(?:years?|months?)\b", text, re.I),
    }
    return {"score": min(score, 100), "breakdown": breakdown, "skills": skills, "suggestions": tips, "extracted_info": info}


def _section_excerpt(text, heading_pattern, limit=1000):
    match = re.search(heading_pattern, text, re.I)
    if not match:
        return ""
    following = text[match.end():]
    next_heading = re.search(r"\n\s*(?:education|experience|employment|work history|skills|technical skills|projects|certifications|summary|profile)\s*\n", following, re.I)
    excerpt = following[:next_heading.start()] if next_heading else following
    return excerpt.strip()[:limit]
