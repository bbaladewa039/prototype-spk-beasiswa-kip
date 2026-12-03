"""Entrypoint WSGI untuk Vercel / Gunicorn.

Vercel mendeteksi file ini lewat framework preset Flask dan memuat `app`.
"""

from app import create_app

app = create_app()
