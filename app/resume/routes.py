import json
import uuid
from pathlib import Path

from flask import abort, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.utils import secure_filename

from ..extensions import db
from ..models import AnalysisResult, Resume, Skill, UserSkill
from ..services.scoring import analyze_resume
from ..services.ai import AIServiceError, resume_feedback
from ..services.skills import skill_catalog
from . import bp


def _paths():
    root = Path(current_app.instance_path) / "private_resumes"
    pending = root / "pending"
    pending.mkdir(parents=True, exist_ok=True)
    (root / "files").mkdir(parents=True, exist_ok=True)
    return root, pending


def _pending_token(token):
    if not token or len(token) != 32 or any(ch not in "0123456789abcdef" for ch in token):
        abort(404)
    _, pending_dir = _paths()
    metadata_path = pending_dir / f"{token}.json"
    if not metadata_path.is_file():
        abort(404)
    data = json.loads(metadata_path.read_text(encoding="utf-8"))
    if data.get("user_id") != current_user.id:
        abort(404)
    return pending_dir, metadata_path, data


@bp.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    if request.method == "POST":
        uploaded = request.files.get("resume")
        if uploaded is None or not uploaded.filename:
            flash("Choose a PDF or DOCX resume to upload.", "error")
            return render_template("resume/upload.html"), 400
        content = uploaded.stream.read(5 * 1024 * 1024 + 1)
        try:
            from ..services.text_extraction import ResumeFileError, extract_text, validate_resume_file
            extension = validate_resume_file(uploaded.filename, content)
            text = extract_text(content, extension)
        except ImportError as exc:
            current_app.logger.exception("Resume parser dependency is unavailable")
            flash("Resume parsing packages are missing. Install the project requirements and try again.", "error")
            return render_template("resume/upload.html"), 503
        except ResumeFileError as exc:
            flash(str(exc), "error")
            return render_template("resume/upload.html"), 400
        analysis = analyze_resume(text)
        token = uuid.uuid4().hex
        _, pending_dir = _paths()
        (pending_dir / f"{token}.{extension}").write_bytes(content)
        data = {
            "user_id": current_user.id,
            "token": token,
            "extension": extension,
            "original_name": secure_filename(uploaded.filename)[:255] or f"resume.{extension}",
            "text": text,
            "analysis": analysis,
        }
        (pending_dir / f"{token}.json").write_text(json.dumps(data), encoding="utf-8")
        pending_tokens = session.get("pending_resume_tokens", [])
        session["pending_resume_tokens"] = (pending_tokens + [token])[-10:]
        return redirect(url_for("resume.review", token=token))
    return render_template("resume/upload.html")


