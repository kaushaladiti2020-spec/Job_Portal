from flask import flash, redirect, render_template, request, url_for

from ..extensions import db
from ..interview.routes import ROLES
from ..models import Job, JobSkill, Question, Skill
from . import admin_required, bp

QUESTION_TYPES = ["Technical", "HR"]
DIFFICULTIES = ["Easy", "Medium", "Hard"]


def _selected_skills():
    ids = {int(value) for value in request.form.getlist("skill_ids") if value.isdigit()}
    return Skill.query.filter(Skill.id.in_(ids)).all() if ids else []


def _read_job_form(job):
    job.title = request.form.get("title", "").strip()[:160]
    job.company = request.form.get("company", "").strip()[:160]
    job.location = request.form.get("location", "").strip()[:160]
    job.description = request.form.get("description", "").strip()
    job.minimum_qualification = request.form.get("minimum_qualification", "").strip()[:120]
    job.is_sample = request.form.get("is_sample") == "on"
    try:
        job.minimum_experience = float(request.form.get("minimum_experience", "0"))
        if not 0 <= job.minimum_experience <= 80:
            raise ValueError
    except ValueError:
        return "Minimum experience must be between 0 and 80 years."
    if not all((job.title, job.company, job.location, job.description)):
        return "Title, company, location, and description are required."
    return None


def _set_job_skills(job, skills):
    selected = {skill.id: skill for skill in skills}
    current = {link.skill_id: link for link in job.job_skills}
    for skill_id, link in current.items():
        if skill_id not in selected:
            job.job_skills.remove(link)
    for skill in skills:
        if skill.id not in current:
            job.job_skills.append(JobSkill(skill=skill))


@bp.route("/", methods=["GET"], strict_slashes=False)
@admin_required
def index():
    return render_template("admin/index.html",
                           job_count=Job.query.count(),
                           question_count=Question.query.count(),
                           skill_count=Skill.query.count())


@bp.route("/jobs", methods=["GET", "POST"])
@admin_required
def jobs():
    if request.method == "POST":
        job = Job()
        error = _read_job_form(job)
        if error:
            flash(error, "error")
            return redirect(url_for("admin.jobs"))
        db.session.add(job)
        db.session.flush()
        _set_job_skills(job, _selected_skills())
        db.session.commit()
        flash("Job added.", "success")
        return redirect(url_for("admin.jobs"))
    return render_template("admin/jobs.html", jobs=Job.query.order_by(Job.title, Job.company).all(),
                           skills=Skill.query.order_by(Skill.name).all())


