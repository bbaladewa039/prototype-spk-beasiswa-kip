"""CRUD admin: periode, mahasiswa, pendaftaran, konfigurasi fuzzy, audit."""

from datetime import datetime

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy.exc import IntegrityError

from ..auth import login_required
from ..extensions import db
from ..models import (
    AuditLog,
    FuzzyRule,
    Hasil,
    Mahasiswa,
    Pendaftaran,
    Periode,
)
from ..services.audit import catat, snapshot

bp = Blueprint("admin", __name__, url_prefix="/admin")

PERIODE_FIELDS = [
    "nama",
    "tahun_akademik",
    "kuota",
    "buffer_cadangan",
    "ambang_min",
    "gate_sktm",
    "gate_dtks",
    "gate_eksklusif",
    "status",
    "tanggal_mulai",
    "tanggal_selesai",
]

MAHASISWA_FIELDS = ["nim", "nama", "prodi", "fakultas", "angkatan", "status_aktif"]

PENDAFTARAN_FIELDS = [
    "periode_id",
    "mahasiswa_id",
    "penghasilan",
    "jumlah_tanggungan",
    "status_yatim",
    "prestasi",
    "punya_sktm",
    "terdaftar_dtks",
    "beasiswa_lain",
    "status_verifikasi",
    "catatan",
]

STATUS_YATIM = [
    ("tidak", "Tidak"),
    ("yatim", "Yatim"),
    ("piatu", "Piatu"),
    ("yatim_piatu", "Yatim Piatu"),
]
STATUS_VERIFIKASI = [
    ("baru", "Baru"),
    ("terverifikasi", "Terverifikasi"),
    ("ditolak", "Ditolak"),
]
STATUS_PERIODE = [("draft", "Draft"), ("aktif", "Aktif"), ("selesai", "Selesai")]


def _to_int(value, default=0):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _to_float(value, default=0.0):
    try:
        return float(str(value).replace(",", ".").strip())
    except (TypeError, ValueError):
        return default


def _to_date(value):
    if not value:
        return None
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except ValueError:
        return None


def _to_bool(value):
    return str(value).lower() in {"1", "on", "true", "ya", "yes"}


def _hapus_hasil(pendaftaran_id):
    hasil = Hasil.query.filter_by(pendaftaran_id=pendaftaran_id).first()
    if hasil is not None:
        db.session.delete(hasil)


# ---------------------------------------------------------------------------
# PERIODE
# ---------------------------------------------------------------------------
def _periode_form(item=None):
    if request.method == "POST":
        return {
            "nama": request.form.get("nama", ""),
            "tahun_akademik": request.form.get("tahun_akademik", ""),
            "kuota": request.form.get("kuota", "0"),
            "buffer_cadangan": request.form.get("buffer_cadangan", "0"),
            "ambang_min": request.form.get("ambang_min", "55"),
            "gate_sktm": _to_bool(request.form.get("gate_sktm")),
            "gate_dtks": _to_bool(request.form.get("gate_dtks")),
            "gate_eksklusif": _to_bool(request.form.get("gate_eksklusif")),
            "status": request.form.get("status", "draft"),
            "tanggal_mulai": request.form.get("tanggal_mulai", ""),
            "tanggal_selesai": request.form.get("tanggal_selesai", ""),
        }
    if item is not None:
        return {
            "nama": item.nama,
            "tahun_akademik": item.tahun_akademik,
            "kuota": item.kuota,
            "buffer_cadangan": item.buffer_cadangan,
            "ambang_min": item.ambang_min,
            "gate_sktm": item.gate_sktm,
            "gate_dtks": item.gate_dtks,
            "gate_eksklusif": item.gate_eksklusif,
            "status": item.status,
            "tanggal_mulai": item.tanggal_mulai.isoformat() if item.tanggal_mulai else "",
            "tanggal_selesai": (
                item.tanggal_selesai.isoformat() if item.tanggal_selesai else ""
            ),
        }
    return {
        "nama": "",
        "tahun_akademik": "",
        "kuota": 0,
        "buffer_cadangan": 0,
        "ambang_min": 55,
        "gate_sktm": True,
        "gate_dtks": True,
        "gate_eksklusif": True,
        "status": "draft",
        "tanggal_mulai": "",
        "tanggal_selesai": "",
    }


