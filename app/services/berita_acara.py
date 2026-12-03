"""Berita acara seleksi KIP dalam format PDF (ReportLab)."""

from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REKOMENDASI_LABEL = {
    "lolos": "Lolos",
    "cadangan": "Cadangan",
    "tidak_lolos": "Tidak lolos",
    "gugur": "Gugur",
}

BULAN = [
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]


def _tanggal(value):
    if value is None:
        return "-"
    return f"{value.day} {BULAN[value.month - 1]} {value.year}"


def _tanggal_indo(value):
    return f"{value.day} {BULAN[value.month - 1]} {value.year}"


def _nama(value):
    return escape(str(value or ""))


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#6b7280"))
    canvas.drawString(18 * mm, 12 * mm, "SPK Beasiswa KIP - Fuzzy Mamdani")
    canvas.drawRightString(
        A4[0] - 18 * mm, 12 * mm, f"Halaman {doc.page}"
    )
    canvas.restoreState()


def buat_berita_acara(periode, hasil_rows, dibuat_oleh=None):
    """Kembalikan bytes PDF berita acara untuk satu periode."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"Berita Acara {periode.nama}",
        author="SPK Beasiswa KIP",
    )

    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "Judul",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        alignment=TA_CENTER,
        spaceAfter=2,
    )
    subtitle = ParagraphStyle(
        "Subjudul",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        alignment=TA_CENTER,
        spaceAfter=10,
    )
    body = ParagraphStyle(
        "Isi",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        alignment=TA_JUSTIFY,
        spaceAfter=6,
    )
    small = ParagraphStyle(
        "Kecil",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
    )
    cell = ParagraphStyle(
        "Sel",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=10,
    )
    cell_center = ParagraphStyle(
        "SelTengah", parent=cell, alignment=TA_CENTER
    )
    header = ParagraphStyle(
        "Kepala",
        parent=cell,
        fontName="Helvetica-Bold",
        textColor=colors.white,
        alignment=TA_CENTER,
    )

    story = [
        Paragraph("BERITA ACARA", title),
        Paragraph(
            "SELEKSI BEASISWA KARTU INDONESIA PINTAR (KIP) KULIAH",
            subtitle,
        ),
        Paragraph(
            f"Periode <b>{_nama(periode.nama)}</b> - Tahun Akademik "
            f"<b>{_nama(periode.tahun_akademik)}</b>",
            body,
        ),
        Paragraph(
            "Pada hari ini, telah dilaksanakan seleksi penerima Beasiswa KIP "
            "Kuliah menggunakan metode <b>Fuzzy Mamdani</b> dengan empat "
            "kriteria: penghasilan orang tua, jumlah tanggungan keluarga, "
            "status yatim/piatu, dan prestasi akademik. Hasil perhitungan "
            "sistem menjadi rekomendasi, sedangkan keputusan final ditetapkan "
            "oleh verifikator/panitia.",
            body,
        ),
        Spacer(1, 2),
    ]

    info = [
        ["Kuota", str(periode.kuota)],
        ["Buffer cadangan", str(periode.buffer_cadangan)],
        ["Ambang skor minimum", f"{float(periode.ambang_min):.2f}"],
    ]
    if getattr(periode, "tanggal_mulai", None) or getattr(
        periode, "tanggal_selesai", None
    ):
        info.append(
            [
                "Periode pelaksanaan",
                f"{_tanggal(getattr(periode, 'tanggal_mulai', None))} s.d. "
                f"{_tanggal(getattr(periode, 'tanggal_selesai', None))}",
            ]
        )

    info_table = Table(info, colWidths=[52 * mm, 110 * mm])
    info_table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 9),
                ("FONT", (1, 0), (1, -1), "Helvetica", 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#374151")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("LINEBELOW", (0, 0), (-1, -2), 0.3, colors.HexColor("#e5e7eb")),
            ]
        )
    )
    story.append(info_table)
    story.append(Spacer(1, 8))

    counts = {"lolos": 0, "cadangan": 0, "tidak_lolos": 0, "gugur": 0}
    for row in hasil_rows:
        counts[row.rekomendasi] = counts.get(row.rekomendasi, 0) + 1
    story.append(
        Paragraph(
            f"Jumlah kandidat: <b>{len(hasil_rows)}</b>. Rekomendasi sistem: "
            f"<b>{counts.get('lolos', 0)}</b> lolos, "
            f"<b>{counts.get('cadangan', 0)}</b> cadangan, "
            f"<b>{counts.get('tidak_lolos', 0)}</b> tidak lolos, "
            f"<b>{counts.get('gugur', 0)}</b> gugur.",
            body,
        )
    )

    data = [
        [
            Paragraph("No", header),
            Paragraph("NIM", header),
            Paragraph("Nama", header),
            Paragraph("Prodi", header),
            Paragraph("Skor", header),
            Paragraph("Rekomendasi", header),
            Paragraph("Keputusan", header),
        ]
    ]

    for index, row in enumerate(hasil_rows, start=1):
        pendaftaran = row.pendaftaran
        mahasiswa = pendaftaran.mahasiswa
        data.append(
            [
                Paragraph(str(index), cell_center),
                Paragraph(_nama(mahasiswa.nim), cell),
                Paragraph(_nama(mahasiswa.nama), cell),
                Paragraph(_nama(mahasiswa.prodi), cell),
                Paragraph(f"{float(row.skor):.2f}", cell_center),
                Paragraph(
                    REKOMENDASI_LABEL.get(row.rekomendasi, row.rekomendasi),
                    cell_center,
                ),
                Paragraph(
                    (row.keputusan_final or "-").replace("_", " ").title(),
                    cell_center,
                ),
            ]
        )

    table = Table(
        data,
        colWidths=[9 * mm, 22 * mm, 45 * mm, 35 * mm, 14 * mm, 25 * mm, 24 * mm],
        repeatRows=1,
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f6f5c")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(table)

    override = [
        row
        for row in hasil_rows
        if getattr(row, "alasan_override", None)
        and row.keputusan_final
    ]
    if override:
        story.append(Spacer(1, 8))
        story.append(Paragraph("Catatan override keputusan:", body))
        for row in override:
            mahasiswa = row.pendaftaran.mahasiswa
            story.append(
                Paragraph(
                    f"- {_nama(mahasiswa.nama)} ({_nama(mahasiswa.nim)}): "
                    f"{_nama(row.alasan_override)}",
                    small,
                )
            )

    story.append(Spacer(1, 14))
    tanggal_cetak = _tanggal_indo(datetime.now())
    tanda_tangan = Table(
        [
            [
                Paragraph(
                    f"Mengetahui,<br/>Pimpinan<br/><br/><br/><br/>"
                    f"(............................................)",
                    body,
                ),
                Paragraph(
                    f"{tanggal_cetak}<br/>Verifikator/Panitia<br/><br/><br/><br/>"
                    f"(............................................)",
                    body,
                ),
            ]
        ],
        colWidths=[85 * mm, 85 * mm],
    )
    tanda_tangan.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ]
        )
    )
    story.append(KeepTogether(tanda_tangan))

    if dibuat_oleh:
        story.append(Spacer(1, 8))
        story.append(
            Paragraph(
                f"Dibuat melalui SPK oleh: {_nama(dibuat_oleh)}",
                small,
            )
        )

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()