@bp.route("/jobs/<int:job_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_job(job_id):
    job = db.session.get(Job, job_id)
    if job is None:
        return render_template("error.html", code=404, message="We could not find that job."), 404
    if request.method == "POST":
        error = _read_job_form(job)
        if error:
            flash(error, "error")
            return render_template("admin/job_edit.html", job=job,
                                   skills=Skill.query.order_by(Skill.name).all()), 400
        _set_job_skills(job, _selected_skills())
        db.session.commit()
        flash("Job updated.", "success")
        return redirect(url_for("admin.jobs"))
    return render_template("admin/job_edit.html", job=job,
                           skills=Skill.query.order_by(Skill.name).all())


@bp.post("/jobs/<int:job_id>/delete")
@admin_required
def delete_job(job_id):
    job = db.session.get(Job, job_id)
    if job is None:
        return render_template("error.html", code=404, message="We could not find that job."), 404
    db.session.delete(job)
    db.session.commit()
    flash("Job deleted.", "success")
    return redirect(url_for("admin.jobs"))


@bp.route("/questions", methods=["GET", "POST"])
@admin_required
def questions():
    if request.method == "POST":
        role = request.form.get("role", "")
        question_type = request.form.get("question_type", "")
        difficulty = request.form.get("difficulty", "")
        question_text = request.form.get("question_text", "").strip()
        model_answer = request.form.get("model_answer", "").strip()
        keywords = request.form.get("keywords", "").strip()
        if role not in ROLES or question_type not in QUESTION_TYPES or difficulty not in DIFFICULTIES or not all((question_text, model_answer, keywords)):
            flash("Choose a valid role, type, and difficulty, then complete all question fields.", "error")
        else:
            db.session.add(Question(role=role, question_type=question_type, difficulty=difficulty,
                                    question_text=question_text, model_answer=model_answer, keywords=keywords))
            db.session.commit()
            flash("Question added.", "success")
        return redirect(url_for("admin.questions"))
    return render_template("admin/questions.html", questions=Question.query.order_by(Question.role, Question.question_type).all(),
                           roles=ROLES, question_types=QUESTION_TYPES, difficulties=DIFFICULTIES)


@bp.route("/questions/<int:question_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_question(question_id):
    question = db.session.get(Question, question_id)
    if question is None:
        return render_template("error.html", code=404, message="We could not find that question."), 404
    if request.method == "POST":
        role = request.form.get("role", "")
        question_type = request.form.get("question_type", "")
        difficulty = request.form.get("difficulty", "")
        question_text = request.form.get("question_text", "").strip()
        model_answer = request.form.get("model_answer", "").strip()
        keywords = request.form.get("keywords", "").strip()
        if role not in ROLES or question_type not in QUESTION_TYPES or difficulty not in DIFFICULTIES or not all((question_text, model_answer, keywords)):
            flash("Choose a valid role, type, and difficulty, then complete all question fields.", "error")
            return render_template("admin/question_edit.html", question=question, roles=ROLES,
                                   question_types=QUESTION_TYPES, difficulties=DIFFICULTIES), 400
        question.role, question.question_type, question.difficulty = role, question_type, difficulty
        question.question_text, question.model_answer, question.keywords = question_text, model_answer, keywords
        db.session.commit()
        flash("Question updated.", "success")
        return redirect(url_for("admin.questions"))
    return render_template("admin/question_edit.html", question=question, roles=ROLES,
                           question_types=QUESTION_TYPES, difficulties=DIFFICULTIES)


@bp.post("/questions/<int:question_id>/delete")
@admin_required
def delete_question(question_id):
    question = db.session.get(Question, question_id)
    if question is None:
        return render_template("error.html", code=404, message="We could not find that question."), 404
    db.session.delete(question)
    db.session.commit()
    flash("Question deleted.", "success")
    return redirect(url_for("admin.questions"))


@bp.route("/skills", methods=["GET", "POST"])
@admin_required
def skills():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        synonyms = request.form.get("synonyms", "").strip()
        duplicate = Skill.query.filter(db.func.lower(Skill.name) == name.casefold()).first() if name else None
        if not name:
            flash("Enter a skill name.", "error")
        elif duplicate:
            flash("That skill already exists.", "error")
        else:
            db.session.add(Skill(name=name[:100], synonyms=synonyms))
            db.session.commit()
            flash("Skill added.", "success")
        return redirect(url_for("admin.skills"))
    return render_template("admin/skills.html", skills=Skill.query.order_by(Skill.name).all())


@bp.route("/skills/<int:skill_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_skill(skill_id):
    skill = db.session.get(Skill, skill_id)
    if skill is None:
        return render_template("error.html", code=404, message="We could not find that skill."), 404
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        synonyms = request.form.get("synonyms", "").strip()
        duplicate = Skill.query.filter(db.func.lower(Skill.name) == name.casefold(), Skill.id != skill.id).first() if name else None
        if not name or duplicate:
            flash("Enter a unique skill name.", "error")
            return render_template("admin/skill_edit.html", skill=skill), 400
        skill.name, skill.synonyms = name[:100], synonyms
        db.session.commit()
        flash("Skill updated.", "success")
        return redirect(url_for("admin.skills"))
    return render_template("admin/skill_edit.html", skill=skill)


@bp.post("/skills/<int:skill_id>/delete")
@admin_required
def delete_skill(skill_id):
    skill = db.session.get(Skill, skill_id)
    if skill is None:
        return render_template("error.html", code=404, message="We could not find that skill."), 404
    db.session.delete(skill)
    db.session.commit()
    flash("Skill and its job/resume links deleted.", "success")
    return redirect(url_for("admin.skills"))
