import json
from urllib.parse import urlparse

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from ..extensions import db
from ..models import AnalysisResult, Job, Resume, SavedJob, UserSkill
from ..services.recommender import recommend_jobs
from ..services.ai import AIServiceError, job_fit_feedback
from . import bp


def _latest_resume_and_skills():
    resume = Resume.query.filter_by(user_id=current_user.id).order_by(Resume.uploaded_at.desc()).first()
    if resume is None:
        return None, set()
    result = AnalysisResult.query.filter_by(resume_id=resume.id).order_by(AnalysisResult.created_at.desc()).first()
    if result is not None:
        skills = set(json.loads(result.detected_skills_json))
    else:
        skills = {link.skill.name for link in UserSkill.query.filter_by(user_id=current_user.id).all()}
    return resume, skills


def _safe_return_target(target, fallback):
    parsed = urlparse(target or "")
    if target.startswith("/") and not target.startswith("//") and not parsed.netloc:
        return target
    return fallback


def _get_job(job_id):
    job = db.session.get(Job, job_id)
    if job is None:
        abort(404)
    return job


@bp.get("/")
@login_required
def index():
    role = request.args.get("role", "").strip()
    location = request.args.get("location", "").strip()
    query = request.args.get("q", "").strip()
    experience_cap = request.args.get("experience", "").strip()

    jobs_query = Job.query
    if role:
        jobs_query = jobs_query.filter(Job.title == role)
    if location:
        jobs_query = jobs_query.filter(Job.location.ilike(f"%{location}%"))
    if query:
        text_filter = f"%{query}%"
        jobs_query = jobs_query.filter(or_(Job.title.ilike(text_filter), Job.company.ilike(text_filter), Job.description.ilike(text_filter)))
    if experience_cap:
        try:
            jobs_query = jobs_query.filter(Job.minimum_experience <= float(experience_cap))
        except ValueError:
            experience_cap = ""
    candidate_jobs = jobs_query.order_by(Job.title, Job.company).all()
    resume, skills = _latest_resume_and_skills()
    recommendations = []
    if resume is not None:
        recommendations = recommend_jobs(
            resume.extracted_text, skills, current_user.profile.qualification,
            current_user.profile.experience_years, candidate_jobs, limit=10,
        )
    roles = [row[0] for row in db.session.query(Job.title).distinct().order_by(Job.title).all()]
    locations = [row[0] for row in db.session.query(Job.location).distinct().order_by(Job.location).all()]
    saved_ids = {row.job_id for row in SavedJob.query.filter_by(user_id=current_user.id).all()}
    return render_template("jobs/index.html", recommendations=recommendations,
                           roles=roles, locations=locations, saved_ids=saved_ids,
                           resume=resume, filters={"role": role, "location": location,
                                                  "q": query, "experience": experience_cap})


@bp.get("/<int:job_id>")
@login_required
def detail(job_id):
    job = _get_job(job_id)
    resume, skills = _latest_resume_and_skills()
    match = None
    if resume is not None:
        match = recommend_jobs(resume.extracted_text, skills,
                               current_user.profile.qualification,
                               current_user.profile.experience_years, [job], limit=1)
        match = match[0] if match else None
    saved = SavedJob.query.filter_by(user_id=current_user.id, job_id=job.id).first() is not None
    return render_template("jobs/detail.html", job=job, match=match, saved=saved)


@bp.post("/<int:job_id>/ai-fit")
@login_required
def ai_fit(job_id):
    job = _get_job(job_id)
    resume, skills = _latest_resume_and_skills()
    if resume is None:
        flash("Upload and save a resume before requesting an AI role-fit explanation.", "error")
        return redirect(url_for("jobs.detail", job_id=job.id))
    required = sorted(link.skill.name for link in job.job_skills)
    try:
        feedback = job_fit_feedback(resume.extracted_text, sorted(skills), job.title,
                                    job.description, required)
    except AIServiceError as exc:
        flash(str(exc), "error")
        return redirect(url_for("jobs.detail", job_id=job.id))
    return render_template("jobs/ai_fit.html", job=job, feedback=feedback)


@bp.post("/<int:job_id>/save")
@login_required
def save(job_id):
    job = _get_job(job_id)
    saved = SavedJob.query.filter_by(user_id=current_user.id, job_id=job.id).first()
    if saved is None:
        db.session.add(SavedJob(user_id=current_user.id, job_id=job.id))
        db.session.commit()
        flash("Job saved to your list.", "success")
    else:
        flash("This job is already in your saved list.", "info")
    fallback = url_for("jobs.detail", job_id=job.id)
    return redirect(_safe_return_target(request.form.get("return_to", ""), fallback))


@bp.post("/<int:job_id>/unsave")
@login_required
def unsave(job_id):
    job = _get_job(job_id)
    saved = SavedJob.query.filter_by(user_id=current_user.id, job_id=job.id).first()
    if saved is not None:
        db.session.delete(saved)
        db.session.commit()
        flash("Job removed from your saved list.", "success")
    fallback = url_for("jobs.detail", job_id=job.id)
    return redirect(_safe_return_target(request.form.get("return_to", ""), fallback))


@bp.get("/saved")
@login_required
def saved():
    saved_jobs = (SavedJob.query.filter_by(user_id=current_user.id)
                  .order_by(SavedJob.saved_at.desc()).all())
    return render_template("jobs/saved.html", saved_jobs=saved_jobs)
