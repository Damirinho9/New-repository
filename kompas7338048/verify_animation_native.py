from __future__ import annotations
import shutil, time
from pathlib import Path

import ksapi
from constants import constants as c
from constants3d import constants as c3d
import native_lib as lib

ROOT=Path("animation7338048").resolve()
A3D="7338048_Механизм_Сборка_ANIMATION.a3d"

EXPECTED=[
    ("stage1",c3d.ksMMotionRotation,c3d.ksMMotionRotation,18.0,25.0),
    ("stage2",c3d.ksMMotionRotation,c3d.ksMMotionRotation,59.0,27.0),
    ("rack",c3d.ksMMotionRotation,c3d.ksMMotionLinear,1.0,50.0),
]

def req(v,msg):
    if v is None or (isinstance(v,bool) and not v):
        raise RuntimeError(msg)
    return v

def app_get():
    for _ in range(60):
        try:a=ksapi.GetKompas()
        except Exception:a=None
        if a is not None:return a
        time.sleep(1)
    raise RuntimeError("KOMPAS API unavailable")

def transmission_signature(t):
    return (
        int(t.GetMotionType1()),
        int(t.GetMotionType2()),
        float(t.GetScale1()),
        float(t.GetScale2()),
    )

def match_expected(sig, e):
    return (
        sig[0]==e[1] and sig[1]==e[2] and
        abs(sig[2]-e[3])<1e-9 and abs(sig[3]-e[4])<1e-9
    )

def inspect_doc(app,path):
    doc=req(app.GetDocuments().Open(str(path),True,False),f"open {path}")
    try:
        req(doc.GetDocumentType()==c.ksDocumentAssembly,f"wrong type {doc.GetDocumentType()}")
        d3=req(ksapi.IKompasDocument3D(doc),"I3D")
        top=req(d3.GetTopPart(),"top")
        req(top.GetParts().GetCount()==10,f"component count {top.GetParts().GetCount()}")
        req(top.RebuildModel(True),"rebuild")
        mates=req(d3.GetMateConstraints(),"mates")
        print("VERIFY_MATES",mates.GetCount(),flush=True)
        req(mates.GetCount()>=16,f"mate count {mates.GetCount()}")

        found=set()
        type_counts={}
        for i in range(mates.GetCount()):
            m=req(mates.GetMateConstraint3D(i),f"mate {i}")
            typ=int(m.GetConstraintType())
            type_counts[typ]=type_counts.get(typ,0)+1
            print("VERIFY_MATE",i,m.GetName(),typ,flush=True)
            if typ!=c3d.mc_Transmission:
                continue
            t=req(ksapi.IMate3DTransmission(m),f"cast transmission {i}")
            sig=transmission_signature(t)
            print("VERIFY_TRANS",i,m.GetName(),sig,
                  "dir",t.GetDirection1(),t.GetDirection2(),
                  "axis1",bool(t.GetRotationAxis1()),
                  "axis2",bool(t.GetRotationAxis2()),
                  "traj1",bool(t.GetTrajectory1()),
                  "traj2",bool(t.GetTrajectory2()),flush=True)
            req(t.GetBaseObject1() is not None and t.GetBaseObject2() is not None,
                f"transmission {i} missing base objects")
            req(t.GetRotationAxis1() is not None,f"transmission {i} missing rotation axis 1")
            if sig[1]==c3d.ksMMotionRotation:
                req(t.GetRotationAxis2() is not None,f"transmission {i} missing rotation axis 2")
                req(t.GetDirection1()!=t.GetDirection2(),f"RR transmission {i} directions must oppose")
            elif sig[1]==c3d.ksMMotionLinear:
                req(t.GetTrajectory2() is not None,f"RL transmission {i} missing trajectory2")
            for e in EXPECTED:
                if match_expected(sig,e):
                    found.add(e[0])

        req(type_counts.get(c3d.mc_Transmission,0)==3,
            f"expected 3 transmissions, got {type_counts}")
        req(found=={e[0] for e in EXPECTED},
            f"missing transmission signatures: {set(e[0] for e in EXPECTED)-found}")
        print("VERIFY_TRANSMISSION_SIGNATURES_OK",sorted(found),flush=True)
        return mates.GetCount()
    finally:
        doc.Close(c.kdDoNotSaveChanges)

def main():
    app=app_get()
    path=ROOT/A3D
    lib.native_gate(path)
    n=inspect_doc(app,path)

    portable=Path("animation7338048_portable").resolve()
    if portable.exists(): shutil.rmtree(portable)
    shutil.copytree(ROOT,portable)
    src=Path("native7338048").resolve()
    src_hidden=Path("native7338048__hidden").resolve()
    anim_hidden=Path("animation7338048__hidden").resolve()
    try:
        if src_hidden.exists(): shutil.rmtree(src_hidden)
        if anim_hidden.exists(): shutil.rmtree(anim_hidden)
        if src.exists(): src.rename(src_hidden)
        ROOT.rename(anim_hidden)
        pn=inspect_doc(app,portable/A3D)
        print("PORTABLE_ANIMATION_OK",pn,flush=True)
    finally:
        if not ROOT.exists() and anim_hidden.exists(): anim_hidden.rename(ROOT)
        if not src.exists() and src_hidden.exists(): src_hidden.rename(src)

    print("RESULT=7338048_ANIMATION_NATIVE_VERIFY_PASS",flush=True)

if __name__=="__main__":
    main()
