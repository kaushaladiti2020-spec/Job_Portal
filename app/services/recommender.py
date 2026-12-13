from .skills import extract_skills
from .preprocessing import preprocess


def _tfidf_cosine(left_text, right_text):
    if not left_text.strip() or not right_text.strip():
        return 0.0
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    try:
        matrix = TfidfVectorizer(ngram_range=(1, 2)).fit_transform([
            preprocess(left_text), preprocess(right_text)
        ])
        return float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0])
    except ValueError:
        return 0.0


def job_description_match(resume_text, job_description):
    resume_skills = set(extract_skills(resume_text))
    required_skills = set(extract_skills(job_description))
    if not resume_text.strip() or not job_description.strip():
        similarity = 0.0
    else:
        similarity = _tfidf_cosine(resume_text, job_description)
    matched = sorted(resume_skills & required_skills)
    missing = sorted(required_skills - resume_skills)
    return {"percentage": round(similarity * 100), "matched_skills": matched, "missing_skills": missing}


def qualification_rank(value):
    """Map common Indian qualification names to simple comparable levels."""
    text = (value or "").strip().lower()
    if not text or "any" in text or "no formal" in text:
        return 0
    if any(term in text for term in ("doctor", "ph.d", "phd")):
        return 6
    if any(term in text for term in ("master", "mca", "m.sc", "msc", "m.tech", "mtech", "mba", "m.com", "mcom")):
        return 5
    if any(term in text for term in ("bachelor", "bca", "b.sc", "bsc", "b.tech", "btech", "b.e", "be ", "b.com", "bcom", "ba ")):
        return 4
    if "diploma" in text or "iti" in text:
        return 3
    if any(term in text for term in ("12th", "higher secondary", "high school", "senior secondary")):
        return 2
    if "10th" in text or "secondary school" in text:
        return 1
    return 0


def recommend_jobs(resume_text, user_skills, qualification, experience_years, jobs, limit=10):
    """Filter eligible jobs, then rank at 60% skill overlap and 40% text similarity."""
    user_skills = set(user_skills)
    user_level = qualification_rank(qualification)
    ranked = []
    for job in jobs:
        if experience_years < (job.minimum_experience or 0):
            continue
        minimum_level = qualification_rank(job.minimum_qualification)
        if minimum_level and user_level < minimum_level:
            continue

        required = {link.skill.name for link in job.job_skills}
        matched = sorted(user_skills & required)
        missing = sorted(required - user_skills)
        overlap = len(matched) / len(required) if required else 0.0
        job_text = f"{job.title}. {job.description}. Required skills: {' '.join(sorted(required))}."
        text_similarity = _tfidf_cosine(resume_text, job_text)
        score = round((0.60 * overlap + 0.40 * text_similarity) * 100)
        if required:
            reason = f"Your skills match {len(matched)} of {len(required)} listed skills; resume text similarity is {round(text_similarity * 100)}%."
        else:
            reason = f"Resume text similarity is {round(text_similarity * 100)}%; no required skills are listed for this sample job."
        ranked.append({
            "job": job,
            "score": score,
            "skill_overlap": round(overlap * 100),
            "text_similarity": round(text_similarity * 100),
            "matched_skills": matched,
            "missing_skills": missing,
            "reason": reason,
        })
    ranked.sort(key=lambda item: (-item["score"], item["job"].title.casefold(), item["job"].company.casefold(), item["job"].id or 0))
    return ranked[:limit]
