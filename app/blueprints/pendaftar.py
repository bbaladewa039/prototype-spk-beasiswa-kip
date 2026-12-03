"""Pendaftaran mandiri oleh mahasiswa (aktor user)."""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..auth import current_mahasiswa, current_user, login_required
from ..extensions import db
from ..models import Hasil, Pendaftaran, Periode
from ..services.audit import catat, snapshot

bp = Blueprint("pendaftar", __name__, url_prefix="/pendaftaran/saya")

STATUS_YATIM = {"tidak", "yatim", "piatu", "yatim_piatu"}
FIELDS = [
    "periode_id",
    "penghasilan",
    "jumlah_tanggungan",
    "status_yatim",
    "prestasi",
    "punya_sktm",
    "terdaftar_dtks",
    "beasiswa_lain",
    "status_verifikasi",
]


def _to_bool(value):
    return str(value).lower() in {"1", "on", "true", "ya", "yes"}


def _to_float(value, default=0.0):
    try:
        return float(str(value).replace(",", ".").strip())
    except (TypeError, ValueError):
        return default


def _parse_form():
    data = {
        "penghasilan": _to_float(request.form.get("penghasilan"), -1),
        "jumlah_tanggungan": _to_float(request.form.get("jumlah_tanggungan"), -1),
        "status_yatim": (request.form.get("status_yatim") or "").strip(),
        "prestasi": _to_float(request.form.get("prestasi"), -1),
        "punya_sktm": _to_bool(request.form.get("punya_sktm")),
        "terdaftar_dtks": _to_bool(request.form.get("terdaftar_dtks")),
        "beasiswa_lain": _to_bool(request.form.get("beasiswa_lain")),
    }
    errors = []
    if data["penghasilan"] < 0:
        errors.append("Penghasilan tidak valid.")
    if not 1 <= data["jumlah_tanggungan"] <= 20:
        errors.append("Jumlah tanggungan harus 1 sampai 20.")
    if data["status_yatim"] not in STATUS_YATIM:
        errors.append("Status yatim/piatu tidak valid.")
    if not 0 <= data["prestasi"] <= 100:
        errors.append("Prestasi harus 0 sampai 100.")
    return data, errors


def _mahasiswa_aktif():
    mahasiswa = current_mahasiswa()
    if mahasiswa is None:
        flash("Halaman ini hanya untuk akun mahasiswa.", "error")
        return None
    return mahasiswa


def _milik(mahasiswa, pendaftaran):
    return pendaftaran.mahasiswa_id == mahasiswa.id


@bp.get("/")
@login_required()
def index():
    mahasiswa = _mahasiswa_aktif()
    if mahasiswa is None:
        return redirect(url_for("main.dashboard"))

    pendaftarans = (
        Pendaftaran.query.filter_by(mahasiswa_id=mahasiswa.id)
        .order_by(Pendaftaran.id.desc())
        .all()
    )
    terpakai = {item.periode_id for item in pendaftarans}
    periodes = [
        periode
        for periode in Periode.query.filter_by(status="aktif")
        .order_by(Periode.id.desc())
        .all()
        if periode.id not in terpakai
    ]

    return render_template(
        "pendaftar_list.html",
        mahasiswa=mahasiswa,
        pendaftarans=pendaftarans,
        periodes=periodes,
    )


@bp.route("/baru", methods=["GET", "POST"])
@login_required()
def baru():
    mahasiswa = _mahasiswa_aktif()
    if mahasiswa is None:
        return redirect(url_for("main.dashboard"))

    periodes = (
        Periode.query.filter_by(status="aktif").order_by(Periode.id.desc()).all()
    )
    if not periodes:
        flash("Belum ada periode aktif. Hubungi admin.", "error")
        return redirect(url_for("pendaftar.index"))

    periode_id = request.args.get("periode_id", type=int)
    form = {"periode_id": periode_id or (periodes[0].id if periodes else None)}
    errors = []

    if request.method == "POST":
        form["periode_id"] = request.form.get("periode_id", type=int)
        data, errors = _parse_form()

        periode = (
            db.session.get(Periode, form["periode_id"])
            if form["periode_id"]
            else None
        )
        if periode is None or periode.status != "aktif":
            errors.append("Periode pendaftaran tidak valid atau sudah ditutup.")
        elif Pendaftaran.query.filter_by(
            periode_id=periode.id, mahasiswa_id=mahasiswa.id
        ).first():
            errors.append("Anda sudah mendaftar pada periode ini.")

        if not errors:
            pendaftaran = Pendaftaran(
                periode_id=periode.id,
                mahasiswa_id=mahasiswa.id,
                penghasilan=data["penghasilan"],
                jumlah_tanggungan=int(data["jumlah_tanggungan"]),
                status_yatim=data["status_yatim"],
                prestasi=data["prestasi"],
                punya_sktm=data["punya_sktm"],
                terdaftar_dtks=data["terdaftar_dtks"],
                beasiswa_lain=data["beasiswa_lain"],
                status_verifikasi="baru",
            )
            db.session.add(pendaftaran)
            db.session.flush()
            catat(
                "daftar_kip",
                "pendaftaran",
                pendaftaran.id,
                sesudah=snapshot(pendaftaran, FIELDS),
            )
            db.session.commit()

            flash(
                "Pendaftaran berhasil dikirim. Silakan unggah dokumen pendukung.",
                "success",
            )
            return redirect(
                url_for("pendaftar.detail", pendaftaran_id=pendaftaran.id)
            )

        form.update(data)

    return render_template(
        "pendaftar_form.html",
        form=form,
        errors=errors,
        mode="baru",
        periode=(
            db.session.get(Periode, form["periode_id"])
            if form.get("periode_id")
            else None
        ),
        periodes=periodes,
        mahasiswa=mahasiswa,
        pendaftaran=None,
    )


