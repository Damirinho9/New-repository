from __future__ import annotations
import json, math, pathlib, time, zipfile, hashlib
import ksapi
from constants import constants as c
from constants3d import constants as c3d

OUT=pathlib.Path("animation7338048").resolve()
assy=OUT/"7338048_Механизм_Сборка_ANIMATION.a3d"

def req(v,msg):
    if v is None or (isinstance(v,bool) and not v):
        raise RuntimeError(msg)
    return v

def native_gate(p):
    req(p.is_file() and p.stat().st_size>1024,"missing/small A3D")
    req(zipfile.is_zipfile(p),"not native A3D")
    with zipfile.ZipFile(p) as z:
        req(z.testzip() is None,"A3D CRC")
        n=set(z.namelist()); req("Contents" in n and "FileInfo" in n,"A3D core members")

app=None
for _ in range(60):
    app=ksapi.GetKompas()
    if app is not None: break
    time.sleep(1)
req(app,"KOMPAS API")
docs=req(app.GetDocuments(),"Documents")
doc=req(docs.Open(str(assy),True,False),"open animation A3D")
d3=req(ksapi.IKompasDocument3D(doc),"I3D")
top=req(d3.GetTopPart(),"top")
parts=req(top.GetParts(),"parts")
req(parts.GetCount()==10,f"parts {parts.GetCount()}")

shaft1=parts.GetPart(0); gear2=parts.GetPart(1); wheel3=parts.GetPart(2); wheel4=parts.GetPart(3)
shaft5=parts.GetPart(4); rack6=parts.GetPart(5); guide7=parts.GetPart(6); carrier8=parts.GetPart(7)
support9=parts.GetPart(8); pinion10=parts.GetPart(9)
mates=req(d3.GetMateConstraints(),"mates")
print("MATES_BEFORE_CHAIN",mates.GetCount(),flush=True)
req(mates.GetCount()>=3,"three transmission mates required first")

def add_mate(kind,obj1,obj2,name):
    raw=req(mates.Add(kind),f"add mate {name}")
    raw.SetName(name)
    raw.SetBaseObject1(obj1)
    raw.SetBaseObject2(obj2)
    req(raw.Update(),f"update mate {name}")
    print("POSITION_MATE_CREATED",name,"type",raw.GetConstraintType(),flush=True)
    return raw

# Keep every rotating member on the actual fixed shaft axis. Concentric mates
# remove translation/tilt while retaining the intended rotation DOF.
add_mate(c3d.mc_Concentric,
         gear2.GetDefaultObject(c3d.o3d_axisOZ),
         shaft1.GetDefaultObject(c3d.o3d_axisOZ),
         "TMM_Шестерня2_соосность_Вал1")
add_mate(c3d.mc_Concentric,
         wheel3.GetDefaultObject(c3d.o3d_axisOZ),
         shaft1.GetDefaultObject(c3d.o3d_axisOZ),
         "TMM_Колесо3_соосность_Вал1")
add_mate(c3d.mc_Parallel,
         wheel4.GetDefaultObject(c3d.o3d_axisOZ),
         shaft5.GetDefaultObject(c3d.o3d_axisOZ),
         "TMM_Колесо4_ось_параллельна_Валу5")
q_axis_distance = add_mate(c3d.mc_Distance,
         wheel4.GetDefaultObject(c3d.o3d_axisOZ),
         shaft5.GetDefaultObject(c3d.o3d_axisOZ),
         "TMM_Колесо4_ось_на_Валу5")
q_axis_distance.SetParamValue(0.0)
req(q_axis_distance.Update(),"wheel4 shaft5 zero axis distance")

# Rigid relationships required by the method.
add_mate(c3d.mc_Dependent,pinion10,wheel4,"TMM_Шестерня10_жестко_с_Колесом4")
add_mate(c3d.mc_Dependent,carrier8,wheel3,"TMM_Водило8_жестко_с_Колесом3")
add_mate(c3d.mc_Dependent,guide7,carrier8,"TMM_Направляющая7_жестко_с_Водилом8")

