"""Fungsi keanggotaan fuzzy (port dari app.js lama)."""


def segitiga(x, a, b, c):
    x = float(x)
    if x <= a or x >= c:
        return 1.0 if (a == b == c == x) else 0.0
    if x == b:
        return 1.0
    if x < b:
        return (x - a) / (b - a) if b != a else 1.0
    return (c - x) / (c - b) if c != b else 1.0


def trapesium(x, a, b, c, d):
    x = float(x)
    if x < a or x > d:
        return 0.0
    if b <= x <= c:
        return 1.0
    if x < b:
        return (x - a) / (b - a) if b != a else 1.0
    return (d - x) / (d - c) if d != c else 1.0


def hitung_mu(x, himpunan):
    """Hitung derajat keanggotaan x terhadap satu himpunan fuzzy.

    himpunan: dict dengan kunci `bentuk` dan `params` (numerik),
    atau `nilai_tegas` (kategorik).
    """
    bentuk = himpunan.get("bentuk")

    if bentuk == "kategorik":
        nilai = himpunan.get("nilai_tegas")
        if nilai is None:
            return 0.0
        return 1.0 if abs(float(x) - float(nilai)) < 1e-9 else 0.0

    params = himpunan.get("params") or []
    if bentuk == "segitiga" and len(params) == 3:
        return segitiga(x, *params)
    if bentuk == "trapesium" and len(params) == 4:
        return trapesium(x, *params)
    return 0.0
