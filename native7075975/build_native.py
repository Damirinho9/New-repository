from __future__ import annotations
from pathlib import Path
from contextlib import contextmanager
import math, json, hashlib
import ksapi
from constants import constants as c
from constants3d import constants as c3d

ROOT=Path("native-out").resolve()
ROOT.mkdir(parents=True,exist_ok=True)
LOG=[]

def req(v,msg):
    # KsAPI interface proxies may be false-y although the pointer is valid.
    if v is None or (isinstance(v,bool) and not v):
        raise RuntimeError(msg)
    return v

def log(*a):
    s=" ".join(str(x) for x in a); print(s,flush=True); LOG.append(s)

def save(doc,path):
    path=Path(path).resolve(); path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists(): path.unlink()
    req(doc.SaveAs(str(path)),f"save {path.name}")
    req(path.is_file() and path.stat().st_size>0,f"missing {path}")
    data=path.read_bytes()
    req(data[:2]==b"PK",f"{path.name}: not native KOMPAS container")
    log("SAVED",path.name,path.stat().st_size,hashlib.sha256(data).hexdigest())
    return path

@contextmanager
def sketch(model,plane):
    sk=req(model.GetSketchs().Add(),"sketch")
    sk.SetPlane(req(plane,"plane")); req(sk.Update(),"sketch plane")
    frag=req(sk.BeginEdit(False),"begin edit")
    try:
        view=req(frag.GetViewsAndLayersManager().GetViews().GetActiveView(),"sketch view")
        yield sk,req(ksapi.IDrawingContainer(view),"drawing")
    finally:
        req(sk.EndEdit(),"end edit")

def line(dc,a,b,style=None):
    q=req(dc.GetLineSegments().Add(),"line")
    q.SetX1(float(a[0]));q.SetY1(float(a[1]));q.SetX2(float(b[0]));q.SetY2(float(b[1]))
    if style is not None:q.SetStyle(style)
    req(q.Update(),"line update");return q

def circle(dc,x,y,r,style=None):
    q=req(dc.GetCircles().Add(),"circle");q.SetXc(float(x));q.SetYc(float(y));q.SetRadius(float(r))
    if style is not None:q.SetStyle(style)
    req(q.Update(),"circle update");return q

def polygon(dc,pts,close=True,style=None):
    for a,b in zip(pts,pts[1:]):line(dc,a,b,style)
    if close and pts[-1]!=pts[0]:line(dc,pts[-1],pts[0],style)

def add_rect(dc,x0,y0,x1,y1):
    polygon(dc,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)])

def extrude(model,sk,depth,cut=False,reverse=False,name=None):
    op=req(model.GetExtrusions().Add(c3d.o3d_cutExtrusion if cut else c3d.o3d_bossExtrusion),"extrusion")
    if name: op.SetName(name)
    op.SetProfiles([sk])
    # Standard Linux API recipe from tested examples.
    op.SetDirection(c3d.dtReverse if (cut ^ reverse) else c3d.dtNormal)
    req(op.SetSideParameters(not (cut ^ reverse),c3d.etBlind,float(depth),0.0,False,None),"extrusion depth")
    req(op.Update(),"extrusion update");return op

def revolve(part,model,pts,name,toroid):
    with sketch(model,part.GetDefaultObject(c3d.o3d_planeXOY)) as (sk,dc):
        polygon(dc,pts)
    op=req(model.GetRotateds().Add(c3d.o3d_bossRotated),"revolve")
    op.SetName(name);op.SetProfile(sk);op.SetAxis(req(part.GetDefaultObject(c3d.o3d_axisOX),"OX"))
    op.SetDirection(c3d.dtNormal);op.SetRotatedType(True,c3d.ksRTAngle);op.SetAngle(True,360.0)
    op.SetToroidShapeType(bool(toroid));req(op.Update(),"revolve update");return op

def check_part(doc,label,min_bodies=1):
    d3=req(ksapi.IKompasDocument3D(doc),"d3");part=req(d3.GetTopPart(),"top")
    req(part.RebuildModel(True),f"{label}: rebuild")
    bodies=ksapi.IFeature(part).GetResultBodies()
    req(len(bodies)>=min_bodies,f"{label}: no body")
    for b in bodies:req(b.IsSolid(),f"{label}: nonsolid")
    gb=[b.GetGabarit(0.,0.,0.,0.,0.,0.) for b in bodies]
    log("PART",label,"bodies",len(bodies),"gabarit",gb)
    return part

