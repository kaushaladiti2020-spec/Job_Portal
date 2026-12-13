from app.extensions import db
from app.models import Profile, User


def register(client, email="learner@example.com", password="safe-password-123"):
    return client.post("/auth/register", data={
        "email": email,
        "password": password,
        "confirm_password": password,
    }, follow_redirects=True)


def test_register_hashes_password_and_creates_profile(app, client):
    response = register(client)
    assert response.status_code == 200
    with app.app_context():
        user = User.query.filter_by(email="learner@example.com").one()
        assert user.password_hash != "safe-password-123"
        assert user.check_password("safe-password-123")
        assert user.profile is not None


def test_login_and_logout(client):
    register(client)
    client.post("/auth/logout", follow_redirects=True)
    response = client.post("/auth/login", data={
        "email": "learner@example.com", "password": "safe-password-123"
    }, follow_redirects=True)
    assert b"Analyze your resume" in response.data
    response = client.post("/auth/logout", follow_redirects=True)
    assert b"You have been signed out" in response.data


def test_profile_requires_login(client):
    response = client.get("/auth/profile")
    assert response.status_code == 302
    assert "/auth/login" in response.location


def test_user_cannot_open_admin_route(app, client):
    register(client)
    response = client.get("/admin")
    assert response.status_code == 403


def test_profile_changes_are_saved(app, client):
    register(client)
    client.post("/auth/profile", data={
        "full_name": "Sam Lee", "qualification": "BCA",
        "experience_years": "1.5", "preferred_role": "Python Developer",
        "interests": "APIs",
    })
    with app.app_context():
        assert Profile.query.one().full_name == "Sam Lee"
        assert Profile.query.one().experience_years == 1.5
