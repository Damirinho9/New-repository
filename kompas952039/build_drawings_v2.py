from __future__ import annotations
from pathlib import Path
import hashlib, math, time, zipfile
import ksapi
from constants import constants as c

ROOT = Path("native952039").resolve()
ROOT.mkdir(parents=True, exist_ok=True)
LOG = []

def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)

def req(v, msg):
    if v is None or (isinstance(v, bool) and not v):
        raise RuntimeError(msg)
    return v

def native_gate(path):
    p = Path(path)
    req(p.is_file() and p.stat().st_size > 1024, f"{p.name}: missing/small")
    req(zipfile.is_zipfile(p), f"{p.name}: not native KOMPAS container")
    with zipfile.ZipFile(p) as z:
        req(z.testzip() is None, f"{p.name}: CRC error")
        names = set(z.namelist())
        req("Contents" in names and "FileInfo" in names, f"{p.name}: core members missing")
    return p

def update_obj(obj):
    try:
        return obj.Update()
    except Exception:
        try:
            return ksapi.IDrawingObject(obj).Update()
        except Exception:
            return True

def system_view(doc):
    d2 = req(ksapi.IKompasDocument2D(doc), "I2D")
    views = req(d2.GetViewsAndLayersManager().GetViews(), "views")
    return d2, views, req(ksapi.IView(views.GetItem(0)), "system view")

def add_view(views, name, x, y, scale):
    vt = getattr(c, "vt_Arbitrary", 2)
    raw = views.Add(vt)
    if raw is None:
        raw = views.Add(0)
    v = req(ksapi.IView(raw), f"create view {name}")
    v.SetName(name)
    v.SetScale(float(scale))
    v.SetX(float(x))
    v.SetY(float(y))
    v.SetVisible(True)
    try: v.SetPrintable(True)
    except Exception: pass
    v.SetCurrent(True)
    update_obj(v)
    log("USER_VIEW", name, "num", v.GetNumber(), "scale", v.GetScale(), "x", v.GetX(), "y", v.GetY())
    return v

def containers(view):
    return req(ksapi.IDrawingContainer(view), "drawing container"), req(ksapi.ISymbols2DContainer(view), "symbols container")

def seg(dc, x1, y1, x2, y2, style=None):
    q = req(dc.GetLineSegments().Add(), "line")
    q.SetX1(float(x1)); q.SetY1(float(y1)); q.SetX2(float(x2)); q.SetY2(float(y2))
    q.SetStyle(c.ksCSNormal if style is None else style)
    req(q.Update(), "line update")
    return q

def circle(dc, xc, yc, r, style=None, axes=False):
    q = req(dc.GetCircles().Add(), "circle")
    q.SetXc(float(xc)); q.SetYc(float(yc)); q.SetRadius(float(r))
    q.SetStyle(c.ksCSNormal if style is None else style)
    req(q.Update(), "circle update")
    if axes:
        seg(dc, xc-r-8, yc, xc+r+8, yc, c.ksCSAxial)
        seg(dc, xc, yc-r-8, xc, yc+r+8, c.ksCSAxial)
    return q

def text(dc, x, y, s, height=3.5):
    t = req(dc.GetDrawingTexts().Add(), "drawing text")
    t.SetX(float(x)); t.SetY(float(y))
    item = req(ksapi.IText(t).Add().Add(), "text item")
    item.SetStr(str(s))
    ksapi.ITextFont(item).SetHeight(float(height))
    req(t.Update(), "text update")
    return t

def ldim(sc, x1, y1, x2, y2, x3, y3, orient, prefix=None, under=None):
    ld = req(sc.GetLineDimensions().Add(), "line dimension")
    ld.SetX1(float(x1)); ld.SetY1(float(y1)); ld.SetX2(float(x2)); ld.SetY2(float(y2))
    ld.SetX3(float(x3)); ld.SetY3(float(y3)); ld.SetOrientation(orient)
    dt = ksapi.IDimensionText(ld)
    if prefix:
        try: dt.GetPrefix().SetStr(prefix)
        except Exception: pass
    if under:
        try: dt.GetTextUnder().SetStr(under)
        except Exception: pass
    req(ld.Update(), "line dimension update")
    return ld

