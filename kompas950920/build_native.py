import os, sys, json, gzip, base64, glob, traceback

BIN = "/opt/ascon/kompas3d-v25/Bin"
sys.path.insert(0, BIN)
import ksapi
from constants import constants as c

ROOT = os.environ.get("GITHUB_WORKSPACE", os.getcwd())
payload_path = os.path.join(ROOT, "kompas950920", "geometry.json.gz.b64")
out_dir = os.path.join(ROOT, "out")
os.makedirs(out_dir, exist_ok=True)
dst = os.path.join(out_dir, "950920_Схема_исправлено.cdw")
png = os.path.join(out_dir, "950920_Схема_исправлено.png")

with open(payload_path, "rt", encoding="utf-8") as f:
    geom = json.loads(gzip.decompress(base64.b64decode(f.read().strip())).decode("utf-8"))

print("REVISION3_CT_UGO_FIX", "SOURCE_SAMPLE_STYLE", flush=True)
print("GEOMETRY_COUNTS", {k: len(v) for k, v in geom.items()}, flush=True)

app = ksapi.GetKompas()
if app is None:
    raise RuntimeError("KOMPAS Invisible API is not connected")
print("APPLICATION", app.GetApplicationName(True), flush=True)
print("BUILD", app.GetBuildNumber(), flush=True)

docs = app.GetDocuments()
doc = docs.Add(c.ksDocumentDrawing, True)
print("DRAWING_CREATE_ADD", doc, flush=True)
if doc is None:
    doc = docs.AddWithDefaultSettings(c.ksDocumentDrawing, True)
    print("DRAWING_CREATE_DEFAULT", doc, flush=True)
if doc is None:
    raise RuntimeError("Could not create ksDocumentDrawing by Add or AddWithDefaultSettings")

try:
    doc.SetAuthor("Качанова Полина Сергеевна")
except Exception as e:
    print("SetAuthor warning", repr(e), flush=True)

# A1 landscape, native KOMPAS GOST first-sheet frame.
sheets = doc.GetLayoutSheets()
sheet = sheets.GetItem(0)
lyt_candidates = [
    "/opt/ascon/kompas3d-v25/Sys/GRAPHIC_2023.LYT",
    "/opt/ascon/kompas3d-v25/Sys/Graphic_2023.lyt",
]
lyt_candidates += glob.glob("/opt/ascon/kompas3d-v25/Sys/*GRAPHIC*.LYT")
lyt = next((p for p in lyt_candidates if os.path.exists(p)), None)
print("LAYOUT_LIBRARY_CANDIDATE", lyt, flush=True)
if lyt:
    sheet.SetLayoutLibraryFileName(lyt)
    sheet.SetLayoutStyleNumber(1)
fmt = sheet.GetFormat()
fmt.SetFormat(c.ksFormatA1)
fmt.SetVerticalOrientation(False)
sheet.Update()
print("SHEET_CONFIGURED", sheet.GetLayoutStyleNumber(), sheet.GetLayoutLibraryFileName(), flush=True)

# Fill the native title block instead of keeping the hand-built DXF stamp.
stamp = sheet.GetStamp()
stamp_values = {
    1: "Главная схема электрических соединений\nподстанции горного района",
    2: "Пз-423.01.19.00.00 Э3",
    6: "б/м",
    8: "1",
    9: "ЮУрГУ\nКафедра ЭССиСЭ",
    110: "Качанова",
    111: "Заварухин",
    130: "2026",
    131: "2026",
}
for cell, value in stamp_values.items():
    try:
        stamp.GetText(cell).SetStr(value)
    except Exception as e:
        print("STAMP_WARNING", cell, repr(e), flush=True)
stamp.Update()

d2 = ksapi.IKompasDocument2D(doc)
view = d2.GetViewsAndLayersManager().GetViews().GetActiveView()
dc = ksapi.IDrawingContainer(view)

style_normal = c.ksCSNormal
style_thick = getattr(c, "ksCSThick", c.ksCSNormal)

