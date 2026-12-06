from __future__ import annotations
import hashlib
import json
import pathlib
import shutil
import zipfile
import time

import ksapi
from constants import constants as c
from constants3d import constants as c3d

SRC = pathlib.Path("native7338048").resolve()
OUT = pathlib.Path("animation7338048").resolve()
OUT.mkdir(parents=True, exist_ok=True)

def req(v,msg):
    if v is None or (isinstance(v,bool) and not v):
        raise RuntimeError(msg)
    return v

def native_gate(p):
    p=pathlib.Path(p)
    req(p.is_file() and p.stat().st_size>1024,f"{p}: missing/small")
    req(zipfile.is_zipfile(p),f"{p}: not native container")
    with zipfile.ZipFile(p) as z:
        req(z.testzip() is None,f"{p}: CRC")
        names=set(z.namelist())
        req("Contents" in names and "FileInfo" in names,f"{p}: core members")
    return p

app=None
for _ in range(60):
    app=ksapi.GetKompas()
    if app is not None: break
    time.sleep(1)
req(app,"KOMPAS API")
docs=req(app.GetDocuments(),"Documents")

# Copy full component set. A3D keeps relative/external links, so all files travel together.
for p in SRC.iterdir():
    if p.is_file() and p.suffix.lower() in {".m3d",".a3d",".cdw"}:
        shutil.copy2(p,OUT/p.name)

src_assy=OUT/"7338048_Механизм_Сборка.a3d"
work_assy=OUT/"7338048_Механизм_Сборка_ANIMATION.a3d"
shutil.copy2(src_assy,work_assy)

doc=req(docs.Open(str(work_assy),True,False),"open animation assembly")
d3=req(ksapi.IKompasDocument3D(doc),"I3D")
top=req(d3.GetTopPart(),"top")
parts=req(top.GetParts(),"parts")
req(parts.GetCount()==10,f"parts={parts.GetCount()}")

# Insertion order is fixed by build_assembly.py:
# 0 shaft1, 1 gear2, 2 wheel3, 3 wheel4, 4 shaft5, 5 rack6,
# 6 guide7, 7 carrier8, 8 support9, 9 pinion10.
shaft1=parts.GetPart(0)
gear2=parts.GetPart(1)
wheel3=parts.GetPart(2)
wheel4=parts.GetPart(3)
shaft5=parts.GetPart(4)
rack6=parts.GetPart(5)
guide7=parts.GetPart(6)
carrier8=parts.GetPart(7)
support9=parts.GetPart(8)
pinion10=parts.GetPart(9)

mates=req(d3.GetMateConstraints(),"mates")
print("MATES_INITIAL",mates.GetCount(),flush=True)

def add_rr(name,p1,p2,z1,z2,axis1,axis2,dir1=True,dir2=False):
    raw=req(mates.Add(c3d.mc_Transmission),f"add {name}")
    tr=req(ksapi.IMate3DTransmission(raw),f"cast {name}")
    tr.SetName(name)
    tr.SetBaseObject1(p1)
    tr.SetBaseObject2(p2)
    tr.SetMotionType1(c3d.ksMMotionRotation)
    tr.SetMotionType2(c3d.ksMMotionRotation)
    tr.SetRotationAxis1(req(axis1,f"{name} axis1"))
    tr.SetRotationAxis2(req(axis2,f"{name} axis2"))
    req(tr.SetScale(float(z1),float(z2)),f"{name} scale")
    tr.SetDirection1(bool(dir1))
    tr.SetDirection2(bool(dir2))
    req(tr.Update(),f"{name} update")
    print("MATE_CREATED",name,
          "type",tr.GetConstraintType(),
          "motion",tr.GetMotionType1(),tr.GetMotionType2(),
          "scale",tr.GetScale1(),tr.GetScale2(),
          "dir",tr.GetDirection1(),tr.GetDirection2(),flush=True)
    return tr

m1=add_rr("TMM_Первая_ступень_18_25",gear2,wheel4,18,25,
          shaft1.GetDefaultObject(c3d.o3d_axisOZ),
          shaft5.GetDefaultObject(c3d.o3d_axisOZ),True,False)
m2=add_rr("TMM_Вторая_ступень_59_27",pinion10,wheel3,59,27,
          shaft5.GetDefaultObject(c3d.o3d_axisOZ),
          shaft1.GetDefaultObject(c3d.o3d_axisOZ),True,False)