def _terapkan_periode(item, form):
    item.nama = (form["nama"] or "").strip()
    item.tahun_akademik = (form["tahun_akademik"] or "").strip()
    item.kuota = max(0, _to_int(form["kuota"]))
    item.buffer_cadangan = max(0, _to_int(form["buffer_cadangan"]))
    item.ambang_min = _to_float(form["ambang_min"], 55)
    item.gate_sktm = bool(form["gate_sktm"])
    item.gate_dtks = bool(form["gate_dtks"])
    item.gate_eksklusif = bool(form["gate_eksklusif"])
    item.status = form["status"]
    item.tanggal_mulai = _to_date(form["tanggal_mulai"])
    item.tanggal_selesai = _to_date(form["tanggal_selesai"])


@bp.get("/periode")
@login_required("admin")
def periode_list():
    items = Periode.query.order_by(Periode.id.desc()).all()
    return render_template("admin/periode_list.html", items=items)


@bp.route("/periode/baru", methods=["GET", "POST"])
@login_required("admin")
def periode_create():
    form = _periode_form()

    if request.method == "POST":
        if not form["nama"].strip() or not form["tahun_akademik"].strip():
            flash("Nama dan tahun akademik wajib diisi.", "error")
            return render_template(
                "admin/periode_form.html", form=form, item=None, title="Tambah Periode"
            )

        item = Periode()
        _terapkan_periode(item, form)
        db.session.add(item)
        try:
            db.session.flush()
            catat(
                "tambah_periode",
                "periode",
                item.id,
                sesudah=snapshot(item, PERIODE_FIELDS),
            )
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Periode dengan nama dan tahun tersebut sudah ada.", "error")
            return render_template(
                "admin/periode_form.html", form=form, item=None, title="Tambah Periode"
            )

        flash("Periode berhasil ditambahkan.", "success")
        return redirect(url_for("admin.periode_list"))

    return render_template(
        "admin/periode_form.html", form=form, item=None, title="Tambah Periode"
    )


@bp.route("/periode/<int:periode_id>/edit", methods=["GET", "POST"])
@login_required("admin")
def periode_edit(periode_id):
    item = db.get_or_404(Periode, periode_id)
    form = _periode_form(item)

    if request.method == "POST":
        if not form["nama"].strip() or not form["tahun_akademik"].strip():
            flash("Nama dan tahun akademik wajib diisi.", "error")
            return render_template(
                "admin/periode_form.html", form=form, item=item, title="Edit Periode"
            )

        sebelum = snapshot(item, PERIODE_FIELDS)
        _terapkan_periode(item, form)
        catat(
            "edit_periode",
            "periode",
            item.id,
            sebelum,
            snapshot(item, PERIODE_FIELDS),
        )
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Periode dengan nama dan tahun tersebut sudah ada.", "error")
            return render_template(
                "admin/periode_form.html", form=form, item=item, title="Edit Periode"
            )

        flash("Periode berhasil diperbarui.", "success")
        return redirect(url_for("admin.periode_list"))

    return render_template(
        "admin/periode_form.html", form=form, item=item, title="Edit Periode"
    )


@bp.post("/periode/<int:periode_id>/hapus")
@login_required("admin")
def periode_delete(periode_id):
    item = db.get_or_404(Periode, periode_id)
    if item.pendaftarans:
        flash("Periode masih memiliki pendaftaran, hapus pendaftarannya dahulu.", "error")
        return redirect(url_for("admin.periode_list"))

    sebelum = snapshot(item, PERIODE_FIELDS)
    catat("hapus_periode", "periode", item.id, sebelum, None)
    db.session.delete(item)
    db.session.commit()
    flash("Periode dihapus.", "success")
    return redirect(url_for("admin.periode_list"))


# ---------------------------------------------------------------------------
# MAHASISWA
# ---------------------------------------------------------------------------
def _mahasiswa_form(item=None):
    if request.method == "POST":
        return {
            "nim": request.form.get("nim", ""),
            "nama": request.form.get("nama", ""),
            "prodi": request.form.get("prodi", ""),
            "fakultas": request.form.get("fakultas", ""),
            "angkatan": request.form.get("angkatan", ""),
            "status_aktif": _to_bool(request.form.get("status_aktif")),
        }
    if item is not None:
        return {
            "nim": item.nim,
            "nama": item.nama,
            "prodi": item.prodi,
            "fakultas": item.fakultas or "",
            "angkatan": item.angkatan,
            "status_aktif": item.status_aktif,
        }
    return {
        "nim": "",
        "nama": "",
        "prodi": "",
        "fakultas": "",
        "angkatan": datetime.utcnow().year,
        "status_aktif": True,
    }


