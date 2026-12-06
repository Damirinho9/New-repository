from __future__ import annotations
import hashlib, json, math, pathlib, shutil, time, zipfile
import ksapi
from constants import constants as c
from constants3d import constants as c3d

SRC=pathlib.Path("native7338048").resolve()
OUT=pathlib.Path("animation7338048").resolve()
OUT.mkdir(parents=True, exist_ok=True)
A3D=OUT/"7338048_Механизм_Сборка_ANIMATION.a3d"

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
        n=set(z.namelist()); req("Contents" in n and "FileInfo" in n,f"{p}: core members")

app=None
for _ in range(60):
    app=ksapi.GetKompas()
    if app is not None: break
    time.sleep(1)
req(app,"KOMPAS API")
docs=req(app.GetDocuments(),"Documents")

# Fresh copy from the already verified base assembly. No prior experimental mates.
for p in SRC.iterdir():
    if p.is_file() and p.suffix.lower() in {".m3d",".a3d",".cdw"}:
        shutil.copy2(p,OUT/p.name)
shutil.copy2(OUT/"7338048_Механизм_Сборка.a3d",A3D)

doc=req(docs.Open(str(A3D),True,False),"open fresh assembly")
d3=req(ksapi.IKompasDocument3D(doc),"I3D")
top=req(d3.GetTopPart(),"top")
parts=req(top.GetParts(),"parts")
req(parts.GetCount()==10,f"parts={parts.GetCount()}")

shaft1=parts.GetPart(0); gear2=parts.GetPart(1); wheel3=parts.GetPart(2); wheel4=parts.GetPart(3)
shaft5=parts.GetPart(4); rack6=parts.GetPart(5); guide7=parts.GetPart(6); carrier8=parts.GetPart(7)
support9=parts.GetPart(8); pinion10=parts.GetPart(9)
mates=req(d3.GetMateConstraints(),"mates")
req(mates.GetCount()==0,f"fresh assembly unexpectedly has {mates.GetCount()} mates")

def add_pos(kind,o1,o2,name,param=None):
    q=req(mates.Add(kind),f"add {name}")
    q.SetName(name); q.SetBaseObject1(o1); q.SetBaseObject2(o2)
    if param is not None: q.SetParamValue(float(param))
    req(q.Update(),f"update {name}")
    print("POSITION_MATE",name,"type",q.GetConstraintType(),"valid",q.IsValid(),flush=True)
    req(q.IsValid(),f"position mate invalid immediately: {name}")
    return q

# §2.3 methodology order: position geometry first.
add_pos(c3d.mc_Concentric,gear2.GetDefaultObject(c3d.o3d_axisOZ),shaft1.GetDefaultObject(c3d.o3d_axisOZ),"TMM_Шестерня2_соосность_Вал1")
add_pos(c3d.mc_Concentric,wheel3.GetDefaultObject(c3d.o3d_axisOZ),shaft1.GetDefaultObject(c3d.o3d_axisOZ),"TMM_Колесо3_соосность_Вал1")
add_pos(c3d.mc_Concentric,wheel4.GetDefaultObject(c3d.o3d_axisOZ),shaft5.GetDefaultObject(c3d.o3d_axisOZ),"TMM_Колесо4_соосность_Вал5")
add_pos(c3d.mc_Dependent,pinion10,wheel4,"TMM_Шестерня10_жестко_с_Колесом4")
add_pos(c3d.mc_Dependent,carrier8,wheel3,"TMM_Водило8_жестко_с_Колесом3")
add_pos(c3d.mc_Dependent,guide7,carrier8,"TMM_Направляющая7_жестко_с_Водилом8")
add_pos(c3d.mc_Coincidence,rack6.GetDefaultObject(c3d.o3d_planeXOY),guide7.GetDefaultObject(c3d.o3d_planeXOY),"TMM_Рейка_Направляющая_XY")
add_pos(c3d.mc_Coincidence,rack6.GetDefaultObject(c3d.o3d_planeXOZ),guide7.GetDefaultObject(c3d.o3d_planeXOZ),"TMM_Рейка_Направляющая_XZ")
req(top.RebuildModel(True),"rebuild positioned assembly")
req(mates.GetCount()==8,f"position mate count {mates.GetCount()}")

# Only after geometric positioning, create mechanical transmissions.
def add_rr(name,p1,p2,s1,s2,axis1,axis2):
    raw=req(mates.Add(c3d.mc_Transmission),f"add {name}")
    tr=req(ksapi.IMate3DTransmission(raw),f"cast {name}")
    tr.SetName(name); tr.SetBaseObject1(p1); tr.SetBaseObject2(p2)
    tr.SetMotionType1(c3d.ksMMotionRotation); tr.SetMotionType2(c3d.ksMMotionRotation)
    tr.SetRotationAxis1(req(axis1,f"{name} axis1")); tr.SetRotationAxis2(req(axis2,f"{name} axis2"))
    req(tr.SetScale(float(s1),float(s2)),f"{name} scale")
    tr.SetDirection1(True); tr.SetDirection2(False)
    req(tr.Update(),f"{name} update")
    print("TRANSMISSION",name,"scale",tr.GetScale1(),tr.GetScale2(),"valid",tr.IsValid(),flush=True)
    req(tr.IsValid(),f"transmission invalid immediately: {name}")
    return tr

