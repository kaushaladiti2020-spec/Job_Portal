from functools import wraps

from flask import Blueprint, abort, redirect, url_for
from flask_login import current_user

bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if current_user.role != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


from . import routes
