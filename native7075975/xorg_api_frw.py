from __future__ import annotations
import math, subprocess, time, hashlib, os
from pathlib import Path
import ksapi
from constants import constants as c

OUT=Path("xorg_api/out/01_Кинематический_механизм.frw").resolve()
OUT.parent.mkdir(parents=True,exist_ok=True)

def log(*a): print(*a,flush=True)

def wait_app(seconds=90):
    end=time.time()+seconds
    while time.time()<end:
        try:
            app=ksapi.GetKompas()
        except Exception as e:
            log("GET_ERR",type(e).__name__,str(e)); app=None
        if app is not None: return app
        time.sleep(1)
    return None

def add_line(dc,a,b,style=None):
    q=dc.GetLineSegments().Add()
    if q is None: raise RuntimeError("LineSegments.Add=None")
    q.SetX1(float(a[0]));q.SetY1(float(a[1]));q.SetX2(float(b[0]));q.SetY2(float(b[1]))
    q.SetStyle(c.ksCSNormal if style is None else style)
    if not q.Update(): raise RuntimeError("line update false")
    return q

def add_circle(dc,p,r=.8):
    q=dc.GetCircles().Add()
    if q is None: raise RuntimeError("Circles.Add=None")
    q.SetXc(float(p[0]));q.SetYc(float(p[1]));q.SetRadius(float(r));q.SetStyle(c.ksCSNormal)
    if not q.Update(): raise RuntimeError("circle update false")
    return q

A=(0.,20.);D=(40.,0.)
def mech(phi):
    B=(A[0]+20*math.cos(phi),A[1]+20*math.sin(phi))
    vx=D[0]-B[0];vy=D[1]-B[1];dist=math.hypot(vx,vy);ux=vx/dist;uy=vy/dist
    aa=(40**2-60**2+dist**2)/(2*dist);hh=math.sqrt(max(0.,40**2-aa**2))
    C=(B[0]+aa*ux-hh*uy,B[1]+aa*uy+hh*ux)
    E=((C[0]+D[0])/2,(C[1]+D[1])/2);X=((B[0]+C[0])/2,(B[1]+C[1])/2)
    F=(E[0]+math.sqrt(max(0.,45**2-(10-E[1])**2)),10.)
    return B,C,E,X,F

app=wait_app()
log("APP",app)
if app is None: raise SystemExit("GetKompas stayed None")
log("APP_NAME",app.GetApplicationName(True));log("BUILD",app.GetBuildNumber())
try: app.SetVisible(True)
except Exception as e: log("VISIBLE_WARN",type(e).__name__,str(e))

docs=app.GetDocuments(); log("DOCS",docs)
doc=None
try: doc=docs.AddWithDefaultSettings(c.ksDocumentFragment,True)
except Exception as e: log("ADD_ERROR",type(e).__name__,str(e))
log("ADD_RESULT",doc)

if doc is None:
    # GUI fallback, since the app object now belongs to this exact visible instance.
    p=subprocess.run(["xdotool","search","--onlyvisible","--name","^КОМПАС-3D v25$"],capture_output=True,text=True)
    if not p.stdout.strip(): raise RuntimeError("main window not found")
    main=p.stdout.strip().splitlines()[-1]
    subprocess.run(["xdotool","windowactivate","--sync",main],check=False)
    subprocess.run(["xdotool","windowfocus","--sync",main],check=False)
    subprocess.run(["xdotool","key","ctrl+n"],check=False)
    time.sleep(3)
    subprocess.run(["import","-display",os.environ["DISPLAY"],"-window","root","xorg_api/evidence/new-doc.png"],check=False)
    p=subprocess.run(["xdotool","search","--onlyvisible","--name","^НОВЫЙ ДОКУМЕНТ$"],capture_output=True,text=True)
    if not p.stdout.strip(): raise RuntimeError("new document dialog not found")
    dlg=p.stdout.strip().splitlines()[-1]
    subprocess.run(["xdotool","mousemove","--window",dlg,"464","128"],check=False)
    subprocess.run(["xdotool","click","1"],check=False)
    time.sleep(8)
    try: doc=app.GetActiveDocument()
    except Exception as e: log("ACTIVE_ERROR",type(e).__name__,str(e));doc=None
    log("GUI_ACTIVE",doc)

if doc is None: raise RuntimeError("no fragment document")
log("DOCTYPE",doc.GetDocumentType())
if doc.GetDocumentType()!=c.ksDocumentFragment: raise RuntimeError("wrong doc type")

d2=ksapi.IKompasDocument2D(doc); 
if d2 is None: raise RuntimeError("IKompasDocument2D=None")
view=d2.GetViewsAndLayersManager().GetViews().GetActiveView()
dc=ksapi.IDrawingContainer(view)
if dc is None: raise RuntimeError("DrawingContainer=None")

B,C,E,X,F=mech(math.pi/2)
for a,b in [(A,B),(B,C),(D,C),(E,F)]: add_line(dc,a,b)
add_line(dc,(45,10),(110,10),getattr(c,"ksCSConstruction",c.ksCSNormal))
for q in [A,B,C,D,E,F,X]: add_circle(dc,q)

prev=None; disp=[]; vel=[]; eps=1e-5
for i in range(361):
    p=2*math.pi*i/360; *_,x,f=mech(p)
    if prev is not None:add_line(dc,prev,x,getattr(c,"ksCSThin",c.ksCSNormal))
    prev=x;disp.append(f[0]);vel.append((mech(p+eps)[4][0]-mech(p-eps)[4][0])/(2*eps)*10*math.pi)
fmin=min(disp)
for mode in ("disp","vel"):
    prev=None
    for i in range(361):
        y=(disp[i]-fmin) if mode=="disp" else vel[i]*.01-35
        q=(125+i/4,y)
        if prev is not None:add_line(dc,prev,q,getattr(c,"ksCSThin",c.ksCSNormal))
        prev=q
try: log("REBUILD",d2.RebuildDocument())
except Exception as e: log("REBUILD_WARN",type(e).__name__,str(e))

if OUT.exists():OUT.unlink()
ok=doc.SaveAs(str(OUT));log("SAVEAS",ok)
if not OUT.exists():raise RuntimeError("FRW absent")
log("SIZE",OUT.stat().st_size,"HEAD",OUT.read_bytes()[:4],"SHA256",hashlib.sha256(OUT.read_bytes()).hexdigest())
if OUT.stat().st_size<1000:raise RuntimeError("FRW too small")
doc.Close(c.kdDoNotSaveChanges);time.sleep(2)
re=docs.Open(str(OUT),True,False);log("REOPEN",re)
if re is None:raise RuntimeError("reopen None")
if re.GetDocumentType()!=c.ksDocumentFragment:raise RuntimeError("reopen wrong type")
rd2=ksapi.IKompasDocument2D(re);rv=rd2.GetViewsAndLayersManager().GetViews().GetActiveView();rdc=ksapi.IDrawingContainer(rv)
cnt=rdc.GetLineSegments().GetCount();log("REOPEN_LINES",cnt)
if cnt<100:raise RuntimeError("reopen geometry count low")
print("RESULT=PASS_NATIVE_FRW",flush=True)

# trigger xephyr native workflow