def _terapkan_mahasiswa(item, form):
    item.nim = (form["nim"] or "").strip()
    item.nama = (form["nama"] or "").strip()
    item.prodi = (form["prodi"] or "").strip()
    item.fakultas = (form["fakultas"] or "").strip() or None
    item.angkatan = _to_int(form["angkatan"], datetime.utcnow().year)
    item.status_aktif = bool(form["status_aktif"])


@bp.get("/mahasiswa")
@login_required("admin")
def mahasiswa_list():
    items = Mahasiswa.query.order_by(Mahasiswa.nim).all()
    return render_template("admin/mahasiswa_list.html", items=items)


@bp.route("/mahasiswa/baru", methods=["GET", "POST"])
@login_required("admin")
def mahasiswa_create():
    form = _mahasiswa_form()

    if request.method == "POST":
        if not form["nim"].strip() or not form["nama"].strip() or not form["prodi"].strip():
            flash("NIM, nama, dan prodi wajib diisi.", "error")
            return render_template(
                "admin/mahasiswa_form.html",
                form=form,
                item=None,
                title="Tambah Mahasiswa",
            )

        item = Mahasiswa()
        _terapkan_mahasiswa(item, form)
        db.session.add(item)
        try:
            db.session.flush()
            catat(
                "tambah_mahasiswa",
                "mahasiswa",
                item.id,
                sesudah=snapshot(item, MAHASISWA_FIELDS),
            )
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("NIM sudah terdaftar.", "error")
            return render_template(
                "admin/mahasiswa_form.html",
                form=form,
                item=None,
                title="Tambah Mahasiswa",
            )

        flash("Mahasiswa berhasil ditambahkan.", "success")
        return redirect(url_for("admin.mahasiswa_list"))

    return render_template(
        "admin/mahasiswa_form.html", form=form, item=None, title="Tambah Mahasiswa"
    )


@bp.route("/mahasiswa/<int:mahasiswa_id>/edit", methods=["GET", "POST"])
@login_required("admin")
def mahasiswa_edit(mahasiswa_id):
    item = db.get_or_404(Mahasiswa, mahasiswa_id)
    form = _mahasiswa_form(item)

    if request.method == "POST":
        if not form["nim"].strip() or not form["nama"].strip() or not form["prodi"].strip():
            flash("NIM, nama, dan prodi wajib diisi.", "error")
            return render_template(
                "admin/mahasiswa_form.html",
                form=form,
                item=item,
                title="Edit Mahasiswa",
            )

        sebelum = snapshot(item, MAHASISWA_FIELDS)
        _terapkan_mahasiswa(item, form)
        catat(
            "edit_mahasiswa",
            "mahasiswa",
            item.id,
            sebelum,
            snapshot(item, MAHASISWA_FIELDS),
        )
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("NIM sudah dipakai mahasiswa lain.", "error")
            return render_template(
                "admin/mahasiswa_form.html",
                form=form,
                item=item,
                title="Edit Mahasiswa",
            )

        flash("Data mahasiswa diperbarui.", "success")
        return redirect(url_for("admin.mahasiswa_list"))

    return render_template(
        "admin/mahasiswa_form.html", form=form, item=item, title="Edit Mahasiswa"
    )


@bp.post("/mahasiswa/<int:mahasiswa_id>/hapus")
@login_required("admin")
def mahasiswa_delete(mahasiswa_id):
    item = db.get_or_404(Mahasiswa, mahasiswa_id)
    if item.pendaftarans:
        flash("Mahasiswa masih punya pendaftaran, hapus pendaftarannya dahulu.", "error")
        return redirect(url_for("admin.mahasiswa_list"))

    sebelum = snapshot(item, MAHASISWA_FIELDS)
    catat("hapus_mahasiswa", "mahasiswa", item.id, sebelum, None)
    db.session.delete(item)
    db.session.commit()
    flash("Mahasiswa dihapus.", "success")
    return redirect(url_for("admin.mahasiswa_list"))


