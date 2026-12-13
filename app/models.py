from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    profile = db.relationship("Profile", back_populates="user", uselist=False,
                               cascade="all, delete-orphan")
    resumes = db.relationship("Resume", back_populates="user", cascade="all, delete-orphan")
    attempts = db.relationship("PracticeAttempt", back_populates="user", cascade="all, delete-orphan")
    saved_jobs = db.relationship("SavedJob", back_populates="user", cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Profile(db.Model):
    __tablename__ = "profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name = db.Column(db.String(120), nullable=False, default="")
    qualification = db.Column(db.String(120), nullable=False, default="")
    experience_years = db.Column(db.Float, nullable=False, default=0)
    interests = db.Column(db.Text, nullable=False, default="")
    preferred_role = db.Column(db.String(120), nullable=False, default="")
    user = db.relationship("User", back_populates="profile")


class Resume(db.Model):
    __tablename__ = "resumes"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_name = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False, unique=True)
    extracted_text = db.Column(db.Text, nullable=False, default="")
    uploaded_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    user = db.relationship("User", back_populates="resumes")
    analysis_results = db.relationship("AnalysisResult", back_populates="resume", cascade="all, delete-orphan")


class AnalysisResult(db.Model):
    __tablename__ = "analysis_results"
    id = db.Column(db.Integer, primary_key=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True)
    score = db.Column(db.Integer, nullable=False)
    breakdown_json = db.Column(db.Text, nullable=False, default="{}")
    detected_skills_json = db.Column(db.Text, nullable=False, default="[]")
    suggestions_json = db.Column(db.Text, nullable=False, default="[]")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    resume = db.relationship("Resume", back_populates="analysis_results")


class Skill(db.Model):
    __tablename__ = "skills"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    synonyms = db.Column(db.Text, nullable=False, default="")
    user_skills = db.relationship("UserSkill", back_populates="skill", cascade="all, delete-orphan")
    job_skills = db.relationship("JobSkill", back_populates="skill", cascade="all, delete-orphan")


class UserSkill(db.Model):
    __tablename__ = "user_skills"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)
    source = db.Column(db.String(30), nullable=False, default="resume")
    skill = db.relationship("Skill", back_populates="user_skills")
    __table_args__ = (db.UniqueConstraint("user_id", "skill_id", name="uq_user_skill"),)


class Job(db.Model):
    __tablename__ = "jobs"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False, index=True)
    company = db.Column(db.String(160), nullable=False)
    location = db.Column(db.String(160), nullable=False, default="Remote")
    description = db.Column(db.Text, nullable=False)
    minimum_qualification = db.Column(db.String(120), nullable=False, default="")
    minimum_experience = db.Column(db.Float, nullable=False, default=0)
    is_sample = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    job_skills = db.relationship("JobSkill", back_populates="job", cascade="all, delete-orphan")
    saved_by = db.relationship("SavedJob", back_populates="job", cascade="all, delete-orphan")


class JobSkill(db.Model):
    __tablename__ = "job_skills"
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)
    job = db.relationship("Job", back_populates="job_skills")
    skill = db.relationship("Skill", back_populates="job_skills")
    __table_args__ = (db.UniqueConstraint("job_id", "skill_id", name="uq_job_skill"),)


class Question(db.Model):
    __tablename__ = "questions"
    id = db.Column(db.Integer, primary_key=True)
    role = db.Column(db.String(120), nullable=False, index=True)
    question_text = db.Column(db.Text, nullable=False)
    question_type = db.Column(db.String(20), nullable=False)
    difficulty = db.Column(db.String(20), nullable=False)
    model_answer = db.Column(db.Text, nullable=False)
    keywords = db.Column(db.Text, nullable=False, default="")
    attempts = db.relationship("PracticeAttempt", back_populates="question")


class PracticeAttempt(db.Model):
    __tablename__ = "practice_attempts"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id", ondelete="SET NULL"))
    answer = db.Column(db.Text, nullable=False)
    score = db.Column(db.Float, nullable=False)
    missed_points = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    user = db.relationship("User", back_populates="attempts")
    question = db.relationship("Question", back_populates="attempts")


class SavedJob(db.Model):
    __tablename__ = "saved_jobs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    saved_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    user = db.relationship("User", back_populates="saved_jobs")
    job = db.relationship("Job", back_populates="saved_by")
    __table_args__ = (db.UniqueConstraint("user_id", "job_id", name="uq_saved_job"),)
