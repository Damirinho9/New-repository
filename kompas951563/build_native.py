from __future__ import annotations
from pathlib import Path
import glob, hashlib, json, math, time
import ksapi
from constants import constants as c
from constants3d import constants as c3d
import native_lib as lib

ROOT=Path("native951563").resolve()
ROOT.mkdir(parents=True,exist_ok=True)
LOG=[]

P={
 "order":951563,
 "scheme_variant":31,
 "data_variant":44,
 "P_out_kW":7.0,
 "n_out_rpm":85.0,
 "motor":"АИР160S6",
 "motor_P_kW":11.0,
 "motor_n_rpm":970.0,
 "u_bevel":4.0,
 "u_chain":2.85,
 "n_calc_out":85.08771929824562,
 "z_pinion":20,
 "z_wheel":80,
 "module":5.0,
 "face_width":60.0,
 "delta1":14.036243467926477,
 "delta2":75.96375653207352,
 "de_pinion":100.0,
 "de_wheel":400.0,
 "da_pinion":109.70142500145332,
 "da_wheel":402.42535625036334,
 "df_pinion":88.35828999825601,
 "df_wheel":397.089572499564,
 "shaft_in_bearing":45.0,
 "shaft_in_seat":50.0,
 "shaft_out_bearing":50.0,
 "shaft_out_seat":55.0,
 "bearing_in":"7309A (30309)",
 "bearing_out":"7310 (30310)",
 "bearing_in_od":100.0,
 "bearing_in_w":27.25,
 "bearing_out_od":110.0,
 "bearing_out_w":29.25,
 "chain":"2ПР-25,4-114",
 "chain_pitch":25.4,
 "sprocket_z":20,
 "sprocket_pitch_d":162.3683118260914,
 "sprocket_da":173.0692884727461,
 "sprocket_df":146.4883118260914,
 "sprocket_width":34.0,
 "coupling":"МУВП 710",
 "coupling_od":190.0,
 "coupling_bore":45.0,
 "housing_wall":8.0
}

def req(v,msg): return lib.req(v,msg)
def log(*a):
    s=" ".join(str(x) for x in a)
    print(s,flush=True); LOG.append(s)

def save(doc,path):
    p=lib.save(doc,path)
    return p

def finish(doc,label,path):
    lib.check_part(doc,label)
    out=save(doc,path)
    lib.close(doc)
    return out

def profile_x(segs):
    pts=[(segs[0][0],0.0),(segs[0][0],segs[0][2])]
    for x0,x1,r in segs:
        if pts[-1]!=(x0,r): pts.append((x0,r))
        pts.append((x1,r))
    pts.append((segs[-1][1],0.0))
    return pts

def profile_y(segs):
    pts=[(0.0,segs[0][0]),(segs[0][2],segs[0][0])]
    for y0,y1,r in segs:
        if pts[-1]!=(r,y0): pts.append((r,y0))
        pts.append((r,y1))
    pts.append((0.0,segs[-1][1]))
    return pts

def annular_y(model,part,r0,r1,y0,y1,name):
    lib.revolve_axis(model,part,[(r0,y0),(r1,y0),(r1,y1),(r0,y1)],name,c3d.o3d_axisOY,True)

def annular_x(model,part,r0,r1,x0,x1,name):
    lib.revolve_axis(model,part,[(x0,r0),(x0,r1),(x1,r1),(x1,r0)],name,c3d.o3d_axisOX,True)

def build_input_shaft(app):
    doc,p,m=lib.new_part(app,"951563 - Быстроходный вал")
    segs=[(-250,-185,22.5),(-185,-120,25.0),(-120,120,22.5),(120,170,25.0),(170,220,22.5)]
    lib.revolve_axis(m,p,profile_x(segs),"Ступенчатый быстроходный вал",c3d.o3d_axisOX,False)
    return finish(doc,"input_shaft",ROOT/"951563_Быстроходный_вал.m3d")

def build_pinion(app):
    doc,p,m=lib.new_part(app,"951563 - Коническая шестерня z20 m5")
    bore=P["shaft_in_seat"]/2
    pts=[(-30,bore),(-30,P["da_pinion"]/2),(30,45.0),(30,bore)]
    lib.revolve_axis(m,p,pts,"Конический зубчатый венец (условная геометрия зубьев)",c3d.o3d_axisOX,True)
    return finish(doc,"pinion",ROOT/"951563_Коническая_шестерня_z20.m3d")