def add_rl():
    raw=req(mates.Add(c3d.mc_Transmission),"add rack transmission")
    tr=req(ksapi.IMate3DTransmission(raw),"cast rack transmission")
    tr.SetName("TMM_Рейка_R50"); tr.SetBaseObject1(gear2); tr.SetBaseObject2(rack6)
    tr.SetMotionType1(c3d.ksMMotionRotation); tr.SetMotionType2(c3d.ksMMotionLinear)
    tr.SetRotationAxis1(req(gear2.GetDefaultObject(c3d.o3d_axisOZ),"rack rotation axis"))
    tr.SetTrajectory2(req(guide7.GetDefaultObject(c3d.o3d_axisOX),"rack guide trajectory"))
    req(tr.SetScale(1.0,50.0),"rack scale")
    tr.SetDirection1(True); tr.SetDirection2(False)
    req(tr.Update(),"rack transmission update")
    print("TRANSMISSION","rack","scale",tr.GetScale1(),tr.GetScale2(),"valid",tr.IsValid(),flush=True)
    req(tr.IsValid(),"rack transmission invalid immediately")
    return tr

add_rr("TMM_Первая_ступень_18_25",gear2,wheel4,18,25,
       gear2.GetDefaultObject(c3d.o3d_axisOZ),wheel4.GetDefaultObject(c3d.o3d_axisOZ))
add_rr("TMM_Вторая_ступень_59_27",pinion10,wheel3,59,27,
       pinion10.GetDefaultObject(c3d.o3d_axisOZ),wheel3.GetDefaultObject(c3d.o3d_axisOZ))
add_rl()
req(mates.GetCount()==11,f"final mate count before save {mates.GetCount()}")
req(top.RebuildModel(True),"rebuild with transmissions")
for i in range(mates.GetCount()):
    q=req(mates.GetMateConstraint3D(i),f"mate {i}")
    print("PRE_SAVE_MATE",i,q.GetConstraintType(),q.IsValid(),q.GetName(),flush=True)
    req(q.IsValid(),f"pre-save mate {i} invalid")

req(doc.SaveAs(str(A3D)),"save method-order assembly")
native_gate(A3D)
print("SAVED_METHOD_ORDER",A3D.stat().st_size,hashlib.sha256(A3D.read_bytes()).hexdigest(),flush=True)
doc.Close(c.kdDoNotSaveChanges)

# Reopen gate.
rd=req(docs.Open(str(A3D),True,False),"reopen method-order assembly")
rd3=req(ksapi.IKompasDocument3D(rd),"reopen I3D")
rtop=req(rd3.GetTopPart(),"reopen top")
req(rtop.RebuildModel(True),"reopen rebuild")
req(rtop.GetParts().GetCount()==10,"reopen component count")
rm=rd3.GetMateConstraints(); req(rm.GetCount()==11,f"reopen mate count {rm.GetCount()}")
counts={}; recs=[]
for i in range(rm.GetCount()):
    q=req(rm.GetMateConstraint3D(i),f"reopen mate {i}")
    t=int(q.GetConstraintType()); counts[t]=counts.get(t,0)+1
    rec={"i":i,"type":t,"valid":bool(q.IsValid()),"name":q.GetName()}
    if t==c3d.mc_Transmission:
        tr=ksapi.IMate3DTransmission(q)
        rec.update({"motion1":tr.GetMotionType1(),"motion2":tr.GetMotionType2(),
                    "scale1":tr.GetScale1(),"scale2":tr.GetScale2(),
                    "dir1":tr.GetDirection1(),"dir2":tr.GetDirection2(),
                    "axis1":bool(tr.GetRotationAxis1()),"axis2":bool(tr.GetRotationAxis2()),
                    "traj2":bool(tr.GetTrajectory2())})
    recs.append(rec)
    req(q.IsValid(),f"reopen mate {i} invalid")
print("METHOD_ORDER_MATE_COUNTS",json.dumps(counts),flush=True)
print("METHOD_ORDER_MATES",json.dumps(recs,ensure_ascii=False),flush=True)
req(counts.get(c3d.mc_Transmission,0)==3,"three transmissions expected")
req(counts.get(c3d.mc_Concentric,0)==3,"three concentric expected")
req(counts.get(c3d.mc_Dependent,0)==3,"three dependent expected")
req(counts.get(c3d.mc_Coincidence,0)==2,"two coincidence expected")
rd.Close(c.kdDoNotSaveChanges)
print("RESULT=7338048_METHOD_ORDER_MATES_PASS",flush=True)
