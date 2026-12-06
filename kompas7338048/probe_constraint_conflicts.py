from __future__ import annotations
import pathlib, shutil, time, json
import ksapi
from constants import constants as c
from constants3d import constants as c3d

ROOT=pathlib.Path("animation7338048").resolve()
A3D=ROOT/"7338048_Механизм_Сборка_ANIMATION.a3d"

def req(v,msg):
    if v is None or (isinstance(v,bool) and not v): raise RuntimeError(msg)
    return v

app=None
for _ in range(60):
    app=ksapi.GetKompas()
    if app is not None: break
    time.sleep(1)
req(app,"KOMPAS API")
docs=req(app.GetDocuments(),"docs")
doc=req(docs.Open(str(A3D),True,False),"open")
d3=req(ksapi.IKompasDocument3D(doc),"I3D")
top=req(d3.GetTopPart(),"top")
parts=top.GetParts()
shaft1=parts.GetPart(0); gear2=parts.GetPart(1); wheel3=parts.GetPart(2); wheel4=parts.GetPart(3)
shaft5=parts.GetPart(4); rack6=parts.GetPart(5); guide7=parts.GetPart(6); carrier8=parts.GetPart(7)
pinion10=parts.GetPart(9)
mates=d3.GetMateConstraints()
req(mates.GetCount()==3,f"initial transmissions {mates.GetCount()}")

def status(label):
    try: top.RebuildModel(True)
    except Exception as e: print("REBUILD_ERR",label,repr(e),flush=True)
    arr=[]
    for i in range(mates.GetCount()):
        q=mates.GetMateConstraint3D(i)
        arr.append({"i":i,"type":int(q.GetConstraintType()),"valid":bool(q.IsValid()),"name":q.GetName()})
    print("STATUS",label,json.dumps(arr,ensure_ascii=False),flush=True)
    return arr

def add(kind,o1,o2,label):
    q=req(mates.Add(kind),f"add {label}")
    q.SetBaseObject1(o1); q.SetBaseObject2(o2); q.SetName(label)
    ok=q.Update()
    print("ADD",label,"kind",kind,"update",ok,flush=True)
    status(label)
    return q

status("initial_3_transmissions")
steps=[
 ("c_gear2_shaft1",c3d.mc_Concentric,gear2.GetDefaultObject(c3d.o3d_axisOZ),shaft1.GetDefaultObject(c3d.o3d_axisOZ)),
 ("c_wheel3_shaft1",c3d.mc_Concentric,wheel3.GetDefaultObject(c3d.o3d_axisOZ),shaft1.GetDefaultObject(c3d.o3d_axisOZ)),
 ("c_wheel4_shaft5",c3d.mc_Concentric,wheel4.GetDefaultObject(c3d.o3d_axisOZ),shaft5.GetDefaultObject(c3d.o3d_axisOZ)),
 ("dep_pinion10_wheel4",c3d.mc_Dependent,pinion10,wheel4),
 ("dep_carrier8_wheel3",c3d.mc_Dependent,carrier8,wheel3),
 ("dep_guide7_carrier8",c3d.mc_Dependent,guide7,carrier8),
 ("coinc_rack_guide_XY",c3d.mc_Coincidence,rack6.GetDefaultObject(c3d.o3d_planeXOY),guide7.GetDefaultObject(c3d.o3d_planeXOY)),
 ("coinc_rack_guide_XZ",c3d.mc_Coincidence,rack6.GetDefaultObject(c3d.o3d_planeXOZ),guide7.GetDefaultObject(c3d.o3d_planeXOZ)),
]
for args in steps: add(args[1],args[2],args[3],args[0])
print("RESULT=7338048_CONSTRAINT_CONFLICT_PROBE_PASS",flush=True)
doc.Close(c.kdDoNotSaveChanges)