def build_wheel(app):
    doc,p,m=lib.new_part(app,"951563 - Коническое колесо z80 m5")
    bore=P["shaft_out_seat"]/2
    # Hub
    annular_y(m,p,bore,50.0,-42,42,"Ступица")
    # Web
    annular_y(m,p,45.0,135.0,-12,12,"Диск")
    # Conical rim, large end at negative Y
    lib.revolve_axis(m,p,[(120,-30),(P["da_wheel"]/2,-30),(170,30),(120,30)],
                     "Конический венец (условная геометрия зубьев)",c3d.o3d_axisOY,True)
    return finish(doc,"wheel",ROOT/"951563_Коническое_колесо_z80.m3d")

def build_output_shaft(app):
    doc,p,m=lib.new_part(app,"951563 - Тихоходный вал")
    segs=[(-250,-170,25.0),(-170,-95,27.5),(-95,95,25.0),(95,170,27.5),(170,270,25.0)]
    lib.revolve_axis(m,p,profile_y(segs),"Ступенчатый тихоходный вал",c3d.o3d_axisOY,False)
    return finish(doc,"output_shaft",ROOT/"951563_Тихоходный_вал.m3d")

def build_sprocket(app):
    doc,p,m=lib.new_part(app,"951563 - Ведущая звездочка z20")
    ro=P["sprocket_da"]/2
    rr=P["sprocket_df"]/2
    pts=[]
    for i in range(P["sprocket_z"]*2):
        a=math.pi*i/P["sprocket_z"]
        r=ro if i%2==0 else rr
        pts.append((r*math.cos(a),r*math.sin(a)))
    with lib.sketch(m,p.GetDefaultObject(c3d.o3d_planeXOZ)) as (sk,dc):
        lib.polygon(dc,pts)
        lib.circle(dc,0,0,P["shaft_out_seat"]/2)
    lib.extrude(m,sk,P["sprocket_width"],name="Зубчатый диск звездочки")
    return finish(doc,"sprocket",ROOT/"951563_Звездочка_z20.m3d")

def build_cover(app):
    doc,p,m=lib.new_part(app,"951563 - Крышка подшипника")
    annular_y(m,p,26.0,78.0,0,14,"Фланец")
    annular_y(m,p,26.0,57.0,-8,2,"Центрирующий поясок")
    return finish(doc,"cover",ROOT/"951563_Крышка_подшипника.m3d")

def build_coupling(app):
    doc,p,m=lib.new_part(app,"951563 - Полумуфта МУВП 710")
    bore=P["coupling_bore"]/2
    annular_x(m,p,bore,48.0,-45,45,"Ступица полумуфты")
    annular_x(m,p,42.0,P["coupling_od"]/2,-18,18,"Фланец полумуфты")
    return finish(doc,"coupling",ROOT/"951563_Полумуфта_МУВП710.m3d")

def build_bearing(app,name,bore,od,width,axis):
    doc,p,m=lib.new_part(app,name)
    if axis=="X":
        annular_x(m,p,bore/2,od/2,-width/2,width/2,"Условное кольцо подшипника")
    else:
        annular_y(m,p,bore/2,od/2,-width/2,width/2,"Условное кольцо подшипника")
    return finish(doc,name,ROOT/(name+".m3d"))

def build_housing(app):
    doc,p,m=lib.new_part(app,"951563 - Корпус конического редуктора")
    lib.box(m,p,-280,-280,280,280,20,"Основание")
    lib.box(m,p,-280,-280,-264,280,380,"Левая стенка")
    lib.box(m,p,264,-280,280,280,380,"Правая стенка")
    # Front and back walls intentionally lower so associative views show the internal layout.
    lib.box(m,p,-264,-280,264,-264,150,"Передняя стенка")
    lib.box(m,p,-264,264,264,280,150,"Задняя стенка")
    return finish(doc,"housing",ROOT/"951563_Корпус_редуктора.m3d")

def build_lid(app):
    doc,p,m=lib.new_part(app,"951563 - Крышка корпуса редуктора")
    lib.box(m,p,-280,-280,280,280,24,"Плита крышки")
    return finish(doc,"lid",ROOT/"951563_Крышка_корпуса.m3d")

