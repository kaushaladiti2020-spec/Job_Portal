import json

from app.extensions import db
from app.models import PracticeAttempt, Question, Skill, User, UserSkill
from app.services.answer_scoring import score_answer


def test_answer_scoring_rewards_keyword_coverage_and_similarity():
    model = "Use Python to validate request data, handle errors, and test the API response."
    full = score_answer(model, model, "Python, validate, errors, API, test")
    partial = score_answer("I use Python and test the result.", model,
                           "Python, validate, errors, API, test")
    assert full["score"] == 100
    assert full["missed_keywords"] == []
    assert partial["score"] < full["score"]
    assert "validate" in partial["missed_keywords"]


def test_question_bank_has_fifteen_complete_questions_for_all_roles():
    from pathlib import Path
    questions = json.loads((Path(__file__).parents[1] / "data" / "questions.json").read_text(encoding="utf-8"))
    roles = {question["role"] for question in questions}
    assert len(roles) == 8
    assert len(questions) == 120
    for role in roles:
        role_questions = [question for question in questions if question["role"] == role]
        assert len(role_questions) >= 15
        assert {"HR", "Technical"}.issubset({question["type"] for question in role_questions})
        assert all(question["model_answer"].strip() and question["keywords"].strip()
                   for question in role_questions)


def test_practice_attempt_is_saved_and_visible_only_to_its_user(app):
    client = app.test_client()
    client.post("/auth/register", data={
        "email": "practice@example.com", "password": "safe-password-123",
        "confirm_password": "safe-password-123",
    }, follow_redirects=True)
    with app.app_context():
        user = User.query.filter_by(email="practice@example.com").one()
        python_skill = Skill(name="Python", synonyms="python3")
        db.session.add(python_skill)
        db.session.flush()
        db.session.add(UserSkill(user_id=user.id, skill_id=python_skill.id, source="resume"))
        question = Question(
            role="Python Developer", question_type="Technical", difficulty="Easy",
            question_text="How do you validate input in a Flask route?",
            model_answer="Use Flask request validation to check input, handle errors, and test the API response.",
            keywords="Python, Flask, validate, errors, API",
        )
        sql_question = Question(
            role="Python Developer", question_type="Technical", difficulty="Easy",
            question_text="How would you tune a SQL query?",
            model_answer="Inspect the SQL execution plan, check indexes, and compare query time.",
            keywords="SQL, indexes, query plan",
        )
        db.session.add_all([question, sql_question])
        db.session.commit()
        question_id = question.id

    prep = client.get("/interview/?role=Python%20Developer")
    assert prep.status_code == 200
    first_pos = prep.data.index(b"How do you validate input")
    second_pos = prep.data.index(b"How would you tune a SQL query")
    assert first_pos < second_pos

    answer = "Use Flask request validation with Python to check input, handle errors, and test the API response."
    result = client.post(f"/interview/practice/{question_id}", data={"answer": answer})
    assert result.status_code == 302
    result_url = result.location
    result_page = client.get(result_url)
    assert result_page.status_code == 200
    assert b"PRACTICE FEEDBACK" in result_page.data
    assert b"Example answer" in result_page.data
    with app.app_context():
        attempt = PracticeAttempt.query.one()
        assert attempt.score > 0
        attempt_id = attempt.id

    history = client.get("/interview/history")
    assert b"How do you validate input" in history.data
    other = app.test_client()
    other.post("/auth/register", data={
        "email": "another-practice@example.com", "password": "safe-password-123",
        "confirm_password": "safe-password-123",
    }, follow_redirects=True)
    assert other.get(f"/interview/result/{attempt_id}").status_code == 404


def test_short_practice_answers_are_not_saved(client, app):
    client.post("/auth/register", data={
        "email": "short-answer@example.com", "password": "safe-password-123",
        "confirm_password": "safe-password-123",
    }, follow_redirects=True)
    with app.app_context():
        question = Question(role="Web Developer", question_type="HR", difficulty="Easy",
                            question_text="Why web development?", model_answer="I enjoy building web products and learning.",
                            keywords="web, learning")
        db.session.add(question)
        db.session.commit()
        question_id = question.id
    response = client.post(f"/interview/practice/{question_id}", data={"answer": "Too short"})
    assert response.status_code == 400
    with app.app_context():
        assert PracticeAttempt.query.count() == 0
