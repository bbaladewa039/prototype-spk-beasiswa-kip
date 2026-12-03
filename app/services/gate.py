"""Gate administratif: syarat lolos/gugur, terpisah dari skor fuzzy."""


def cek_gate(pendaftaran, periode):
    """Kembalikan (lolos: bool, alasan: list[str])."""
    alasan = []

    if not pendaftaran.mahasiswa.status_aktif:
        alasan.append("Mahasiswa tidak aktif")

    if periode.gate_sktm and not pendaftaran.punya_sktm:
        alasan.append("SKTM tidak ada")

    if periode.gate_dtks and not pendaftaran.terdaftar_dtks:
        alasan.append("Tidak terdaftar DTKS/PIP")

    if periode.gate_eksklusif and pendaftaran.beasiswa_lain:
        alasan.append("Sudah menerima beasiswa lain")

    if pendaftaran.status_verifikasi != "terverifikasi":
        alasan.append("Belum terverifikasi")

    return (len(alasan) == 0, alasan)
