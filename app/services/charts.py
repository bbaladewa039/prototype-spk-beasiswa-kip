"""Grafik fungsi keanggotaan fuzzy sebagai SVG (tanpa library JS)."""

from xml.sax.saxutils import escape

from markupsafe import Markup

from .fuzzy.membership import hitung_mu

PALETTE = ["#1f6f5c", "#b45309", "#4338ca", "#b91c1c", "#0f766e"]
GRID = "#ece9e2"
AXIS = "#9aa1a9"
TEXT = "#4b5563"


def _domain(variabel):
    dmin = variabel.get("domain_min")
    dmax = variabel.get("domain_max")

    if dmin is None or dmax is None:
        nilai = []
        for himpunan in variabel.get("himpunan", {}).values():
            for param in himpunan.get("params") or []:
                nilai.append(float(param))
            if himpunan.get("nilai_tegas") is not None:
                nilai.append(float(himpunan["nilai_tegas"]))
        if not nilai:
            return 0.0, 1.0
        dmin, dmax = min(nilai), max(nilai)

    dmin, dmax = float(dmin), float(dmax)
    if dmax <= dmin:
        dmax = dmin + 1.0
    return dmin, dmax


def _fmt(value):
    value = float(value)
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:g} jt"
    if abs(value) >= 1_000:
        return f"{value / 1_000:g} rb"
    return f"{value:g}"


def _frame(width, height):
    return {
        "w": float(width),
        "h": float(height),
        "pl": 36.0,
        "pr": 10.0,
        "pt": 12.0,
        "pb": 22.0,
    }


def membership_svg(variabel, nilai=None, width=360, height=150):
    """Kurva semua himpunan satu variabel, dengan penanda nilai tegas."""
    dmin, dmax = _domain(variabel)
    f = _frame(width, height)
    inner_w = f["w"] - f["pl"] - f["pr"]
    inner_h = f["h"] - f["pt"] - f["pb"]

    def px(v):
        return f["pl"] + (float(v) - dmin) / (dmax - dmin) * inner_w

    def py(mu):
        return f["pt"] + (1.0 - float(mu)) * inner_h

    parts = [
        f'<svg viewBox="0 0 {f["w"]:.0f} {f["h"]:.0f}" class="chart" '
        'role="img" xmlns="http://www.w3.org/2000/svg">'
    ]

    for mu in (0.5, 1.0):
        parts.append(
            f'<line x1="{f["pl"]}" y1="{py(mu):.1f}" x2="{f["w"] - f["pr"]}" '
            f'y2="{py(mu):.1f}" stroke="{GRID}" stroke-width="1"/>'
        )

    parts.append(
        f'<line x1="{f["pl"]}" y1="{py(0):.1f}" x2="{f["w"] - f["pr"]}" '
        f'y2="{py(0):.1f}" stroke="{AXIS}" stroke-width="1"/>'
    )
    parts.append(
        f'<line x1="{f["pl"]}" y1="{f["pt"]}" x2="{f["pl"]}" '
        f'y2="{py(0):.1f}" stroke="{AXIS}" stroke-width="1"/>'
    )

    for idx, (nama, himpunan) in enumerate(variabel.get("himpunan", {}).items()):
        warna = PALETTE[idx % len(PALETTE)]

        if himpunan.get("bentuk") == "kategorik":
            tegas = float(himpunan.get("nilai_tegas") or 0)
            x = px(tegas)
            parts.append(
                f'<line x1="{x:.1f}" y1="{py(0):.1f}" x2="{x:.1f}" '
                f'y2="{py(1):.1f}" stroke="{warna}" stroke-width="2"/>'
            )
            parts.append(
                f'<circle cx="{x:.1f}" cy="{py(1):.1f}" r="3" fill="{warna}"/>'
            )
            label_x = min(max(x, f["pl"] + 18), f["w"] - f["pr"] - 18)
        else:
            points = []
            peak_x, peak_mu = px(dmin), 0.0
            for step in range(121):
                v = dmin + (dmax - dmin) * step / 120.0
                mu = hitung_mu(v, himpunan)
                points.append(f"{px(v):.1f},{py(mu):.1f}")
                if mu > peak_mu:
                    peak_mu, peak_x = mu, px(v)
            parts.append(
                f'<polyline points="{" ".join(points)}" fill="none" '
                f'stroke="{warna}" stroke-width="2"/>'
            )
            label_x = min(max(peak_x, f["pl"] + 18), f["w"] - f["pr"] - 18)

        label_y = f["pt"] + 10 + (idx % 3) * 11
        parts.append(
            f'<text x="{label_x:.1f}" y="{label_y:.1f}" fill="{warna}" '
            f'font-size="9" font-family="Segoe UI, sans-serif" '
            f'text-anchor="middle">{escape(nama)}</text>'
        )

    if nilai is not None:
        x = px(min(max(float(nilai), dmin), dmax))
        parts.append(
            f'<line x1="{x:.1f}" y1="{f["pt"]}" x2="{x:.1f}" y2="{py(0):.1f}" '
            f'stroke="#111827" stroke-width="1.5" stroke-dasharray="4 3"/>'
        )
        parts.append(f'<circle cx="{x:.1f}" cy="{py(0):.1f}" r="3" fill="#111827"/>')

    parts.append(
        f'<text x="{f["pl"]}" y="{f["h"] - 6}" fill="{TEXT}" font-size="8" '
        f'font-family="Segoe UI, sans-serif">{escape(_fmt(dmin))}</text>'
    )
    parts.append(
        f'<text x="{f["w"] - f["pr"]}" y="{f["h"] - 6}" fill="{TEXT}" font-size="8" '
        f'font-family="Segoe UI, sans-serif" text-anchor="end">{escape(_fmt(dmax))}</text>'
    )

    parts.append("</svg>")
    return Markup("".join(parts))


