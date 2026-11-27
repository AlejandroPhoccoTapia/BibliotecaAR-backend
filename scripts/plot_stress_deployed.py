"""Draw a PNG figure from three deployed load-test runs."""

import json
import statistics
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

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
OUTPUT = EVIDENCE / "figura-carga-api-desplegada.png"


def font(size, bold=False):
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    path = Path("C:/Windows/Fonts") / name
    if path.exists():
        return ImageFont.truetype(str(path), size)
    fallback = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(fallback, size)


def centered(draw, x, y, value, face, fill):
    width = draw.textbbox((0, 0), value, font=face)[2]
    draw.text((x - width / 2, y), value, font=face, fill=fill)


def panel(draw, bounds, title, ylabel, key, ymax, ticks, color, threshold=None):
    left, top, right, bottom = bounds
    draw.rounded_rectangle(bounds, radius=18, fill="white", outline="#d9e2e8", width=2)
    draw.text((left + 30, top + 23), title, font=font(27, True), fill="#152d3b")
    draw.text((left + 30, top + 60), ylabel, font=font(19), fill="#526977")
    x0, y0, x1, y1 = left + 78, top + 105, right - 30, bottom - 72
    for tick in ticks:
        y = y1 - tick / ymax * (y1 - y0)
        draw.line((x0, y, x1, y), fill="#e6ecef", width=2)
        label = str(tick)
        width = draw.textbbox((0, 0), label, font=font(17))[2]
        draw.text((x0 - 13 - width, y - 10), label, font=font(17), fill="#526977")
    if threshold is not None:
        y = y1 - threshold / ymax * (y1 - y0)
        for x in range(x0, x1, 18):
            draw.line((x, y, min(x + 10, x1), y), fill="#ce683b", width=3)
        draw.text((x1 - 167, y - 29), "Umbral: 1000 ms", font=font(17), fill="#a94e27")

    points = []
    for users in (1, 5, 10, 20):
        values = [
            next(stage[key] for stage in run["stages"] if stage["users"] == users)
            for run in RUNS
        ]
        x = x0 + (users - 1) / 19 * (x1 - x0)
        median = statistics.median(values)
        y = y1 - median / ymax * (y1 - y0)
        low = y1 - min(values) / ymax * (y1 - y0)
        high = y1 - max(values) / ymax * (y1 - y0)
        points.append((x, y))
        draw.line((x, low, x, high), fill=color, width=3)
        draw.line((x - 9, low, x + 9, low), fill=color, width=3)
        draw.line((x - 9, high, x + 9, high), fill=color, width=3)
        centered(draw, x, y1 + 17, str(users), font(18), "#526977")
        centered(draw, x, y - 34 if key == "p95_ms" else y + 13, f"{median:.0f}", font(19, True), color)
    draw.line(points, fill=color, width=5, joint="curve")
    for x, y in points:
        draw.ellipse((x - 7, y - 7, x + 7, y + 7), fill=color, outline="white", width=2)
    centered(draw, (x0 + x1) / 2, bottom - 35, "Clientes simultáneos", font(18), "#526977")


canvas = Image.new("RGB", (1700, 825), "#f6f9fa")
draw = ImageDraw.Draw(canvas)
draw.text((65, 40), "Prueba de carga en el sistema desplegado", font=font(38, True), fill="#152d3b")
draw.text((65, 94), "Mediana de tres ejecuciones; las barras indican el mínimo y el máximo", font=font(22), fill="#526977")
panel(draw, (65, 155, 830, 745), "Caudal observado", "Solicitudes correctas por segundo", "requests_per_s", 20, (0, 5, 10, 15, 20), "#087d82")
panel(draw, (865, 155, 1635, 745), "Tiempo de respuesta", "Latencia p95 (ms)", "p95_ms", 2000, (0, 500, 1000, 1500, 2000), "#254f91", threshold=1000)
draw.text((65, 773), "GET /api/unity/scenes/<qr>/ · 20 s por nivel · 0 errores en 3340 consultas", font=font(20), fill="#526977")
canvas.save(OUTPUT, dpi=(300, 300))
print(OUTPUT)
