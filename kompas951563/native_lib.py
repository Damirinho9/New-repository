from __future__ import annotations
from pathlib import Path
from contextlib import contextmanager
import hashlib, zipfile
import ksapi
from constants import constants as c
from constants3d import constants as c3d

LOG=[]

def req(v,msg):
    if v is None or (isinstance(v,bool) and not v):
        raise RuntimeError(msg)
    return v

def log(*a):
    s=" ".join(str(x) for x in a)
    print(s,flush=True)
    LOG.append(s)

def native_gate(path):
    p=Path(path)
    req(p.is_file() and p.stat().st_size>1024,f"{p.name}: missing/small")
    req(zipfile.is_zipfile(p),f"{p.name}: not native KOMPAS container")
    with zipfile.ZipFile(p) as z:
        req(z.testzip() is None,f"{p.name}: CRC error")
        names=set(z.namelist())
        req("Contents" in names and "FileInfo" in names,f"{p.name}: core members missing")
    return p

def save(doc,path):
    p=Path(path).resolve()
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists(): p.unlink()
    req(doc.SaveAs(str(p)),f"save {p.name}")
    native_gate(p)
    log("SAVED",p.name,p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest())
    return p

def close(doc):
    try: doc.Close(c.kdDoNotSaveChanges)
    except Exception: pass

@contextmanager
def sketch(model,plane):
    sk=req(model.GetSketchs().Add(),"sketch")
    sk.SetPlane(req(plane,"plane"))
    req(sk.Update(),"sketch plane")
    frag=req(sk.BeginEdit(False),"begin edit")
    try:
        view=req(frag.GetViewsAndLayersManager().GetViews().GetActiveView(),"sketch view")
        yield sk,req(ksapi.IDrawingContainer(view),"drawing")
    finally:
        req(sk.EndEdit(),"end edit")

def line(dc,a,b,style=None):
    q=req(dc.GetLineSegments().Add(),"line")
    q.SetX1(float(a[0])); q.SetY1(float(a[1]))
    q.SetX2(float(b[0])); q.SetY2(float(b[1]))
    if style is not None: q.SetStyle(style)
    req(q.Update(),"line update")
    return q

def circle(dc,x,y,r,style=None):
    q=req(dc.GetCircles().Add(),"circle")
    q.SetXc(float(x)); q.SetYc(float(y)); q.SetRadius(float(r))
    if style is not None: q.SetStyle(style)
    req(q.Update(),"circle update")
    return q

def polygon(dc,pts,close=True,style=None):
    for a,b in zip(pts,pts[1:]): line(dc,a,b,style)
    if close and pts[-1]!=pts[0]: line(dc,pts[-1],pts[0],style)

def add_rect(dc,x0,y0,x1,y1):
    polygon(dc,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)])

def extrude(model,sk,depth,cut=False,reverse=False,name=None):
    op=req(model.GetExtrusions().Add(c3d.o3d_cutExtrusion if cut else c3d.o3d_bossExtrusion),"extrusion")
    if name: op.SetName(name)
    op.SetProfiles([sk])
    op.SetDirection(c3d.dtReverse if (cut ^ reverse) else c3d.dtNormal)
    req(op.SetSideParameters(not (cut ^ reverse),c3d.etBlind,float(depth),0.0,False,None),"extrusion depth")
    req(op.Update(),"extrusion update")
    return op

def revolve_axis(model,part,pts,name,axis_const,toroid=False):
    with sketch(model,part.GetDefaultObject(c3d.o3d_planeXOY)) as (sk,dc):
        polygon(dc,pts)
    op=req(model.GetRotateds().Add(c3d.o3d_bossRotated),"revolve")
    op.SetName(name); op.SetProfile(sk)
    op.SetAxis(req(part.GetDefaultObject(axis_const),"axis"))
    op.SetDirection(c3d.dtNormal)
    op.SetRotatedType(True,c3d.ksRTAngle); op.SetAngle(True,360.0)
    op.SetToroidShapeType(bool(toroid))
    req(op.Update(),f"{name}: revolve update")
    return op

def new_part(app,name):
    doc=req(app.GetDocuments().AddWithDefaultSettings(c.ksDocumentPart,True),"new part")
    part=req(ksapi.IKompasDocument3D(doc).GetTopPart(),"top")
    part.SetName(name)
    return doc,part,req(part.GetModelContainer(),"model")

def check_part(doc,label,min_bodies=1):
    d3=req(ksapi.IKompasDocument3D(doc),"d3")
    part=req(d3.GetTopPart(),"top")
    req(part.RebuildModel(True),f"{label}: rebuild")
    bodies=ksapi.IFeature(part).GetResultBodies()
    req(len(bodies)>=min_bodies,f"{label}: no body")
    for b in bodies: req(b.IsSolid(),f"{label}: nonsolid")
    log("PART_OK",label,"bodies",len(bodies))
    return part

def box(model,part,x0,y0,x1,y1,h,name,z_reverse=False):
    with sketch(model,part.GetDefaultObject(c3d.o3d_planeXOY)) as (sk,dc):
        add_rect(dc,x0,y0,x1,y1)
    return extrude(model,sk,h,reverse=z_reverse,name=name)