def add_rl(name,rot_part,lin_part,radius_mm,rot_axis,dir1=True,dir2=False):
    raw=req(mates.Add(c3d.mc_Transmission),f"add {name}")
    tr=req(ksapi.IMate3DTransmission(raw),f"cast {name}")
    tr.SetName(name)
    tr.SetBaseObject1(rot_part)
    tr.SetBaseObject2(lin_part)
    tr.SetMotionType1(c3d.ksMMotionRotation)
    tr.SetMotionType2(c3d.ksMMotionLinear)
    tr.SetRotationAxis1(req(rot_axis,f"{name} axis1"))
    tr.SetTrajectory2(req(guide7.GetDefaultObject(c3d.o3d_axisOX),f"{name} trajectory2"))
    # KOMPAS v25 help: rotation-linear ratio 1:R means one revolution
    # produces 2*pi*R mm of linear travel.
    req(tr.SetScale(1.0,float(radius_mm)),f"{name} scale")
    tr.SetDirection1(bool(dir1))
    tr.SetDirection2(bool(dir2))
    req(tr.Update(),f"{name} update")
    print("MATE_CREATED",name,
          "type",tr.GetConstraintType(),
          "motion",tr.GetMotionType1(),tr.GetMotionType2(),
          "scale",tr.GetScale1(),tr.GetScale2(),
          "dir",tr.GetDirection1(),tr.GetDirection2(),flush=True)
    return tr

m3=add_rl("TMM_Рейка_R50",gear2,rack6,50.0,
          shaft1.GetDefaultObject(c3d.o3d_axisOZ),True,False)
req(mates.GetCount()>=3,f"mate count after create {mates.GetCount()}")
req(top.RebuildModel(True),"assembly rebuild with RR mates")
req(doc.SaveAs(str(work_assy)),"save animation assembly")
native_gate(work_assy)
print("SAVED",work_assy.name,work_assy.stat().st_size,hashlib.sha256(work_assy.read_bytes()).hexdigest(),flush=True)
doc.Close(c.kdDoNotSaveChanges)

# Native reopen gate.
rd=req(docs.Open(str(work_assy),True,False),"reopen animation assembly")
rd3=req(ksapi.IKompasDocument3D(rd),"reopen I3D")
rtop=req(rd3.GetTopPart(),"reopen top")
req(rtop.RebuildModel(True),"reopen rebuild")
rparts=rtop.GetParts()
req(rparts.GetCount()==10,f"reopen parts {rparts.GetCount()}")
rmates=req(rd3.GetMateConstraints(),"reopen mates")
count=rmates.GetCount()
print("MATES_REOPEN_COUNT",count,flush=True)
req(count>=3,"transmission mates not persisted")
names=[]
details=[]
for i in range(count):
    q=rmates.GetMateConstraint3D(i)
    if q is None: continue
    n=q.GetName()
    names.append(n)
    rec={"name":n,"type":q.GetConstraintType()}
    if q.GetConstraintType()==c3d.mc_Transmission:
        t=ksapi.IMate3DTransmission(q)
        rec.update({
            "motion1":t.GetMotionType1(),"motion2":t.GetMotionType2(),
            "scale1":t.GetScale1(),"scale2":t.GetScale2(),
            "direction1":t.GetDirection1(),"direction2":t.GetDirection2(),
            "axis1":bool(t.GetRotationAxis1()),"axis2":bool(t.GetRotationAxis2()),
            "trajectory1":bool(t.GetTrajectory1()),"trajectory2":bool(t.GetTrajectory2()),
        })
    details.append(rec)
print("MATE_NAMES",names,flush=True)
print("MATE_DETAILS",json.dumps(details,ensure_ascii=False),flush=True)
rr = [d for d in details if d.get("type") == c3d.mc_Transmission and d.get("motion1") == c3d.ksMMotionRotation and d.get("motion2") == c3d.ksMMotionRotation]
def has_rr(a,b):
    for d in rr:
        if abs(float(d.get("scale1",0))-a) < 1e-9 and abs(float(d.get("scale2",0))-b) < 1e-9 and d.get("axis1") and d.get("axis2") and d.get("direction1") != d.get("direction2"):
            return True
    return False
req(has_rr(18.0,25.0),"first RR mate missing after reopen")
req(has_rr(59.0,27.0),"second RR mate missing after reopen")
rl = [d for d in details if d.get("type") == c3d.mc_Transmission and d.get("motion1") == c3d.ksMMotionRotation and d.get("motion2") == c3d.ksMMotionLinear]
req(any(abs(float(d.get("scale1",0))-1.0)<1e-9 and abs(float(d.get("scale2",0))-50.0)<1e-9 and d.get("axis1") and d.get("trajectory2") for d in rl),
    "rotation-linear rack mate missing after reopen")
rd.Close(c.kdDoNotSaveChanges)

manifest={
    "order":7338048,
    "application":app.GetApplicationName(True),
    "build":app.GetBuildNumber(),
    "assembly":work_assy.name,
    "components":10,
    "mates":details,
    "sha256":hashlib.sha256(work_assy.read_bytes()).hexdigest(),
    "result":"PASS"
}
(OUT/"7338048_animation_mates_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
print("RESULT=7338048_NATIVE_TRANSMISSION_MATES_PASS",flush=True)