# Two coincident coordinate planes leave rack 6 with exactly one linear DOF along local X.
add_mate(c3d.mc_Coincidence,
         rack6.GetDefaultObject(c3d.o3d_planeXOY),
         guide7.GetDefaultObject(c3d.o3d_planeXOY),
         "TMM_Рейка_Направляющая_XY")
add_mate(c3d.mc_Coincidence,
         rack6.GetDefaultObject(c3d.o3d_planeXOZ),
         guide7.GetDefaultObject(c3d.o3d_planeXOZ),
         "TMM_Рейка_Направляющая_XZ")

req(mates.GetCount()>=12,f"mate count after chain {mates.GetCount()}")
req(top.RebuildModel(True),"rebuild full motion chain")
req(doc.SaveAs(str(assy)),"save full motion chain")
native_gate(assy)
print("CHAIN_SAVED",mates.GetCount(),assy.stat().st_size,hashlib.sha256(assy.read_bytes()).hexdigest(),flush=True)
doc.Close(c.kdDoNotSaveChanges)

# Reopen and validate type counts.
rd=req(docs.Open(str(assy),True,False),"reopen full motion chain")
rd3=req(ksapi.IKompasDocument3D(rd),"reopen I3D")
rtop=req(rd3.GetTopPart(),"reopen top")
req(rtop.RebuildModel(True),"reopen rebuild")
rparts=rtop.GetParts(); req(rparts.GetCount()==10,"reopen component count")
rmates=rd3.GetMateConstraints()
counts={}
records=[]
for i in range(rmates.GetCount()):
    q=rmates.GetMateConstraint3D(i)
    if q is None: continue
    typ=int(q.GetConstraintType()); counts[typ]=counts.get(typ,0)+1
    records.append({"i":i,"type":typ,"name":q.GetName(),"valid":bool(q.IsValid())})
print("REOPEN_MATE_COUNTS",json.dumps(counts,ensure_ascii=False),flush=True)
print("REOPEN_MATES",json.dumps(records,ensure_ascii=False),flush=True)
req(counts.get(c3d.mc_Transmission,0)>=3,"missing transmissions")
req(counts.get(c3d.mc_Dependent,0)>=3,"missing dependent mates")
req(counts.get(c3d.mc_Coincidence,0)>=2,"missing rack guide mates")
req(counts.get(c3d.mc_Concentric,0)>=2,"missing central shaft concentric mates")\nreq(counts.get(c3d.mc_Parallel,0)>=1,"missing wheel4 shaft parallel mate")\nreq(counts.get(c3d.mc_Distance,0)>=1,"missing wheel4 shaft zero-distance mate")
req(all(x["valid"] for x in records),"one or more mates invalid")

def snap(part,label):
    pl=part.GetPlacement()
    rec={"label":label}
    for meth,args in [
        ("GetMatrix3D",()),
        ("GetEulerAngles",()),
        ("GetOrigin",()),
        ("GetVector",(c3d.o3d_axisOX,)),
    ]:
        try:
            rec[meth]=getattr(pl,meth)(*args)
        except Exception as e:
            rec[meth+"_error"]=repr(e)
    print("SNAP",json.dumps(rec,ensure_ascii=False,default=str),flush=True)
    return rec

# Use reopened component handles.
gear2=rparts.GetPart(1); wheel3=rparts.GetPart(2); wheel4=rparts.GetPart(3)
rack6=rparts.GetPart(5); guide7=rparts.GetPart(6); carrier8=rparts.GetPart(7); pinion10=rparts.GetPart(9)
before={k:snap(v,k) for k,v in {
    "gear2":gear2,"wheel4":wheel4,"pinion10":pinion10,"wheel3":wheel3,
    "carrier8":carrier8,"guide7":guide7,"rack6":rack6}.items()}

