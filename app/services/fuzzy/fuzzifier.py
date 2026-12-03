"""Fuzzifikasi: nilai tegas -> derajat keanggotaan tiap himpunan."""

from .membership import hitung_mu


def fuzzify(inputs, variabels):
    hasil = {}
    for kode, variabel in variabels.items():
        if variabel.get("tipe") != "input":
            continue
        if kode not in inputs:
            continue
        hasil[kode] = {
            nama: hitung_mu(inputs[kode], himpunan)
            for nama, himpunan in variabel["himpunan"].items()
        }
    return hasil