def new_part(app,name):
    doc=req(app.GetDocuments().AddWithDefaultSettings(c.ksDocumentPart,True),"new part")
    part=req(ksapi.IKompasDocument3D(doc).GetTopPart(),"top");part.SetName(name)
    return doc,part,req(part.GetModelContainer(),"model")

def close(doc):
    req(doc.Close(c.kdDoNotSaveChanges),"close")

def build_workpiece(app,out):
    doc,p,m=new_part(app,"02 - Обрабатываемая деталь")
    # Same variant-04 meridian as the existing intermediate build. Arc is sampled.
    p0=(29.,25.);p1=(60.,18.);R=25.
    dx=p1[0]-p0[0];dy=p1[1]-p0[1];d=math.hypot(dx,dy)
    mx=(p0[0]+p1[0])/2;my=(p0[1]+p1[1])/2
    h=math.sqrt(R*R-d*d/4);nx=-dy/d;ny=dx/d
    cx=mx-h*nx;cy=my-h*ny
    a0=math.atan2(p0[1]-cy,p0[0]-cx);a1=math.atan2(p1[1]-cy,p1[0]-cx)
    # Choose the short arc matching the intermediate CAD model.
    da=(a1-a0+math.pi)%(2*math.pi)-math.pi
    arc=[(cx+R*math.cos(a0+da*i/16),cy+R*math.sin(a0+da*i/16)) for i in range(1,17)]
    pts=[(0,0),(0,28),(2,30),(16,30),(22,25),(29,25)]+arc+[(66,18),(68,16),(68,0)]
    revolve(p,m,pts,"Профиль детали",False)
    check_part(doc,"workpiece")
    save(doc,out);close(doc)

def tool_radius_data():
    p0=(29.,25.);p1=(60.,18.);R=25.;dx=p1[0]-p0[0];dy=p1[1]-p0[1];d=math.hypot(dx,dy)
    mx=(p0[0]+p1[0])/2;my=(p0[1]+p1[1])/2;h=math.sqrt(R*R-d*d/4);nx=-dy/d;ny=dx/d
    cx=mx-h*nx;cy=my-h*ny
    arc=lambda x: cy+math.sqrt(max(0,R*R-(x-cx)**2))
    rmax=max(30,cy+25);rmin=16.;lcut=73.;Pz=220*lcut
    dcalc=1.36*lcut**.33*Pz**.25;dbore=60 if dcalc<=60 else 65
    alpha=math.radians(10);gamma=math.radians(15);a=8;e=dbore/2
    Laxis=rmax+a+e+dbore/2;zaxis=(Laxis-rmin)*math.tan(alpha)
    Rmax=math.hypot(Laxis-rmin,zaxis)
    def rc(r):
        q=-rmin*math.cos(gamma)+math.sqrt(max(0,r*r-rmin*rmin*math.sin(gamma)**2))
        return math.hypot(Laxis-rmin-q*math.cos(gamma),zaxis-q*math.sin(gamma))
    segments=[(0,2,lambda u:28+u),(2,16,lambda u:30),(16,22,lambda u:30-(u-16)*5/6),
              (22,29,lambda u:25),(29,60,arc),(60,66,lambda u:18),(66,68,lambda u:18-(u-66))]
    outer=[(-5,rc(28)+2),(0,rc(28))]
    for s,e_,f in segments:
        for i in range(1,9):
            x=s+(e_-s)*i/8;outer.append((x,rc(f(x))))
    r1=rc(16);rb=dbore/2;collar=1.6*rb
    outer += [(70,r1),(72,r1-2),(72,collar),(77,collar)]
    return outer,rb,{"Pz":Pz,"dcalc":dcalc,"d":dbore,"axis":Laxis,"zaxis":zaxis,"Rmax":Rmax,"collarD":2*collar}

