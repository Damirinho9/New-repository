from __future__ import annotations
import math, os, subprocess, time, hashlib
from pathlib import Path
import ksapi
from constants import constants as c

OUT=Path("visible_api/out/01_Кинематический_механизм.frw").resolve()
OUT.parent.mkdir(parents=True,exist_ok=True)

def log(*a):
    print(*a,flush=True)

def add_line(dc,a,b,style=None):
    q=dc.GetLineSegments().Add()
    if q is None: raise RuntimeError("LineSegments.Add returned None")
    q.SetX1(float(a[0]));q.SetY1(float(a[1]));q.SetX2(float(b[0]));q.SetY2(float(b[1]))
    q.SetStyle(c.ksCSNormal if style is None else style)
    if not q.Update(): raise RuntimeError("line update failed")
    return q

def add_circle(dc,p,r=0.8):
    q=dc.GetCircles().Add()
    if q is None: raise RuntimeError("Circles.Add returned None")
    q.SetXc(float(p[0]));q.SetYc(float(p[1]));q.SetRadius(float(r));q.SetStyle(c.ksCSNormal)
    if not q.Update(): raise RuntimeError("circle update failed")
    return q

A=(0.0,20.0); D=(40.0,0.0)
def mech(phi):
    B=(A[0]+20*math.cos(phi),A[1]+20*math.sin(phi))
    vx=D[0]-B[0]; vy=D[1]-B[1]; dist=math.hypot(vx,vy)
    ux=vx/dist; uy=vy/dist
    aa=(40**2-60**2+dist**2)/(2*dist)
    hh=math.sqrt(max(0.0,40**2-aa**2))
    C=(B[0]+aa*ux-hh*uy,B[1]+aa*uy+hh*ux)
    E=((C[0]+D[0])/2,(C[1]+D[1])/2)
    X=((B[0]+C[0])/2,(B[1]+C[1])/2)
    F=(E[0]+math.sqrt(max(0.0,45**2-(10-E[1])**2)),10.0)
    return B,C,E,X,F

log("OPENKOMPAS_START")
app=ksapi.OpenKompas()
log("APP",app)
if app is None:
    raise SystemExit("OpenKompas returned None")
app.SetVisible(True)
log("APP_NAME",app.GetApplicationName(True))
log("BUILD",app.GetBuildNumber())
time.sleep(5)

docs=app.GetDocuments()
log("DOCS",docs)
doc=None
try:
    doc=docs.AddWithDefaultSettings(c.ksDocumentFragment,True)
except Exception as exc:
    log("ADD_EXCEPTION",type(exc).__name__,str(exc))
log("ADD_RESULT",doc)

if doc is None:
    # Create the fragment through the real GUI. Relative click is based on
    # the verified 1920x1080 "НОВЫЙ ДОКУМЕНТ" dialog from the successful run.
    main=""
    for _ in range(60):
        p=subprocess.run(["xdotool","search","--onlyvisible","--name","^КОМПАС-3Д v25$"],capture_output=True,text=True)
        if not p.stdout.strip():
            p=subprocess.run(["xdotool","search","--onlyvisible","--name","^КОМПАС-3D v25$"],capture_output=True,text=True)
        if p.stdout.strip():
            main=p.stdout.strip().splitlines()[-1]; break
        time.sleep(1)
    if not main: raise RuntimeError("main GUI window not found")
    subprocess.run(["xdotool","windowactivate","--sync",main],check=False)
    subprocess.run(["xdotool","windowfocus","--sync",main],check=False)
    subprocess.run(["xdotool","key","ctrl+n"],check=False)
    time.sleep(3)
    subprocess.run(["import","-display",":99","-window","root","visible_api/evidence/new-document-dialog.png"],check=False)
    p=subprocess.run(["xdotool","search","--onlyvisible","--name","^НОВЫЙ ДОКУМЕНТ$"],capture_output=True,text=True)
    create=p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""
    log("CREATE_DIALOG",create)
    if not create: raise RuntimeError("new document dialog not found")
    # Fragment tile is the 4th item in the first row.
    subprocess.run(["xdotool","mousemove","--window",create,"464","128"],check=False)
    subprocess.run(["xdotool","click","1"],check=False)
    time.sleep(7)
    active=None
    for _ in range(20):
        try: active=app.GetActiveDocument()
        except Exception: active=None
        if active is not None: break
        time.sleep(1)
    doc=active
    log("GUI_ACTIVE",doc)

