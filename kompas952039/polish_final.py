from __future__ import annotations
from pathlib import Path
import hashlib, json, math, sys, time, zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ksapi
from constants import constants as c
import build_drawings_v2 as base

ROOT = Path("native952039").resolve()
OUT = Path("final952039").resolve()
OUT.mkdir(parents=True, exist_ok=True)
LOG = []

def req(v, msg):
    return base.req(v, msg)

def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)

def native_gate(path):
    return base.native_gate(path)

def seg(dc, x1, y1, x2, y2, style=None):
    return base.seg(dc, x1, y1, x2, y2, style)

def text(dc, x, y, s, h=3.0):
    return base.text(dc, x, y, s, h)

def rect(dc, x0, y0, x1, y1, style=None):
    seg(dc, x0, y0, x1, y0, style)
    seg(dc, x1, y0, x1, y1, style)
    seg(dc, x1, y1, x0, y1, style)
    seg(dc, x0, y1, x0, y0, style)

def hatch_rect(dc, x0, y0, x1, y1, spacing=5.0, reverse=False):
    """Simple clipped 45-degree sectional hatching made of native line objects."""
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    h = y1 - y0
    if h <= 0 or x1 <= x0:
        return
    t = x0 - h
    while t <= x1 + 1e-9:
        pts = []
        # x = t + (y-y0), or mirrored for reverse.
        if not reverse:
            candidates = [
                (t, y0),
                (t + h, y1),
                (x0, y0 + (x0 - t)),
                (x1, y0 + (x1 - t)),
            ]
        else:
            # x = t - (y-y0)
            candidates = [
                (t, y0),
                (t - h, y1),
                (x0, y0 + (t - x0)),
                (x1, y0 + (t - x1)),
            ]
        for x, y in candidates:
            if x0 - 1e-7 <= x <= x1 + 1e-7 and y0 - 1e-7 <= y <= y1 + 1e-7:
                if not any(abs(x-p[0]) < 1e-6 and abs(y-p[1]) < 1e-6 for p in pts):
                    pts.append((x, y))
        if len(pts) >= 2:
            # choose farthest pair
            best = None
            for i in range(len(pts)):
                for j in range(i+1, len(pts)):
                    d = (pts[i][0]-pts[j][0])**2 + (pts[i][1]-pts[j][1])**2
                    if best is None or d > best[0]:
                        best = (d, pts[i], pts[j])
            if best and best[0] > 1e-6:
                seg(dc, best[1][0], best[1][1], best[2][0], best[2][1], c.ksCSThin)
        t += spacing

def table(dc, x0, y_top, widths, row_h, rows, font=2.6):
    total = sum(widths)
    n = len(rows)
    y_bottom = y_top - n * row_h
    rect(dc, x0, y_bottom, x0 + total, y_top, c.ksCSThin)
    x = x0
    for w in widths[:-1]:
        x += w
        seg(dc, x, y_bottom, x, y_top, c.ksCSThin)
    for i in range(1, n):
        y = y_top - i * row_h
        seg(dc, x0, y, x0 + total, y, c.ksCSThin)
    for r, row in enumerate(rows):
        y = y_top - (r + 0.72) * row_h
        x = x0
        for j, cell in enumerate(row):
            text(dc, x + 1.5, y, str(cell), font)
            x += widths[j]

def callout(dc, x_text, y_text, x_anchor, y_anchor, label):
    text(dc, x_text, y_text, str(label), 4.0)
    seg(dc, x_text + 4, y_text + 1, x_anchor, y_anchor, c.ksCSThin)

def get_dc(doc):
    d2 = req(ksapi.IKompasDocument2D(doc), "I2D")
    views = req(d2.GetViewsAndLayersManager().GetViews(), "views")
    view = req(views.GetActiveView(), "active view")
    return d2, req(ksapi.IDrawingContainer(view), "drawing container")