@bp.route("/review/<token>", methods=["GET", "POST"])
@login_required
def review(token):
    pending_dir, metadata_path, data = _pending_token(token)
    analysis = data["analysis"]
    catalog = skill_catalog()
    if request.method == "POST":
        allowed = set(catalog)
        selected = set(request.form.getlist("skills")) & allowed
        breakdown = dict(analysis["breakdown"])
        breakdown["Skills"] = dict(breakdown["Skills"])
        breakdown["Skills"]["earned"] = min(len(selected), 5) * 5
        adjusted_score = sum(item["earned"] for item in breakdown.values())
        suggestions = [tip for tip in analysis["suggestions"]
                       if not tip.startswith("List relevant skills that you can demonstrate")]
        if len(selected) < 5:
            suggestions.append(f"Confirm at least five relevant skills you can demonstrate; {len(selected)} were saved.")
        ai_feedback = data.get("ai_feedback")
        if ai_feedback and request.form.get("save_ai_feedback") == "yes":
            for strength in ai_feedback.get("strengths", []):
                suggestions.append(f"AI: Strength: {strength}")
            for item in ai_feedback.get("improvements", []):
                suggestions.append(f"AI: Improve: {item}")
            for item in ai_feedback.get("sample_rewrites", []):
                suggestions.append(f"AI: Example rewrite: {item}")
        root, _ = _paths()
        final_name = f"{uuid.uuid4().hex}.{data['extension']}"
        source = pending_dir / f"{token}.{data['extension']}"
        destination = root / "files" / final_name
        source.replace(destination)
        resume = Resume(user_id=current_user.id, original_name=data["original_name"],
                        stored_name=final_name, extracted_text=data["text"])
        breakdown["extracted_info"] = analysis.get("extracted_info", {})
        result = AnalysisResult(resume=resume, score=adjusted_score,
                                breakdown_json=json.dumps(breakdown),
                                detected_skills_json=json.dumps(sorted(selected)),
                                suggestions_json=json.dumps(suggestions))
        db.session.add_all([resume, result])
        try:
            db.session.query(UserSkill).filter_by(user_id=current_user.id, source="resume").delete(synchronize_session=False)
            existing_user_skill_ids = {
                row.skill_id for row in UserSkill.query.filter_by(user_id=current_user.id).all()
            }
            for name in selected:
                skill = Skill.query.filter_by(name=name).first()
                if skill is None:
                    synonyms = ",".join(catalog[name])
                    skill = Skill(name=name, synonyms=synonyms)
                    db.session.add(skill)
                    db.session.flush()
                if skill.id not in existing_user_skill_ids:
                    db.session.add(UserSkill(user_id=current_user.id, skill_id=skill.id, source="resume"))
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            destination.unlink(missing_ok=True)
            current_app.logger.exception("Could not save resume analysis")
            flash("We could not save this analysis. Please try again.", "error")
            return render_template("resume/review.html", data=data, token=token,
                                   analysis=analysis, catalog=catalog, selected=selected), 500
        source.unlink(missing_ok=True)
        metadata_path.unlink(missing_ok=True)
        session["pending_resume_tokens"] = [t for t in session.get("pending_resume_tokens", []) if t != token]
        flash("Resume analysis saved.", "success")
        return redirect(url_for("resume.report", resume_id=resume.id))
    return render_template("resume/review.html", data=data, token=token,
                           analysis=analysis, catalog=catalog, selected=set(analysis["skills"]))


@bp.post("/review/<token>/ai-feedback")
@login_required
def ai_review_feedback(token):
    _, metadata_path, data = _pending_token(token)
    try:
        data["ai_feedback"] = resume_feedback(data["text"])
        metadata_path.write_text(json.dumps(data), encoding="utf-8")
        flash("AI resume feedback is ready. Choose whether to save it with your report.", "success")
    except AIServiceError as exc:
        flash(str(exc), "error")
    return redirect(url_for("resume.review", token=token))


@bp.get("/report/<int:resume_id>")
@login_required
def report(resume_id):
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    result = AnalysisResult.query.filter_by(resume_id=resume.id).order_by(AnalysisResult.created_at.desc()).first_or_404()
    breakdown = json.loads(result.breakdown_json)
    info = breakdown.pop("extracted_info", {})
    suggestions = json.loads(result.suggestions_json)
    ai_suggestions = [item[4:] for item in suggestions if item.startswith("AI: ")]
    rule_suggestions = [item for item in suggestions if not item.startswith("AI: ")]
    return render_template("resume/report.html", resume=resume, result=result,
                           breakdown=breakdown, info=info,
                           skills=json.loads(result.detected_skills_json),
                           suggestions=rule_suggestions, ai_suggestions=ai_suggestions)


@bp.route("/match", methods=["GET", "POST"])
@login_required
def match():
    resumes = Resume.query.filter_by(user_id=current_user.id).order_by(Resume.uploaded_at.desc()).all()
    result = None
    if request.method == "POST":
        description = request.form.get("job_description", "").strip()
        resume = Resume.query.filter_by(id=request.form.get("resume_id", type=int), user_id=current_user.id).first()
        if resume is None:
            flash("Choose one of your saved resumes.", "error")
        elif len(description) < 30:
            flash("Paste a job description with at least 30 characters.", "error")
        elif len(description) > 30000:
            flash("Keep the job description under 30,000 characters.", "error")
        else:
            from ..services.recommender import job_description_match
            result = job_description_match(resume.extracted_text, description)
    return render_template("resume/match.html", resumes=resumes, result=result)
