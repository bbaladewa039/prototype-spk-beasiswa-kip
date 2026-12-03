"""Pencatatan audit log untuk perubahan data dan keputusan."""

from datetime import date, datetime
from decimal import Decimal

from flask import has_request_context, request, session

from ..extensions import db
from ..models import AuditLog


def _ip_address():
    if not has_request_context():
        return None
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()[:45]
    return (request.remote_addr or "")[:45] or None


def snapshot(obj, fields):
    """Ambil sebagian atribut model jadi dict yang aman disimpan sebagai JSON."""
    hasil = {}
    for field in fields:
        value = getattr(obj, field, None)
        if isinstance(value, Decimal):
            value = float(value)
        elif isinstance(value, (datetime, date)):
            value = value.isoformat()
        hasil[field] = value
    return hasil


def catat(aksi, entitas, entitas_id=None, sebelum=None, sesudah=None):
    """Tambahkan baris audit ke session (commit dilakukan pemanggil)."""
    log = AuditLog(
        user_id=session.get("user_id"),
        aksi=aksi,
        entitas=entitas,
        entitas_id=entitas_id,
        data_sebelum=sebelum,
        data_sesudah=sesudah,
        ip_address=_ip_address(),
    )
    db.session.add(log)
    return log
