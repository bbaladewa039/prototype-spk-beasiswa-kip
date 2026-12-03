"""Unggah, unduh, dan verifikasi dokumen pendukung pendaftaran."""

import mimetypes
import os
import uuid
from datetime import datetime

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename

from ..auth import current_user, login_required
from ..extensions import db
from ..models import Dokumen, Hasil, Pendaftaran
from ..services.audit import catat, snapshot

bp = Blueprint("dokumen", __name__)

JENIS_VALID = {"sktm", "kk", "dtks", "lainnya"}
STATUS_VALID = {"menunggu", "valid", "tidak_valid"}
EKSTENSI_VALID = {"pdf", "jpg", "jpeg", "png"}
DOKUMEN_FIELDS = [
    "jenis",
    "nama_asli",
    "status",
    "catatan",
    "diverifikasi_oleh",
    "diverifikasi_pada",
]


def _folder():
    return current_app.config["UPLOAD_FOLDER"]


def _ekstensi(nama):
    if "." not in nama:
        return ""
    return nama.rsplit(".", 1)[1].lower()


def _hapus_berkas(nama_simpan):
    if not nama_simpan:
        return
    path = os.path.join(_folder(), nama_simpan)
    try:
        os.remove(path)
    except OSError:
        pass


def _admin(user=None):
    user = user or current_user()
    return user is not None and user.role == "admin"


def _milik(user, pendaftaran):
    """True bila pendaftaran ini milik akun mahasiswa yang sedang login."""
    if user is None or user.role != "user" or user.mahasiswa is None:
        return False
    return pendaftaran.mahasiswa_id == user.mahasiswa.id


def _boleh_ubah(user, pendaftaran):
    """Admin selalu boleh; mahasiswa hanya miliknya dan belum terverifikasi."""
    return _admin(user) or (
        _milik(user, pendaftaran)
        and pendaftaran.status_verifikasi != "terverifikasi"
    )


def _kembali(pendaftaran_id=None):
    target = (request.form.get("next") or "").strip()
    if target.startswith("/") and not target.startswith("//"):
        return redirect(target)

    user = current_user()
    if pendaftaran_id is not None:
        if user is not None and user.role == "user":
            return redirect(
                url_for("pendaftar.detail", pendaftaran_id=pendaftaran_id)
            )
        hasil = Hasil.query.filter_by(pendaftaran_id=pendaftaran_id).first()
        if hasil is not None:
            return redirect(url_for("main.hasil_detail", hasil_id=hasil.id))
        return redirect(
            url_for("verifikasi.pendaftaran_detail", pendaftaran_id=pendaftaran_id)
        )
    return redirect(url_for("verifikasi.index"))


@bp.post("/pendaftaran/<int:pendaftaran_id>/dokumen")
@login_required()
def unggah(pendaftaran_id):
    pendaftaran = db.get_or_404(Pendaftaran, pendaftaran_id)
    user = current_user()

    if not _boleh_ubah(user, pendaftaran):
        flash(
            "Anda tidak dapat mengunggah dokumen untuk pendaftaran ini.",
            "error",
        )
        return _kembali(pendaftaran_id)

    jenis = (request.form.get("jenis") or "").strip().lower()
    berkas = request.files.get("berkas")

    if jenis not in JENIS_VALID:
        flash("Jenis dokumen tidak valid.", "error")
        return _kembali(pendaftaran_id)

    if berkas is None or not berkas.filename:
        flash("Pilih berkas yang akan diunggah.", "error")
        return _kembali(pendaftaran_id)

    nama_asli = secure_filename(berkas.filename) or "dokumen"
    ekstensi = _ekstensi(nama_asli)
    if ekstensi not in EKSTENSI_VALID:
        flash("Format berkas harus PDF, JPG, atau PNG.", "error")
        return _kembali(pendaftaran_id)

    os.makedirs(_folder(), exist_ok=True)
    nama_simpan = f"{uuid.uuid4().hex}.{ekstensi}"
    path = os.path.join(_folder(), nama_simpan)
    berkas.save(path)

    ukuran = os.path.getsize(path)
    batas = current_app.config.get("MAX_CONTENT_LENGTH") or 5 * 1024 * 1024
    if ukuran == 0 or ukuran > batas:
        _hapus_berkas(nama_simpan)
        flash("Berkas kosong atau melebihi batas 5 MB.", "error")
        return _kembali(pendaftaran_id)

    mime = mimetypes.guess_type(nama_asli)[0] or "application/octet-stream"
    dokumen = Dokumen(
        pendaftaran_id=pendaftaran.id,
        jenis=jenis,
        nama_asli=nama_asli,
        nama_simpan=nama_simpan,
        mime=mime,
        ukuran=ukuran,
        status="menunggu",
        diunggah_oleh=user.id if user else None,
    )
    db.session.add(dokumen)
    db.session.flush()

    catat(
        "unggah_dokumen",
        "dokumen",
        dokumen.id,
        sesudah=snapshot(dokumen, DOKUMEN_FIELDS),
    )
    db.session.commit()

    flash(f"Dokumen {jenis.upper()} berhasil diunggah.", "success")
    return _kembali(pendaftaran_id)


