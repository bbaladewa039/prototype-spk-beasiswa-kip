"""Orkestrasi seleksi: gate -> fuzzy -> ranking -> kuota -> simpan."""

from datetime import datetime

from ..extensions import db
from ..fuzzy_config import STATUS_YATIM_VALUE
from ..models import Hasil
from .fuzzy.loader import load_rules, load_variabel
from .fuzzy.mamdani import MamdaniService
from .gate import cek_gate
from .tiebreak import kunci_urut, tandai_seri


def input_dari_pendaftaran(pendaftaran):
    return {
        "penghasilan": float(pendaftaran.penghasilan),
        "jumlah_tanggungan": float(pendaftaran.jumlah_tanggungan),
        "status_yatim": STATUS_YATIM_VALUE.get(pendaftaran.status_yatim, 0.0),
        "prestasi": float(pendaftaran.prestasi),
    }


def hitung_kandidat(pendaftarans, periode, variabels, rules):
    service = MamdaniService(variabels, rules)
    rows = []

    for pendaftaran in pendaftarans:
        lolos, alasan = cek_gate(pendaftaran, periode)

        if not lolos:
            rows.append(
                {
                    "pendaftaran": pendaftaran,
                    "skor": 0.0,
                    "label": None,
                    "rekomendasi": "gugur",
                    "alasan": alasan,
                    "detail": None,
                }
            )
            continue

        hasil = service.hitung(input_dari_pendaftaran(pendaftaran))
        rows.append(
            {
                "pendaftaran": pendaftaran,
                "skor": hasil["skor"],
                "label": hasil["label"],
                "rekomendasi": None,
                "alasan": [],
                "detail": hasil,
            }
        )

    return rows


def tetapkan_rekomendasi(rows, periode):
    for row in rows:
        row.setdefault("seri", False)

    rows.sort(key=kunci_urut)

    urutan = 0
    ambang = float(periode.ambang_min)

    for row in rows:
        if row["rekomendasi"] == "gugur":
            row["peringkat"] = 0
            continue

        urutan += 1
        row["peringkat"] = urutan

        if row["skor"] < ambang:
            row["rekomendasi"] = "tidak_lolos"
        elif urutan <= periode.kuota:
            row["rekomendasi"] = "lolos"
        elif urutan <= periode.kuota + periode.buffer_cadangan:
            row["rekomendasi"] = "cadangan"
        else:
            row["rekomendasi"] = "tidak_lolos"

    tandai_seri(rows)
    return rows


def simpan_hasil(periode, rows):
    for row in rows:
        pendaftaran = row["pendaftaran"]
        hasil = Hasil.query.filter_by(pendaftaran_id=pendaftaran.id).first()

        if hasil is None:
            hasil = Hasil(
                periode_id=periode.id,
                pendaftaran_id=pendaftaran.id,
                dihitung_pada=datetime.utcnow(),
            )
            db.session.add(hasil)

        detail = dict(row.get("detail") or {})
        detail["seri"] = row.get("seri", False)
        detail["alasan_gugur"] = row.get("alasan", [])

        hasil.skor = round(row["skor"], 6)
        hasil.peringkat = row["peringkat"]
        hasil.rekomendasi = row["rekomendasi"]
        hasil.detail_json = detail

    db.session.commit()


def jalankan_seleksi(periode):
    variabels = load_variabel()
    rules = load_rules()
    rows = hitung_kandidat(periode.pendaftarans, periode, variabels, rules)
    tetapkan_rekomendasi(rows, periode)
    simpan_hasil(periode, rows)
    return rows
