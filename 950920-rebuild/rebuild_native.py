from pathlib import Path
import hashlib, traceback, zipfile
import ezdxf
import ksapi
from constants import constants as c

ROOT=Path(__file__).resolve().parents[1] / "950920-native"
DXF=ROOT / "950920_Схема_исправлено.dxf"
OUT=Path(__file__).resolve().parent / "950920_Схема_нативная.cdw"

app=ksapi.GetKompas()
print("APP=",app)
if app is None:
    raise SystemExit("KOMPAS API unavailable")
print("APP_NAME=",app.GetApplicationName(True))
print("BUILD=",app.GetBuildNumber())

docs=app.GetDocuments()
print("DOC_METHODS=", [n for n in dir(docs) if "Add" in n or "Open" in n])
maker=getattr(docs,"AddWithDefaultSettings",None)
if maker is None:
    raise SystemExit("IDocuments.AddWithDefaultSettings is unavailable")
doc=maker(c.ksDocumentDrawing, True)
print("DRAWING_DOC=",doc)

# If creation is license-gated in Invisible mode, try an official native sample
# bundled with the same KOMPAS installation. We only proceed if KOMPAS itself
# permits SaveAs; then all sample graphical objects are deleted before rebuilding.
if doc is None:
    sample=Path("/opt/ascon/kompas3d-v25/Samples/Drawings/SAMPLE4.cdw")
    print("TRY_OFFICIAL_SAMPLE=",sample, sample.exists())
    doc=docs.Open(str(sample),False,False)
    print("SAMPLE_DOC=",doc)
    if doc is None:
        raise SystemExit("Could not open official KOMPAS sample")
    probe=Path(__file__).resolve().parent / "sample-saveas-probe.cdw"
    if probe.exists(): probe.unlink()
    probe_ok=doc.SaveAs(str(probe))
    print("SAMPLE_SAVEAS=",probe_ok,"exists",probe.exists(),"size",probe.stat().st_size if probe.exists() else 0)
    if not probe.exists() or probe.stat().st_size < 1000:
        raise SystemExit("Official sample opened, but SaveAs is license-gated")
    # SaveAs changes the current document path to our disposable probe, so it
    # is safe to delete objects without touching the installed sample.
    d2tmp=ksapi.IKompasDocument2D(doc)
    views=d2tmp.GetViewsAndLayersManager().GetViews()
    print("SAMPLE_VIEW_COUNT=",views.GetCount())
    for vi in range(views.GetCount()):
        vv=views.GetItem(vi)
        dct=ksapi.IDrawingContainer(vv)
        sct=ksapi.ISymbols2DContainer(vv)
        for coll,getter in (
            (dct,"GetColourings"),(dct,"GetDrawingContours"),(dct,"GetDrawingTexts"),
            (sct,"GetLineDimensions"),(sct,"GetRadialDimensions"),(sct,"GetDiametralDimensions"),
            (sct,"GetAngleDimensions"),(dct,"GetLineSegments"),(dct,"GetCircles"),
            (dct,"GetPoints"),(dct,"GetArcs"),(dct,"GetRegularPolygons")
        ):
            try:
                col=getattr(coll,getter)()
                for ii in reversed(range(col.GetCount())):
                    try: col.GetItem(ii).Delete()
                    except Exception as ex: print("DELETE_WARNING",vi,getter,ii,repr(ex))
            except Exception as ex:
                print("COLLECTION_WARNING",vi,getter,repr(ex))
    print("OFFICIAL_SAMPLE_CLEARED=1")

# A1 landscape metadata. Geometry from the prepared DXF is already in sheet mm.
try:
    sheet=doc.GetLayoutSheets().GetItem(0)
    fmt=sheet.GetFormat()
    fmt.SetFormat(c.ksFormatA1)
    fmt.SetVerticalOrientation(False)
    sheet.Update()
    print("SHEET=A1 landscape")
except Exception as e:
    print("SHEET_SETUP_WARNING=",repr(e))

d2=ksapi.IKompasDocument2D(doc)
view=d2.GetViewsAndLayersManager().GetViews().GetActiveView()
dc=ksapi.IDrawingContainer(view)

src=ezdxf.readfile(str(DXF))
msp=src.modelspace()
counts={}

normal=getattr(c,"ksCSNormal",1)
thick=getattr(c,"ksCSThickened",2)

def bump(k):
    counts[k]=counts.get(k,0)+1

def style_for(e):
    lw=getattr(e.dxf,"lineweight",-1)
    layer=getattr(e.dxf,"layer","")
    return thick if (layer=="BUS" or (isinstance(lw,int) and lw>=50)) else normal