positioner=req(rd3.GetComponentPositioner(),"component positioner")
axis=req(gear2.GetDefaultObject(c3d.o3d_axisOZ),"gear2 OZ")
req(positioner.InitAxis(axis),"positioner InitAxis")
prep=positioner.Prepare(gear2,c3d.pnRotate)
print("POSITIONER_PREPARE",prep,flush=True)
req(prep==0,f"positioner Prepare failed {prep}")
angle=math.radians(10.0)
req(positioner.RotateComponent(angle),"RotateComponent 10deg")
req(positioner.Finish(),"positioner Finish")
print("POSITIONER_ROTATED_RAD",angle,flush=True)

after={k:snap(v,k) for k,v in {
    "gear2":gear2,"wheel4":wheel4,"pinion10":pinion10,"wheel3":wheel3,
    "carrier8":carrier8,"guide7":guide7,"rack6":rack6}.items()}
print("MOTION_SNAPSHOTS",json.dumps({"before":before,"after":after},ensure_ascii=False,default=str),flush=True)

def rot3(rec):
    m=rec["GetMatrix3D"]
    return [[float(m[r*4+c]) for c in range(3)] for r in range(3)]

def transpose(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]

def mm(a,b):
    return [[sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]

def rotation_delta_deg(b,a):
    rr=mm(rot3(a),transpose(rot3(b)))
    v=max(-1.0,min(1.0,(rr[0][0]+rr[1][1]+rr[2][2]-1.0)/2.0))
    return math.degrees(math.acos(v))

def translation(rec):
    m=rec["GetMatrix3D"]
    return [float(m[12]),float(m[13]),float(m[14])]

def row_mul(v,R):
    return [sum(v[k]*R[k][j] for k in range(3)) for j in range(3)]

def rack_in_guide(state):
    tr=translation(state["rack6"]); tg=translation(state["guide7"])
    diff=[tr[i]-tg[i] for i in range(3)]
    return row_mul(diff,transpose(rot3(state["guide7"])))

measured={k:rotation_delta_deg(before[k],after[k]) for k in before}
rack_rel_before=rack_in_guide(before)
rack_rel_after=rack_in_guide(after)
rack_slide=abs(rack_rel_after[0]-rack_rel_before[0])
expected={
    "gear2":10.0,
    "wheel4":10.0*25.0/18.0,
    "pinion10":10.0*25.0/18.0,
    "wheel3":10.0/(18.0/25.0*59.0/27.0),
    "carrier8":10.0/(18.0/25.0*59.0/27.0),
    "guide7":10.0/(18.0/25.0*59.0/27.0),
    "rack6":10.0/(18.0/25.0*59.0/27.0),
}
expected_rack_slide=50.0*math.radians(10.0)
print("MOTION_MEASURED_DEG",json.dumps(measured,ensure_ascii=False),flush=True)
print("MOTION_EXPECTED_DEG",json.dumps(expected,ensure_ascii=False),flush=True)
print("RACK_REL_BEFORE",rack_rel_before,"RACK_REL_AFTER",rack_rel_after,
      "RACK_SLIDE_MM",rack_slide,"EXPECTED",expected_rack_slide,flush=True)

for k,v in expected.items():
    req(abs(measured[k]-v) <= 0.15, f"motion ratio mismatch {k}: {measured[k]} vs {v}")
req(abs(rack_slide-expected_rack_slide) <= 0.15,
    f"rack slide mismatch {rack_slide} vs {expected_rack_slide}")
print("RESULT=7338048_NATIVE_MOTION_NUMERIC_PASS",flush=True)

# Do not save the displaced test position. The A3D remains in its initial state with persistent mates.
rd.Close(c.kdDoNotSaveChanges)
print("RESULT=7338048_FULL_NATIVE_MOTION_CHAIN_PROBE_PASS",flush=True)
