"""Konfigurasi fuzzy default: 4 variabel input + 1 output, 81 rule.

Basis aturan dibangkitkan dari tabel tingkat keputusan (lihat docs/rancangan-sistem.md).
Tujuannya menjamin seluruh kombinasi tercakup dan hasilnya monoton.
"""

from itertools import product

STATUS_YATIM_VALUE = {
    "tidak": 0.0,
    "yatim": 0.6,
    "piatu": 0.6,
    "yatim_piatu": 1.0,
}

VARIABELS = [
    {
        "kode": "penghasilan",
        "nama": "Penghasilan Orang Tua",
        "tipe": "input",
        "tipe_data": "numerik",
        "domain_min": 0,
        "domain_max": 10000000,
        "satuan": "Rp/bulan",
        "keterangan": "Total penghasilan orang tua per bulan",
    },
    {
        "kode": "jumlah_tanggungan",
        "nama": "Jumlah Tanggungan Keluarga",
        "tipe": "input",
        "tipe_data": "numerik",
        "domain_min": 1,
        "domain_max": 10,
        "satuan": "orang",
        "keterangan": "Jumlah anggota keluarga yang ditanggung",
    },
    {
        "kode": "status_yatim",
        "nama": "Status Yatim/Piatu",
        "tipe": "input",
        "tipe_data": "kategorik",
        "domain_min": 0,
        "domain_max": 1,
        "satuan": None,
        "keterangan": "0=tidak; 0,6=yatim/piatu; 1=yatim piatu",
    },
    {
        "kode": "prestasi",
        "nama": "Prestasi Akademik",
        "tipe": "input",
        "tipe_data": "numerik",
        "domain_min": 0,
        "domain_max": 100,
        "satuan": "poin",
        "keterangan": "Skor prestasi akademik 0-100",
    },
    {
        "kode": "kelayakan",
        "nama": "Tingkat Kelayakan KIP",
        "tipe": "output",
        "tipe_data": "numerik",
        "domain_min": 0,
        "domain_max": 100,
        "satuan": "poin",
        "keterangan": "Hasil defuzzifikasi centroid Mamdani",
    },
]

HIMPUNANS = {
    "penghasilan": [
        {"nama": "Rendah", "bentuk": "trapesium", "params": [0, 0, 1000000, 2500000], "urutan": 1},
        {"nama": "Sedang", "bentuk": "segitiga", "params": [1500000, 3500000, 5500000], "urutan": 2},
        {"nama": "Tinggi", "bentuk": "trapesium", "params": [4500000, 6500000, 10000000, 10000000], "urutan": 3},
    ],
    "jumlah_tanggungan": [
        {"nama": "Sedikit", "bentuk": "trapesium", "params": [1, 1, 2, 4], "urutan": 1},
        {"nama": "Sedang", "bentuk": "segitiga", "params": [2, 4, 6], "urutan": 2},
        {"nama": "Banyak", "bentuk": "trapesium", "params": [4, 6, 10, 10], "urutan": 3},
    ],
    "status_yatim": [
        {"nama": "Tidak", "bentuk": "kategorik", "nilai_tegas": 0.0, "urutan": 1},
        {"nama": "Yatim/Piatu", "bentuk": "kategorik", "nilai_tegas": 0.6, "urutan": 2},
        {"nama": "Yatim Piatu", "bentuk": "kategorik", "nilai_tegas": 1.0, "urutan": 3},
    ],
    "prestasi": [
        {"nama": "Rendah", "bentuk": "trapesium", "params": [0, 0, 30, 50], "urutan": 1},
        {"nama": "Sedang", "bentuk": "segitiga", "params": [40, 60, 80], "urutan": 2},
        {"nama": "Tinggi", "bentuk": "trapesium", "params": [70, 85, 100, 100], "urutan": 3},
    ],
    "kelayakan": [
        {"nama": "Tidak Layak", "bentuk": "trapesium", "params": [0, 0, 25, 45], "urutan": 1},
        {"nama": "Dipertimbangkan", "bentuk": "segitiga", "params": [30, 50, 70], "urutan": 2},
        {"nama": "Layak", "bentuk": "segitiga", "params": [55, 75, 90], "urutan": 3},
        {"nama": "Sangat Layak", "bentuk": "trapesium", "params": [80, 90, 100, 100], "urutan": 4},
    ],
}

# Tingkat tiap label: 0 = paling tidak butuh, 2 = paling butuh.
LEVELS = {
    "penghasilan": {"Tinggi": 0, "Sedang": 1, "Rendah": 2},
    "jumlah_tanggungan": {"Sedikit": 0, "Sedang": 1, "Banyak": 2},
    "status_yatim": {"Tidak": 0, "Yatim/Piatu": 1, "Yatim Piatu": 2},
    "prestasi": {"Rendah": 0, "Sedang": 1, "Tinggi": 2},
}

WEIGHTS = {
    "penghasilan": 2.0,
    "jumlah_tanggungan": 1.0,
    "status_yatim": 1.0,
    "prestasi": 0.5,
}

INPUT_ORDER = ["penghasilan", "jumlah_tanggungan", "status_yatim", "prestasi"]

OUTPUT_ORDER = ["Tidak Layak", "Dipertimbangkan", "Layak", "Sangat Layak"]


def _consequent(need):
    if need >= 6.75:
        return "Sangat Layak"
    if need >= 4.0:
        return "Layak"
    if need >= 1.0:
        return "Dipertimbangkan"
    return "Tidak Layak"


def build_rules():
    """Bangkitkan 81 rule (3^4) dari tabel tingkat keputusan."""
    labels = {kode: list(LEVELS[kode].keys()) for kode in INPUT_ORDER}
    rules = []
    for index, combo in enumerate(product(*(labels[kode] for kode in INPUT_ORDER)), start=1):
        antecedent = dict(zip(INPUT_ORDER, combo))
        need = sum(WEIGHTS[kode] * LEVELS[kode][antecedent[kode]] for kode in INPUT_ORDER)
        rules.append(
            {
                "kode": f"R{index:03d}",
                "antecedent": antecedent,
                "consequent": _consequent(need),
                "keterangan": f"need={need:.1f}",
            }
        )
    return rules


def variabel_config():
    """Bentuk konfigurasi siap-pakai untuk engine (tanpa DB)."""
    config = {}
    for variabel in VARIABELS:
        config[variabel["kode"]] = {
            "tipe": variabel["tipe"],
            "tipe_data": variabel["tipe_data"],
            "himpunan": {
                himpunan["nama"]: dict(himpunan)
                for himpunan in HIMPUNANS[variabel["kode"]]
            },
        }
    return config
