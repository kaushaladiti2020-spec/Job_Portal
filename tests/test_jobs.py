from types import SimpleNamespace

from app.extensions import db
from app.models import AnalysisResult, Job, JobSkill, Profile, Resume, SavedJob, Skill, User
from app.services.recommender import _tfidf_cosine, recommend_jobs


def sample_job(job_id, title, skills, qualification="Any qualification", years=0, description=""):
    links = [SimpleNamespace(skill=SimpleNamespace(name=name)) for name in skills]
    return SimpleNamespace(id=job_id, title=title, description=description,
                           minimum_experience=years, minimum_qualification=qualification,
                           job_skills=links, company=f"Sample Co {job_id}")


def test_recommendations_use_60_40_and_filter_qualification_and_experience():
    resume = "Python Flask SQL developer builds web API services and writes tests"
    good = sample_job(1, "Python Developer", ["Python", "Flask"], "Bachelor's degree", 1,
                      "Build Python Flask web API services and write tests")
    less_relevant = sample_job(2, "Database Administrator", ["SQL"], "Diploma", 1,
                               "Maintain database backups and tune relational queries")
    too_senior = sample_job(3, "Senior Python Developer", ["Python"], "Bachelor's degree", 3,
                            "Develop Python services")
    too_qualified = sample_job(4, "Data Scientist", ["Python"], "Master's degree", 1,
                               "Analyze machine learning data")
    results = recommend_jobs(resume, {"Python", "Flask"}, "BCA", 1,
                             [good, less_relevant, too_senior, too_qualified])
    assert [item["job"].id for item in results] == [1, 2]
    expected_score = round(0.60 * 100 + 0.40 * _tfidf_cosine(
        resume, "Python Developer. Build Python Flask web API services and write tests. Required skills: Flask Python."
    ) * 100)
    assert results[0]["score"] == expected_score
    assert results[0]["missing_skills"] == []
    assert "0 of 1 listed skills" in results[1]["reason"]


def create_user_with_resume(app, client):
    client.post("/auth/register", data={
        "email": "jobs@example.com", "password": "safe-password-123",
        "confirm_password": "safe-password-123",
    }, follow_redirects=True)
    with app.app_context():
        user = User.query.filter_by(email="jobs@example.com").one()
        user.profile.qualification = "BCA"
        user.profile.experience_years = 1
        skill = Skill(name="Python", synonyms="python3")
        flask_skill = Skill(name="Flask", synonyms="flask framework")
        job = Job(title="Python Developer", company="Sample Studio", location="Pune",
                  description="Build Python Flask APIs and deliver useful developer tools.",
                  minimum_qualification="Bachelor's degree", minimum_experience=1,
                  is_sample=True)
        db.session.add_all([skill, flask_skill, job])
        db.session.flush()
        db.session.add_all([JobSkill(job_id=job.id, skill_id=skill.id),
                            JobSkill(job_id=job.id, skill_id=flask_skill.id)])
        resume = Resume(user_id=user.id, original_name="resume.docx", stored_name="test-resume.docx",
                        extracted_text="Python Flask developer builds APIs and writes software tests")
        db.session.add(resume)
        db.session.flush()
        db.session.add(AnalysisResult(resume_id=resume.id, score=80,
                                      detected_skills_json='["Python", "Flask"]'))
        db.session.commit()
        return job.id


def test_job_search_saving_and_saved_job_privacy(app):
    client = app.test_client()
    job_id = create_user_with_resume(app, client)
    response = client.get("/jobs/?role=Python%20Developer&location=Pune")
    assert response.status_code == 200
    assert b"60% skill overlap" in response.data
    assert b"Sample Studio" in response.data
    assert b"SAMPLE" in response.data
    detail = client.get(f"/jobs/{job_id}")
    assert detail.status_code == 200
    assert b"Python" in detail.data
    assert b"NOT A LIVE VACANCY" in detail.data

    response = client.post(f"/jobs/{job_id}/save", data={"return_to": "/jobs/"})
    assert response.status_code == 302
    assert response.location == "/jobs/"
    assert client.get("/jobs/saved").status_code == 200
    with app.app_context():
        assert SavedJob.query.count() == 1

    other = app.test_client()
    other.post("/auth/register", data={
        "email": "other-jobs@example.com", "password": "safe-password-123",
        "confirm_password": "safe-password-123",
    }, follow_redirects=True)
    assert b"No saved jobs yet" in other.get("/jobs/saved").data


def test_job_search_filters_location(app, client):
    create_user_with_resume(app, client)
    assert b"Sample Studio" in client.get("/jobs/?location=Pune").data
    assert b"Sample Studio" not in client.get("/jobs/?location=Chennai").data