def ddim(sc, xc, yc, r, ang=0, prefix=None, half=False):
    dd = req(sc.GetDiametralDimensions().Add(), "diametral dimension")
    dd.SetXc(float(xc)); dd.SetYc(float(yc)); dd.SetRadius(float(r)); dd.SetAngle(float(ang))
    dd.SetDimensionType(bool(half))
    if prefix:
        try: ksapi.IDimensionText(dd).GetPrefix().SetStr(prefix)
        except Exception: pass
    req(dd.Update(), "diametral dimension update")
    return dd

def note_block(dc, x, y, lines, height=3.5, step=5.0, title=None):
    yy = float(y)
    if title:
        text(dc, x, yy, title, height+0.3)
        yy -= step+1
    for s in lines:
        text(dc, x, yy, s, height)
        yy -= step
    return yy

def sheet_setup(doc, fmt, title, designation, scale_text, material=""):
    try: doc.SetAuthor("")
    except Exception: pass
    sheet = req(doc.GetLayoutSheets().GetItem(0), "layout sheet")
    candidates = [
        "/opt/ascon/kompas3d-v25/Sys/GRAPHIC_2023.LYT",
        "/opt/ascon/kompas3d-v25/Sys/Graphic_2023.lyt",
    ]
    import glob
    candidates += glob.glob("/opt/ascon/kompas3d-v25/Sys/*GRAPHIC*.LYT")
    lyt = next((p for p in candidates if Path(p).is_file()), None)
    if lyt:
        sheet.SetLayoutLibraryFileName(lyt)
        sheet.SetLayoutStyleNumber(1)
    f = req(sheet.GetFormat(), "format")
    f.SetFormat(fmt)
    f.SetVerticalOrientation(False)
    req(sheet.Update(), "sheet update")
    st = req(sheet.GetStamp(), "stamp")
    values = {
        1: title,
        2: designation,
        3: material,
        6: scale_text,
        8: "1",
        9: "АГТУ\nКафедра общеинженерных дисциплин и наземного транспорта",
        130: "2026",
        131: "2026",
    }
    for cell, value in values.items():
        if not value: continue
        try: st.GetText(cell).SetStr(value)
        except Exception as e: log("STAMP_WARN", cell, repr(e))
    try: st.Update()
    except Exception as e: log("STAMP_UPDATE_WARN", repr(e))

def new_drawing(app, fmt, title, designation, scale_text, material=""):
    docs = req(app.GetDocuments(), "documents")
    doc = docs.AddWithDefaultSettings(c.ksDocumentDrawing, True)
    if doc is None: doc = docs.Add(c.ksDocumentDrawing, True)
    doc = req(doc, "new drawing")
    sheet_setup(doc, fmt, title, designation, scale_text, material)
    d2, views, sys = system_view(doc)
    sys.SetCurrent(True)
    update_obj(sys)
    return doc, d2, views, sys

