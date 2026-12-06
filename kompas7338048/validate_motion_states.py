from __future__ import annotations
import json, math, pathlib, time
import ksapi
from constants import constants as c
from constants3d import constants as c3d

A3D=pathlib.Path("animation7338048/7338048_Механизм_Сборка_ANIMATION.a3d").resolve()
I=(18.0/25.0)*(59.0/27.0)  # input/carrier
R=50.0

def req(v,msg):
    if v is None or (isinstance(v,bool) and not v):
        raise RuntimeError(msg)
    return v

def rot3(m):
    return [[float(m[r*4+c]) for c in range(3)] for r in range(3)]
def transpose(a): return [[a[j][i] for j in range(3)] for i in range(3)]
def mm(a,b): return [[sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
def rotation_delta_deg(m0,m1):
    rr=mm(rot3(m1),transpose(rot3(m0)))
    v=max(-1.0,min(1.0,(rr[0][0]+rr[1][1]+rr[2][2]-1.0)/2.0))
    return math.degrees(math.acos(v))
def principal(deg):
    x=abs(deg)%360.0
    return x if x<=180.0 else 360.0-x
def trans(m): return [float(m[12]),float(m[13]),float(m[14])]
def row_mul(v,R): return [sum(v[k]*R[k][j] for k in range(3)) for j in range(3)]
def relative_translation(child,parent):
    tc=trans(child); tp=trans(parent)
    diff=[tc[i]-tp[i] for i in range(3)]
    return row_mul(diff,transpose(rot3(parent)))

app=None
for _ in range(60):
    app=ksapi.GetKompas()
    if app is not None: break
    time.sleep(1)
req(app,"KOMPAS API")
docs=req(app.GetDocuments(),"Documents")
results=[]

for phi in [15.0,30.0,45.0,60.0,75.0,90.0]:
    theta=I*phi
    doc=req(docs.Open(str(A3D),True,False),f"open state {phi}")
    d3=req(ksapi.IKompasDocument3D(doc),"I3D")
    top=req(d3.GetTopPart(),"top")
    req(top.RebuildModel(True),f"initial rebuild {phi}")
    parts=top.GetParts(); req(parts.GetCount()==10,"component count")
    gear2=parts.GetPart(1); wheel3=parts.GetPart(2); wheel4=parts.GetPart(3)
    rack6=parts.GetPart(5); guide7=parts.GetPart(6); carrier8=parts.GetPart(7); pinion10=parts.GetPart(9)
    objs={"gear2":gear2,"wheel4":wheel4,"pinion10":pinion10,"wheel3":wheel3,"carrier8":carrier8,"guide7":guide7,"rack6":rack6}
    before={k:list(v.GetPlacement().GetMatrix3D()) for k,v in objs.items()}
    rack_rel0=relative_translation(before["rack6"],before["guide7"])

    pos=req(d3.GetComponentPositioner(),"positioner")
    axis=req(gear2.GetDefaultObject(c3d.o3d_axisOZ),"gear2 axis")
    req(pos.InitAxis(axis),"InitAxis")
    rc=pos.Prepare(gear2,c3d.pnRotate)
    req(rc==0,f"Prepare {phi} rc={rc}")
    req(pos.RotateComponent(math.radians(theta)),f"Rotate {theta}")
    req(pos.Finish(),f"Finish {phi}")

    after={k:list(v.GetPlacement().GetMatrix3D()) for k,v in objs.items()}
    measured={k:rotation_delta_deg(before[k],after[k]) for k in objs}
    rack_rel1=relative_translation(after["rack6"],after["guide7"])
    rack_slide=abs(rack_rel1[0]-rack_rel0[0])
    net_extension=rack_slide-R*math.radians(phi)

    expected={
        "gear2":principal(theta),
        "wheel4":principal(theta*25.0/18.0),
        "pinion10":principal(theta*25.0/18.0),
        "wheel3":phi,
        "carrier8":phi,
        "guide7":phi,
        "rack6":phi,
    }
    expected_slide=R*math.radians(theta)
    expected_net=R*math.radians(theta-phi)

    for k,v in expected.items():
        req(abs(measured[k]-v)<=0.20,f"state {phi}: {k} {measured[k]} vs {v}")
    req(abs(rack_slide-expected_slide)<=0.20,f"state {phi}: rack slide {rack_slide} vs {expected_slide}")
    req(abs(net_extension-expected_net)<=0.20,f"state {phi}: net extension {net_extension} vs {expected_net}")

    rec={
        "carrier_deg":phi,
        "input_deg":theta,
        "measured_principal_deg":measured,
        "rack_slide_mm":rack_slide,
        "expected_rack_slide_mm":expected_slide,
        "net_extension_mm":net_extension,
        "expected_net_extension_mm":expected_net,
    }
    results.append(rec)
    print("STATE_PASS",json.dumps(rec,ensure_ascii=False),flush=True)
    doc.Close(c.kdDoNotSaveChanges)

final=results[-1]
req(abs(final["net_extension_mm"]-45.0294947014537)<=0.20,
    f"final net extension {final['net_extension_mm']}")
print("MOTION_STATES",json.dumps(results,ensure_ascii=False),flush=True)
print("RESULT=7338048_NATIVE_7_STATES_PASS",flush=True)
