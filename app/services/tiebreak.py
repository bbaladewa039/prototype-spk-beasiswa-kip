"""Pengurutan kandidat dan deteksi nilai seri."""

from collections import defaultdict

from ..fuzzy_config import STATUS_YATIM_VALUE


def kunci_urut(row):
    """Urutan: skor turun, yatim lebih berat, tanggungan lebih banyak, id kecil."""
    pendaftaran = row["pendaftaran"]
    return (
        row.get("rekomendasi") == "gugur",  # gugur selalu di bawah
        -row["skor"],
        -STATUS_YATIM_VALUE.get(pendaftaran.status_yatim, 0.0),
        -int(pendaftaran.jumlah_tanggungan),
        pendaftaran.id,
    )


def tandai_seri(rows):
    """Tandai kandidat dengan skor + data tie-break identik."""
    groups = defaultdict(list)

    for row in rows:
        if row.get("rekomendasi") == "gugur":
            continue
        pendaftaran = row["pendaftaran"]
        key = (
            round(row["skor"], 6),
            pendaftaran.status_yatim,
            int(pendaftaran.jumlah_tanggungan),
        )
        groups[key].append(row)

    for group in groups.values():
        if len(group) > 1:
            for row in group:
                row["seri"] = True