def count_dims(d2):
    views = d2.GetViewsAndLayersManager().GetViews()
    total = 0
    for i in range(views.GetCount()):
        v = ksapi.IView(views.GetItem(i))
        sc = ksapi.ISymbols2DContainer(v)
        total += sc.GetLineDimensions().GetCount()
        total += sc.GetDiametralDimensions().GetCount()
        total += sc.GetRadialDimensions().GetCount()
        total += sc.GetAngleDimensions().GetCount()
    return total

def polish_worm(dc):
    rows = [
        ("Параметр", "Обозн.", "Значение"),
        ("Модуль", "m", "12,5 мм"),
        ("Число заходов", "z1", "2"),
        ("Коэф. диаметра", "q", "10"),
        ("Делит. диаметр", "d1", "125 мм"),
        ("Диаметр вершин", "da1", "150 мм"),
        ("Диаметр впадин", "df1", "95 мм"),
        ("Длина нарезки", "b1", "210 мм"),
    ]
    table(dc, 245, 242, [58, 35, 72], 6.0, rows, 2.4)
    text(dc, 245, 188, "Посадки: Ø55 k6 под подшипники; Ø45 h6 под шкив.", 2.8)
    text(dc, 245, 183, "Паз 14x9x70. Кромки притупить 0,5x45°.", 2.8)

def polish_wheel(dc):
    rows = [
        ("Параметр", "Обозн.", "Значение"),
        ("Модуль", "m", "12,5 мм"),
        ("Число зубьев", "z2", "45"),
        ("Делит. диаметр", "d2", "562,5 мм"),
        ("Диаметр вершин", "da2", "587,5 мм"),
        ("Диаметр впадин", "df2", "532,5 мм"),
        ("Ширина венца", "b2", "110 мм"),
        ("Отверстие", "-", "Ø100 H7"),
    ]
    table(dc, 245, 242, [58, 35, 72], 6.0, rows, 2.35)
    # Section hatching in the side view (hub, disk, rim), alternating direction.
    hatch_rect(dc, 307.4, 191.0, 342.6, 205.4, 4.5, False)
    hatch_rect(dc, 307.4, 144.6, 342.6, 159.0, 4.5, False)
    hatch_rect(dc, 321.2, 205.4, 328.8, 253.4, 4.5, True)
    hatch_rect(dc, 321.2, 96.6, 328.8, 144.6, 4.5, True)
    hatch_rect(dc, 307.4, 245.4, 342.6, 269.0, 4.5, False)
    hatch_rect(dc, 307.4, 81.0, 342.6, 104.6, 4.5, False)
    text(dc, 245, 188, "Паз 28x16; ступица и венец показаны в разрезе.", 2.8)

def polish_shaft(dc):
    rows = [
        ("Поверхность", "Посадка / требование"),
        ("Под колесо Ø100", "k6; Ra 1,6"),
        ("Подшипники Ø90", "k6; Ra 1,6"),
        ("Концы Ø85", "h6; Ra 3,2"),
        ("Шпоночный паз", "28x16; lраб=110"),
    ]
    table(dc, 245, 238, [78, 82], 7.0, rows, 2.5)
    text(dc, 245, 197, "Галтели R3...5 согласовать с фасками колец подшипников.", 2.7)
    text(dc, 245, 192, "Неуказанные фаски 1x45°.", 2.7)

def polish_pulley(dc):
    # Enlarged groove profile B, matching the three-groove section already on the sheet.
    x0, y0 = 245.0, 88.0
    text(dc, x0, y0 + 34, "Выносной профиль канавки Б", 3.2)
    seg(dc, x0, y0 + 25, x0 + 9, y0 + 25, c.ksCSNormal)
    seg(dc, x0 + 9, y0 + 25, x0 + 18, y0 + 7, c.ksCSNormal)
    seg(dc, x0 + 18, y0 + 7, x0 + 24, y0 + 7, c.ksCSNormal)
    seg(dc, x0 + 24, y0 + 7, x0 + 33, y0 + 25, c.ksCSNormal)
    seg(dc, x0 + 33, y0 + 25, x0 + 42, y0 + 25, c.ksCSNormal)
    text(dc, x0 + 47, y0 + 23, "b=17", 2.8)
    text(dc, x0 + 47, y0 + 17, "h=11", 2.8)
    text(dc, x0 + 47, y0 + 11, "α=36°", 2.8)
    text(dc, x0 + 47, y0 + 5, "шаг ручьев 24", 2.8)
    text(dc, 245, 65, "Ступица Ø120; отверстие Ø45 H7; паз 14x9x70.", 2.8)

