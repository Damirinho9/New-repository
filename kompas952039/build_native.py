from __future__ import annotations
from pathlib import Path
import glob, hashlib, json, time, zipfile
import ksapi
from constants import constants as c
from constants3d import constants as c3d
import native_lib as lib

ROOT=Path("native952039").resolve()
ROOT.mkdir(parents=True,exist_ok=True)
P={
 "m":12.5,"q":10.0,"z1":2,"z2":45,"aw":343.75,
 "worm_d":125.0,"worm_da":150.0,"worm_df":95.0,"worm_len":210.0,
 "wheel_d":562.5,"wheel_da":587.5,"wheel_df":532.5,"wheel_b":110.0,
 "input_end":45.0,"input_journal":55.0,
 "output_end":85.0,"output_journal":90.0,"wheel_bore":100.0,
 "pulley_d":400.0,"pulley_bore":45.0,"pulley_width":78.0,
 "bearing_in_od":120.0,"bearing_in_w":31.5,
 "bearing_out_od":190.0,"bearing_out_w":46.5,
 "worm_z":150.0
}
P["wheel_z"]=P["worm_z"]+P["aw"]
LOG=[]

def req(v,msg):
    return lib.req(v,msg)

def log(*a):
    s=" ".join(str(x) for x in a); print(s,flush=True); LOG.append(s)

def native_gate(path):
    p=Path(path)
    req(p.is_file() and p.stat().st_size>1024,f"{p.name}: missing/small")
    req(zipfile.is_zipfile(p),f"{p.name}: not KOMPAS container")
    with zipfile.ZipFile(p) as z:
        req(z.testzip() is None,f"{p.name}: CRC error")
        n=set(z.namelist())
        req("Contents" in n and "FileInfo" in n,f"{p.name}: core members missing")
    return p

def save(doc,path):
    p=Path(path).resolve()
    if p.exists(): p.unlink()
    req(doc.SaveAs(str(p)),f"save {p.name}")
    native_gate(p)
    log("SAVED",p.name,p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest())
    return p

def close(doc):
    try: doc.Close(c.kdDoNotSaveChanges)
    except Exception: pass

def revolve_axis(model,part,pts,name,axis_const,toroid=False):
    with lib.sketch(model,part.GetDefaultObject(c3d.o3d_planeXOY)) as (sk,dc):
        lib.polygon(dc,pts)
    op=req(model.GetRotateds().Add(c3d.o3d_bossRotated),"revolve")
    op.SetName(name); op.SetProfile(sk)
    op.SetAxis(req(part.GetDefaultObject(axis_const),"axis"))
    op.SetDirection(c3d.dtNormal)
    op.SetRotatedType(True,c3d.ksRTAngle); op.SetAngle(True,360.0)
    op.SetToroidShapeType(bool(toroid))
    req(op.Update(),f"{name}: revolve update")
    return op

def profile_x(segs):
    pts=[(segs[0][0],0.0),(segs[0][0],segs[0][2]),(segs[0][1],segs[0][2])]
    for x0,x1,r in segs[1:]:
        pts.append((x0,r)); pts.append((x1,r))
    pts.append((segs[-1][1],0.0))
    return pts

def profile_y(segs):
    pts=[(0.0,segs[0][0]),(segs[0][2],segs[0][0]),(segs[0][2],segs[0][1])]
    for y0,y1,r in segs[1:]:
        pts.append((r,y0)); pts.append((r,y1))
    pts.append((0.0,segs[-1][1]))
    return pts

def finish_part(doc,label,path):
    lib.check_part(doc,label)
    save(doc,path); close(doc)
    return Path(path)

def build_worm(app):
    doc,p,m=lib.new_part(app,"952039 - Червяк и входной вал")
    segs=[(-205,-125,22.5),(-125,-60,27.5),(-60,150,75.0),(150,215,27.5),(215,285,22.5)]
    revolve_axis(m,p,profile_x(segs),"Основной профиль червяка",c3d.o3d_axisOX,False)
    return finish_part(doc,"worm",ROOT/"952039_Червяк_вал.m3d")

def build_shaft(app):
    doc,p,m=lib.new_part(app,"952039 - Выходной вал")
    segs=[(-220,-130,42.5),(-130,-60,45.0),(-60,60,50.0),(60,130,45.0),(130,220,42.5)]
    revolve_axis(m,p,profile_y(segs),"Ступенчатый вал",c3d.o3d_axisOY,False)
    return finish_part(doc,"shaft",ROOT/"952039_Выходной_вал.m3d")

