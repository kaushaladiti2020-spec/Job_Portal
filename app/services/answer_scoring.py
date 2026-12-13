import re

from .preprocessing import preprocess


def _contains(answer, keyword):
    phrase = re.sub(r"\s+", " ", keyword.strip().lower())
    if not phrase:
        return False
    escaped = re.escape(phrase).replace(r"\ ", r"\s+")
    return re.search(r"(?<![\w])" + escaped + r"(?![\w])", answer.lower()) is not None


def score_answer(answer, model_answer, keywords):
    """Return a feedback estimate: 60% keyword coverage and 40% text similarity."""
    keywords = [item.strip() for item in keywords.split(",") if item.strip()]
    missed = [keyword for keyword in keywords if not _contains(answer, keyword)]
    coverage = (len(keywords) - len(missed)) / len(keywords) if keywords else 0.0
    similarity = 0.0
    if answer.strip() and model_answer.strip():
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
        try:
            vectors = TfidfVectorizer(ngram_range=(1, 2)).fit_transform([
                preprocess(answer), preprocess(model_answer)
            ])
            similarity = float(cosine_similarity(vectors[0:1], vectors[1:2])[0][0])
        except ValueError:
            similarity = 0.0
    score = round((0.60 * coverage + 0.40 * similarity) * 100)
    return {
        "score": score,
        "keyword_coverage": round(coverage * 100),
        "similarity": round(similarity * 100),
        "missed_keywords": missed,
    }
