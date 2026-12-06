from __future__ import annotations
import json, math, pathlib, shutil, time
import ksapi
from constants import constants as c
from constants3d import constants as c3d

A3D=pathlib.Path("animation7338048/7338048_Механизм_Сборка_ANIMATION.a3d").resolve()
OUT=pathlib.Path("video7338048/frames").resolve()
N=136
INPUT_TOTAL_DEG=141.6
CARRIER_TOTAL_DEG=90.0
R=50.0
I=INPUT_TOTAL_DEG/CARRIER_TOTAL_DEG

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
def translation(m): return [m[12],m[13],m[14]]
def rowmul(v,Rm): return [sum(v[k]*Rm[k][j] for k in range(3)) for j in range(3)]
def relative(child,parent):
    d=[translation(child)[i]-translation(parent)[i] for i in range(3)]
    return rowmul(d,tr(rot3(parent)))

def get_app():
    for _ in range(60):
        try: app=ksapi.GetKompas()
        except Exception: app=None
        if app is not None: return app
        time.sleep(1)
    raise RuntimeError("KOMPAS API unavailable")

def raster_param(doc):
    raw=req(doc.GetInterface(c.ksObjectRasterConvertParameters),"raster interface")
    p=req(ksapi.IRasterConvertParameters(raw),"raster params")
    req(p.Clear(),"raster clear")
    p.SetRasterFormat(2)  # ksRasterFormatJPG
    p.SetColorBPP(24)
    p.SetGreyScale(False)
    p.SetResolution(96)
    p.SetScale(0.5)
    p.SetSaveWorkArea(True)
    p.SetUncompressed(False)
    return p

def export_frame(doc,p,index):
    fn=OUT/f"frame{index:03d}.jpg"
    req(doc.SaveAsToRasterFormat(str(fn),p),f"raster frame {index}")
    req(fn.exists() and fn.stat().st_size>1000,f"small/missing frame {index}")
    head=fn.read_bytes()[:2]
    req(head==b"\xff\xd8",f"frame {index} is not JPEG: {head!r}")
    return fn.stat().st_size

def main():
    if OUT.parent.exists(): shutil.rmtree(OUT.parent)
    OUT.mkdir(parents=True)
    app=get_app()
    doc=req(app.GetDocuments().Open(str(A3D),True,False),"open A3D")
    try:
        d3=req(ksapi.IKompasDocument3D(doc),"I3D")
        top=req(d3.GetTopPart(),"top")
        req(top.RebuildModel(True),"rebuild")
        parts=top.GetParts(); req(parts.GetCount()==10,f"parts {parts.GetCount()}")
        mates=d3.GetMateConstraints(); req(mates.GetCount()==16,f"mates {mates.GetCount()}")
        objs={
          "gear2":parts.GetPart(1),"wheel3":parts.GetPart(2),"wheel4":parts.GetPart(3),
          "rack6":parts.GetPart(5),"guide7":parts.GetPart(6),"carrier8":parts.GetPart(7),
          "pinion10":parts.GetPart(9)
        }
        initial={k:matrix(v) for k,v in objs.items()}
        rack0=relative(initial["rack6"],initial["guide7"])
        p=raster_param(doc)
        sizes=[]
        sizes.append(export_frame(doc,p,0))

        delta_deg_input=INPUT_TOTAL_DEG/(N-1)
        gear=objs["gear2"]
        axis=req(gear.GetDefaultObject(c3d.o3d_axisOZ),"gear axis")
        for idx in range(1,N):
            pos=req(d3.GetComponentPositioner(),"positioner")
            req(pos.InitAxis(axis),f"InitAxis {idx}")
            rc=pos.Prepare(gear,c3d.pnRotate)
            req(rc==0,f"Prepare {idx}: rc={rc}")
            req(pos.RotateComponent(math.radians(delta_deg_input)),f"Rotate {idx}")
            req(pos.Finish(),f"Finish {idx}")
            try:
                doc.RedrawDocument()
            except Exception:
                pass
            try:
                app.PumpWaitingMessages()
            except Exception:
                pass
            sizes.append(export_frame(doc,p,idx))
            if idx in (1,34,68,102,135):
                print("FRAME_PROGRESS",idx,"input_deg",idx*delta_deg_input,
                      "size",sizes[-1],flush=True)

        final={k:matrix(v) for k,v in objs.items()}
        carrier=delta_deg(initial["carrier8"],final["carrier8"])
        input_angle=delta_deg(initial["gear2"],final["gear2"])
        rack1=relative(final["rack6"],final["guide7"])
        slide=abs(rack1[0]-rack0[0])
        print("FINAL_STATE",json.dumps({
            "frames":N,
            "input_principal_deg":input_angle,
            "carrier_deg":carrier,
            "rack_slide_mm":slide,
            "expected_input_deg":INPUT_TOTAL_DEG,
            "expected_carrier_deg":CARRIER_TOTAL_DEG,
            "expected_rack_slide_mm":R*math.radians(INPUT_TOTAL_DEG-CARRIER_TOTAL_DEG),
            "min_frame_bytes":min(sizes),
            "max_frame_bytes":max(sizes),
            "sum_frame_bytes":sum(sizes)
        },ensure_ascii=False),flush=True)
        req(abs(input_angle-INPUT_TOTAL_DEG)<=0.25,f"input final {input_angle}")
        req(abs(carrier-CARRIER_TOTAL_DEG)<=0.25,f"carrier final {carrier}")
        req(abs(slide-45.0294947014537)<=0.25,f"rack final {slide}")
        req(len(list(OUT.glob("frame*.jpg")))==N,"frame count")
        print("RESULT=7338048_KOMPAS_NATIVE_FRAMES_PASS",flush=True)
    finally:
        doc.Close(c.kdDoNotSaveChanges)

if __name__=="__main__":
    main()