def polish_cover(dc):
    # Native hatch lines in the axial section.
    hatch_rect(dc, 323.8, 211.7, 330.0, 252.2, 4.0, False)
    hatch_rect(dc, 323.8, 97.8, 330.0, 138.3, 4.0, False)
    hatch_rect(dc, 330.0, 211.7, 344.0, 270.5, 4.0, True)
    hatch_rect(dc, 330.0, 79.5, 344.0, 138.3, 4.0, True)
    text(dc, 245, 190, "6 отверстий Ø13 на окружности Ø210, через 60°.", 2.8)
    text(dc, 245, 185, "Центрирующий поясок Ø198; посадка по корпусу.", 2.8)

def polish_assembly(dc):
    # Housing section - visible hatching on the main longitudinal section.
    hatch_rect(dc, 60.0, 70.0, 77.5, 480.0, 6.0, False)
    hatch_rect(dc, 402.5, 70.0, 420.0, 480.0, 6.0, True)
    hatch_rect(dc, 77.5, 70.0, 402.5, 85.0, 6.0, False)
    hatch_rect(dc, 77.5, 480.0, 402.5, 492.0, 6.0, True)

    # Additional visible bearing / cover / seal details around input-shaft supports.
    for xc in (192.5, 332.5):  # centers corresponding approximately to x=-95 and x=185
        rect(dc, xc-8, 112, xc+8, 178, c.ksCSNormal)
        rect(dc, xc-5, 118, xc+5, 172, c.ksCSThin)
        seg(dc, xc-12, 118, xc-8, 118, c.ksCSNormal)
        seg(dc, xc-12, 172, xc-8, 172, c.ksCSNormal)
        seg(dc, xc+8, 118, xc+12, 118, c.ksCSNormal)
        seg(dc, xc+8, 172, xc+12, 172, c.ksCSNormal)

    # Lid fasteners and split line.
    for x in (100, 145, 190, 290, 335, 380):
        seg(dc, x, 477, x, 498, c.ksCSNormal)
        seg(dc, x-3, 498, x+3, 498, c.ksCSNormal)

    # Position continuation. Positions 1-6 already exist on the 03.12 drawing.
    rows = [
        "7  Крышка корпуса",
        "8  Шпонка 14x9x70",
        "9  Шпонка 28x16x125",
        "10 Подшипник 30311 - 2 шт.",
        "11 Подшипник 30318 - 2 шт.",
        "12 Манжета входного вала",
        "13 Манжета выходного вала",
        "14 Болты М12",
        "15 Шайбы 12",
        "16 Пробки резьбовые",
    ]
    y = 565.0
    for line in rows:
        text(dc, 145, y, line, 3.0)
        y -= 4.6

    # Leader callouts for new positions.
    callout(dc, 395, 485, 360, 482, 7)
    callout(dc, 315, 188, 300, 160, 8)
    callout(dc, 682, 340, 660, 315, 9)
    callout(dc, 180, 214, 193, 176, 10)
    callout(dc, 748, 352, 720, 318, 11)
    callout(dc, 340, 118, 332, 130, 12)
    callout(dc, 700, 255, 680, 275, 13)
    callout(dc, 115, 505, 145, 493, 14)
    callout(dc, 430, 505, 380, 493, 15)
    callout(dc, 90, 105, 110, 82, 16)

    # Explicit reference dimension label and assembly notes.
    text(dc, 505, 535, "Справочно: aw = 343,75 мм; червячная пара 2/45; m=12,5.", 3.0)
    text(dc, 505, 529, "Подшипники: 30311 - 2 шт.; 30318 - 2 шт.", 3.0)
    text(dc, 505, 523, "Шкив: 3 ручья, профиль Б, расчетный Ø400.", 3.0)

