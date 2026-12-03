"""Muat konfigurasi fuzzy dari database."""

from ...models import FuzzyRule, FuzzyVariabel


def load_variabel():
    hasil = {}

    for variabel in FuzzyVariabel.query.all():
        himpunan = {}
        for item in variabel.himpunans:
            data = {"bentuk": item.bentuk, "urutan": item.urutan}
            if item.params is not None:
                data["params"] = item.params
            if item.nilai_tegas is not None:
                data["nilai_tegas"] = float(item.nilai_tegas)
            himpunan[item.nama] = data

        hasil[variabel.kode] = {
            "nama": variabel.nama,
            "tipe": variabel.tipe,
            "tipe_data": variabel.tipe_data,
            "domain_min": float(variabel.domain_min) if variabel.domain_min is not None else None,
            "domain_max": float(variabel.domain_max) if variabel.domain_max is not None else None,
            "satuan": variabel.satuan,
            "himpunan": himpunan,
        }

    return hasil


def load_rules():
    aturan = []
    for rule in FuzzyRule.query.filter_by(aktif=True).order_by(FuzzyRule.id).all():
        aturan.append(
            {
                "kode": rule.kode,
                "antecedent": rule.antecedent,
                "consequent": rule.consequent,
            }
        )
    return aturan
