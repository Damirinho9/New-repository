from pathlib import Path
import hashlib, zipfile, traceback
import ezdxf, ksapi
from constants import constants as c

ROOT=Path(__file__).resolve().parents[1]/"950920-native"
DXF=ROOT/"950920_Схема_исправлено.dxf"
OUT=Path(__file__).resolve().parent/"950920_Схема_нативная.frw"

app=ksapi.GetKompas()
print("APP=",app.GetApplicationName(True) if app else None)
if app is None: raise SystemExit("No KOMPAS")
docs=app.GetDocuments()
doc=docs.Add(c.ksDocumentFragment,True)
print("FRAGMENT_DOC=",doc)
if doc is None: raise SystemExit("Fragment creation blocked")

d2=ksapi.IKompasDocument2D(doc)
view=d2.GetViewsAndLayersManager().GetViews().GetActiveView()
dc=ksapi.IDrawingContainer(view)
normal=getattr(c,"ksCSNormal",1); thick=getattr(c,"ksCSThickened",2)
src=ezdxf.readfile(str(DXF)); msp=src.modelspace(); counts={}

def bump(k): counts[k]=counts.get(k,0)+1

def sty(e):
    lw=getattr(e.dxf,"lineweight",-1); layer=getattr(e.dxf,"layer","")
    return thick if layer=="BUS" or (isinstance(lw,int) and lw>=50) else normal

for e in msp.query("LINE"):
    p=e.dxf.start; q=e.dxf.end
    o=dc.GetLineSegments().Add(); o.SetX1(float(p.x)); o.SetY1(float(p.y)); o.SetX2(float(q.x)); o.SetY2(float(q.y)); o.SetStyle(sty(e)); o.Update(); bump("LINE")
for e in msp.query("CIRCLE"):
    p=e.dxf.center
    o=dc.GetCircles().Add(); o.SetXc(float(p.x)); o.SetYc(float(p.y)); o.SetRadius(float(e.dxf.radius)); o.SetStyle(sty(e)); o.Update(); bump("CIRCLE")
for e in msp.query("TEXT"):
    if not e.dxf.text: continue
    p=e.dxf.insert
    t=dc.GetDrawingTexts().Add(); t.SetX(float(p.x)); t.SetY(float(p.y))
    try: t.SetAngle(float(e.dxf.rotation))
    except Exception: pass
    it=ksapi.IText(t).Add().Add(); it.SetStr(str(e.dxf.text)); ksapi.ITextFont(it).SetHeight(float(e.dxf.height)); t.Update(); bump("TEXT")
for e in msp.query("HATCH"):
    try:
        ed=list(e.paths[0].edges)[0]
        x=float(ed.center.x); y=float(ed.center.y); r=float(ed.radius)
        ci=dc.GetCircles().Add(); ci.SetXc(x); ci.SetYc(y); ci.SetRadius(r); ci.SetStyle(thick); ci.Update(); bump("HATCH_OUTLINE")
    except Exception: traceback.print_exc()
print("COUNTS=",counts)
if OUT.exists(): OUT.unlink()
ok=doc.SaveAs(str(OUT)); print("SAVEAS=",ok)
if not OUT.exists() or OUT.stat().st_size<1000: raise SystemExit("FRW not written")
b=OUT.read_bytes(); print("SIZE=",len(b),"SHA256=",hashlib.sha256(b).hexdigest(),"HEAD=",b[:8])
if b[:2]==b"PK":
    with zipfile.ZipFile(OUT) as z: print("ENTRIES=",z.namelist(),"ZIP_TEST=",z.testzip())
print("NATIVE_FRW_OK=1")