created_lines = []
for x1, y1, x2, y2, sty in geom["lines"]:
    s = dc.GetLineSegments().Add()
    s.SetX1(x1); s.SetY1(y1); s.SetX2(x2); s.SetY2(y2)
    s.SetStyle(style_thick if sty == "thick" else style_normal)
    s.Update()
    created_lines.append(s)

created_circles = []

# The previous reconstruction represented current transformers as three
# tangent circles. That is not the UGO used in the supplied RGR example.
# Remove those placeholders and draw a compact three-phase CT set with
# winding loops, following the graphical convention in the source sample.
ct_raw = []
for xc, yc, r in geom["circles"]:
    if abs(r - 1.65) < 0.05:
        ct_raw.append((float(xc), float(yc)))
        continue
    ci = dc.GetCircles().Add()
    ci.SetXc(xc); ci.SetYc(yc); ci.SetRadius(r); ci.SetStyle(style_normal); ci.Update()
    created_circles.append(ci)

def add_seg(x1, y1, x2, y2):
    q = dc.GetLineSegments().Add()
    q.SetX1(float(x1)); q.SetY1(float(y1)); q.SetX2(float(x2)); q.SetY2(float(y2))
    q.SetStyle(style_normal)
    q.Update()
    created_lines.append(q)

def coil_polyline(points):
    for a, b in zip(points, points[1:]):
        add_seg(a[0], a[1], b[0], b[1])

def add_vertical_ct(cx, cy):
    # Three phase conductors, each with three secondary-winding loops.
    # Overall height ~= 20 mm to fit the existing equipment spacing.
    for px in (cx - 3.8, cx, cx + 3.8):
        add_seg(px, cy - 10.0, px, cy + 10.0)
        for dy in (-6.0, 0.0, 6.0):
            yy = cy + dy
            coil_polyline([
                (px, yy - 2.1),
                (px - 1.7, yy - 1.5),
                (px - 2.6, yy),
                (px - 1.7, yy + 1.5),
                (px, yy + 2.1),
            ])

def add_horizontal_ct(cx, cy):
    # Same UGO rotated by 90 degrees for the sectional-breaker circuit.
    for py in (cy - 3.8, cy, cy + 3.8):
        add_seg(cx - 10.0, py, cx + 10.0, py)
        for dx in (-6.0, 0.0, 6.0):
            xx = cx + dx
            coil_polyline([
                (xx - 2.1, py),
                (xx - 1.5, py + 1.7),
                (xx, py + 2.6),
                (xx + 1.5, py + 1.7),
                (xx + 2.1, py),
            ])

# Base CT placeholders come in groups of three circles with the same x and
# y spacing 3 mm. Their centres are 1.7 mm left of the actual conductor.
by_x = {}
for x, y in ct_raw:
    by_x.setdefault(round(x, 3), []).append(y)

ct_centres = []
for x, ys in sorted(by_x.items()):
    ys = sorted(ys)
    i = 0
    while i + 2 < len(ys):
        trio = ys[i:i+3]
        if abs((trio[1] - trio[0]) - 3.0) < 0.1 and abs((trio[2] - trio[1]) - 3.0) < 0.1:
            ct_centres.append((x + 1.7, sum(trio) / 3.0))
            i += 3
        else:
            i += 1

for cx, cy in ct_centres:
    add_vertical_ct(cx, cy)

# STO 56947007-29.240.30.047-2010, scheme 110-9, item 15 requires CTs
# in every connection and in the sectional-breaker circuit.
add_horizontal_ct(463.0, 448.0)  # QCB1, 110 kV
add_horizontal_ct(463.0, 215.0)  # QCB2, 6.3 kV
print("CT_UGO_REBUILT", "base_sets", len(ct_centres), "section_sets", 2, flush=True)

text_failures = []
for x, y, txt, h, align, angle in geom["texts"]:
    try:
        t = dc.GetDrawingTexts().Add()
        t.SetX(x); t.SetY(y)
        if angle:
            t.SetAngle(angle)
        tx = ksapi.IText(t)
        line = tx.Add()
        try:
            line.SetAlign(int(align))
        except Exception:
            try:
                ksapi.ITextLine(line).SetAlign(int(align))
            except Exception as ee:
                print("TEXT_ALIGN_WARNING", txt, repr(ee), flush=True)
        item = line.Add()
        item.SetStr(txt)
        ksapi.ITextFont(item).SetHeight(h)
        t.Update()
    except Exception as e:
        text_failures.append((txt, repr(e)))
        print("TEXT_FAILURE", repr(txt), repr(e), flush=True)

