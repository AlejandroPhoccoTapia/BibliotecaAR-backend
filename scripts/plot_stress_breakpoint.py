"""Create a single-column, print-ready figure for the deployed stress test.

The first panel stops at the last error-free level: the p95 value at 150
clients includes eight-second client timeouts and must not be plotted as a
normal successful-response latency. The second panel shows those failures.

Requires reportlab and pypdfium2 (scripts/requirements-figures.txt).
"""

import json
from pathlib import Path

import pypdfium2 as pdfium
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/tesis/evidencias-pruebas-2026-12-03"
SOURCES = (
    EVIDENCE / "estres-api-render-hasta-fallo.json",
    EVIDENCE / "estres-api-render-hasta-fallo-continuacion.json",
)
PDF = EVIDENCE / "figura-estres-progresion.pdf"
PNG = EVIDENCE / "figura-estres-progresion.png"

WIDTH, HEIGHT = 86 * mm, 100 * mm
X0, X1 = 28, WIDTH - 12
BLACK = colors.Color(0.12, 0.12, 0.12)
GRID = colors.Color(0.82, 0.82, 0.82)
BAR = colors.Color(0.30, 0.30, 0.30)


def load_stages():
    stages = [
        stage
        for source in SOURCES
        for stage in json.loads(source.read_text(encoding="utf-8"))["stages"]
    ]
    stages.sort(key=lambda stage: stage["users"])
    if [stage["users"] for stage in stages] != [20, 40, 60, 80, 100, 125, 150]:
        raise ValueError("Unexpected stress levels in the evidence files")
    if any(stage["errors"] for stage in stages[:-1]) or not stages[-1]["errors"]:
        raise ValueError("Expected the first errors at 150 clients")
    return stages


def x_position(users):
    return X0 + (users - 20) / 130 * (X1 - X0)


def panel_frame(pdf, bottom, top, maximum, ticks, x_levels, heading, y_suffix):
    pdf.setFillColor(BLACK)
    pdf.setFont("Times-Bold", 8.6)
    pdf.drawString(X0, top + 15, heading)
    pdf.setFont("Times-Roman", 7.1)
    for tick in ticks:
        y = bottom + tick / maximum * (top - bottom)
        pdf.setStrokeColor(GRID)
        pdf.setLineWidth(0.4)
        pdf.line(X0, y, X1, y)
        pdf.setFillColor(BLACK)
        pdf.drawRightString(X0 - 5, y - 2.4, f"{tick}{y_suffix}")
    pdf.setStrokeColor(BLACK)
    pdf.setLineWidth(0.75)
    pdf.line(X0, bottom, X1, bottom)
    pdf.line(X0, bottom, X0, top)
    for users in x_levels:
        x = x_position(users)
        pdf.line(x, bottom, x, bottom - 2)
        pdf.drawCentredString(x, bottom - 11, str(users))
    pdf.drawCentredString((X0 + X1) / 2, bottom - 22, "Clientes simultáneos")


def draw_latency(pdf, stages):
    bottom, top, maximum = 168, HEIGHT - 34, 8.5
    panel_frame(
        pdf, bottom, top, maximum, (0, 2, 4, 6, 8),
        (20, 40, 60, 80, 100, 125), "(a) Latencia p95 sin fallas", " s",
    )
    threshold = bottom + 8 / maximum * (top - bottom)
    pdf.setStrokeColor(BAR)
    pdf.setLineWidth(0.6)
    pdf.setDash(2.5, 2)
    pdf.line(X0, threshold, X1, threshold)
    pdf.setDash()

    points = [
        (x_position(stage["users"]), bottom + stage["p95_ms"] / 1000 / maximum * (top - bottom))
        for stage in stages if stage["errors"] == 0
    ]
    path = pdf.beginPath()
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    pdf.setStrokeColor(BLACK)
    pdf.setLineWidth(1.1)
    pdf.drawPath(path)
    for x, y in points:
        pdf.setFillColor(colors.white)
        pdf.circle(x, y, 2.4, stroke=1, fill=1)


def draw_failures(pdf, stages):
    bottom, top, maximum = 32, 119, 65
    panel_frame(
        pdf, bottom, top, maximum, (0, 20, 40, 60),
        (20, 40, 60, 80, 100, 125, 150), "(b) Solicitudes con timeout", " %",
    )
    pdf.setStrokeColor(BAR)
    pdf.setFillColor(BAR)
    for stage in stages:
        x = x_position(stage["users"])
        error_pct = 100 * stage["errors"] / stage["requests"]
        if error_pct:
            height = error_pct / maximum * (top - bottom)
            pdf.rect(x - 4.7, bottom, 9.4, height, stroke=0, fill=1)
            pdf.setFillColor(BLACK)
            pdf.setFont("Times-Bold", 7.6)
            pdf.drawRightString(X1 - 2, bottom + height + 4, "57,75 %")
        else:
            pdf.circle(x, bottom, 1.9, stroke=0, fill=1)


def main():
    stages = load_stages()
    pdf = canvas.Canvas(str(PDF), pagesize=(WIDTH, HEIGHT), pageCompression=1)
    pdf.setTitle("Evolución de la latencia y los timeouts en la prueba de estrés")
    draw_latency(pdf, stages)
    draw_failures(pdf, stages)
    pdf.showPage()
    pdf.save()

    document = pdfium.PdfDocument(str(PDF))
    image = document[0].render(scale=600 / 72).to_pil()
    image.save(PNG, dpi=(600, 600), optimize=True)
    print(PDF)
    print(PNG)


if __name__ == "__main__":
    main()