def build_tool(app,out):
    outer,rb,meta=tool_radius_data()
    # Closed annular meridian - native editable revolve, bore included in the sketch.
    pts=outer+[(77,rb),(-5,rb)]
    doc,p,m=new_part(app,"02 - Круглый фасонный резец")
    revolve(p,m,pts,"Фасонный профиль",True)
    check_part(doc,"form_tool")
    save(doc,out);close(doc)
    Path(ROOT/"02_Фасонный_резец_параметры.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
    return meta

def annular_extrusion(app,name,outer,inner,depth,out,extra=None):
    doc,p,m=new_part(app,name)
    with sketch(m,p.GetDefaultObject(c3d.o3d_planeXOY)) as (sk,dc):
        circle(dc,0,0,outer);circle(dc,0,0,inner)
    extrude(m,sk,depth,name="Основное тело")
    if extra:
        for ro,ri,h,nm in extra:
            with sketch(m,p.GetDefaultObject(c3d.o3d_planeXOY)) as (sk2,dc):
                circle(dc,0,0,ro);circle(dc,0,0,ri)
            extrude(m,sk2,h,name=nm)
    check_part(doc,name);save(doc,out);close(doc)

def build_cage(app,out):
    doc,p,m=new_part(app,"04 - Сепаратор")
    with sketch(m,p.GetDefaultObject(c3d.o3d_planeXOY)) as (sk,dc):
        circle(dc,0,0,24.2);circle(dc,0,0,21.8)
        for j in range(13):
            a=2*math.pi*j/13;circle(dc,23*math.cos(a),23*math.sin(a),4.15)
    extrude(m,sk,12.5,name="Сепаратор с окнами")
    check_part(doc,"cage");save(doc,out);close(doc)

def build_roller(app,out):
    doc,p,m=new_part(app,"04 - Ролик")
    with sketch(m,p.GetDefaultObject(c3d.o3d_planeXOY)) as (sk,dc): circle(dc,0,0,4)
    extrude(m,sk,11.6,name="Ролик")
    check_part(doc,"roller");save(doc,out);close(doc)

def box_part(app,name,rects,out):
    doc,p,m=new_part(app,name)
    for x0,y0,x1,y1,depth,nm in rects:
        with sketch(m,p.GetDefaultObject(c3d.o3d_planeXOY)) as (sk,dc):add_rect(dc,x0,y0,x1,y1)
        extrude(m,sk,depth,name=nm)
    check_part(doc,name);save(doc,out);close(doc)

def build_axis_part(app,name,profile,out,toroid=False):
    doc,p,m=new_part(app,name);revolve(p,m,profile,name,toroid);check_part(doc,name);save(doc,out);close(doc)

def assembly(app,name,out,components):
    doc=req(app.GetDocuments().AddWithDefaultSettings(c.ksDocumentAssembly,True),"new assembly")
    top=req(ksapi.IKompasDocument3D(doc).GetTopPart(),"assembly top");top.SetName(name)
    parts=req(top.GetParts(),"parts")
    for i,(path,xyz,fixed,label) in enumerate(components):
        q=req(parts.AddFromFile(str(Path(path).resolve()),True,True),f"insert {label}")
        q.SetName(label);q.SetFixed(bool(fixed))
        if any(abs(v)>1e-12 for v in xyz):
            req(q.GetPlacement().SetOrigin(*map(float,xyz)),f"place {label}")
            q.UpdatePlacement(True)
    req(top.RebuildModel(True),"assembly rebuild")
    req(parts.GetCount()==len(components),"assembly count")
    save(doc,out);close(doc)

def build_frw(app,out):
    docs=app.GetDocuments()
    doc=docs.AddWithDefaultSettings(c.ksDocumentFragment,True)
    if doc is None: doc=docs.Add(c.ksDocumentFragment,True)
    doc=req(doc,"fragment")
    d2=req(ksapi.IKompasDocument2D(doc),"2d")
    view=req(d2.GetViewsAndLayersManager().GetViews().GetActiveView(),"view")
    dc=req(ksapi.IDrawingContainer(view),"dc")
    A=(0.,20.);D=(40.,0.)
    def mech(phi):
        B=(A[0]+20*math.cos(phi),A[1]+20*math.sin(phi))
        vx=D[0]-B[0];vy=D[1]-B[1];dist=math.hypot(vx,vy);ux=vx/dist;uy=vy/dist
        aa=(40**2-60**2+dist**2)/(2*dist);hh=math.sqrt(max(0,40**2-aa**2))
        C=(B[0]+aa*ux-hh*uy,B[1]+aa*uy+hh*ux)
        E=((C[0]+D[0])/2,(C[1]+D[1])/2);X=((B[0]+C[0])/2,(B[1]+C[1])/2)
        F=(E[0]+math.sqrt(max(0,45**2-(10-E[1])**2)),10.)
        return B,C,E,X,F
    phi=math.pi/2;B,C,E,X,F=mech(phi)
    for a,b in [(A,B),(B,C),(D,C),(E,F)]:line(dc,a,b,c.ksCSNormal)
    line(dc,(42,10),(112,10),c.ksCSDashed)
    for q in [A,B,C,D,E,F,X]:circle(dc,q[0],q[1],0.8,c.ksCSNormal)
    tr=[mech(2*math.pi*i/180)[3] for i in range(181)]
    for a,b in zip(tr,tr[1:]):line(dc,a,b,c.ksCSThin)
    # displacement and velocity graphs in same native fragment
    samples=[]
    for i in range(181):
        ph=2*math.pi*i/180;ff=mech(ph)[4][0];samples.append((ph,ff))
    fmin=min(v for _,v in samples)
    graph=[(125+math.degrees(ph)/4, v-fmin-25) for ph,v in samples]
    for a,b in zip(graph,graph[1:]):line(dc,a,b,c.ksCSThin)
    vel=[]
    eps=1e-4
    for ph,_ in samples:
        vv=(mech(ph+eps)[4][0]-mech(ph-eps)[4][0])/(2*eps)*10*math.pi
        vel.append((125+math.degrees(ph)/4,vv/100-55))
    for a,b in zip(vel,vel[1:]):line(dc,a,b,c.ksCSThin)
    save(doc,out);close(doc)

def make_drawing(app,model_path,out_cdw,out_pdf):
    docs=app.GetDocuments()
    doc=docs.AddWithDefaultSettings(c.ksDocumentDrawing,True)
    if doc is None: doc=docs.Add(c.ksDocumentDrawing,True)
    doc=req(doc,"drawing")
    d2=req(ksapi.IKompasDocument2D(doc),"drawing 2d")
    mgr=req(d2.GetViewsAndLayersManager(),"manager");views=req(mgr.GetViews(),"views")
    ok=views.AddStandartViews(str(Path(model_path).resolve()),"Спереди",[1,3,5,7],100.0,150.0,0.7,45.0,55.0)
    req(ok,"AddStandartViews")
    # Default sheet is retained intentionally: associative views are the priority.
    req(d2.RebuildDocument(),"drawing rebuild")
    save(doc,out_cdw);close(doc)
    conv=req(app.GetConverterByPath("/opt/ascon/kompas3d-v25/Bin/libPdf2d.so"),"PDF converter")
    r=conv.Convert(str(Path(out_cdw).resolve()),str(Path(out_pdf).resolve()),0,False)
    req(r and Path(out_pdf).is_file() and Path(out_pdf).stat().st_size>0,"PDF export")
    log("PDF",Path(out_pdf).name,Path(out_pdf).stat().st_size)

def verify_reopen(app,paths):
    docs=app.GetDocuments()
    for p in paths:
        p=Path(p).resolve();doc=req(docs.Open(str(p),True,False),f"reopen {p.name}")
        log("REOPEN",p.name,"type",doc.GetDocumentType())
        if p.suffix.lower() in (".m3d",".a3d"):
            d3=req(ksapi.IKompasDocument3D(doc),"d3 reopen");top=req(d3.GetTopPart(),"top reopen");req(top.RebuildModel(True),f"rebuild {p.name}")
        elif p.suffix.lower()==".cdw":
            req(ksapi.IKompasDocument2D(doc).RebuildDocument(),f"rebuild {p.name}")
        doc.Close(c.kdDoNotSaveChanges)

def main():
    app=req(ksapi.GetKompas(),"KOMPAS session")
    log("APP",app.GetApplicationName(True),app.GetBuildNumber())
    p01=ROOT/"01_Кинематический_механизм.frw";build_frw(app,p01)
    p02w=ROOT/"02_Обрабатываемая_деталь.m3d";build_workpiece(app,p02w)
    p02t=ROOT/"02_Фасонный_резец.m3d";meta=build_tool(app,p02t)
    p02a=ROOT/"02_Проектирование_резца.a3d"
    assembly(app,"02 - Проектирование резца",p02a,[(p02t,(0,0,0),True,"Фасонный резец"),(p02w,(0,meta["axis"],meta["zaxis"]),False,"Обрабатываемая деталь")])
    p03=ROOT/"03_Фасонный_резец.cdw";p03pdf=ROOT/"03_Фасонный_резец.pdf";make_drawing(app,p02t,p03,p03pdf)

    p04o=ROOT/"04_Наружное_кольцо.m3d";annular_extrusion(app,"04 - Наружное кольцо",31,25,16,p04o)
    p04i=ROOT/"04_Внутреннее_кольцо.m3d";annular_extrusion(app,"04 - Внутреннее кольцо",19,15,16,p04i,[(21,15,2,"Однобортовый фланец")])
    p04r=ROOT/"04_Ролик.m3d";build_roller(app,p04r)
    p04c=ROOT/"04_Сепаратор.m3d";build_cage(app,p04c)
    comps=[(p04o,(0,0,0),True,"Наружное кольцо"),(p04i,(0,0,0),False,"Внутреннее кольцо"),(p04c,(0,0,1.75),False,"Сепаратор")]
    for j in range(13):
        a=2*math.pi*j/13;comps.append((p04r,(23*math.cos(a),23*math.sin(a),2.2),False,f"Ролик {j+1:02d}"))
    p04a=ROOT/"04_Подшипник.a3d";assembly(app,"04 - Подшипник",p04a,comps)

    p05b=ROOT/"05_Основание.m3d";box_part(app,"05 - Основание",[(0,-40,190,40,12,"Плита"),(0,25.5,190,32.5,19,"Направляющая 1"),(0,-32.5,190,-25.5,19,"Направляющая 2"),(178,-28,190,28,52,"Правая стойка")],p05b)
    p05j=ROOT/"05_Губка.m3d";box_part(app,"05 - Плавающая губка",[(0,-25,18,25,44,"Губка")],p05j)
    p05jg=ROOT/"05_Губка_направляющая.m3d";box_part(app,"05 - Плавающая губка с направляющей",[(0,-25,18,25,44,"Губка")],p05jg)
    p05s=ROOT/"05_Винт.m3d";build_axis_part(app,"05 - Ходовой винт",[(0,0),(0,8),(200,8),(200,12),(208,12),(208,0)],p05s,False)
    p05g=ROOT/"05_Направляющая.m3d";build_axis_part(app,"05 - Направляющая",[(0,0),(0,5),(104,5),(104,0)],p05g,False)
    p05n=ROOT/"05_Гайка.m3d";build_axis_part(app,"05 - Гайка",[(0,8.5),(0,14),(12,14),(12,8.5)],p05n,True)
    p05sp=ROOT/"05_Пружина_упрощенная.m3d";build_axis_part(app,"05 - Пружина упрощенная",[(0,9),(0,12),(16,12),(16,9)],p05sp,True)
    p05a=ROOT/"05_Зажим_тисковый_сдвоенный.a3d"
    c5=[(p05b,(0,0,0),True,"Основание"),(p05j,(10,0,12),False,"Губка 1"),(p05j,(50,0,12),False,"Губка 2"),
        (p05jg,(88,0,12),False,"Губка 3"),(p05jg,(128,0,12),False,"Губка 4"),(p05s,(-10,0,30),False,"Винт"),
        (p05g,(86,15,43),False,"Направляющая"),(p05n,(-2,0,30),False,"Гайка"),
        (p05sp,(31,0,30),False,"Пружина 1"),(p05sp,(109,0,30),False,"Пружина 2")]
    assembly(app,"05 - Зажим тисковый сдвоенный",p05a,c5)

    native=[p01,p02w,p02t,p02a,p03,p04o,p04i,p04r,p04c,p04a,p05b,p05j,p05jg,p05s,p05g,p05n,p05sp,p05a]
    verify_reopen(app,native)
    manifest={"app":app.GetApplicationName(True),"build":app.GetBuildNumber(),"files":[{"name":p.name,"size":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in native+[p03pdf]]}
    (ROOT/"native_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    (ROOT/"native_build.log").write_text("\n".join(LOG),encoding="utf-8")
    log("NATIVE_BUILD=PASS",len(native),"native docs")

if __name__=="__main__":
    main()
