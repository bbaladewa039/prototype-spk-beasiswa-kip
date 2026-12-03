"""Defuzzifikasi centroid Mamdani."""

from .membership import hitung_mu


def centroid(aggregated, output_himpunan, lo=0.0, hi=100.0, step=0.1):
    """Hitung titik pusat (centroid) daerah hasil agregasi.

    Returns:
        (skor, pembilang, penyebut)
    """
    pembilang = 0.0
    penyebut = 0.0
    x = lo

    while x <= hi + 1e-9:
        mu = 0.0
        for label, alpha in aggregated.items():
            if alpha <= 0:
                continue
            himpunan = output_himpunan.get(label)
            if not himpunan:
                continue
            mu = max(mu, min(alpha, hitung_mu(x, himpunan)))
        pembilang += x * mu
        penyebut += mu
        x += step

    if penyebut == 0:
        return 0.0, 0.0, 0.0
    return pembilang / penyebut, pembilang, penyebut
