from __future__ import annotations
import math, time, hashlib
from pathlib import Path
import ksapi
from constants import constants as c

OUT=Path("gui_api/out/01_Кинематический_механизм.frw").resolve()
OUT.parent.mkdir(parents=True,exist_ok=True)

def log(*a): print(*a,flush=True)
def req(v,msg):
    if v is None: raise RuntimeError(msg)
    return v

A=(0.,20.); D=(40.,0.)
def mech(phi):
    B=(A[0]+20*math.cos(phi),A[1]+20*math.sin(phi))
    vx=D[0]-B[0]; vy=D[1]-B[1]; dist=math.hypot(vx,vy)
    ux=vx/dist; uy=vy/dist
    aa=(40**2-60**2+dist**2)/(2*dist)
    hh=math.sqrt(max(0.,40**2-aa**2))
    C=(B[0]+aa*ux-hh*uy,B[1]+aa*uy+hh*ux)
    E=((C[0]+D[0])/2,(C[1]+D[1])/2)
    X=((B[0]+C[0])/2,(B[1]+C[1])/2)
    F=(E[0]+math.sqrt(max(0.,45**2-(10-E[1])**2)),10.)
    return B,C,E,X,F

def add_line(dc,a,b,style=None):
    q=req(dc.GetLineSegments().Add(),"line Add None")
    q.SetX1(float(a[0])); q.SetY1(float(a[1])); q.SetX2(float(b[0])); q.SetY2(float(b[1]))
    q.SetStyle(c.ksCSNormal if style is None else style)
    if not q.Update(): raise RuntimeError("line Update false")

def add_circle(dc,p,r=.8):
    q=req(dc.GetCircles().Add(),"circle Add None")
    q.SetXc(float(p[0])); q.SetYc(float(p[1])); q.SetRadius(float(r)); q.SetStyle(c.ksCSNormal)
    if not q.Update(): raise RuntimeError("circle Update false")

app=None
for i in range(60):
    try: app=ksapi.GetKompas()
    except Exception as e: log("GET_ERR",type(e).__name__,str(e))
    if app is not None: break
    time.sleep(1)
log("APP",app)
if app is None: raise SystemExit("GetKompas=None")
log("APP_NAME",app.GetApplicationName(True),"BUILD",app.GetBuildNumber())

doc=app.GetActiveDocument()
log("ACTIVE",doc)
if doc is None: raise RuntimeError("GetActiveDocument=None")
dtype=doc.GetDocumentType(); log("DOCTYPE",dtype,"EXPECTED",c.ksDocumentFragment)
if dtype!=c.ksDocumentFragment: raise RuntimeError(f"active type {dtype}, not fragment")

d2=req(ksapi.IKompasDocument2D(doc),"I2D None")
view=req(d2.GetViewsAndLayersManager().GetViews().GetActiveView(),"active view None")
dc=req(ksapi.IDrawingContainer(view),"drawing container None")

B,C,E,X,F=mech(math.pi/2)
for a,b in [(A,B),(B,C),(D,C),(E,F)]: add_line(dc,a,b)
add_line(dc,(42,10),(112,10),getattr(c,"ksCSConstruction",c.ksCSNormal))
for p in [A,B,C,D,E,F,X]: add_circle(dc,p)

prev=None
disp=[]; vel=[]; eps=1e-5
for i in range(361):
    ph=2*math.pi*i/360
    *_,x,f=mech(ph)
    if prev is not None: add_line(dc,prev,x,getattr(c,"ksCSThin",c.ksCSNormal))
    prev=x
    disp.append(f[0])
    vel.append((mech(ph+eps)[4][0]-mech(ph-eps)[4][0])/(2*eps)*10*math.pi)

fmin=min(disp)
prev=None
for i,v in enumerate(disp):
    q=(125+i/4,v-fmin-25)
    if prev is not None: add_line(dc,prev,q,getattr(c,"ksCSThin",c.ksCSNormal))
    prev=q
prev=None
for i,v in enumerate(vel):
    q=(125+i/4,v*.01-55)
    if prev is not None: add_line(dc,prev,q,getattr(c,"ksCSThin",c.ksCSNormal))
    prev=q

try: log("REBUILD",d2.RebuildDocument())
except Exception as e: log("REBUILD_WARN",type(e).__name__,str(e))

if OUT.exists(): OUT.unlink()
ok=doc.SaveAs(str(OUT)); log("SAVEAS",ok)
if not OUT.exists() or OUT.stat().st_size<1000: raise RuntimeError("native FRW missing/small")
data=OUT.read_bytes()
log("SIZE",len(data),"HEAD",data[:4],"SHA256",hashlib.sha256(data).hexdigest())

doc.Close(c.kdDoNotSaveChanges)
time.sleep(2)
re=app.GetDocuments().Open(str(OUT),True,False)
log("REOPEN",re)
if re is None: raise RuntimeError("reopen None")
if re.GetDocumentType()!=c.ksDocumentFragment: raise RuntimeError("reopen wrong type")
rd2=req(ksapi.IKompasDocument2D(re),"reopen I2D None")
rv=req(rd2.GetViewsAndLayersManager().GetViews().GetActiveView(),"reopen view None")
rdc=req(ksapi.IDrawingContainer(rv),"reopen container None")
lines=rdc.GetLineSegments().GetCount()
circles=rdc.GetCircles().GetCount()
log("REOPEN_LINES",lines,"CIRCLES",circles)
if lines<700 or circles<7: raise RuntimeError("geometry count too low")
print("RESULT=PASS_NATIVE_FRW_GUI_API_ATTACH",flush=True)