POLISHERS = {
    "952039_Червяк_A3.cdw": polish_worm,
    "952039_Червячное_колесо_A3.cdw": polish_wheel,
    "952039_Вал_A3.cdw": polish_shaft,
    "952039_Шкив_A3.cdw": polish_pulley,
    "952039_Крышка_A3.cdw": polish_cover,
    "952039_Редуктор_СБ_A1.cdw": polish_assembly,
}

MIN_DIMS = {
    "952039_Червяк_A3.cdw": 8,
    "952039_Червячное_колесо_A3.cdw": 7,
    "952039_Вал_A3.cdw": 8,
    "952039_Шкив_A3.cdw": 6,
    "952039_Крышка_A3.cdw": 7,
    "952039_Редуктор_СБ_A1.cdw": 7,
}

def export_pdf(app, cdw):
    conv = req(app.GetConverterByPath("/opt/ascon/kompas3d-v25/Bin/libPdf2d.so"),
               "PDF converter")
    p = Path(cdw).resolve()
    pdf = p.with_suffix(".pdf")
    pdf.unlink(missing_ok=True)
    rc = conv.Convert(str(p), str(pdf), 0, False)
    req(rc and pdf.is_file() and pdf.stat().st_size > 2000,
        f"{p.name}: PDF export failed")
    log("PDF_FINAL", pdf.name, pdf.stat().st_size)
    return pdf

def polish_one(app, name, fn):
    src = ROOT / name
    native_gate(src)
    docs = req(app.GetDocuments(), "documents")
    doc = req(docs.Open(str(src.resolve()), True, False), f"open {name}")
    d2, dc = get_dc(doc)
    before = count_dims(d2)
    req(before >= MIN_DIMS[name], f"{name}: dimensions lost before polish: {before}")

    fn(dc)
    req(d2.RebuildDocument(), f"{name}: rebuild after polish")

    out = OUT / name
    out.unlink(missing_ok=True)
    req(doc.SaveAs(str(out.resolve())), f"save final {name}")
    close_ok = True
    try:
        doc.Close(c.kdDoNotSaveChanges)
    except Exception:
        close_ok = False
    native_gate(out)

    chk = req(docs.Open(str(out.resolve()), True, False), f"reopen final {name}")
    d2c = req(ksapi.IKompasDocument2D(chk), "reopen I2D")
    req(d2c.RebuildDocument(), f"{name}: reopened rebuild")
    dims = count_dims(d2c)
    req(dims >= MIN_DIMS[name], f"{name}: dimensions lost after polish: {dims}")
    try:
        chk.Close(c.kdDoNotSaveChanges)
    except Exception:
        pass

    pdf = export_pdf(app, out)
    log("FINAL_OK", name, "dims", dims, "size", out.stat().st_size, "close", close_ok)
    return out, pdf, dims

def main():
    app = None
    for _ in range(60):
        app = ksapi.GetKompas()
        if app is not None:
            break
        time.sleep(1)
    req(app, "KOMPAS API")
    try:
        app.SetHideMessage(c.ksHideMessageYes)
    except Exception:
        pass
    log("APP", app.GetApplicationName(True), app.GetBuildNumber())

    records = []
    for name, fn in POLISHERS.items():
        cdw, pdf, dims = polish_one(app, name, fn)
        records.append({
            "cdw": cdw.name,
            "pdf": pdf.name,
            "dimensions": dims,
            "cdw_size": cdw.stat().st_size,
            "cdw_sha256": hashlib.sha256(cdw.read_bytes()).hexdigest(),
            "pdf_size": pdf.stat().st_size,
            "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        })

    (OUT / "952039_final_drawings_manifest.json").write_text(
        json.dumps({"order": 952039, "drawings": records}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    (OUT / "952039_final_polish.log").write_text(
        "\n".join(LOG) + "\nRESULT=FINAL_DRAWINGS_952039_PASS\n",
        encoding="utf-8")
    print("RESULT=FINAL_DRAWINGS_952039_PASS")

if __name__ == "__main__":
    main()
