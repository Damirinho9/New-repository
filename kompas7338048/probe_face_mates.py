from __future__ import annotations
import pathlib, shutil, time, json, os, math
import ksapi
from constants import constants as c
from constants3d import constants as c3d

BASE=pathlib.Path("native7338048/7338048_Механизм_Сборка.a3d").resolve()
TMP=pathlib.Path("face_mate_probe").resolve()
TMP.mkdir(exist_ok=True)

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

def as_face(obj):
    try:
        if obj.GetModelObjectType() != c3d.o3d_face:
            return None
    except Exception:
        return None
    # Python wrapper may expose FindObjectsByPoint results as generic IModelObject.
    # Use the official QueryInterface id for ksObjectFace (11281).
    for fn in (
        lambda: ksapi.IFace(obj),
        lambda: ksapi.IFace(obj.reference, app),
        lambda: ksapi.IFace(obj.QueryInterface(getattr(c,"ksObjectFace",11281))),
    ):
        try:
            f=fn()
            if f is not None:
                # Force a face-specific call to confirm the cast.
                f.IsCylinder()
                return f
        except Exception:
            pass
    return None

def desc(obj):
    rec={"type":type(obj).__name__}
    for m in ("GetName","GetModelObjectType"):
        try: rec[m]=getattr(obj,m)()
        except Exception: pass
    try:
        part=obj.GetPart()
        rec["part_file"]=os.path.basename(part.GetFileName())
        rec["part_name"]=part.GetName()
    except Exception: pass
    f=as_face(obj)
    if f is not None:
        rec["face"]=True
        try: rec["cylinder"]=bool(f.IsCylinder())
        except Exception as e: rec["cylinder_error"]=repr(e)
        try: rec["radius"]=float(f.GetRadius())
        except Exception as e: rec["radius_error"]=repr(e)
    else:
        rec["face"]=False
    return rec

p=TMP/"face_probe.a3d"
shutil.copy2(BASE,p)
doc=req(docs.Open(str(p),True,False),"open")
d3=req(ksapi.IKompasDocument3D(doc),"I3D")
top=req(d3.GetTopPart(),"top")
parts=top.GetParts()
shaft1=parts.GetPart(0); gear2=parts.GetPart(1); wheel4=parts.GetPart(3); shaft5=parts.GetPart(4)

# Probe points on the coincident cylindrical surfaces, away from end edges.
q=10.0/math.sqrt(2.0)
def face_from_component(part, basename, radius, points):
    seen=[]
    for pt in points:
        for first in (True, False):
            try:
                arr=part.FindObjectsByPoint(float(pt[0]),float(pt[1]),float(pt[2]),first)
            except Exception as e:
                print("PART_FIND_ERR",basename,pt,first,repr(e),flush=True)
                continue
            recs=[]
            for obj in arr:
                d=desc(obj); recs.append(d)
                f=as_face(obj)
                if f is not None:
                    try:
                        cyl=bool(f.IsCylinder()); rad=float(f.GetRadius())
                    except Exception:
                        continue
                    if cyl and abs(rad-radius)<0.2:
                        print("PART_FACE_FOUND",basename,pt,first,d,flush=True)
                        return f
            seen.extend(recs)
            print("PART_POINT_OBJECTS",basename,pt,first,json.dumps(recs,ensure_ascii=False),flush=True)
    raise RuntimeError(f"component cylindrical face not found {basename}, seen={seen}")

q=10.0/math.sqrt(2.0)

# Query each component directly. Candidate coordinates include both local
# component coordinates and already transformed assembly coordinates.
f_gear2=face_from_component(gear2,"7338048_Шестерня_2_z25_m4.m3d",10.0,
                            [(q,q,8.0),(q,q,13.0)])
f_shaft1=face_from_component(shaft1,"7338048_Вал_1_ведущий.m3d",10.0,
                             [(q,q,13.0),(q,q,8.0)])
f_wheel4=face_from_component(wheel4,"7338048_Колесо_4_z18_m4.m3d",10.0,
                             [(q,q,4.0),(86.0+q,q,4.0)])
f_shaft5=face_from_component(shaft5,"7338048_Вал_5_ведомый.m3d",10.0,
                             [(q,q,10.0),(86.0+q,q,5.0),(86.0+q,q,10.0)])

print("FACES_SELECTED",
      f_gear2.GetRadius(),f_shaft1.GetRadius(),
      f_wheel4.GetRadius(),f_shaft5.GetRadius(),flush=True)

mates=d3.GetMateConstraints()
def add_conc(a,b,label):
    q=req(mates.Add(c3d.mc_Concentric),"add "+label)
    q.SetBaseObject1(a); q.SetBaseObject2(b); q.SetName(label)
    req(q.Update(),"update "+label)
    print("CONC",label,"valid",q.IsValid(),flush=True)
    return q
add_conc(f_gear2,f_shaft1,"face_gear2_shaft1")
add_conc(f_wheel4,f_shaft5,"face_wheel4_shaft5")
req(top.RebuildModel(True),"rebuild face concentric")

def test_rr(axis_mode):
    raw=req(mates.Add(c3d.mc_Transmission),"add rr")
    tr=req(ksapi.IMate3DTransmission(raw),"cast rr")
    tr.SetBaseObject1(gear2); tr.SetBaseObject2(wheel4)
    tr.SetMotionType1(c3d.ksMMotionRotation); tr.SetMotionType2(c3d.ksMMotionRotation)
    if axis_mode=="faces":
        tr.SetRotationAxis1(f_gear2); tr.SetRotationAxis2(f_wheel4)
    else:
        tr.SetRotationAxis1(gear2.GetDefaultObject(c3d.o3d_axisOZ))
        tr.SetRotationAxis2(wheel4.GetDefaultObject(c3d.o3d_axisOZ))
    tr.SetScale(18.0,25.0); tr.SetDirection1(True); tr.SetDirection2(False)
    ok=tr.Update()
    rec={"mode":axis_mode,"update":bool(ok),"valid":bool(tr.IsValid()),
         "scale1":tr.GetScale1(),"scale2":tr.GetScale2()}
    print("FACE_RR",json.dumps(rec),flush=True)
    return rec

# Test one mode per fresh mate; if first invalid it stays in collection, so run
# component-axis mode first and report. Face-axis mode is only attempted if first invalid.
r1=test_rr("component_axes")
valid=r1["valid"]
if not valid:
    r2=test_rr("faces")
    valid=r2["valid"]
req(valid,"face-based positioning still invalidates RR")
print("RESULT=7338048_FACE_MATE_RR_PASS",flush=True)
doc.Close(c.kdDoNotSaveChanges)