def output_svg(variabel, aggregated, skor=None, width=360, height=160):
    """Daerah hasil agregasi (MAX) dan posisi skor centroid."""
    dmin, dmax = _domain(variabel)
    f = _frame(width, height)
    inner_w = f["w"] - f["pl"] - f["pr"]
    inner_h = f["h"] - f["pt"] - f["pb"]

    def px(v):
        return f["pl"] + (float(v) - dmin) / (dmax - dmin) * inner_w

    def py(mu):
        return f["pt"] + (1.0 - float(mu)) * inner_h

    def mu_agregat(v):
        mu = 0.0
        for label, alpha in (aggregated or {}).items():
            if alpha <= 0:
                continue
            himpunan = variabel.get("himpunan", {}).get(label)
            if not himpunan:
                continue
            mu = max(mu, min(float(alpha), hitung_mu(v, himpunan)))
        return mu

    parts = [
        f'<svg viewBox="0 0 {f["w"]:.0f} {f["h"]:.0f}" class="chart" '
        'role="img" xmlns="http://www.w3.org/2000/svg">'
    ]

    for mu in (0.5, 1.0):
        parts.append(
            f'<line x1="{f["pl"]}" y1="{py(mu):.1f}" x2="{f["w"] - f["pr"]}" '
            f'y2="{py(mu):.1f}" stroke="{GRID}" stroke-width="1"/>'
        )

    for idx, (nama, himpunan) in enumerate(variabel.get("himpunan", {}).items()):
        warna = PALETTE[idx % len(PALETTE)]
        points = []
        peak_x = px(dmin)
        peak_mu = 0.0
        for step in range(121):
            v = dmin + (dmax - dmin) * step / 120.0
            mu = hitung_mu(v, himpunan)
            points.append(f"{px(v):.1f},{py(mu):.1f}")
            if mu > peak_mu:
                peak_mu, peak_x = mu, px(v)

        parts.append(
            f'<polyline points="{" ".join(points)}" fill="none" '
            f'stroke="{warna}" stroke-width="1" stroke-opacity="0.45"/>'
        )
        label_x = min(max(peak_x, f["pl"] + 18), f["w"] - f["pr"] - 18)
        label_y = f["pt"] + 10 + (idx % 4) * 11
        parts.append(
            f'<text x="{label_x:.1f}" y="{label_y:.1f}" fill="{warna}" '
            f'font-size="8" font-family="Segoe UI, sans-serif" '
            f'text-anchor="middle">{escape(nama)}</text>'
        )

    area = [f"{px(dmin):.1f},{py(0):.1f}"]
    for step in range(121):
        v = dmin + (dmax - dmin) * step / 120.0
        area.append(f"{px(v):.1f},{py(mu_agregat(v)):.1f}")
    area.append(f"{px(dmax):.1f},{py(0):.1f}")
    parts.append(
        f'<polygon points="{" ".join(area)}" fill="#1f6f5c" fill-opacity="0.20" '
        'stroke="#1f6f5c" stroke-width="1.5"/>'
    )

    parts.append(
        f'<line x1="{f["pl"]}" y1="{py(0):.1f}" x2="{f["w"] - f["pr"]}" '
        f'y2="{py(0):.1f}" stroke="{AXIS}" stroke-width="1"/>'
    )

    if skor is not None:
        x = px(min(max(float(skor), dmin), dmax))
        parts.append(
            f'<line x1="{x:.1f}" y1="{f["pt"]}" x2="{x:.1f}" y2="{py(0):.1f}" '
            f'stroke="#b91c1c" stroke-width="1.5" stroke-dasharray="4 3"/>'
        )
        parts.append(
            f'<text x="{x:.1f}" y="{f["pt"] + 8}" fill="#b91c1c" font-size="9" '
            f'font-family="Segoe UI, sans-serif" text-anchor="middle">'
            f"Z* {float(skor):.2f}</text>"
        )

    parts.append(
        f'<text x="{f["pl"]}" y="{f["h"] - 6}" fill="{TEXT}" font-size="8" '
        f'font-family="Segoe UI, sans-serif">{escape(_fmt(dmin))}</text>'
    )
    parts.append(
        f'<text x="{f["w"] - f["pr"]}" y="{f["h"] - 6}" fill="{TEXT}" font-size="8" '
        f'font-family="Segoe UI, sans-serif" text-anchor="end">{escape(_fmt(dmax))}</text>'
    )

    parts.append("</svg>")
    return Markup("".join(parts))