# ---------------------------------------------------------------------------
# PENDAFTARAN
# ---------------------------------------------------------------------------
def _pendaftaran_form(item=None):
    if request.method == "POST":
        return {
            "periode_id": request.form.get("periode_id", ""),
            "mahasiswa_id": request.form.get("mahasiswa_id", ""),
            "penghasilan": request.form.get("penghasilan", "0"),
            "jumlah_tanggungan": request.form.get("jumlah_tanggungan", "1"),
            "status_yatim": request.form.get("status_yatim", "tidak"),
            "prestasi": request.form.get("prestasi", "0"),
            "punya_sktm": _to_bool(request.form.get("punya_sktm")),
            "terdaftar_dtks": _to_bool(request.form.get("terdaftar_dtks")),
            "beasiswa_lain": _to_bool(request.form.get("beasiswa_lain")),
            "status_verifikasi": request.form.get("status_verifikasi", "baru"),
            "catatan": request.form.get("catatan", ""),
        }
    if item is not None:
        return {
            "periode_id": item.periode_id,
            "mahasiswa_id": item.mahasiswa_id,
            "penghasilan": item.penghasilan,
            "jumlah_tanggungan": item.jumlah_tanggungan,
            "status_yatim": item.status_yatim,
            "prestasi": item.prestasi,
            "punya_sktm": item.punya_sktm,
            "terdaftar_dtks": item.terdaftar_dtks,
            "beasiswa_lain": item.beasiswa_lain,
            "status_verifikasi": item.status_verifikasi,
            "catatan": item.catatan or "",
        }
    return {
        "periode_id": "",
        "mahasiswa_id": "",
        "penghasilan": 0,
        "jumlah_tanggungan": 1,
        "status_yatim": "tidak",
        "prestasi": 0,
        "punya_sktm": False,
        "terdaftar_dtks": False,
        "beasiswa_lain": False,
        "status_verifikasi": "baru",
        "catatan": "",
    }


def _terapkan_pendaftaran(item, form):
    item.periode_id = _to_int(form["periode_id"])
    item.mahasiswa_id = _to_int(form["mahasiswa_id"])
    item.penghasilan = max(0, _to_float(form["penghasilan"]))
    item.jumlah_tanggungan = max(1, _to_int(form["jumlah_tanggungan"], 1))
    item.status_yatim = form["status_yatim"]
    item.prestasi = min(100, max(0, _to_float(form["prestasi"])))
    item.punya_sktm = bool(form["punya_sktm"])
    item.terdaftar_dtks = bool(form["terdaftar_dtks"])
    item.beasiswa_lain = bool(form["beasiswa_lain"])
    item.status_verifikasi = form["status_verifikasi"]
    item.catatan = (form["catatan"] or "").strip() or None


def _pendaftaran_context(form, item, title):
    return {
        "form": form,
        "item": item,
        "title": title,
        "periodes": Periode.query.order_by(Periode.id.desc()).all(),
        "mahasiswas": Mahasiswa.query.order_by(Mahasiswa.nim).all(),
        "status_yatim_options": STATUS_YATIM,
        "status_verifikasi_options": STATUS_VERIFIKASI,
    }


@bp.get("/pendaftaran")
@login_required("admin")
def pendaftaran_list():
    periode_id = request.args.get("periode_id", type=int)
    query = Pendaftaran.query
    if periode_id:
        query = query.filter_by(periode_id=periode_id)
    items = query.order_by(Pendaftaran.id.desc()).all()
    return render_template(
        "admin/pendaftaran_list.html",
        items=items,
        periodes=Periode.query.order_by(Periode.id.desc()).all(),
        periode_id=periode_id,
    )


@bp.route("/pendaftaran/baru", methods=["GET", "POST"])
@login_required("admin")
def pendaftaran_create():
    form = _pendaftaran_form()

    if request.method == "POST":
        if not form["periode_id"] or not form["mahasiswa_id"]:
            flash("Periode dan mahasiswa wajib dipilih.", "error")
            return render_template(
                "admin/pendaftaran_form.html",
                **_pendaftaran_context(form, None, "Tambah Pendaftaran"),
            )

        item = Pendaftaran()
        _terapkan_pendaftaran(item, form)
        db.session.add(item)
        try:
            db.session.flush()
            catat(
                "tambah_pendaftaran",
                "pendaftaran",
                item.id,
                sesudah=snapshot(item, PENDAFTARAN_FIELDS),
            )
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Mahasiswa tersebut sudah mendaftar di periode ini.", "error")
            return render_template(
                "admin/pendaftaran_form.html",
                **_pendaftaran_context(form, None, "Tambah Pendaftaran"),
            )

        flash("Pendaftaran berhasil ditambahkan.", "success")
        return redirect(url_for("admin.pendaftaran_list"))

    return render_template(
        "admin/pendaftaran_form.html",
        **_pendaftaran_context(form, None, "Tambah Pendaftaran"),
    )