def build_assembly(app,components):
    doc=req(app.GetDocuments().AddWithDefaultSettings(c.ksDocumentAssembly,True),"new assembly")
    top=req(ksapi.IKompasDocument3D(doc).GetTopPart(),"assembly top")
    top.SetName("951563 - Привод ленточного конвейера, редуктор конический")
    parts=req(top.GetParts(),"parts")
    for src,xyz,fixed,label in components:
        q=req(parts.AddFromFile(str(Path(src).resolve()),True,True),f"insert {label}")
        q.SetName(label); q.SetFixed(bool(fixed))
        if any(abs(v)>1e-9 for v in xyz):
            pl=req(q.GetPlacement(),f"placement {label}")
            req(pl.SetOrigin(float(xyz[0]),float(xyz[1]),float(xyz[2])),f"origin {label}")
            try: q.UpdatePlacement(True)
            except Exception: pass
    req(top.RebuildModel(True),"assembly rebuild")
    req(parts.GetCount()==len(components),"assembly component count")
    out=ROOT/"951563_Редуктор_Сборка.a3d"
    save(doc,out); lib.close(doc)
    return out

def sheet_setup(doc,fmt,title,designation,scale):
    sh=req(doc.GetLayoutSheets().GetItem(0),"sheet")
    candidates=["/opt/ascon/kompas3d-v25/Sys/GRAPHIC_2023.LYT","/opt/ascon/kompas3d-v25/Sys/Graphic_2023.lyt"]
    candidates += glob.glob("/opt/ascon/kompas3d-v25/Sys/*GRAPHIC*.LYT")
    lyt=next((q for q in candidates if Path(q).is_file()),None)
    if lyt:
        sh.SetLayoutLibraryFileName(lyt); sh.SetLayoutStyleNumber(1)
    f=req(sh.GetFormat(),"format"); f.SetFormat(fmt); f.SetVerticalOrientation(False)
    req(sh.Update(),"sheet update")
    st=req(sh.GetStamp(),"stamp")
    values={1:title,2:designation,6:scale,8:"1",9:"АГТУ\nПрикладная механика",130:"2026"}
    for cell,value in values.items():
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
    req(d2.RebuildDocument(),"drawing rebuild")
    out=ROOT/name
    save(doc,out); lib.close(doc)
    return out

def set_spec_column(obj,key,value):
    try: cols=req(obj.GetColumns(),"spec columns")
    except Exception: return False
    ok=False
    try: n=cols.GetCount()
    except Exception: n=0
    for i in range(n):
        try:
            col=cols.GetItem(i)
            nm=(col.GetColumnName() or "").strip().lower()
            if key(nm):
                col.GetText().SetStr(str(value))
                ok=True
        except Exception:
            pass
    return ok

def add_spec_row(desc,section,designation,name,qty="1",fmt="",note=""):
    base=req(desc.GetBaseObjects(),"base objects")
    obj=req(base.Add(int(section),0.0),f"spec add section {section}")
    set_spec_column(obj,lambda s:"формат" in s,fmt)
    set_spec_column(obj,lambda s:"обознач" in s,designation)
    set_spec_column(obj,lambda s:"наимен" in s,name)
    set_spec_column(obj,lambda s:s.startswith("кол") or "колич" in s,qty)
    set_spec_column(obj,lambda s:"примеч" in s,note)
    req(obj.Update(),f"spec update {name}")
    return obj