if text_failures:
    raise RuntimeError(f"Failed to create {len(text_failures)} texts")

# Filled connection dots. The original DXF hatches are all solid full circles.
fill_failures = []
for xc, yc, r in geom["fills"]:
    try:
        ci = dc.GetCircles().Add()
        ci.SetXc(xc); ci.SetYc(yc); ci.SetRadius(r); ci.SetStyle(style_normal); ci.Update()
        grp = dc.GetDrawingContours().MakeEncloseContours([ci], xc, yc, False)
        col = dc.GetColourings().Add()
        col.SetColouringType(c.ksColouringSolid)
        col.SetColor1(0)
        ksapi.IBoundariesObject(col).AddBoundaries(grp.GetObjects([0]), True)
        col.Update()
    except Exception as e:
        fill_failures.append(((xc, yc, r), repr(e)))
        print("FILL_WARNING", xc, yc, r, repr(e), flush=True)

print("OBJECT_COUNTS_BEFORE_SAVE",
      "lines", dc.GetLineSegments().GetCount(),
      "circles", dc.GetCircles().GetCount(),
      "texts", dc.GetDrawingTexts().GetCount(),
      "colourings", dc.GetColourings().GetCount(),
      flush=True)

if os.path.exists(dst):
    os.remove(dst)
ok = doc.SaveAs(dst)
print("SAVEAS_RESULT", ok, flush=True)
print("SAVED_EXISTS", os.path.exists(dst), os.path.getsize(dst) if os.path.exists(dst) else 0, flush=True)
if not os.path.exists(dst) or os.path.getsize(dst) < 4096:
    raise RuntimeError("Native CDW was not written or is unexpectedly small")

try:
    doc.Close(c.kdDoNotSaveChanges)
except Exception:
    traceback.print_exc()

check = docs.Open(dst, True, True)
if check is None:
    raise RuntimeError("KOMPAS could not reopen its generated CDW")

dtype = check.GetDocumentType()
print("REOPEN_TYPE", dtype, "EXPECTED", c.ksDocumentDrawing, flush=True)
print("REOPEN_NAME", check.GetName(), flush=True)
print("REOPEN_PATH", check.GetFullPath(), flush=True)
print("REOPEN_AUTHOR", check.GetAuthor(), flush=True)
if dtype != c.ksDocumentDrawing:
    raise RuntimeError(f"Reopened file has wrong document type: {dtype}")

check2d = ksapi.IKompasDocument2D(check)
check_view = check2d.GetViewsAndLayersManager().GetViews().GetActiveView()
check_dc = ksapi.IDrawingContainer(check_view)
print("OBJECT_COUNTS_REOPENED",
      "lines", check_dc.GetLineSegments().GetCount(),
      "circles", check_dc.GetCircles().GetCount(),
      "texts", check_dc.GetDrawingTexts().GetCount(),
      "colourings", check_dc.GetColourings().GetCount(),
      flush=True)

# Raster proof produced by KOMPAS itself from the reopened CDW.
try:
    if os.path.exists(png):
        os.remove(png)
    rp = ksapi.IRasterConvertParameters(check.GetInterface(c.ksObjectRasterConvertParameters))
    rp.SetRasterFormat(c.ksRasterFormatPNG)
    rp.SetResolution(120)
    rp.SetColorBPP(24)
    rp.SetColorType(1)
    rr = check.SaveAsToRasterFormat(png, rp)
    print("PNG_EXPORT_RESULT", rr, os.path.exists(png), os.path.getsize(png) if os.path.exists(png) else 0, flush=True)
except Exception as e:
    print("PNG_EXPORT_WARNING", repr(e), flush=True)
    traceback.print_exc()

try:
    check.Close(c.kdDoNotSaveChanges)
except Exception:
    pass

print("NATIVE_CDW_OK", os.path.getsize(dst), flush=True)