@bp.get("/<int:pendaftaran_id>")
@login_required()
def detail(pendaftaran_id):
    mahasiswa = _mahasiswa_aktif()
    if mahasiswa is None:
        return redirect(url_for("main.dashboard"))

    item = db.get_or_404(Pendaftaran, pendaftaran_id)
    if not _milik(mahasiswa, item):
        flash("Anda tidak memiliki akses ke pendaftaran tersebut.", "error")
        return redirect(url_for("pendaftar.index"))

    return render_template(
        "pendaftaran_detail.html",
        item=item,
        pendaftaran=item,
        hasil=item.hasil,
        dari_pendaftar=True,
    )


@bp.route("/<int:pendaftaran_id>/edit", methods=["GET", "POST"])
@login_required()
def edit(pendaftaran_id):
    mahasiswa = _mahasiswa_aktif()
    if mahasiswa is None:
        return redirect(url_for("main.dashboard"))

    item = db.get_or_404(Pendaftaran, pendaftaran_id)
    if not _milik(mahasiswa, item):
        flash("Anda tidak memiliki akses ke pendaftaran tersebut.", "error")
        return redirect(url_for("pendaftar.index"))

    if item.status_verifikasi == "terverifikasi":
        flash(
            "Pendaftaran sudah terverifikasi dan tidak dapat diubah. "
            "Hubungi admin bila ada perbaikan.",
            "error",
        )
        return redirect(url_for("pendaftar.detail", pendaftaran_id=item.id))

    form = {
        "periode_id": item.periode_id,
        "penghasilan": float(item.penghasilan),
        "jumlah_tanggungan": item.jumlah_tanggungan,
        "status_yatim": item.status_yatim,
        "prestasi": float(item.prestasi),
        "punya_sktm": item.punya_sktm,
        "terdaftar_dtks": item.terdaftar_dtks,
        "beasiswa_lain": item.beasiswa_lain,
    }
    errors = []

    if request.method == "POST":
        data, errors = _parse_form()
        if not errors:
            sebelum = snapshot(item, FIELDS)
            item.penghasilan = data["penghasilan"]
            item.jumlah_tanggungan = int(data["jumlah_tanggungan"])
            item.status_yatim = data["status_yatim"]
            item.prestasi = data["prestasi"]
            item.punya_sktm = data["punya_sktm"]
            item.terdaftar_dtks = data["terdaftar_dtks"]
            item.beasiswa_lain = data["beasiswa_lain"]
            item.status_verifikasi = "baru"
            item.diverifikasi_oleh = None
            item.diverifikasi_pada = None

            hasil = Hasil.query.filter_by(pendaftaran_id=item.id).first()
            if hasil is not None:
                db.session.delete(hasil)

            catat(
                "ubah_pendaftaran_mandiri",
                "pendaftaran",
                item.id,
                sebelum,
                snapshot(item, FIELDS),
            )
            db.session.commit()

            flash(
                "Data pendaftaran diperbarui dan menunggu verifikasi ulang.",
                "success",
            )
            return redirect(
                url_for("pendaftar.detail", pendaftaran_id=item.id)
            )

        form.update(data)

    return render_template(
        "pendaftar_form.html",
        form=form,
        errors=errors,
        mode="edit",
        periode=item.periode,
        periodes=[item.periode],
        mahasiswa=mahasiswa,
        pendaftaran=item,
    )