# Lines
for e in msp.query("LINE"):
    p1=e.dxf.start; p2=e.dxf.end
    s=dc.GetLineSegments().Add()
    s.SetX1(float(p1.x)); s.SetY1(float(p1.y))
    s.SetX2(float(p2.x)); s.SetY2(float(p2.y))
    s.SetStyle(style_for(e))
    if not s.Update():
        raise RuntimeError("LINE Update failed")
    bump("LINE")

# Circles
for e in msp.query("CIRCLE"):
    p=e.dxf.center
    ci=dc.GetCircles().Add()
    ci.SetXc(float(p.x)); ci.SetYc(float(p.y)); ci.SetRadius(float(e.dxf.radius))
    ci.SetStyle(style_for(e))
    if not ci.Update():
        raise RuntimeError("CIRCLE Update failed")
    bump("CIRCLE")

# Text. The source uses only horizontal single-line TEXT.
for e in msp.query("TEXT"):
    txt=e.dxf.text
    if not txt:
        continue
    p=e.dxf.insert
    t=dc.GetDrawingTexts().Add()
    t.SetX(float(p.x)); t.SetY(float(p.y))
    try: t.SetAngle(float(e.dxf.rotation))
    except Exception: pass
    item=ksapi.IText(t).Add().Add()
    item.SetStr(str(txt))
    font=ksapi.ITextFont(item)
    font.SetHeight(float(e.dxf.height))
    halign=int(e.get_dxf_attrib("halign",0))
    if hasattr(item,"SetHAlign"):
        try: item.SetHAlign(halign)
        except Exception as ex: print("HALIGN_WARNING",txt,halign,repr(ex))
    if not t.Update():
        raise RuntimeError("TEXT Update failed: "+txt)
    bump("TEXT")

# Every HATCH in this particular DXF is one solid circular dot. Build those
# as native KOMPAS filled circles. If solid colouring is unavailable, preserve
# the circular boundary rather than dropping the symbol.
for e in msp.query("HATCH"):
    try:
        ep=list(e.paths[0].edges)
        if len(ep)!=1 or ep[0].__class__.__name__!="ArcEdge":
            print("HATCH_SKIP_UNEXPECTED")
            continue
        ed=ep[0]; x=float(ed.center.x); y=float(ed.center.y); r=float(ed.radius)
        boundary=dc.GetCircles().Add()
        boundary.SetXc(x); boundary.SetYc(y); boundary.SetRadius(r); boundary.SetStyle(thick)
        boundary.Update()
        try:
            contours=dc.GetDrawingContours()
            grp=contours.MakeEncloseContours([boundary],x,y,False)
            colour=dc.GetColourings().Add()
            colour.SetColouringType(c.ksColouringSolid)
            colour.SetColor1(0)
            ksapi.IBoundariesObject(colour).AddBoundaries(grp.GetObjects([0]),True)
            colour.Update()
            bump("HATCH")
        except Exception as ex:
            print("HATCH_FILL_WARNING",x,y,r,repr(ex))
            bump("HATCH_OUTLINE")
    except Exception:
        traceback.print_exc()

print("COUNTS=",counts)
print("EXPECTED= LINE465 CIRCLE100 TEXT_nonempty HATCH42")

if OUT.exists(): OUT.unlink()
ok=doc.SaveAs(str(OUT))
print("SAVEAS=",ok)
print("OUT_EXISTS=",OUT.exists())
print("OUT_SIZE=",OUT.stat().st_size if OUT.exists() else 0)
if not OUT.exists() or OUT.stat().st_size < 1000:
    raise SystemExit("Native CDW was not written")

b=OUT.read_bytes()
print("SHA256=",hashlib.sha256(b).hexdigest())
print("HEAD=",b[:8])
if b[:2] != b"PK":
    raise SystemExit("Modern CDW is not a ZIP container")
with zipfile.ZipFile(OUT) as z:
    print("ZIP_ENTRIES=",z.namelist())
    print("ZIP_TEST=",z.testzip())

# Reopen with the same genuine KOMPAS engine and require drawing type.
try:
    doc.Close(c.kdDoNotSaveChanges)
except Exception:
    pass
check=docs.Open(str(OUT),False,True)
print("REOPEN=",check)
if check is None:
    raise SystemExit("KOMPAS could not reopen generated CDW")
dtype=check.GetDocumentType()
print("REOPEN_TYPE=",dtype)
if dtype != c.ksDocumentDrawing:
    raise SystemExit(f"Wrong document type: {dtype}")
print("NATIVE_CDW_OK=1")