def build_specification(app):
    docs=req(app.GetDocuments(),"documents")
    doc=docs.AddWithDefaultSettings(c.ksDocumentSpecification,True)
    if doc is None: doc=docs.Add(c.ksDocumentSpecification,True)
    doc=req(doc,"new specification")
    descs=req(doc.GetSpecificationDescriptions(),"spec descriptions")
    desc=req(descs.GetActive(),"active specification description")

    # Standard GOST simple specification section IDs: 5 documentation, 20 details, 25 standard products, 30 other products.
    add_spec_row(desc,5,"КР.ПМ.31-44.СБ","Редуктор конический. Сборочный чертеж","1","А1")
    details=[
      ("КР.ПМ.31-44.01","Корпус редуктора"),
      ("КР.ПМ.31-44.02","Крышка корпуса"),
      ("КР.ПМ.31-44.03","Вал быстроходный"),
      ("КР.ПМ.31-44.04","Шестерня коническая z20, m=5"),
      ("КР.ПМ.31-44.05","Колесо коническое z80, m=5"),
      ("КР.ПМ.31-44.06","Вал тихоходный"),
      ("КР.ПМ.31-44.07","Звездочка ведущая z20, t=25,4"),
      ("КР.ПМ.31-44.08","Крышка подшипника"),
      ("КР.ПМ.31-44.09","Полумуфта МУВП 710"),
    ]
    for des,nm in details: add_spec_row(desc,20,des,nm,"1","А3" if nm in ("Шестерня коническая z20, m=5","Колесо коническое z80, m=5","Вал тихоходный","Звездочка ведущая z20, t=25,4","Крышка подшипника") else "")
    add_spec_row(desc,25,"","Подшипник роликовый конический 7309A (30309)","2","",P["bearing_in"])
    add_spec_row(desc,25,"","Подшипник роликовый конический 7310 (30310)","2","",P["bearing_out"])
    add_spec_row(desc,30,"","Муфта упругая втулочно-пальцевая МУВП 710","1","","ГОСТ 21424-93")

    try:
        sp=ksapi.ISpecificationDocument(doc)
        req(sp.RebuildDocument(),"spec rebuild")
    except Exception as e:
        log("SPEC_REBUILD_WARNING",repr(e))
    out=ROOT/"951563_Спецификация.spw"
    save(doc,out); lib.close(doc)
    return out

def verify_reopen(app,files):
    docs=req(app.GetDocuments(),"documents")
    types={".m3d":c.ksDocumentPart,".a3d":c.ksDocumentAssembly,".cdw":c.ksDocumentDrawing,".spw":c.ksDocumentSpecification}
    for p in files:
        p=Path(p); lib.native_gate(p)
        d=req(docs.Open(str(p.resolve()),True,False),f"reopen {p.name}")
        req(d.GetDocumentType()==types[p.suffix.lower()],f"{p.name}: wrong document type {d.GetDocumentType()}")
        if p.suffix.lower()==".cdw":
            d2=req(ksapi.IKompasDocument2D(d),"reopen I2D")
            req(d2.RebuildDocument(),f"{p.name}: rebuild")
            req(d2.GetViewsAndLayersManager().GetViews().GetCount()>=2,f"{p.name}: views missing")
        elif p.suffix.lower() in (".m3d",".a3d"):
            top=req(ksapi.IKompasDocument3D(d).GetTopPart(),"reopen top")
            req(top.RebuildModel(True),f"{p.name}: rebuild")
        elif p.suffix.lower()==".spw":
            try:
                req(ksapi.ISpecificationDocument(d).RebuildDocument(),f"{p.name}: spec rebuild")
            except Exception as e:
                log("SPEC_REOPEN_REBUILD_WARNING",repr(e))
        log("REOPEN_OK",p.name,d.GetDocumentType(),p.stat().st_size)
        lib.close(d)