def annular_y(m,p,r0,r1,y0,y1,name):
    revolve_axis(m,p,[(r0,y0),(r1,y0),(r1,y1),(r0,y1)],name,c3d.o3d_axisOY,True)

def build_wheel(app):
    doc,p,m=lib.new_part(app,"952039 - Червячное колесо")
    annular_y(m,p,50.0,95.0,-55.0,55.0,"Ступица")
    annular_y(m,p,88.0,245.0,-12.0,12.0,"Диск")
    annular_y(m,p,220.0,P["wheel_da"]/2,-55.0,55.0,"Венец")
    return finish_part(doc,"wheel",ROOT/"952039_Червячное_колесо.m3d")

def build_pulley(app):
    doc,p,m=lib.new_part(app,"952039 - Шкив клиноременной передачи")
    rin=P["pulley_bore"]/2; rout=P["pulley_d"]/2
    xs=[-39,-34,-31,-24,-17,-14,-10,-7,0,7,10,14,17,24,31,34,39]
    outer=[]
    for x in xs:
        d=min(abs(x+24),abs(x),abs(x-24))
        rr=rout-12.0*max(0.0,1.0-d/7.0)
        outer.append((x,rr))
    pts=[(-39,rin)]+outer+[(39,rin)]
    revolve_axis(m,p,pts,"Трехручьевой шкив",c3d.o3d_axisOX,True)
    return finish_part(doc,"pulley",ROOT/"952039_Шкив_ведомый.m3d")

def build_cover(app):
    doc,p,m=lib.new_part(app,"952039 - Крышка подшипника")
    annular_y(m,p,47.0,122.5,0.0,18.0,"Фланец")
    annular_y(m,p,47.0,99.0,-8.0,1.0,"Центрирующий поясок")
    return finish_part(doc,"cover",ROOT/"952039_Крышка_подшипника.m3d")

def box(m,p,x0,y0,x1,y1,h,name):
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOY)) as (sk,dc):
        lib.add_rect(dc,x0,y0,x1,y1)
    lib.extrude(m,sk,h,name=name)

def build_housing(app):
    doc,p,m=lib.new_part(app,"952039 - Корпус редуктора нижний")
    box(m,p,-360,-215,360,215,30,"Основание")
    box(m,p,-360,-215,-325,215,820,"Левая стенка")
    box(m,p,325,-215,360,215,820,"Правая стенка")
    box(m,p,-325,-215,325,-180,820,"Передняя стенка")
    box(m,p,-325,180,325,215,820,"Задняя стенка")
    return finish_part(doc,"housing",ROOT/"952039_Корпус_нижний.m3d")

def build_lid(app):
    doc,p,m=lib.new_part(app,"952039 - Крышка корпуса")
    box(m,p,-360,-215,360,215,45,"Плита крышки")
    return finish_part(doc,"lid",ROOT/"952039_Крышка_корпуса.m3d")

def build_bearing(app,name,bore,od,width,axis):
    doc,p,m=lib.new_part(app,name)
    if axis=="X":
        revolve_axis(m,p,[(-width/2,bore/2),(-width/2,od/2),(width/2,od/2),(width/2,bore/2)],"Условное кольцо",c3d.o3d_axisOX,True)
    else:
        annular_y(m,p,bore/2,od/2,-width/2,width/2,"Условное кольцо")
    return finish_part(doc,name,ROOT/(name+".m3d"))

def build_assembly(app,components):
    doc=req(app.GetDocuments().AddWithDefaultSettings(c.ksDocumentAssembly,True),"new assembly")
    top=req(ksapi.IKompasDocument3D(doc).GetTopPart(),"assembly top")
    top.SetName("952039 - Червячный редуктор, вариант 87")
    parts=req(top.GetParts(),"parts")
    for src,xyz,fixed,label in components:
        q=req(parts.AddFromFile(str(Path(src).resolve()),True,True),f"insert {label}")
        q.SetName(label); q.SetFixed(bool(fixed))
        if any(abs(v)>1e-9 for v in xyz):
            pl=req(q.GetPlacement(),f"placement {label}")
            req(pl.SetOrigin(float(xyz[0]),float(xyz[1]),float(xyz[2])),f"origin {label}")
            q.UpdatePlacement(True)
    req(top.RebuildModel(True),"assembly rebuild")
    req(parts.GetCount()==len(components),"assembly component count")
    out=ROOT/"952039_Редуктор_Сборка.a3d"
    save(doc,out); close(doc)
    return out

