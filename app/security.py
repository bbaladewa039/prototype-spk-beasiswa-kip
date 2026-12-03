"""Proteksi CSRF dan header keamanan (tanpa dependensi tambahan)."""

import secrets
from hmac import compare_digest

from flask import abort, render_template, request, session
from markupsafe import Markup

SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}
SESSION_KEY = "_csrf_token"


def generate_csrf():
    """Ambil token CSRF dari session, buat baru bila belum ada."""
    token = session.get(SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[SESSION_KEY] = token
    return token


def csrf_field():
    """Hidden input siap tempel di dalam <form method="post">."""
    return Markup(
        f'<input type="hidden" name="csrf_token" value="{generate_csrf()}">'
    )


def validate_csrf(token):
    expected = session.get(SESSION_KEY)
    if not token or not expected:
        return False
    return compare_digest(str(token), str(expected))


def init_app(app):
    app.jinja_env.globals["csrf_field"] = csrf_field
    app.jinja_env.globals["csrf_token"] = generate_csrf

    @app.before_request
    def protect_from_csrf():
        if request.method in SAFE_METHODS:
            return None
        token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        if not validate_csrf(token):
            abort(
                400,
                description=(
                    "Token CSRF tidak valid atau sudah kedaluwarsa. "
                    "Muat ulang halaman, lalu kirim ulang formulir."
                ),
            )
        return None

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "font-src 'self'; "
            "form-action 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "object-src 'none'",
        )
        if response.mimetype == "text/html":
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.errorhandler(400)
    def bad_request(error):
        return (
            render_template(
                "error.html",
                code=400,
                title="Permintaan ditolak",
                message=getattr(error, "description", "Permintaan tidak valid."),
            ),
            400,
        )
