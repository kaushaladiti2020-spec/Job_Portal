import json

from flask import render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from ..extensions import db
from ..models import AnalysisResult, Job, PracticeAttempt, Resume, SavedJob
from ..services.recommender import recommend_jobs
from . import bp


@bp.route("/")
@login_required
def index():
    resume = (Resume.query.filter_by(user_id=current_user.id)
              .order_by(Resume.uploaded_at.desc()).first())
    latest_result = None
    recommendations = []
    score_history = []
    if resume is not None:
        latest_result = (AnalysisResult.query.filter_by(resume_id=resume.id)
                         .order_by(AnalysisResult.created_at.desc()).first())
        history = (AnalysisResult.query.join(Resume)
                   .filter(Resume.user_id == current_user.id)
                   .order_by(AnalysisResult.created_at.desc())
                   .limit(10).all())
        history.reverse()
        count = len(history)
        for index, result in enumerate(history):
            x = 28 if count == 1 else 28 + index * (744 / (count - 1))
            y = 185 - result.score * 1.55
            score_history.append({
                "x": round(x, 1), "y": round(y, 1), "score": result.score,
                "date": result.created_at.strftime("%b %d"),
                "resume_id": result.resume_id,
            })
        if latest_result is not None:
            selected_skills = set(json.loads(latest_result.detected_skills_json))
            recommendations = recommend_jobs(
                resume.extracted_text, selected_skills,
                current_user.profile.qualification,
                current_user.profile.experience_years,
                Job.query.order_by(Job.id).all(), limit=3,
            )

    saved_jobs = (SavedJob.query.filter_by(user_id=current_user.id)
                  .order_by(SavedJob.saved_at.desc()).limit(5).all())
    saved_job_count = SavedJob.query.filter_by(user_id=current_user.id).count()
    attempts = (PracticeAttempt.query.filter_by(user_id=current_user.id)
                .order_by(PracticeAttempt.created_at.desc()).limit(5).all())
    attempt_count = PracticeAttempt.query.filter_by(user_id=current_user.id).count()
    average_practice_score = db.session.query(func.avg(PracticeAttempt.score)).filter_by(user_id=current_user.id).scalar()

    next_steps = []
    if resume is None:
        next_steps.append({"title": "Upload a resume", "description": "Get a score breakdown and confirm your skills.", "url": url_for("resume.upload")})
    elif latest_result is None:
        next_steps.append({"title": "Run resume analysis", "description": "Save an analysis to see your score and role matches.", "url": url_for("resume.upload")})
    elif latest_result and latest_result.score < 80:
        next_steps.append({"title": "Review resume suggestions", "description": "Use the latest report to choose a few improvements.", "url": url_for("resume.report", resume_id=latest_result.resume_id)})
    if not saved_jobs:
        next_steps.append({"title": "Explore matching jobs", "description": "Browse eligible sample roles and save useful examples.", "url": url_for("jobs.index")})
    if attempt_count == 0:
        next_steps.append({"title": "Practice an interview answer", "description": "Choose a role and try one question from the bank.", "url": url_for("interview.index")})
    if not next_steps:
        next_steps.append({"title": "Keep your momentum", "description": "Review a saved role or practice another answer.", "url": url_for("jobs.index")})

    return render_template(
        "dashboard/index.html", resume=resume, latest_result=latest_result,
        score_history=score_history, score_points=" ".join(
            f"{point['x']},{point['y']}" for point in score_history
        ), recommendations=recommendations, saved_jobs=saved_jobs,
        saved_job_count=saved_job_count,
        attempts=attempts, attempt_count=attempt_count,
        average_practice_score=round(average_practice_score or 0),
        next_steps=next_steps,
    )
