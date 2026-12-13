from datetime import datetime, timedelta

from app.extensions import db
from app.models import (AnalysisResult, Job, JobSkill, PracticeAttempt, Question,
                        Resume, SavedJob, Skill, User)
from app.services.skills import extract_skills


def register(client, email):
    return client.post("/auth/register", data={
        "email": email, "password": "safe-password-123",
        "confirm_password": "safe-password-123",
    }, follow_redirects=True)


def make_admin(app, client):
    register(client, "administrator@example.com")
    with app.app_context():
        user = User.query.filter_by(email="administrator@example.com").one()
        user.role = "admin"
        db.session.commit()


def test_dashboard_shows_live_scores_recommendations_and_progress(app, client):
    register(client, "dashboard@example.com")
    with app.app_context():
        user = User.query.filter_by(email="dashboard@example.com").one()
        user.profile.qualification = "BCA"
        user.profile.experience_years = 1
        python = Skill(name="Python", synonyms="python3")
        flask = Skill(name="Flask", synonyms="flask framework")
        job = Job(title="Python Developer", company="Dashboard Sample", location="Remote",
                  description="Build Python Flask APIs, test services, and support software users.",
                  minimum_qualification="Bachelor's degree", minimum_experience=1, is_sample=True)
        question = Question(role="Python Developer", question_text="How do you test a Flask API?",
                            question_type="Technical", difficulty="Easy",
                            model_answer="Test API inputs and responses.", keywords="Python, Flask, API")
        db.session.add_all([python, flask, job, question])
        db.session.flush()
        db.session.add_all([JobSkill(job_id=job.id, skill_id=python.id),
                            JobSkill(job_id=job.id, skill_id=flask.id)])
        resume = Resume(user_id=user.id, original_name="dashboard.docx",
                        stored_name="dashboard-test.docx", extracted_text="Python Flask API developer builds tested services")
        db.session.add(resume)
        db.session.flush()
        db.session.add(AnalysisResult(
            resume_id=resume.id, score=65, detected_skills_json='["Python", "Flask"]',
            created_at=datetime.utcnow() - timedelta(days=2),
        ))
        db.session.add(AnalysisResult(
            resume_id=resume.id, score=84, detected_skills_json='["Python", "Flask"]',
            created_at=datetime.utcnow(),
        ))
        db.session.add(SavedJob(user_id=user.id, job_id=job.id))
        db.session.add(PracticeAttempt(user_id=user.id, question_id=question.id,
                                       answer="I test the Flask API request and response.", score=76,
                                       missed_points="[]"))
        db.session.commit()

    response = client.get("/dashboard/")
    assert response.status_code == 200
    assert b"84" in response.data
    assert b"score-chart" in response.data
    assert b"chart-line" in response.data
    assert b"Dashboard Sample" in response.data
    assert b"Practice progress" in response.data
    assert b"Next steps" in response.data


def test_admin_routes_block_normal_users(client):
    assert client.get("/admin").status_code == 302
    register(client, "regular-admin-check@example.com")
    assert client.get("/admin").status_code == 403
    assert client.get("/admin/jobs").status_code == 403
    assert client.get("/admin/questions").status_code == 403
    assert client.get("/admin/skills").status_code == 403


def test_admin_can_create_edit_and_delete_jobs_questions_and_skills(app):
    client = app.test_client()
    make_admin(app, client)
    assert client.get("/admin").status_code == 200

    response = client.post("/admin/skills", data={"name": "Kubernetes", "synonyms": "k8s, kube"})
    assert response.status_code == 302
    with app.app_context():
        skill = Skill.query.filter_by(name="Kubernetes").one()
        skill_id = skill.id
        assert "Kubernetes" in extract_skills("Kubernetes operations")
    assert client.get(f"/admin/skills/{skill_id}/edit").status_code == 200
    client.post(f"/admin/skills/{skill_id}/edit", data={"name": "Kubernetes", "synonyms": "k8s"})
    with app.app_context():
        assert "Kubernetes" in extract_skills("k8s operations")

    response = client.post("/admin/jobs", data={
        "title": "Cloud Support Engineer", "company": "Admin Studio", "location": "Remote",
        "description": "Support sample services and improve cloud operations.",
        "minimum_qualification": "Bachelor's degree", "minimum_experience": "1",
        "skill_ids": [str(skill_id)], "is_sample": "on",
    })
    assert response.status_code == 302
    with app.app_context():
        job = Job.query.filter_by(company="Admin Studio").one()
        job_id = job.id
    assert client.get(f"/admin/jobs/{job_id}/edit").status_code == 200
    client.post(f"/admin/jobs/{job_id}/edit", data={
        "title": "Cloud Support Specialist", "company": "Admin Studio", "location": "Chennai",
        "description": "Updated job description.", "minimum_qualification": "Diploma",
        "minimum_experience": "0", "skill_ids": [str(skill_id)], "is_sample": "on",
    })
    with app.app_context():
        assert db.session.get(Job, job_id).title == "Cloud Support Specialist"

    response = client.post("/admin/questions", data={
        "role": "Network Support", "question_type": "Technical", "difficulty": "Medium",
        "question_text": "How do you check DNS resolution?",
        "model_answer": "Check the resolver, query the DNS record, and compare results.",
        "keywords": "DNS, resolver, record",
    })
    assert response.status_code == 302
    with app.app_context():
        question = Question.query.filter_by(question_text="How do you check DNS resolution?").one()
        question_id = question.id
        admin_id = User.query.filter_by(email="administrator@example.com").one().id
    assert client.get(f"/admin/questions/{question_id}/edit").status_code == 200
    client.post(f"/admin/questions/{question_id}/edit", data={
        "role": "Network Support", "question_type": "HR", "difficulty": "Easy",
        "question_text": "How do you document a network issue?",
        "model_answer": "Record the symptom, checks, and resolution.",
        "keywords": "documentation, symptom, resolution",
    })
    with app.app_context():
        assert db.session.get(Question, question_id).question_type == "HR"

    with app.app_context():
        db.session.add(PracticeAttempt(user_id=admin_id, question_id=question_id,
                                       answer="I check the resolver and verify the DNS record.",
                                       score=70, missed_points="[]"))
        db.session.commit()
    client.post(f"/admin/questions/{question_id}/delete")
    client.post(f"/admin/skills/{skill_id}/delete")
    with app.app_context():
        assert db.session.get(Job, job_id) is not None
        assert JobSkill.query.filter_by(job_id=job_id, skill_id=skill_id).count() == 0
        assert db.session.get(Question, question_id) is None
        saved_attempt = PracticeAttempt.query.one()
        assert saved_attempt.question_id is None
        assert saved_attempt.answer.startswith("I check the resolver")
        assert db.session.get(Skill, skill_id) is None
        assert "Kubernetes" not in extract_skills("Kubernetes operations")
    client.post(f"/admin/jobs/{job_id}/delete")
    with app.app_context():
        assert db.session.get(Job, job_id) is None