def save_drawing(app, doc, d2, path):
    req(d2.RebuildDocument(), f"{Path(path).name}: rebuild")
    p = Path(path).resolve()
    if p.exists(): p.unlink()
    req(doc.SaveAs(str(p)), f"save {p.name}")
    native_gate(p)
    log("SAVED_V2", p.name, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
    try: doc.Close(c.kdDoNotSaveChanges)
    except Exception: pass
    # Reopen and verify dimension objects across all views.
    docs = req(app.GetDocuments(), "documents")
    chk = req(docs.Open(str(p), True, False), f"reopen {p.name}")
    d2c = req(ksapi.IKompasDocument2D(chk), "reopen I2D")
    req(d2c.RebuildDocument(), f"{p.name}: rebuild reopened")
    vv = req(d2c.GetViewsAndLayersManager().GetViews(), "reopen views")
    dims = 0
    for i in range(vv.GetCount()):
        v = ksapi.IView(vv.GetItem(i))
        sc = ksapi.ISymbols2DContainer(v)
        dims += sc.GetLineDimensions().GetCount()
        dims += sc.GetDiametralDimensions().GetCount()
        dims += sc.GetRadialDimensions().GetCount()
        dims += sc.GetAngleDimensions().GetCount()
    log("DIMENSION_COUNT", p.name, dims)
    req(dims >= 4, f"{p.name}: too few native dimensions ({dims})")
    try: chk.Close(c.kdDoNotSaveChanges)
    except Exception: pass
    conv = req(app.GetConverterByPath("/opt/ascon/kompas3d-v25/Bin/libPdf2d.so"), "PDF converter")
    pdf = p.with_suffix(".pdf")
    if pdf.exists(): pdf.unlink()
    rc = conv.Convert(str(p), str(pdf), 0, False)
    req(rc and pdf.is_file() and pdf.stat().st_size > 2000, f"{p.name}: PDF export")
    log("PDF_V2", pdf.name, pdf.stat().st_size)
    return p

def outline_step(dc, xs, rs):
    # xs has N+1 boundaries, rs has N radii.
    top = []
    for i, r in enumerate(rs):
        x0, x1 = xs[i], xs[i+1]
        if not top:
            top.append((x0, r))
        top.append((x1, r))
        if i+1 < len(rs):
            top.append((x1, rs[i+1]))
    bot = [(x, -y) for x, y in reversed(top)]
    pts = top + bot
    for a, b in zip(pts, pts[1:] + pts[:1]):
        seg(dc, a[0], a[1], b[0], b[1])
    seg(dc, xs[0]-12, 0, xs[-1]+12, 0, c.ksCSAxial)

def dim_vertical_diameter(sc, x, r, xline, prefix="Ø"):
    return ldim(sc, x, -r, x, r, xline, 0, c.ksLinDVertical, prefix=prefix)

def draw_worm(app):
    doc,d2,views,sys = new_drawing(app,c.ksFormatA3,"Червяк","КР.ПМ.15.03.02.87.02","1:2","Сталь 45 ГОСТ 1050-2013")
    dcs,_ = containers(sys)
    note_block(dcs, 274, 270, [
        "z1 = 2; m = 12,5 мм; q = 10",
        "d1 = 125 мм; da1 = 150 мм; df1 = 95 мм",
        "Шпоночный паз 14x9x70",
        "Фаски 1x45°; галтели R3...5",
        "Неуказанная шероховатость Ra 6,3",
    ], 3.2, 5.0, "Технические данные")
    v=add_view(views,"Главный вид",190,175,0.5)
    dc,sc=containers(v)
    xs=[-205,-125,-60,150,215,285]; rs=[22.5,27.5,75,27.5,22.5]
    outline_step(dc,xs,rs)
    # Pitch/root reference lines on worm portion.
    seg(dc,-60,62.5,150,62.5,c.ksCSDashed); seg(dc,-60,-62.5,150,-62.5,c.ksCSDashed)
    seg(dc,-60,47.5,150,47.5,c.ksCSThin); seg(dc,-60,-47.5,150,-47.5,c.ksCSThin)
    for xx in range(-52,151,18):
        seg(dc,xx,-75,min(xx+18,150),75,c.ksCSThin)
    # Length chain and overall.
    y1=-92
    for a,b in zip(xs,xs[1:]):
        ldim(sc,a,0,b,0,(a+b)/2,y1,c.ksLinDHorizontal)
    ldim(sc,xs[0],0,xs[-1],0,40,-118,c.ksLinDHorizontal)
    dim_vertical_diameter(sc,-165,22.5,-190)
    dim_vertical_diameter(sc,-92,27.5,-112)
    dim_vertical_diameter(sc,45,75,105)
    # End view for keyway.
    ve=add_view(views,"Торец",345,178,1.0)
    dce,sce=containers(ve)
    circle(dce,0,0,22.5,axes=True)
    seg(dce,-7,22.5,-7,18); seg(dce,7,22.5,7,18); seg(dce,-7,18,7,18)
    ddim(sce,0,0,22.5,35)
    ldim(sce,-7,18,7,18,0,30,c.ksLinDHorizontal)
    return save_drawing(app,doc,d2,ROOT/"952039_Червяк_A3.cdw")

def draw_shaft(app):
    doc,d2,views,sys = new_drawing(app,c.ksFormatA3,"Вал выходной","КР.ПМ.15.03.02.87.03","1:2","Сталь 45 ГОСТ 1050-2013")
    dcs,_=containers(sys)
    note_block(dcs,274,270,[
        "Посадка колеса Ø100 k6",
        "Подшипниковые шейки Ø90 k6",
        "Выходные концы Ø85",
        "Шпоночный паз 28x16, рабочая длина 110 мм",
        "Галтели R3...5; Ra посадочных шеек 1,6",
    ],3.2,5.0,"Технические данные")
    v=add_view(views,"Главный вид",190,175,0.5)
    dc,sc=containers(v)
    xs=[-220,-130,-60,60,130,220]; rs=[42.5,45,50,45,42.5]
    outline_step(dc,xs,rs)
    # Keyway in the wheel seat, conventional longitudinal representation.
    seg(dc,-55,50,-55,42,c.ksCSNormal); seg(dc,55,50,55,42,c.ksCSNormal); seg(dc,-55,42,55,42,c.ksCSNormal)
    y=-72
    for a,b in zip(xs,xs[1:]):
        ldim(sc,a,0,b,0,(a+b)/2,y,c.ksLinDHorizontal)
    ldim(sc,xs[0],0,xs[-1],0,0,-98,c.ksLinDHorizontal)
    dim_vertical_diameter(sc,-175,42.5,-202)
    dim_vertical_diameter(sc,-95,45,-115)
    dim_vertical_diameter(sc,0,50,75)
    ldim(sc,-55,50,55,50,0,72,c.ksLinDHorizontal)
    ve=add_view(views,"Сечение шпоночного паза",345,178,1.0)
    dce,sce=containers(ve)
    circle(dce,0,0,50,axes=True)
    seg(dce,-14,50,-14,42); seg(dce,14,50,14,42); seg(dce,-14,42,14,42)
    ddim(sce,0,0,50,35)
    ldim(sce,-14,42,14,42,0,62,c.ksLinDHorizontal)
    return save_drawing(app,doc,d2,ROOT/"952039_Вал_A3.cdw")

def draw_wheel(app):
    doc,d2,views,sys = new_drawing(app,c.ksFormatA3,"Колесо червячное","КР.ПМ.15.03.02.87.01","1:2,5","Венец БрА9Ж3Л; ступица Сталь 45")
    dcs,_=containers(sys)
    note_block(dcs,258,278,[
        "m = 12,5 мм; z2 = 45; q = 10",
        "d2 = 562,5 мм; da2 = 587,5 мм; df2 = 532,5 мм",
        "Отверстие Ø100 H7",
        "Шпоночный паз 28x16",
        "Неуказанная шероховатость Ra 6,3",
    ],3.1,4.7,"Технические данные")
    vf=add_view(views,"Вид спереди",132,165,0.4)
    dc,sc=containers(vf)
    outer=circle(dc,0,0,293.75,axes=True)
    pitch=circle(dc,0,0,281.25,c.ksCSDashed)
    root=circle(dc,0,0,266.25,c.ksCSThin)
    circle(dc,0,0,245,c.ksCSNormal)
    circle(dc,0,0,220,c.ksCSNormal)
    circle(dc,0,0,95,c.ksCSNormal)
    bore=circle(dc,0,0,50,c.ksCSNormal)
    seg(dc,-14,50,-14,58); seg(dc,14,50,14,58); seg(dc,-14,58,14,58)
    ddim(sc,0,0,293.75,20)
    ddim(sc,0,0,281.25,50)
    ddim(sc,0,0,266.25,80)
    ddim(sc,0,0,50,140)
    ldim(sc,-14,58,14,58,0,76,c.ksLinDHorizontal)
    vs=add_view(views,"Вид сбоку",330,165,0.4)
    dc2,sc2=containers(vs)
    # Hub, disk and rim side silhouettes.
    for x0,x1,r in [(-55,55,95),(-12,12,245),(-55,55,293.75)]:
        seg(dc2,x0,-r,x1,-r); seg(dc2,x1,-r,x1,r); seg(dc2,x1,r,x0,r); seg(dc2,x0,r,x0,-r)
    seg(dc2,-70,0,70,0,c.ksCSAxial)
    ldim(sc2,-55,-293.75,55,-293.75,0,-325,c.ksLinDHorizontal)
    ldim(sc2,-12,-245,12,-245,0,-275,c.ksLinDHorizontal)
    return save_drawing(app,doc,d2,ROOT/"952039_Червячное_колесо_A3.cdw")

def draw_pulley(app):
    doc,d2,views,sys = new_drawing(app,c.ksFormatA3,"Шкив клиноременный","КР.ПМ.15.03.02.87.04","1:2","СЧ20")
    dcs,_=containers(sys)
    note_block(dcs,270,278,[
        "Расчетный диаметр 400 мм",
        "3 ручья под ремень сечения Б",
        "Ширина профиля ремня 17 мм; высота 11 мм",
        "Угол канавки 36°",
        "Отверстие Ø45 H7; шпоночный паз 14x9x70",
    ],3.1,4.7,"Технические данные")
    vf=add_view(views,"Вид спереди",130,165,0.5)
    dc,sc=containers(vf)
    circle(dc,0,0,200,axes=True)
    circle(dc,0,0,60,c.ksCSNormal)
    circle(dc,0,0,22.5,c.ksCSNormal)
    for a in range(0,360,60):
        aa=math.radians(a)
        seg(dc,60*math.cos(aa),60*math.sin(aa),180*math.cos(aa),180*math.sin(aa),c.ksCSThin)
    seg(dc,-7,22.5,-7,28); seg(dc,7,22.5,7,28); seg(dc,-7,28,7,28)
    ddim(sc,0,0,200,20)
    ddim(sc,0,0,22.5,140)
    ddim(sc,0,0,60,80)
    vs=add_view(views,"Профиль ручьев",328,165,0.5)
    dc2,sc2=containers(vs)
    # Side contour: 78 mm total, 3 V-grooves with 24 mm pitch.
    centers=[-24,0,24]
    top=[(-39,200)]
    for cc in centers:
        top += [(cc-9,200),(cc,188),(cc+9,200)]
    top += [(39,200)]
    bot=[(x,-y) for x,y in top]
    for pts in (top,bot):
        for a,b in zip(pts,pts[1:]): seg(dc2,a[0],a[1],b[0],b[1])
    seg(dc2,-39,-200,-39,200); seg(dc2,39,-200,39,200); seg(dc2,-55,0,55,0,c.ksCSAxial)
    ldim(sc2,-39,-200,39,-200,0,-230,c.ksLinDHorizontal)
    ldim(sc2,-24,200,0,200,-12,230,c.ksLinDHorizontal)
    ldim(sc2,-9,200,9,200,0,250,c.ksLinDHorizontal)
    return save_drawing(app,doc,d2,ROOT/"952039_Шкив_A3.cdw")

def draw_cover(app):
    doc,d2,views,sys = new_drawing(app,c.ksFormatA3,"Крышка подшипника","КР.ПМ.15.03.02.87.05","1:1","СЧ20")
    dcs,_=containers(sys)
    note_block(dcs,270,278,[
        "Наружный диаметр Ø245",
        "Центрирующий поясок Ø198",
        "Отверстие под вал Ø94",
        "6 отв. Ø13 равнорасп. на Ø210",
        "Фланец 18 мм; поясок 8 мм",
        "Неуказанная шероховатость Ra 6,3",
    ],3.0,4.5,"Технические данные")
    vf=add_view(views,"Вид спереди",132,165,1.0)
    dc,sc=containers(vf)
    circle(dc,0,0,122.5,axes=True)
    circle(dc,0,0,99,c.ksCSNormal)
    circle(dc,0,0,47,c.ksCSNormal)
    circle(dc,0,0,105,c.ksCSDashed)
    holes=[]
    for a in range(0,360,60):
        aa=math.radians(a)
        holes.append(circle(dc,105*math.cos(aa),105*math.sin(aa),6.5,c.ksCSNormal))
    ddim(sc,0,0,122.5,15)
    ddim(sc,0,0,99,55)
    ddim(sc,0,0,47,130)
    ddim(sc,0,0,105,95,prefix="Болт. окр. ")
    # Hole dimension based on top hole.
    ddim(sc,0,105,6.5,0,prefix="6 отв. ")
    vs=add_view(views,"Разрез",330,165,1.0)
    dc2,sc2=containers(vs)
    # Axial x, radial y.
    pts=[(-8,47),(-8,99),(0,99),(0,122.5),(18,122.5),(18,47)]
    bot=[(x,-y) for x,y in reversed(pts)]
    poly=pts+bot
    for a,b in zip(poly,poly[1:]+poly[:1]): seg(dc2,a[0],a[1],b[0],b[1])
    seg(dc2,-20,0,30,0,c.ksCSAxial)
    ldim(sc2,-8,-122.5,18,-122.5,5,-145,c.ksLinDHorizontal)
    ldim(sc2,0,-122.5,18,-122.5,9,-165,c.ksLinDHorizontal)
    ldim(sc2,-8,-99,0,-99,-4,-118,c.ksLinDHorizontal)
    return save_drawing(app,doc,d2,ROOT/"952039_Крышка_A3.cdw")

def draw_assembly(app):
    doc,d2,views,sys = new_drawing(app,c.ksFormatA1,"Редуктор червячный. Сборочный чертеж","КР.ПМ.15.03.02.87.СБ","1:2","")
    dcs,_=containers(sys)
    # Parts table and technical requirements in sheet coordinates.
    note_block(dcs,20,92,[
        "1  Корпус редуктора",
        "2  Вал-червяк",
        "3  Червячное колесо",
        "4  Вал выходной",
        "5  Шкив ведомый",
        "6  Крышки и подшипниковые узлы",
    ],3.2,5.0,"Поз.  Наименование")
    note_block(dcs,555,126,[
        "1. Перед сборкой промыть детали и смазать посадочные поверхности.",
        "2. Осевой зазор подшипников отрегулировать крышками.",
        "3. Залить масло до контрольного уровня.",
        "4. Неуказанные предельные отклонения - по ГОСТ 30893.1-m.",
        "5. После сборки проверить плавность вращения валов.",
    ],3.1,5.0,"Технические требования")
    vf=add_view(views,"Продольный разрез",260,300,0.5)
    dc,sc=containers(vf)
    # Housing corrected to clear the wheel.
    H=865.0
    seg(dc,-360,0,360,0); seg(dc,360,0,360,H); seg(dc,360,H,-360,H); seg(dc,-360,H,-360,0)
    # Split line / lid.
    seg(dc,-360,820,360,820,c.ksCSThin)
    # Worm shaft in XZ projection at z=150.
    xs=[-205,-125,-60,150,215,285]; rs=[22.5,27.5,75,27.5,22.5]
    for i,r in enumerate(rs):
        x0,x1=xs[i],xs[i+1]
        seg(dc,x0,150+r,x1,150+r); seg(dc,x0,150-r,x1,150-r)
        if i==0: seg(dc,x0,150-r,x0,150+r)
        seg(dc,x1,150-r,x1,150+r)
    seg(dc,-225,150,305,150,c.ksCSAxial)
    # Worm wheel in front projection.
    circle(dc,0,493.75,293.75,axes=False)
    circle(dc,0,493.75,95,c.ksCSNormal)
    circle(dc,0,493.75,50,c.ksCSNormal)
    seg(dc,-315,493.75,315,493.75,c.ksCSAxial); seg(dc,0,180,0,807,c.ksCSAxial)
    # Input bearings and pulley conventional outlines.
    for xx in (-95,185):
        seg(dc,xx-15.75,90,xx+15.75,90); seg(dc,xx+15.75,90,xx+15.75,210)
        seg(dc,xx+15.75,210,xx-15.75,210); seg(dc,xx-15.75,210,xx-15.75,90)
    # Pulley at left of housing.
    seg(dc,-300,-50,-222,-50); seg(dc,-222,-50,-222,350); seg(dc,-222,350,-300,350); seg(dc,-300,350,-300,-50)
    # Native assembly dimensions.
    ldim(sc,-360,0,360,0,0,-45,c.ksLinDHorizontal)
    ldim(sc,360,0,360,H,410,H/2,c.ksLinDVertical)
    ldim(sc,0,150,0,493.75,335,(150+493.75)/2,c.ksLinDVertical)
    ldim(sc,-360,0,-360,150,-400,75,c.ksLinDVertical)
    # Position labels.
    text(dc,-320,780,"1",10); text(dc,230,150,"2",10); text(dc,230,690,"3",10)
    text(dc,30,493.75,"4",10); text(dc,-285,330,"5",10); text(dc,-120,230,"6",10)

    vs=add_view(views,"Поперечный разрез",650,300,0.5)
    dc2,sc2=containers(vs)
    # YZ projection: housing depth 430, overall height 865.
    seg(dc2,-215,0,215,0); seg(dc2,215,0,215,H); seg(dc2,215,H,-215,H); seg(dc2,-215,H,-215,0)
    seg(dc2,-215,820,215,820,c.ksCSThin)
    # Worm end.
    circle(dc2,0,150,75,axes=True)
    # Output shaft and wheel side silhouette.
    for y0,y1,r in [(-220,220,42.5),(-130,130,45),(-60,60,50)]:
        seg(dc2,y0,493.75-r,y1,493.75-r); seg(dc2,y1,493.75-r,y1,493.75+r)
        seg(dc2,y1,493.75+r,y0,493.75+r); seg(dc2,y0,493.75+r,y0,493.75-r)
    for y0,y1,r in [(-55,55,95),(-12,12,245),(-55,55,293.75)]:
        seg(dc2,y0,493.75-r,y1,493.75-r); seg(dc2,y1,493.75-r,y1,493.75+r)
        seg(dc2,y1,493.75+r,y0,493.75+r); seg(dc2,y0,493.75+r,y0,493.75-r)
    seg(dc2,-235,493.75,235,493.75,c.ksCSAxial)
    ldim(sc2,-215,0,215,0,0,-45,c.ksLinDHorizontal)
    ldim(sc2,-220,493.75,220,493.75,0,825,c.ksLinDHorizontal)
    ldim(sc2,-55,200,55,200,0,170,c.ksLinDHorizontal)
    return save_drawing(app,doc,d2,ROOT/"952039_Редуктор_СБ_A1.cdw")

def main():
    app=None
    for _ in range(60):
        app=ksapi.GetKompas()
        if app is not None: break
        time.sleep(1)
    req(app,"KOMPAS API")
    log("APP",app.GetApplicationName(True)); log("BUILD",app.GetBuildNumber())
    try: app.SetHideMessage(c.ksHideMessageYes)
    except Exception: pass
    out=[
        draw_wheel(app),
        draw_worm(app),
        draw_shaft(app),
        draw_pulley(app),
        draw_cover(app),
        draw_assembly(app),
    ]
    (ROOT/"952039_v2_drawings.log").write_text("\n".join(LOG)+"\nRESULT=DRAWINGS_V2_PASS\n",encoding="utf-8")
    print("RESULT=DRAWINGS_V2_PASS")
    for p in out: print(p)

if __name__=="__main__":
    main()
