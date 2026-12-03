import csv
import io
from datetime import datetime

from flask import (
    Blueprint,
    Response,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from ..auth import current_mahasiswa, current_user, login_required
from ..extensions import db
from ..models import Hasil, Mahasiswa, Pendaftaran, Periode
from ..services.audit import catat, snapshot
from ..services.berita_acara import buat_berita_acara
from ..services.fuzzy.loader import load_variabel
from ..services.seleksi import input_dari_pendaftaran, jalankan_seleksi

bp = Blueprint("main", __name__)

# Pemetaan rekomendasi sistem -> keputusan final yang setara.
SETARA = {
    ("lolos", "diterima"),
    ("cadangan", "cadangan"),
    ("tidak_lolos", "ditolak"),
    ("gugur", "ditolak"),
}

HASIL_FIELDS = [
    "skor",
    "peringkat",
    "rekomendasi",
    "keputusan_final",
    "alasan_override",
]


@bp.get("/")
@login_required()
def dashboard():
    user = current_user()

    if user.role == "user":
        mahasiswa = current_mahasiswa()
        pendaftarans = []
        periodes_tersedia = []
        if mahasiswa is not None:
            pendaftarans = (
                Pendaftaran.query.filter_by(mahasiswa_id=mahasiswa.id)
                .order_by(Pendaftaran.id.desc())
                .all()
            )
            terpakai = {item.periode_id for item in pendaftarans}
            periodes_tersedia = [
                periode
                for periode in Periode.query.filter_by(status="aktif")
                .order_by(Periode.id.desc())
                .all()
                if periode.id not in terpakai
            ]
        return render_template(
            "dashboard_user.html",
            mahasiswa=mahasiswa,
            pendaftarans=pendaftarans,
            periodes_tersedia=periodes_tersedia,
        )

    periodes = Periode.query.order_by(Periode.id.desc()).all()
    stats = {
        "mahasiswa": Mahasiswa.query.count(),
        "pendaftaran": Pendaftaran.query.count(),
        "periode": len(periodes),
        "terverifikasi": Pendaftaran.query.filter_by(
            status_verifikasi="terverifikasi"
        ).count(),
        "lolos": Hasil.query.filter_by(rekomendasi="lolos").count(),
    }

    ringkasan = {}
    for periode in periodes:
        counts = dict(
            db.session.query(Hasil.rekomendasi, db.func.count(Hasil.id))
            .filter(Hasil.periode_id == periode.id)
            .group_by(Hasil.rekomendasi)
            .all()
        )
        ringkasan[periode.id] = counts

    return render_template(
        "dashboard.html", periodes=periodes, stats=stats, ringkasan=ringkasan
    )


@bp.get("/periode/<int:periode_id>")
@login_required("admin")
def ranking(periode_id):
    periode = db.get_or_404(Periode, periode_id)
    hasil = (
        Hasil.query.filter_by(periode_id=periode.id)
        .order_by((Hasil.peringkat == 0).asc(), Hasil.peringkat.asc())
        .all()
    )

    counts = {key: 0 for key in ("lolos", "cadangan", "tidak_lolos", "gugur")}
    for item in hasil:
        counts[item.rekomendasi] = counts.get(item.rekomendasi, 0) + 1

    return render_template(
        "ranking.html", periode=periode, hasil=hasil, counts=counts
    )


@bp.post("/periode/<int:periode_id>/hitung")
@login_required("admin")
def hitung(periode_id):
    periode = db.get_or_404(Periode, periode_id)
    rows = jalankan_seleksi(periode)
    catat(
        "hitung_seleksi",
        "periode",
        periode.id,
        sesudah={
            "jumlah_kandidat": len(rows),
            "lolos": sum(1 for row in rows if row["rekomendasi"] == "lolos"),
            "cadangan": sum(1 for row in rows if row["rekomendasi"] == "cadangan"),
        },
    )
    db.session.commit()
    flash("Perhitungan seleksi selesai.", "success")
    return redirect(url_for("main.ranking", periode_id=periode.id))


@bp.get("/hasil/<int:hasil_id>")
@login_required()
def hasil_detail(hasil_id):
    hasil = db.get_or_404(Hasil, hasil_id)
    pendaftaran = hasil.pendaftaran

    user = current_user()
    if user.role == "user":
        mahasiswa = current_mahasiswa()
        if mahasiswa is None or pendaftaran.mahasiswa_id != mahasiswa.id:
            flash("Anda tidak memiliki akses ke hasil kandidat tersebut.", "error")
            return redirect(url_for("main.dashboard"))

    return render_template(
        "hasil_detail.html",
        hasil=hasil,
        detail=hasil.detail_json or {},
        variabels=load_variabel(),
        inputs=input_dari_pendaftaran(pendaftaran),
        pendaftaran=pendaftaran,
        periode=hasil.periode,
    )


@bp.post("/hasil/<int:hasil_id>/keputusan")
@login_required("admin")
def keputusan(hasil_id):
    hasil = db.get_or_404(Hasil, hasil_id)
    keputusan_final = (request.form.get("keputusan_final") or "").strip()
    alasan = (request.form.get("alasan_override") or "").strip()

    if keputusan_final not in {"diterima", "ditolak", "cadangan"}:
        flash("Keputusan final tidak valid.", "error")
        return redirect(url_for("main.hasil_detail", hasil_id=hasil.id))

    if (hasil.rekomendasi, keputusan_final) not in SETARA and not alasan:
        flash(
            "Keputusan berbeda dari rekomendasi sistem, alasan override wajib diisi.",
            "error",
        )
        return redirect(url_for("main.hasil_detail", hasil_id=hasil.id))

    user = current_user()
    sebelum = snapshot(hasil, HASIL_FIELDS)
    hasil.keputusan_final = keputusan_final
    hasil.alasan_override = alasan or None
    hasil.diputuskan_oleh = user.id if user else None
    hasil.diputuskan_pada = datetime.utcnow()
    sesudah = snapshot(hasil, HASIL_FIELDS)
    catat("keputusan_final", "hasil", hasil.id, sebelum, sesudah)
    db.session.commit()

    flash("Keputusan final tersimpan.", "success")
    return redirect(url_for("main.hasil_detail", hasil_id=hasil.id))


@bp.get("/periode/<int:periode_id>/export.csv")
@login_required("admin")
def export_csv(periode_id):
    periode = db.get_or_404(Periode, periode_id)
    hasil = (
        Hasil.query.filter_by(periode_id=periode.id)
        .order_by((Hasil.peringkat == 0).asc(), Hasil.peringkat.asc())
        .all()
    )

    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(
        [
            "Peringkat",
            "NIM",
            "Nama",
            "Prodi",
            "Penghasilan",
            "Tanggungan",
            "Status Yatim",
            "Prestasi",
            "Skor",
            "Label",
            "Rekomendasi",
            "Keputusan Final",
            "Alasan Override",
        ]
    )

    for item in hasil:
        pendaftaran = item.pendaftaran
        mahasiswa = pendaftaran.mahasiswa
        detail = item.detail_json or {}
        writer.writerow(
            [
                item.peringkat or "",
                mahasiswa.nim,
                mahasiswa.nama,
                mahasiswa.prodi,
                float(pendaftaran.penghasilan),
                pendaftaran.jumlah_tanggungan,
                pendaftaran.status_yatim,
                float(pendaftaran.prestasi),
                f"{float(item.skor):.4f}",
                detail.get("label", ""),
                item.rekomendasi,
                item.keputusan_final or "",
                item.alasan_override or "",
            ]
        )

    filename = f"ranking-{periode.id}.csv"
    return Response(
        "\ufeff" + buffer.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@bp.get("/periode/<int:periode_id>/berita-acara.pdf")
@login_required("admin")
def berita_acara(periode_id):
    periode = db.get_or_404(Periode, periode_id)
    hasil = (
        Hasil.query.filter_by(periode_id=periode.id)
        .order_by((Hasil.peringkat == 0).asc(), Hasil.peringkat.asc())
        .all()
    )
    if not hasil:
        flash("Belum ada hasil seleksi untuk dibuat berita acara.", "error")
        return redirect(url_for("main.ranking", periode_id=periode.id))

    user = current_user()
    pdf = buat_berita_acara(periode, hasil, dibuat_oleh=user.name if user else None)
    filename = f"berita-acara-{periode.id}.pdf"
    return send_file(
        io.BytesIO(pdf),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )
