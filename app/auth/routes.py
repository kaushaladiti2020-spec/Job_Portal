from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func

from ..extensions import db
from ..models import Profile, User
from . import bp


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not email or "@" not in email:
            flash("Enter a valid email address.", "error")
        elif len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
        elif password != confirm:
            flash("The passwords do not match.", "error")
        elif db.session.query(User.id).filter(func.lower(User.email) == email).first():
            flash("An account with that email already exists.", "error")
        else:
            user = User(email=email, role="user")
            user.set_password(password)
            user.profile = Profile()
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash("Your account is ready.", "success")
            return redirect(url_for("dashboard.index"))
    return render_template("auth/register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.query.filter(func.lower(User.email) == email).first()
        if user is None or not user.check_password(request.form.get("password", "")):
            flash("Email or password is incorrect.", "error")
        else:
            login_user(user, remember=False)
            return redirect(url_for("dashboard.index"))
    return render_template("auth/login.html")


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("home"))


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    profile = current_user.profile
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        years = request.form.get("experience_years", "0").strip()
        try:
            years = float(years)
            if years < 0 or years > 80:
                raise ValueError
        except ValueError:
            flash("Experience must be a number between 0 and 80.", "error")
            return render_template("auth/profile.html", profile=profile)
        profile.full_name = name[:120]
        profile.qualification = request.form.get("qualification", "").strip()[:120]
        profile.experience_years = years
        profile.interests = request.form.get("interests", "").strip()
        profile.preferred_role = request.form.get("preferred_role", "").strip()[:120]
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("auth.profile"))
    return render_template("auth/profile.html", profile=profile)
