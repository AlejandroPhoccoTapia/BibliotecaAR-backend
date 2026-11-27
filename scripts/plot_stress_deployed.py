"""Generate a compact, print-friendly load-test figure for a two-column article.

Requires reportlab and pypdfium2. The PDF is vector; the PNG is 600 dpi.
"""

import json
import statistics
from pathlib import Path

import pypdfium2 as pdfium
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/tesis/evidencias-pruebas-2026-11-27"
RUNS = [
    json.loads((EVIDENCE / name).read_text(encoding="utf-8"))
    for name in (
        "estres-api-render.json",
        "estres-api-render-rep2.json",
        "estres-api-render-rep3.json",
    )
]
PDF = EVIDENCE / "figura-carga-api-desplegada.pdf"
PNG = EVIDENCE / "figura-carga-api-desplegada.png"
WIDTH, HEIGHT = 176 * mm, 73 * mm
FONT = "Times-Roman"
FONT_BOLD = "Times-Bold"
LEVELS = (1, 5, 10, 20)


def values(users, key):
    return [
        next(stage[key] for stage in run["stages"] if stage["users"] == users)
        for run in RUNS
    ]


def draw_panel(pdf, left, panel_width, title, key, ymax, yticks, threshold=None):
    x0 = left + 34
    x1 = left + panel_width - 11
    y0 = 36
    y1 = HEIGHT - 26
    pdf.setFillColor(colors.black)
    pdf.setFont(FONT_BOLD, 9)
    pdf.drawCentredString(left + panel_width / 2, HEIGHT - 14, title)

    pdf.setFont(FONT, 7.3)
    for tick in yticks:
        y = y0 + tick / ymax * (y1 - y0)
        pdf.setStrokeColor(colors.Color(0.86, 0.86, 0.86))
        pdf.setLineWidth(0.45)
        pdf.line(x0, y, x1, y)
        pdf.setFillColor(colors.black)
        pdf.drawRightString(x0 - 5, y - 2.5, str(tick))

    pdf.setStrokeColor(colors.black)
    pdf.setLineWidth(0.8)
    pdf.line(x0, y0, x1, y0)
    pdf.line(x0, y0, x0, y1)

    if threshold is not None:
        y = y0 + threshold / ymax * (y1 - y0)
        pdf.setStrokeColor(colors.Color(0.45, 0.45, 0.45))
        pdf.setLineWidth(0.75)
        pdf.setDash(3, 2)
        pdf.line(x0, y, x1, y)
        pdf.setDash()
        pdf.setFillColor(colors.Color(0.35, 0.35, 0.35))
        pdf.setFont(FONT, 7.2)
        pdf.drawRightString(x1 - 2, y + 3, "1000 ms")

    points = []
    for users in LEVELS:
        observations = values(users, key)
        x = x0 + (users - 1) / 19 * (x1 - x0)
        median = statistics.median(observations)
        y = y0 + median / ymax * (y1 - y0)
        low = y0 + min(observations) / ymax * (y1 - y0)
        high = y0 + max(observations) / ymax * (y1 - y0)
        points.append((x, y))
        pdf.setStrokeColor(colors.black)
        pdf.setLineWidth(0.7)
        pdf.line(x, low, x, high)
        pdf.line(x - 2.5, low, x + 2.5, low)
        pdf.line(x - 2.5, high, x + 2.5, high)
        pdf.setFont(FONT, 7.5)
        pdf.setFillColor(colors.black)
        pdf.drawCentredString(x, y0 - 12, str(users))

    pdf.setStrokeColor(colors.black)
    pdf.setLineWidth(1.15)
    path = pdf.beginPath()
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    pdf.drawPath(path)
    for x, y in points:
        pdf.setFillColor(colors.white)
        pdf.circle(x, y, 2.5, stroke=1, fill=1)

    pdf.setFillColor(colors.black)
    pdf.setFont(FONT, 7.6)
    pdf.drawCentredString(left + panel_width / 2, 11, "Clientes simultáneos")


def main():
    PDF.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(PDF), pagesize=(WIDTH, HEIGHT), pageCompression=1)
    pdf.setTitle("Prueba de carga de la consulta de capítulos")
    margin = 7 * mm
    gap = 6 * mm
    panel_width = (WIDTH - 2 * margin - gap) / 2
    draw_panel(
        pdf, margin, panel_width, "(a) Caudal (consultas/s)",
        "requests_per_s", 20, (0, 5, 10, 15, 20),
    )
    draw_panel(
        pdf, margin + panel_width + gap, panel_width,
        "(b) Latencia p95 (ms)", "p95_ms", 2000,
        (0, 500, 1000, 1500, 2000), threshold=1000,
    )
    pdf.showPage()
    pdf.save()

    document = pdfium.PdfDocument(str(PDF))
    image = document[0].render(scale=600 / 72).to_pil()
    image.save(PNG, dpi=(600, 600), optimize=True)
    print(PDF)
    print(PNG)


if __name__ == "__main__":
    main()
