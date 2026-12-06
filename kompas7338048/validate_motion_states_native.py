from __future__ import annotations
import json, math, pathlib, time
import ksapi
from constants import constants as c
from constants3d import constants as c3d

A3D=pathlib.Path("animation7338048/7338048_Механизм_Сборка_ANIMATION.a3d").resolve()
I=(18.0/25.0)*(59.0/27.0)
R=50.0

def req(v,msg):
    if v is None or (isinstance(v,bool) and not v):
        raise RuntimeError(msg)
    return v

def matrix(part):
    a=[float(x) for x in part.GetPlacement().GetMatrix3D()]
    req(len(a)==16,f"matrix len {len(a)}")
    return a

def rot3(m): return [[m[r*4+c] for c in range(3)] for r in range(3)]
def tr(a): return [[a[j][i] for j in range(3)] for i in range(3)]
def mm(a,b): return [[sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
def delta_deg(m0,m1):
    rr=mm(rot3(m1),tr(rot3(m0)))
    x=max(-1.0,min(1.0,(rr[0][0]+rr[1][1]+rr[2][2]-1.0)/2.0))
    return math.degrees(math.acos(x))
def principal(x):
    y=abs(x)%360.0
    return y if y<=180 else 360-y
def translation(m): return [m[12],m[13],m[14]]
def rowmul(v,Rm): return [sum(v[k]*Rm[k][j] for k in range(3)) for j in range(3)]
def relative(child,parent):
    d=[translation(child)[i]-translation(parent)[i] for i in range(3)]
    return rowmul(d,tr(rot3(parent)))

app=None
for _ in range(60):
    try: app=ksapi.GetKompas()
    except Exception: app=None
    if app is not None: break
    time.sleep(1)
req(app,"KOMPAS API")
docs=req(app.GetDocuments(),"Documents")
doc=req(docs.Open(str(A3D),True,False),"open animation A3D")
try:
    d3=req(ksapi.IKompasDocument3D(doc),"I3D")
    top=req(d3.GetTopPart(),"top")
    req(top.RebuildModel(True),"initial rebuild")
    parts=top.GetParts(); req(parts.GetCount()==10,"components")
    objs={
      "gear2":parts.GetPart(1),"wheel3":parts.GetPart(2),"wheel4":parts.GetPart(3),
      "rack6":parts.GetPart(5),"guide7":parts.GetPart(6),"carrier8":parts.GetPart(7),
      "pinion10":parts.GetPart(9)
    }
    mates=d3.GetMateConstraints()
    req(mates.GetCount()>=16,f"mates {mates.GetCount()}")
    initial={k:matrix(v) for k,v in objs.items()}
    rack0=relative(initial["rack6"],initial["guide7"])
    results=[]

    # Drive the mechanism continuously. A single 0 -> 141.6 degree Positioner
    # command makes the intermediate rigid group cross 180 degrees, where an
    # interactive positioner may choose the equivalent principal orientation.
    # A real animation advances incrementally, so use six equal working steps.
    delta_phi=15.0
    delta_theta=I*delta_phi

    for step,phi in enumerate([15.,30.,45.,60.,75.,90.], start=1):
        pos=req(d3.GetComponentPositioner(),"positioner")
        gear=objs["gear2"]
        axis=req(gear.GetDefaultObject(c3d.o3d_axisOZ),"gear axis")
        req(pos.InitAxis(axis),"InitAxis")
        rc=pos.Prepare(gear,c3d.pnRotate)
        req(rc==0,f"Prepare rc={rc} at step {step}")
        req(pos.RotateComponent(math.radians(delta_theta)),f"Rotate step {step}")
        req(pos.Finish(),f"Finish step {step}")

        theta=I*phi
        current={k:matrix(v) for k,v in objs.items()}
        rack1=relative(current["rack6"],current["guide7"])
        measured={k:delta_deg(initial[k],current[k]) for k in objs}
        slide=abs(rack1[0]-rack0[0])
        expected={
          "gear2":principal(theta),
          "wheel4":principal(theta*25.0/18.0),
          "pinion10":principal(theta*25.0/18.0),
          "wheel3":principal(phi),
          "carrier8":principal(phi),
          "guide7":principal(phi),
          "rack6":principal(phi),
        }
        total_pitch_path=R*math.radians(theta)
        carrier_wrap=R*math.radians(phi)
        expected_slide=R*math.radians(theta-phi)
        rec={"step":step,"carrier_deg":phi,"input_deg":theta,"measured_deg":measured,
             "expected_deg":expected,
             "total_pitch_path_mm":total_pitch_path,"carrier_wrap_mm":carrier_wrap,
             "rack_slide_mm":slide,"expected_slide_mm":expected_slide}
        print("STATE",json.dumps(rec,ensure_ascii=False),flush=True)
        for k,v in expected.items():
            req(abs(measured[k]-v)<=0.25,f"{phi} {k}: {measured[k]} != {v}")
        req(abs(slide-expected_slide)<=0.25,f"{phi} slide {slide} != {expected_slide}")
        results.append(rec)

    req(abs(results[-1]["rack_slide_mm"]-45.0294947014537)<=0.25,"final rack extension")
    req(abs(results[-1]["carrier_deg"]-90.0)<=1e-9,"final carrier target")
    req(abs(results[-1]["input_deg"]-141.6)<=1e-9,"final input target")
    req(abs(results[-1]["total_pitch_path_mm"]-
            (results[-1]["carrier_wrap_mm"]+results[-1]["rack_slide_mm"]))<=0.25,
        "pitch path decomposition")
    print("RESULT=7338048_NATIVE_6_STATE_NUMERIC_PASS",flush=True)
finally:
    doc.Close(c.kdDoNotSaveChanges)