def sheet_setup(doc,fmt,title,designation,scale):
    sh=req(doc.GetLayoutSheets().GetItem(0),"sheet")
    candidates=["/opt/ascon/kompas3d-v25/Sys/GRAPHIC_2023.LYT","/opt/ascon/kompas3d-v25/Sys/Graphic_2023.lyt"]
    candidates += glob.glob("/opt/ascon/kompas3d-v25/Sys/*GRAPHIC*.LYT")
    lyt=next((p for p in candidates if Path(p).is_file()),None)
    if lyt:
        sh.SetLayoutLibraryFileName(lyt); sh.SetLayoutStyleNumber(1)
    f=req(sh.GetFormat(),"format"); f.SetFormat(fmt); f.SetVerticalOrientation(False)
    req(sh.Update(),"sheet update")
    st=req(sh.GetStamp(),"stamp")
    for cell,value in {1:title,2:designation,6:scale,8:"1",9:"АГТУ\nПрикладная механика",130:"2026"}.items():
        try: st.GetText(cell).SetStr(value)
        except Exception as e: log("STAMP_WARNING",cell,repr(e))
    try: st.Update()
    except Exception as e: log("STAMP_UPDATE_WARNING",repr(e))

def drawing(app,model,name,fmt,title,designation,scale):
    docs=req(app.GetDocuments(),"documents")
    doc=docs.AddWithDefaultSettings(c.ksDocumentDrawing,True)
    if doc is None: doc=docs.Add(c.ksDocumentDrawing,True)
    doc=req(doc,"new drawing")
    sheet_setup(doc,fmt,title,designation,"1:5" if fmt==c.ksFormatA1 else "1:2")
    d2=req(ksapi.IKompasDocument2D(doc),"I2D")
    views=req(d2.GetViewsAndLayersManager().GetViews(),"views")
    req(views.AddStandartViews(str(Path(model).resolve()),"Спереди",[1,3,5,7],110.0,140.0,float(scale),45.0,55.0),"standard views")
    log("VIEW_COUNT",name,views.GetCount())
    for i in range(views.GetCount()):
        try:
            v=ksapi.IView(views.GetItem(i))
            log("VIEW_INFO",name,i,
                "name",getattr(v,"GetName",lambda:"?")(),
                "num",getattr(v,"GetNumber",lambda:-1)(),
                "scale",getattr(v,"GetScale",lambda:-1)(),
                "x",getattr(v,"GetX",lambda:-1)(),
                "y",getattr(v,"GetY",lambda:-1)(),
                "methods",",".join([m for m in dir(v) if m.startswith("Get") or m.startswith("Set")][:80]))
        except Exception as e:
            log("VIEW_INFO_ERR",name,i,repr(e))
    req(d2.RebuildDocument(),"drawing rebuild")
    out=ROOT/name
    save(doc,out); close(doc)
    return out

def verify_reopen(app,files):
    docs=req(app.GetDocuments(),"documents")
    types={".m3d":c.ksDocumentPart,".a3d":c.ksDocumentAssembly,".cdw":c.ksDocumentDrawing}
    for p in files:
        p=Path(p); native_gate(p)
        d=req(docs.Open(str(p.resolve()),True,False),f"reopen {p.name}")
        req(d.GetDocumentType()==types[p.suffix.lower()],f"{p.name}: wrong type")
        if p.suffix.lower()==".cdw":
            d2=req(ksapi.IKompasDocument2D(d),"reopen I2D")
            req(d2.RebuildDocument(),f"{p.name}: rebuild")
            req(d2.GetViewsAndLayersManager().GetViews().GetCount()>=2,f"{p.name}: views missing")
        else:
            top=req(ksapi.IKompasDocument3D(d).GetTopPart(),"reopen top")
            req(top.RebuildModel(True),f"{p.name}: rebuild")
        log("REOPEN_OK",p.name,d.GetDocumentType(),p.stat().st_size)
        close(d)