if doc is None:
    raise RuntimeError("no fragment document")
log("DOCTYPE",doc.GetDocumentType())
if doc.GetDocumentType()!=c.ksDocumentFragment:
    raise RuntimeError(f"wrong doc type {doc.GetDocumentType()}")

d2=ksapi.IKompasDocument2D(doc)
if d2 is None: raise RuntimeError("IKompasDocument2D failed")
view=d2.GetViewsAndLayersManager().GetViews().GetActiveView()
if view is None: raise RuntimeError("active view missing")
dc=ksapi.IDrawingContainer(view)
if dc is None: raise RuntimeError("drawing container missing")

phi=math.pi/2
B,C,E,X,F=mech(phi)
for a,b in [(A,B),(B,C),(D,C),(E,F)]:
    add_line(dc,a,b)
add_line(dc,(45,10),(110,10),getattr(c,"ksCSConstruction",c.ksCSNormal))
for p in [A,B,C,D,E,F,X]:
    add_circle(dc,p,0.8)

# trajectory X
prev=None
disp=[]; vel=[]
eps=1e-5
for i in range(361):
    p=2*math.pi*i/360
    _,_,_,x,f=mech(p)
    if prev is not None: add_line(dc,prev,x,getattr(c,"ksCSThin",c.ksCSNormal))
    prev=x
    disp.append(f[0])
    vel.append((mech(p+eps)[4][0]-mech(p-eps)[4][0])/(2*eps)*10*math.pi)
fmin=min(disp)
for series,yscale,yoff in [(disp,1.0,0.0),(vel,0.01,-35.0)]:
    prev=None
    for i,v in enumerate(series):
        p=(125+i/4,(v-fmin if series is disp else v*yscale+yoff))
        if prev is not None: add_line(dc,prev,p,getattr(c,"ksCSThin",c.ksCSNormal))
        prev=p

try:
    log("REBUILD",d2.RebuildDocument())
except Exception as exc:
    log("REBUILD_WARN",type(exc).__name__,str(exc))

if OUT.exists(): OUT.unlink()
saved=doc.SaveAs(str(OUT))
log("SAVEAS",saved)
log("EXISTS",OUT.exists(),"SIZE",OUT.stat().st_size if OUT.exists() else 0)
if not saved or not OUT.exists() or OUT.stat().st_size<1000:
    raise RuntimeError("native FRW save failed")
log("HEAD",OUT.read_bytes()[:4])
log("SHA256",hashlib.sha256(OUT.read_bytes()).hexdigest())

# Close and reopen with the same visible API session.
doc.Close(c.kdDoNotSaveChanges)
time.sleep(1)
reopened=docs.Open(str(OUT),True,False)
log("REOPEN",reopened)
if reopened is None: raise RuntimeError("reopen failed")
log("REOPEN_TYPE",reopened.GetDocumentType())
if reopened.GetDocumentType()!=c.ksDocumentFragment: raise RuntimeError("reopened wrong type")
rd2=ksapi.IKompasDocument2D(reopened)
rv=rd2.GetViewsAndLayersManager().GetViews().GetActiveView()
rdc=ksapi.IDrawingContainer(rv)
count=rdc.GetLineSegments().GetCount()
log("REOPEN_LINE_COUNT",count)
if count < 100: raise RuntimeError("too few geometry objects after reopen")
print("RESULT=PASS_NATIVE_FRW",flush=True)
time.sleep(3)
