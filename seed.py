import os
import json
from pathlib import Path

from app import create_app
from app.extensions import db
from app.models import Job, JobSkill, Question, Skill, User
from app.services.skills import static_skill_catalog

app = create_app()

with app.app_context():
    db.create_all()
    job_data = json.loads((Path(__file__).parent / "data" / "jobs.json").read_text(encoding="utf-8"))
    catalog = static_skill_catalog()
    for skill_name, synonyms in catalog.items():
        if Skill.query.filter_by(name=skill_name).first() is None:
            db.session.add(Skill(name=skill_name, synonyms=",".join(synonyms)))
    db.session.flush()
    print(f"Skill catalog ready: {Skill.query.count()} skills")
    for item in job_data:
        job = Job.query.filter_by(title=item["title"], company=item["company"],
                                  location=item["location"]).first()
        if job is None:
            job = Job(title=item["title"], company=item["company"], location=item["location"])
            db.session.add(job)
        job.description = item["description"]
        job.minimum_qualification = item["minimum_qualification"]
        job.minimum_experience = item["minimum_experience"]
        job.is_sample = True
        db.session.flush()
        for skill_name in item["skills"]:
            skill = Skill.query.filter_by(name=skill_name).first()
            if skill is None:
                skill = Skill(name=skill_name, synonyms=",".join(catalog.get(skill_name, [])))
                db.session.add(skill)
                db.session.flush()
            relation = JobSkill.query.filter_by(job_id=job.id, skill_id=skill.id).first()
            if relation is None:
                db.session.add(JobSkill(job_id=job.id, skill_id=skill.id))
    db.session.commit()
    print(f"Sample job catalog ready: {Job.query.filter_by(is_sample=True).count()} listings")

    question_data = json.loads((Path(__file__).parent / "data" / "questions.json").read_text(encoding="utf-8"))
    for item in question_data:
        question = Question.query.filter_by(role=item["role"], question_text=item["question"]).first()
        if question is None:
            question = Question(role=item["role"], question_text=item["question"])
            db.session.add(question)
        question.question_type = item["type"]
        question.difficulty = item["difficulty"]
        question.model_answer = item["model_answer"]
        question.keywords = item["keywords"]
    db.session.commit()
    print(f"Interview question bank ready: {Question.query.count()} questions")

    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    if email and password:
        user = User.query.filter_by(email=email).first()
        if user is None:
            user = User(email=email)
            user.set_password(password)
            db.session.add(user)
        else:
            user.set_password(password)
        user.role = "admin"
        if user.profile is None:
            from app.models import Profile
            user.profile = Profile()
        db.session.commit()
        print(f"Admin account is ready: {email}")
    else:
        print("Tables created. Set ADMIN_EMAIL and ADMIN_PASSWORD in .env to create an admin.")
