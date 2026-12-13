from flask import Flask, render_template

from .config import Config
from .extensions import csrf, db, login_manager


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please sign in to continue."
    login_manager.login_message_category = "error"

    from .models import User

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    from .auth import bp as auth_bp
    from .admin import bp as admin_bp
    from .dashboard import bp as dashboard_bp
    from .jobs import bp as jobs_bp
    from .interview import bp as interview_bp
    from .resume import bp as resume_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(jobs_bp)
    app.register_blueprint(interview_bp)
    app.register_blueprint(resume_bp)

    @app.get("/")
    def home():
        return render_template("home.html")

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("error.html", code=403, message="You do not have permission to view this page."), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, message="We could not find that page."), 404

    @app.errorhandler(500)
    def server_error(_error):
        db.session.rollback()
        return render_template("error.html", code=500, message="Something went wrong. Please try again."), 500

    @app.errorhandler(413)
    def request_too_large(_error):
        return render_template("error.html", code=413,
                               message="That upload is larger than the 5 MB limit."), 413

    return app
