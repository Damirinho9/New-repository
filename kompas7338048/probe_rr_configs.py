from __future__ import annotations
import pathlib, shutil, time, json
import ksapi
from constants import constants as c
from constants3d import constants as c3d

BASE=pathlib.Path("native7338048/7338048_Механизм_Сборка.a3d").resolve()
TMP=pathlib.Path("rr_config_probe").resolve()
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

def add_mate(mates,kind,o1,o2,param=None):
    q=req(mates.Add(kind),"add pos")
    q.SetBaseObject1(o1); q.SetBaseObject2(o2)
    if param is not None: q.SetParamValue(float(param))
    ok=q.Update()
    return q,ok,bool(q.IsValid())

def add_rr(mates,g1,g2,axis1,axis2):
    raw=req(mates.Add(c3d.mc_Transmission),"add transmission")
    tr=req(ksapi.IMate3DTransmission(raw),"cast transmission")
    tr.SetBaseObject1(g1); tr.SetBaseObject2(g2)
    tr.SetMotionType1(c3d.ksMMotionRotation); tr.SetMotionType2(c3d.ksMMotionRotation)
    tr.SetRotationAxis1(axis1); tr.SetRotationAxis2(axis2)
    tr.SetScale(18.0,25.0); tr.SetDirection1(True); tr.SetDirection2(False)
    ok=tr.Update()
    return tr,ok,bool(tr.IsValid())

configs=[
    {"name":"no_position","concentric":False,"axial":False,"shaft_axes":False},
    {"name":"concentric_component_axes","concentric":True,"axial":False,"shaft_axes":False},
    {"name":"concentric_shaft_axes","concentric":True,"axial":False,"shaft_axes":True},
    {"name":"concentric_axial_component_axes","concentric":True,"axial":True,"shaft_axes":False},
    {"name":"concentric_axial_shaft_axes","concentric":True,"axial":True,"shaft_axes":True},
]
results=[]
for cfg in configs:
    p=TMP/(cfg["name"]+".a3d")
    shutil.copy2(BASE,p)
    doc=req(docs.Open(str(p),True,False),"open "+cfg["name"])
    d3=req(ksapi.IKompasDocument3D(doc),"I3D")
    top=req(d3.GetTopPart(),"top")
    parts=top.GetParts()
    shaft1=parts.GetPart(0); gear2=parts.GetPart(1); wheel4=parts.GetPart(3); shaft5=parts.GetPart(4)
    mates=d3.GetMateConstraints()
    rec={"config":cfg["name"]}
    if cfg["concentric"]:
        a=add_mate(mates,c3d.mc_Concentric,gear2.GetDefaultObject(c3d.o3d_axisOZ),shaft1.GetDefaultObject(c3d.o3d_axisOZ))
        b=add_mate(mates,c3d.mc_Concentric,wheel4.GetDefaultObject(c3d.o3d_axisOZ),shaft5.GetDefaultObject(c3d.o3d_axisOZ))
        rec["concentric"]=[a[1:],b[1:]]
    if cfg["axial"]:
        # Initial placement puts each first-stage gear local XOY plane 5 mm
        # above the corresponding shaft local XOY plane.
        a=add_mate(mates,c3d.mc_Distance,gear2.GetDefaultObject(c3d.o3d_planeXOY),shaft1.GetDefaultObject(c3d.o3d_planeXOY),5.0)
        b=add_mate(mates,c3d.mc_Distance,wheel4.GetDefaultObject(c3d.o3d_planeXOY),shaft5.GetDefaultObject(c3d.o3d_planeXOY),5.0)
        rec["axial_distance"]=[a[1:],b[1:]]
    try:
        top.RebuildModel(True)
    except Exception as e:
        rec["rebuild_before_rr"]=repr(e)

    # Check whether each component can still be prepared for rotation.
    pos=d3.GetComponentPositioner()
    dofs={}
    for key,part,axis in [
        ("gear2",gear2,shaft1.GetDefaultObject(c3d.o3d_axisOZ)),
        ("wheel4",wheel4,shaft5.GetDefaultObject(c3d.o3d_axisOZ)),
    ]:
        try:
            pos.InitAxis(axis)
            rc=pos.Prepare(part,c3d.pnRotate)
            dofs[key]=rc
            if rc==0:
                pos.Finish()
        except Exception as e:
            dofs[key]=repr(e)
    rec["rotate_prepare"]=dofs

    ax1=(shaft1 if cfg["shaft_axes"] else gear2).GetDefaultObject(c3d.o3d_axisOZ)
    ax2=(shaft5 if cfg["shaft_axes"] else wheel4).GetDefaultObject(c3d.o3d_axisOZ)
    try:
        tr,ok,valid=add_rr(mates,gear2,wheel4,ax1,ax2)
        rec["rr_update"]=bool(ok); rec["rr_valid"]=valid
        rec["mate_count"]=mates.GetCount()
    except Exception as e:
        rec["rr_error"]=repr(e)
    print("RR_CONFIG",json.dumps(rec,ensure_ascii=False),flush=True)
    results.append(rec)
    doc.Close(c.kdDoNotSaveChanges)

valid=[r for r in results if r.get("rr_valid")]
print("RR_VALID_CONFIGS",[r["config"] for r in valid],flush=True)
req(valid,"no valid positioned RR configuration found")
print("RESULT=7338048_RR_CONFIG_PROBE_PASS",flush=True)
