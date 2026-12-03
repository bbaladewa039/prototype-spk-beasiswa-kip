"""Autentikasi sederhana berbasis session (tanpa dependensi tambahan)."""

import re
from functools import wraps

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db
from .models import Mahasiswa, User
from .services.audit import catat

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def current_user():
    """Ambil user aktif dari session, atau None."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.session.get(User, user_id)


def current_mahasiswa():
    """Data mahasiswa yang terhubung dengan akun user (jika ada)."""
    user = current_user()
    if user is None or user.role != "user":
        return None
    return user.mahasiswa


def login_required(*roles):
    """Batasi akses ke user yang sudah masuk (opsional: role tertentu)."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if user is None:
                flash("Silakan masuk terlebih dahulu.", "error")
                return redirect(url_for("auth.login", next=request.full_path))
            if roles and user.role not in roles:
                flash("Anda tidak memiliki akses ke halaman tersebut.", "error")
                return redirect(url_for("main.dashboard"))
            return view(*args, **kwargs)

        return wrapped

    return decorator


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user() is not None:
        return redirect(url_for("main.dashboard"))

    form = {
        "nama": "",
        "email": "",
        "nim": "",
        "prodi": "",
        "fakultas": "",
        "angkatan": "",
    }
    error = None

    if request.method == "POST":
        form = {key: (request.form.get(key) or "").strip() for key in form}
        password = request.form.get("password") or ""

        if not all([form["nama"], form["email"], form["nim"], form["prodi"], form["angkatan"]]):
            error = "Nama, email, NIM, prodi, dan angkatan wajib diisi."
        elif not EMAIL_RE.match(form["email"]):
            error = "Format email tidak valid."
        elif len(password) < 6:
            error = "Kata sandi minimal 6 karakter."
        elif User.query.filter(db.func.lower(User.email) == form["email"].lower()).first():
            error = "Email sudah terdaftar."
        elif Mahasiswa.query.filter_by(nim=form["nim"]).first():
            error = "NIM sudah terdaftar. Hubungi admin bila data Anda sudah ada."
        else:
            try:
                angkatan = int(form["angkatan"])
            except ValueError:
                angkatan = 0
            if not 2000 <= angkatan <= 2100:
                error = "Angkatan tidak valid."

        if error is None:
            user = User(
                name=form["nama"],
                email=form["email"].lower(),
                password=generate_password_hash(password),
                role="user",
            )
            db.session.add(user)
            db.session.flush()

            db.session.add(
                Mahasiswa(
                    user_id=user.id,
                    nim=form["nim"],
                    nama=form["nama"],
                    prodi=form["prodi"],
                    fakultas=form["fakultas"] or None,
                    angkatan=angkatan,
                )
            )
            db.session.commit()

            session.clear()
            session["user_id"] = user.id
            session.permanent = True
            catat(
                "registrasi",
                "user",
                user.id,
                sesudah={"email": user.email, "role": user.role},
            )
            db.session.commit()

            flash("Akun berhasil dibuat. Lengkapi pendaftaran KIP Anda.", "success")
            return redirect(url_for("main.dashboard"))

    return render_template("register.html", form=form, error=error)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user() is not None:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = User.query.filter(db.func.lower(User.email) == email).first()

        if user is not None and user.is_active and check_password_hash(
            user.password, password
        ):
            session.clear()
            session["user_id"] = user.id
            session.permanent = True
            flash(f"Selamat datang, {user.name}.", "success")

            target = request.args.get("next") or url_for("main.dashboard")
            if not target.startswith("/") or target.startswith("//"):
                target = url_for("main.dashboard")
            return redirect(target)

        flash("Email atau kata sandi salah.", "error")

    return render_template("login.html")


@bp.get("/logout")
def logout():
    session.clear()
    flash("Anda telah keluar.", "success")
    return redirect(url_for("auth.login"))