def pdf(app,cdw):
    conv=app.GetConverterByPath("/opt/ascon/kompas3d-v25/Bin/libPdf2d.so")
    if conv is None: return
    out=Path(cdw).with_suffix(".pdf")
    try:
        if out.exists(): out.unlink()
        rc=conv.Convert(str(Path(cdw).resolve()),str(out.resolve()),0,False)
        if rc and out.is_file(): log("PDF_OK",out.name,out.stat().st_size)
    except Exception as e: log("PDF_WARNING",Path(cdw).name,repr(e))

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

    worm=build_worm(app); wheel=build_wheel(app); shaft=build_shaft(app)
    pulley=build_pulley(app); cover=build_cover(app)
    housing=build_housing(app); lid=build_lid(app)
    b311=build_bearing(app,"952039_Подшипник_30311_условный",P["input_journal"],P["bearing_in_od"],P["bearing_in_w"],"X")
    b318=build_bearing(app,"952039_Подшипник_30318_условный",P["output_journal"],P["bearing_out_od"],P["bearing_out_w"],"Y")

    assy=build_assembly(app,[
      (housing,(0,0,0),True,"Корпус нижний"),
      (lid,(0,0,820),False,"Крышка корпуса"),
      (worm,(0,0,P["worm_z"]),False,"Червяк и входной вал"),
      (wheel,(0,0,P["wheel_z"]),False,"Червячное колесо"),
      (shaft,(0,0,P["wheel_z"]),False,"Выходной вал"),
      (pulley,(-260,0,P["worm_z"]),False,"Шкив"),
      (b311,(-95,0,P["worm_z"]),False,"30311 левый"),
      (b311,(185,0,P["worm_z"]),False,"30311 правый"),
      (b318,(0,-105,P["wheel_z"]),False,"30318 передний"),
      (b318,(0,105,P["wheel_z"]),False,"30318 задний"),
      (cover,(0,215,P["wheel_z"]),False,"Крышка подшипника")
    ])

    drawings=[
      drawing(app,assy,"952039_Редуктор_СБ_A1.cdw",c.ksFormatA1,"Редуктор червячный. Сборочный чертеж","КР.ПМ.15.03.02.87.СБ",0.30),
      drawing(app,wheel,"952039_Червячное_колесо_A3.cdw",c.ksFormatA3,"Колесо червячное","КР.ПМ.15.03.02.87.01",0.35),
      drawing(app,worm,"952039_Червяк_A3.cdw",c.ksFormatA3,"Червяк","КР.ПМ.15.03.02.87.02",0.50),
      drawing(app,shaft,"952039_Вал_A3.cdw",c.ksFormatA3,"Вал выходной","КР.ПМ.15.03.02.87.03",0.50),
      drawing(app,pulley,"952039_Шкив_A3.cdw",c.ksFormatA3,"Шкив клиноременной передачи","КР.ПМ.15.03.02.87.04",0.38),
      drawing(app,cover,"952039_Крышка_A3.cdw",c.ksFormatA3,"Крышка подшипника","КР.ПМ.15.03.02.87.05",0.60)
    ]
    native=[worm,wheel,shaft,pulley,cover,housing,lid,b311,b318,assy]+drawings
    verify_reopen(app,native)
    for d in drawings: pdf(app,d)

    manifest={
      "order":952039,"variant":87,"P2_kW":10,"n2_rpm":35,
      "parameters":P,"application":app.GetApplicationName(True),"build":app.GetBuildNumber(),
      "verification":"Every M3D/A3D/CDW reopened in KOMPAS and rebuilt.",
      "files":[{"name":Path(p).name,"size":Path(p).stat().st_size,"sha256":hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in native],
      "limitations":"3D worm thread and wheel tooth form are intentionally simplified; calculated reference diameters and center distance are retained."
    }
    (ROOT/"952039_native_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    (ROOT/"952039_native_build.log").write_text("\n".join(LOG)+"\nRESULT=NATIVE_952039_PASS\n",encoding="utf-8")
    (ROOT/"README.txt").write_text(
      "952039, вариант 87. Нативный комплект КОМПАС-3D v25 Study.\n"
      "M3D/A3D/CDW созданы самим КОМПАС через официальный ksapi, затем повторно открыты и перестроены.\n"
      "Расчетные параметры: P2=10 кВт, n2=35 об/мин, z1/z2=2/45, m=12,5 мм, aw=343,75 мм.\n"
      "Форма резьбы червяка и зубьев колеса в 3D учебно-упрощенная.\n",encoding="utf-8")
    print("RESULT=NATIVE_952039_PASS")

if __name__=="__main__":
    main()
