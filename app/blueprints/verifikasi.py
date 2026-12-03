"""Verifikasi data pendaftaran oleh admin."""

from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..auth import current_user, login_required
from ..extensions import db
from ..models import Pendaftaran, Periode
from ..services.audit import catat, snapshot

bp = Blueprint("verifikasi", __name__, url_prefix="/verifikasi")

STATUS_VALID = {"baru", "terverifikasi", "ditolak"}
VERIFIKASI_FIELDS = [
    "status_verifikasi",
    "diverifikasi_oleh",
    "diverifikasi_pada",
    "catatan",
]


@bp.get("/")
@login_required("admin")
def index():
    periode_id = request.args.get("periode_id", type=int)
    status = request.args.get("status") or ""

    query = Pendaftaran.query
    if periode_id:
        query = query.filter_by(periode_id=periode_id)
    if status in STATUS_VALID:
        query = query.filter_by(status_verifikasi=status)

    items = query.order_by(Pendaftaran.id.desc()).all()
    periodes = Periode.query.order_by(Periode.id.desc()).all()

    ringkasan = {"baru": 0, "terverifikasi": 0, "ditolak": 0}
    for item in Pendaftaran.query.all():
        ringkasan[item.status_verifikasi] = ringkasan.get(item.status_verifikasi, 0) + 1

    return render_template(
        "verifikasi_list.html",
        items=items,
        periodes=periodes,
        periode_id=periode_id,
        status=status,
        ringkasan=ringkasan,
    )


@bp.get("/pendaftaran/<int:pendaftaran_id>")
@login_required("admin")
def pendaftaran_detail(pendaftaran_id):
    item = db.get_or_404(Pendaftaran, pendaftaran_id)
    return render_template(
        "pendaftaran_detail.html",
        item=item,
        pendaftaran=item,
        hasil=item.hasil,
    )


@bp.post("/<int:pendaftaran_id>")
@login_required("admin")
def ubah_status(pendaftaran_id):
    item = db.get_or_404(Pendaftaran, pendaftaran_id)
    status = (request.form.get("status") or "").strip()
    catatan = (request.form.get("catatan") or "").strip()

    if status not in STATUS_VALID:
        flash("Status verifikasi tidak valid.", "error")
        return redirect(request.referrer or url_for("verifikasi.index"))

    user = current_user()
    sebelum = snapshot(item, VERIFIKASI_FIELDS)

    item.status_verifikasi = status
    item.catatan = catatan or None
    if status == "baru":
        item.diverifikasi_oleh = None
        item.diverifikasi_pada = None
    else:
        item.diverifikasi_oleh = user.id if user else None
        item.diverifikasi_pada = datetime.utcnow()

    catat(
        "verifikasi_pendaftaran",
        "pendaftaran",
        item.id,
        sebelum,
        snapshot(item, VERIFIKASI_FIELDS),
    )
    db.session.commit()

    flash("Status verifikasi diperbarui.", "success")
    return redirect(request.referrer or url_for("verifikasi.index"))