@bp.route("/pendaftaran/<int:pendaftaran_id>/edit", methods=["GET", "POST"])
@login_required("admin")
def pendaftaran_edit(pendaftaran_id):
    item = db.get_or_404(Pendaftaran, pendaftaran_id)
    form = _pendaftaran_form(item)

    if request.method == "POST":
        if not form["periode_id"] or not form["mahasiswa_id"]:
            flash("Periode dan mahasiswa wajib dipilih.", "error")
            return render_template(
                "admin/pendaftaran_form.html",
                **_pendaftaran_context(form, item, "Edit Pendaftaran"),
            )

        sebelum = snapshot(item, PENDAFTARAN_FIELDS)
        _terapkan_pendaftaran(item, form)
        _hapus_hasil(item.id)
        catat(
            "edit_pendaftaran",
            "pendaftaran",
            item.id,
            sebelum,
            snapshot(item, PENDAFTARAN_FIELDS),
        )
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Mahasiswa tersebut sudah mendaftar di periode ini.", "error")
            return render_template(
                "admin/pendaftaran_form.html",
                **_pendaftaran_context(form, item, "Edit Pendaftaran"),
            )

        flash("Pendaftaran diperbarui. Hitung ulang seleksi untuk skor terbaru.", "success")
        return redirect(url_for("admin.pendaftaran_list"))

    return render_template(
        "admin/pendaftaran_form.html",
        **_pendaftaran_context(form, item, "Edit Pendaftaran"),
    )


@bp.post("/pendaftaran/<int:pendaftaran_id>/hapus")
@login_required("admin")
def pendaftaran_delete(pendaftaran_id):
    item = db.get_or_404(Pendaftaran, pendaftaran_id)
    sebelum = snapshot(item, PENDAFTARAN_FIELDS)
    catat("hapus_pendaftaran", "pendaftaran", item.id, sebelum, None)
    db.session.delete(item)
    db.session.commit()
    flash("Pendaftaran dihapus.", "success")
    return redirect(url_for("admin.pendaftaran_list"))


# ---------------------------------------------------------------------------
# KONFIGURASI FUZZY (baca + aktif/nonaktif rule)
# ---------------------------------------------------------------------------
@bp.get("/fuzzy")
@login_required("admin")
def fuzzy():
    from ..models import FuzzyVariabel

    variabels = FuzzyVariabel.query.order_by(FuzzyVariabel.id).all()
    rules = FuzzyRule.query.order_by(FuzzyRule.id).all()
    per_consequent = {}
    for rule in rules:
        per_consequent.setdefault(rule.consequent, 0)
        per_consequent[rule.consequent] += 1
    return render_template(
        "admin/fuzzy.html",
        variabels=variabels,
        rules=rules,
        per_consequent=per_consequent,
    )


@bp.post("/fuzzy/rule/<int:rule_id>/toggle")
@login_required("admin")
def fuzzy_rule_toggle(rule_id):
    rule = db.get_or_404(FuzzyRule, rule_id)
    sebelum = {"aktif": rule.aktif}
    rule.aktif = not rule.aktif
    catat(
        "toggle_rule", "fuzzy_rule", rule.id, sebelum, {"aktif": rule.aktif}
    )
    db.session.commit()
    flash(
        f"Rule {rule.kode} {'diaktifkan' if rule.aktif else 'dinonaktifkan'}.",
        "success",
    )
    return redirect(url_for("admin.fuzzy"))


# ---------------------------------------------------------------------------
# AUDIT LOG
# ---------------------------------------------------------------------------
@bp.get("/audit")
@login_required("admin")
def audit():
    logs = AuditLog.query.order_by(AuditLog.id.desc()).limit(200).all()
    return render_template("admin/audit.html", logs=logs)