def pdf(app,src):
    conv=app.GetConverterByPath("/opt/ascon/kompas3d-v25/Bin/libPdf2d.so")
    if conv is None: return None
    out=Path(src).with_suffix(".pdf")
    try:
        if out.exists(): out.unlink()
        rc=conv.Convert(str(Path(src).resolve()),str(out.resolve()),0,False)
        if rc and out.is_file() and out.stat().st_size>0:
            log("PDF_OK",out.name,out.stat().st_size); return out
    except Exception as e: log("PDF_WARNING",Path(src).name,repr(e))
    return None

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

    input_shaft=build_input_shaft(app)
    pinion=build_pinion(app)
    wheel=build_wheel(app)
    output_shaft=build_output_shaft(app)
    sprocket=build_sprocket(app)
    cover=build_cover(app)
    coupling=build_coupling(app)
    housing=build_housing(app)
    lid=build_lid(app)
    b_in=build_bearing(app,"951563_Подшипник_7309A_условный",P["shaft_in_bearing"],P["bearing_in_od"],P["bearing_in_w"],"X")
    b_out=build_bearing(app,"951563_Подшипник_7310_условный",P["shaft_out_bearing"],P["bearing_out_od"],P["bearing_out_w"],"Y")

    z=200.0
    assy=build_assembly(app,[
      (housing,(0,0,0),True,"Корпус редуктора"),
      (lid,(0,0,380),False,"Крышка корпуса"),
      (input_shaft,(0,0,z),False,"Быстроходный вал"),
      (pinion,(85,0,z),False,"Коническая шестерня z20"),
      (wheel,(0,85,z),False,"Коническое колесо z80"),
      (output_shaft,(0,0,z),False,"Тихоходный вал"),
      (sprocket,(0,245,z),False,"Ведущая звездочка z20"),
      (coupling,(-225,0,z),False,"Полумуфта МУВП 710"),
      (b_in,(-95,0,z),False,"7309A левый"),
      (b_in,(120,0,z),False,"7309A правый"),
      (b_out,(0,-105,z),False,"7310 передний"),
      (b_out,(0,130,z),False,"7310 задний"),
      (cover,(0,178,z),False,"Крышка подшипника")
    ])

    drawings=[
      drawing(app,assy,"951563_Редуктор_СБ_A1.cdw",c.ksFormatA1,"Редуктор конический. Сборочный чертеж","КР.ПМ.31-44.СБ",0.35),
      drawing(app,wheel,"951563_Колесо_коническое_A3.cdw",c.ksFormatA3,"Колесо коническое z80, m=5","КР.ПМ.31-44.05",0.55),
      drawing(app,pinion,"951563_Шестерня_коническая_A3.cdw",c.ksFormatA3,"Шестерня коническая z20, m=5","КР.ПМ.31-44.04",0.90),
      drawing(app,output_shaft,"951563_Вал_A3.cdw",c.ksFormatA3,"Вал тихоходный","КР.ПМ.31-44.06",0.65),
      drawing(app,sprocket,"951563_Звездочка_A3.cdw",c.ksFormatA3,"Звездочка ведущая z20, t=25,4","КР.ПМ.31-44.07",0.85),
      drawing(app,cover,"951563_Крышка_A3.cdw",c.ksFormatA3,"Крышка подшипника","КР.ПМ.31-44.08",0.95)
    ]
    spec=build_specification(app)

    native=[input_shaft,pinion,wheel,output_shaft,sprocket,cover,coupling,housing,lid,b_in,b_out,assy]+drawings+[spec]
    verify_reopen(app,native)
    pdf_files=[]
    for d in drawings+[spec]:
        q=pdf(app,d)
        if q: pdf_files.append(q)

    manifest={
      "order":951563,
      "scheme_variant":31,
      "source_data_variant":44,
      "P_out_kW":7.0,
      "n_out_rpm":85.0,
      "parameters":P,
      "application":app.GetApplicationName(True),
      "build":app.GetBuildNumber(),
      "verification":"Every M3D/A3D/CDW/SPW was saved by KOMPAS, reopened in KOMPAS and type-checked; 3D and drawing documents were rebuilt.",
      "native_counts":{"m3d":11,"a3d":1,"cdw":6,"spw":1},
      "files":[{"name":Path(p).name,"size":Path(p).stat().st_size,"sha256":hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in native],
      "limitations":"Bevel gear tooth flanks are represented by editable conical native solids rather than generated involute tooth surfaces. Sprocket teeth are represented explicitly in the native solid. All shaft, bore, pitch and envelope dimensions are based on the approved calculation set."
    }
    (ROOT/"951563_native_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    (ROOT/"951563_native_build.log").write_text("\n".join(LOG)+"\nRESULT=NATIVE_951563_PASS\n",encoding="utf-8")
    (ROOT/"README.txt").write_text(
      "Заказ 951563. Кинематическая схема варианта 31, исходные данные варианта 44: P=7 кВт, n=85 об/мин.\n"
      "Нативные M3D/A3D/CDW/SPW созданы непосредственно КОМПАС-3D v25 Study через официальный ksapi.\n"
      "Каждый нативный файл после сохранения повторно открыт самим КОМПАС и проверен по типу документа; модели/чертежи перестроены.\n"
      "Коническая пара: z1/z2=20/80, m=5 мм, b=60 мм. Цепь 2ПР-25,4-114, ведущая звездочка z=20.\n"
      "Зубья конической пары в 3D представлены учебно-упрощенными коническими венцами; расчетные диаметры и посадки сохранены.\n",
      encoding="utf-8")
    print("RESULT=NATIVE_951563_PASS")

if __name__=="__main__":
    main()
