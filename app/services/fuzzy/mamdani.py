"""Orkestrasi Fuzzy Mamdani: fuzzifikasi -> inferensi -> defuzzifikasi."""

from .defuzzifier import centroid
from .fuzzifier import fuzzify
from .inference import infer
from .membership import hitung_mu

# Dipakai jika skor jatuh tepat di celah antar himpunan output.
FALLBACK_THRESHOLDS = [
    (80.0, "Sangat Layak"),
    (55.0, "Layak"),
    (30.0, "Dipertimbangkan"),
]


class MamdaniService:
    def __init__(self, variabels, rules):
        self.variabels = variabels
        self.rules = rules
        self.output_kode = next(
            kode for kode, variabel in variabels.items() if variabel.get("tipe") == "output"
        )
        self.output_himpunan = variabels[self.output_kode]["himpunan"]

    def hitung(self, inputs):
        fuzzy = fuzzify(inputs, self.variabels)
        fired, aggregated = infer(fuzzy, self.rules)
        skor, pembilang, penyebut = centroid(aggregated, self.output_himpunan)

        return {
            "skor": skor,
            "label": self._label(skor),
            "fuzzifikasi": fuzzy,
            "fired": fired,
            "aggregated": aggregated,
            "centroid": {"pembilang": pembilang, "penyebut": penyebut},
        }

    def _label(self, skor):
        best_label = None
        best_mu = -1.0

        for nama, himpunan in self.output_himpunan.items():
            mu = hitung_mu(skor, himpunan)
            if mu > best_mu:
                best_mu = mu
                best_label = nama

        if best_mu > 0:
            return best_label

        for batas, label in FALLBACK_THRESHOLDS:
            if skor >= batas:
                return label
        return "Tidak Layak"
