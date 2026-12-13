import json

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import AnalysisResult, PracticeAttempt, Question, Resume, UserSkill
from ..services.answer_scoring import score_answer
from ..services.ai import AIServiceError, generate_questions, interview_feedback
from . import bp

ROLES = ["Web Developer", "Python Developer", "Java Developer", "Data Analyst",
         "Software Tester", "UI/UX Designer", "Database Administrator", "Network Support"]
DIFFICULTY_ORDER = {"Easy": 0, "Medium": 1, "Hard": 2}


def _user_skills():
    latest_resume = (Resume.query.filter_by(user_id=current_user.id)
                     .order_by(Resume.uploaded_at.desc()).first())
    if latest_resume is not None:
        result = (AnalysisResult.query.filter_by(resume_id=latest_resume.id)
                  .order_by(AnalysisResult.created_at.desc()).first())
        if result is not None:
            return set(json.loads(result.detected_skills_json))
    return {row.skill.name for row in UserSkill.query.filter_by(user_id=current_user.id).all()}


@bp.get("/")
@login_required
def index():
    requested_role = request.args.get("role", "").strip()
    role = requested_role if requested_role in ROLES else None
    if role is None and current_user.profile.preferred_role in ROLES:
        role = current_user.profile.preferred_role
    role = role or ROLES[0]
    question_type = request.args.get("type", "").strip()
    difficulty = request.args.get("difficulty", "").strip()
    query = Question.query.filter_by(role=role)
    if question_type in {"Technical", "HR"}:
        query = query.filter_by(question_type=question_type)
    if difficulty in DIFFICULTY_ORDER:
        query = query.filter_by(difficulty=difficulty)

    skills = {skill.casefold() for skill in _user_skills()}
    questions = query.all()
    cards = []
    for question in questions:
        keywords = [part.strip() for part in question.keywords.split(",") if part.strip()]
        matched_skills = sorted({word for word in keywords if word.casefold() in skills})
        cards.append({"question": question, "matched_skills": matched_skills})
    cards.sort(key=lambda card: (-len(card["matched_skills"]),
                                 DIFFICULTY_ORDER.get(card["question"].difficulty, 9),
                                 card["question"].question_type != "Technical",
                                 card["question"].id))
    return render_template("interview/index.html", roles=ROLES, role=role,
                           question_type=question_type, difficulty=difficulty,
                           cards=cards, has_skills=bool(skills))


@bp.route("/practice/<int:question_id>", methods=["GET", "POST"])
@login_required
def practice(question_id):
    question = db.session.get(Question, question_id)
    if question is None:
        abort(404)
    if request.method == "POST":
        answer = request.form.get("answer", "").strip()
        if len(answer) < 20:
            flash("Write at least 20 characters so the practice feedback has something to review.", "error")
            return render_template("interview/practice.html", question=question), 400
        if len(answer) > 8000:
            flash("Keep your answer under 8,000 characters.", "error")
            return render_template("interview/practice.html", question=question), 400
        feedback = score_answer(answer, question.model_answer, question.keywords)
        ai_review = None
        if request.form.get("ai_feedback") == "yes":
            try:
                ai_review = interview_feedback(question.question_text, answer,
                                               question.model_answer, question.keywords)
                flash("AI coaching was generated and saved with this practice attempt.", "success")
            except AIServiceError as exc:
                flash(f"AI coaching was unavailable; your regular feedback is ready. {exc}", "error")
        attempt = PracticeAttempt(
            user_id=current_user.id,
            question_id=question.id,
            answer=answer,
            score=feedback["score"],
            missed_points=json.dumps({
                "keywords": feedback["missed_keywords"],
                "keyword_coverage": feedback["keyword_coverage"],
                "similarity": feedback["similarity"],
                "ai_feedback": ai_review,
            }),
        )
        db.session.add(attempt)
        db.session.commit()
        return redirect(url_for("interview.result", attempt_id=attempt.id))
    return render_template("interview/practice.html", question=question)


@bp.post("/generate")
@login_required
def generate():
    role = request.form.get("role", "").strip()
    if role not in ROLES:
        abort(400)
    try:
        questions = generate_questions(role, sorted(_user_skills()))
    except AIServiceError as exc:
        flash(str(exc), "error")
        return redirect(url_for("interview.index", role=role))
    return render_template("interview/generated.html", role=role, questions=questions)


@bp.post("/practice-generated")
@login_required
def practice_generated():
    role = request.form.get("role", "").strip()
    question = request.form.get("question", "").strip()
    answer = request.form.get("answer", "").strip()
    model_answer = request.form.get("model_answer", "").strip()
    keywords = request.form.get("keywords", "").strip()
    if role not in ROLES or not question or len(question) > 500 or len(answer) < 20 or len(answer) > 8000:
        flash("Add a complete answer under 8,000 characters to practice this generated question.", "error")
        return redirect(url_for("interview.index", role=role if role in ROLES else ROLES[0]))
    try:
        ai_review = interview_feedback(question, answer, model_answer, keywords)
    except AIServiceError as exc:
        flash(str(exc), "error")
        return redirect(url_for("interview.index", role=role))
    return render_template("interview/generated_feedback.html", role=role, question=question,
                           ai_review=ai_review)


@bp.get("/result/<int:attempt_id>")
@login_required
def result(attempt_id):
    attempt = PracticeAttempt.query.filter_by(id=attempt_id, user_id=current_user.id).first_or_404()
    saved_feedback = json.loads(attempt.missed_points or "[]")
    if isinstance(saved_feedback, list):
        missed, keyword_coverage, similarity = saved_feedback, 0, 0
    else:
        missed = saved_feedback.get("keywords", [])
        keyword_coverage = saved_feedback.get("keyword_coverage", 0)
        similarity = saved_feedback.get("similarity", 0)
    ai_review = saved_feedback.get("ai_feedback") if isinstance(saved_feedback, dict) else None
    return render_template("interview/result.html", attempt=attempt,
                           question=attempt.question, missed=missed,
                           keyword_coverage=keyword_coverage, similarity=similarity,
                           ai_review=ai_review)


@bp.get("/history")
@login_required
def history():
    attempts = (PracticeAttempt.query.filter_by(user_id=current_user.id)
                .order_by(PracticeAttempt.created_at.desc()).limit(50).all())
    return render_template("interview/history.html", attempts=attempts)