@bp.get("/dokumen/<int:dokumen_id>")
@login_required()
def unduh(dokumen_id):
    dokumen = db.get_or_404(Dokumen, dokumen_id)
    user = current_user()
    if not (_admin(user) or _milik(user, dokumen.pendaftaran)):
        flash("Anda tidak memiliki akses ke dokumen tersebut.", "error")
        return redirect(url_for("main.dashboard"))

    path = os.path.join(_folder(), dokumen.nama_simpan)
    if not os.path.exists(path):
        abort(404, description="Berkas dokumen tidak ditemukan di penyimpanan.")
    return send_from_directory(
        _folder(),
        dokumen.nama_simpan,
        as_attachment=True,
        download_name=dokumen.nama_asli,
        mimetype=dokumen.mime or "application/octet-stream",
    )


@bp.post("/dokumen/<int:dokumen_id>/verifikasi")
@login_required("admin")
def verifikasi(dokumen_id):
    dokumen = db.get_or_404(Dokumen, dokumen_id)
    status = (request.form.get("status") or "").strip().lower()
    catatan = (request.form.get("catatan") or "").strip()

    if status not in STATUS_VALID:
        flash("Status dokumen tidak valid.", "error")
        return _kembali(dokumen.pendaftaran_id)

    sebelum = snapshot(dokumen, DOKUMEN_FIELDS)
    user = current_user()
    dokumen.status = status
    dokumen.catatan = catatan or None
    if status == "menunggu":
        dokumen.diverifikasi_oleh = None
        dokumen.diverifikasi_pada = None
    else:
        dokumen.diverifikasi_oleh = user.id if user else None
        dokumen.diverifikasi_pada = datetime.utcnow()

    catat(
        "verifikasi_dokumen",
        "dokumen",
        dokumen.id,
        sebelum,
        snapshot(dokumen, DOKUMEN_FIELDS),
    )
    db.session.commit()

    flash("Status dokumen diperbarui.", "success")
    return _kembali(dokumen.pendaftaran_id)


@bp.post("/dokumen/<int:dokumen_id>/hapus")
@login_required()
def hapus(dokumen_id):
    dokumen = db.get_or_404(Dokumen, dokumen_id)
    user = current_user()

    if not _boleh_ubah(user, dokumen.pendaftaran):
        flash("Anda tidak dapat menghapus dokumen ini.", "error")
        return _kembali(dokumen.pendaftaran_id)

    pendaftaran_id = dokumen.pendaftaran_id
    sebelum = snapshot(dokumen, DOKUMEN_FIELDS)
    nama_simpan = dokumen.nama_simpan

    db.session.delete(dokumen)
    catat("hapus_dokumen", "dokumen", dokumen_id, sebelum, None)
    db.session.commit()
    _hapus_berkas(nama_simpan)

    flash("Dokumen dihapus.", "success")
    return _kembali(pendaftaran_id)
